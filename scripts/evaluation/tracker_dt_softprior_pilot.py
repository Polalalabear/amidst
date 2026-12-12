"""Issue #922: replay the frozen badge and tracking ablations offline for zero API spend."""

from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import tracker_n1 as n1
import tracker_n3 as n3
import tracker_n3_reid as n3l
import tracker_n6_appearance as appearance
import tracker_n6_frames as frame_source
import tracker_n6_scores as frame_scores
from amidst.live_mode.color import _hsv

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'local/evidence'
PACK = EVIDENCE / 'e8-pack-20261128/pack'
CACHE = EVIDENCE / 'tracker-n5-cloud-20261201/r1'
N6_SCORES = EVIDENCE / 'tracker-n6-20261130/scores.json'
DT_GRAPH = ROOT / 'configs/q1q5/graphs/r004/camera_graph_v3_1.json'
N6_REPORTS = ROOT / 'report/tracker/data/n6'
OUT = ROOT / 'report/tracker/data/dt-softprior-pilot'
DOC = ROOT / 'docs/evaluation/TRACKER_DT_SOFTPRIOR_PILOT_20261205.md'
RUN_COMMAND = 'PYTHONPATH=src .venv/bin/python scripts/evaluation/tracker_dt_softprior_pilot.py'

BADGE_ROI = (0.18, 0.32)
MAX_SPEED_MPS = 2.5
POSITION_TOL_M = 1.5
EXCESS_DECAY_M = 1.0
ESCAPE_FLOOR = 0.05
DISCONNECTED_WEIGHT = 0.25
EXTRA_HOP_WEIGHT = 0.5
ANCHOR_MIN_P = 0.5
PINS = {
    str(DT_GRAPH.relative_to(ROOT)): 'e250413a0d0a2aeb61bd98bb1763236b1e39127f919cee1ee3ca3bd906b78409',
    str(N6_SCORES.relative_to(ROOT)): '2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d',
    'report/tracker/data/n1/entry_a.json': 'fbca7091c1f5594b88283e286c78c5847fdbe9b947700c42479e07611ccbf2cb',
    'report/tracker/data/n1/entry_b.json': '8463f180d9f869287a716c5f621b911063178a2c9325dcf08b8bce65195b9a03',
    'report/tracker/data/n3-l/arms_report.json': '2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13',
    'report/tracker/data/n3-l/entry_b.json': '8a705d56f8dbb523bb393946a453b717d42c9c8bd3c7653a9eee56484d7f89f6',
    'report/tracker/data/n6/frames.json': 'b2db54b2d258c63a6ff157d1ce7d83ad58cf780c9987c00a64763a3c1ebb3b2e',
    'report/tracker/data/n6/single_point.json': '03d8905d3e6377f1fb46854c48130b2aa47022623b9640f919e15b48d789bf39',
    'report/tracker/data/n6/closed_loop.json': '610f7414dc0f0909504ded8b82e68edced886b7e1c9dd7c5885576a214c74459',
}
METRICS = ('follow_rate', 'wrong_person_s', 'wrong_camera_s', 'blind_fl_s', 'wrong_plus_blind_fl_s', 'lost_s')
BASELINES = {'N1': ('report/tracker/data/n1/entry_b.json', 0.4220),
             'N3-L': ('report/tracker/data/n3-l/entry_b.json', 0.6811)}
N6_METHODS = {
    'badge': ('L_bd',),
    'N6a': ('L_hue', 'L_bp', 'L_bd'),
    'N6a+N6b': ('L_hue', 'L_bp', 'L_bd', 'L_reid'),
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def pinned_json(path: Path, digest: str) -> dict:
    raw = path.read_bytes()
    if sha(raw) != digest:
        raise SystemExit(f'PIN_MISMATCH {path.relative_to(ROOT)}')
    return json.loads(raw)


def fixed_badge(crop: np.ndarray) -> bool | None:
    """Apply the frozen badge pixel rule only within the upper chest of a detection."""
    height = crop.shape[0]
    if height < appearance.BADGE_MIN_H or not crop.size:
        return None
    start, end = (math.floor(height * value) for value in BADGE_ROI)
    _, saturation, value = _hsv(crop[start:end])
    chroma = (saturation >= appearance.CHROMA_S) & (value >= appearance.CHROMA_V)
    if np.count_nonzero(chroma) < appearance.CHROMA_MIN:
        return None
    left = np.logical_or.accumulate(chroma, axis=1)
    right = np.logical_or.accumulate(chroma[:, ::-1], axis=1)[:, ::-1]
    bright = (value >= appearance.BADGE_V) & (saturation <= appearance.BADGE_S)
    count = int(np.count_nonzero(bright[:, 1:-1] & left[:, :-2] & right[:, 2:]))
    return count >= appearance.BADGE_MIN_PX and count / chroma.size >= appearance.BADGE_FRAC


def camera_hops(graph: dict) -> dict:
    """Directed shortest hop lengths over the committed static transition edges."""
    neighbors = {camera['camera_id']: [] for camera in graph['cameras']}
    for edge in graph['transitions']:
        neighbors[edge['from_camera_id']].append(edge['to_camera_id'])
    hops = {}
    for start in sorted(neighbors):
        visited, pending = {start: 0}, deque([start])
        while pending:
            camera = pending.popleft()
            for linked in neighbors[camera]:
                if linked not in visited:
                    visited[linked] = visited[camera] + 1
                    pending.append(linked)
        hops[start] = visited
    return hops


@dataclass(frozen=True)
class Anchor:
    tick: int
    xy: tuple[float, float]
    cameras: tuple[str, ...]


def anchor_of(tick: int, observation: dict) -> Anchor:
    return Anchor(tick, tuple(observation['xy']), tuple(sorted(m['camera_id'] for m in observation['members'])))


def transition_weight(hops: dict, previous: Anchor | None, current: Anchor, dt_s: float) -> float:
    if previous is None or current.tick <= previous.tick:
        return 1.0
    topology = max(
        1.0 if a == b or a not in hops or b not in hops else
        EXTRA_HOP_WEIGHT ** max(0, hops[a][b] - 1) if b in hops[a] else DISCONNECTED_WEIGHT
        for a in previous.cameras for b in current.cameras
    )
    elapsed = (current.tick - previous.tick) * dt_s
    excess = max(0.0, math.dist(previous.xy, current.xy) - POSITION_TOL_M - MAX_SPEED_MPS * elapsed)
    return max(ESCAPE_FLOOR, topology * math.exp(-excess / EXCESS_DECAY_M))


class SoftPrior:
    """Add the geometry to the target's association LR and keep its anchor in belief snapshots."""

    def __init__(self, *args, hops: dict, **kwargs):
        super().__init__(*args, **kwargs)
        self.hops = hops
        self.anchor = None
        if self.spec['alpha'] != 1.0:
            raise ValueError('The pilot requires the frozen N3 alpha of 1')

    def _snapshot(self):
        return super()._snapshot(), self.anchor

    def _restore(self, snapshot):
        belief, self.anchor = snapshot
        super()._restore(belief)

    def _lr_vector(self, tick, obs):
        lr = super()._lr_vector(tick, obs)
        if self.anchor is not None:
            for j, observation in enumerate(obs):
                weight = transition_weight(self.hops, self.anchor, anchor_of(tick, observation), self.p['dt_s'])
                if weight != 1.0:
                    lr[j] = lr.get(j, 1.0) * weight
        return lr

    def _belief_step(self, tick, obs):
        asc, had, acquired = super()._belief_step(tick, obs)
        if obs and acquired:
            j = min(range(len(obs)), key=lambda i: (math.dist(obs[i]['xy'], self.acquire[1]), i))
            if math.dist(obs[j]['xy'], self.acquire[1]) <= n1.ACQUIRE_RADIUS_M:
                self.anchor = anchor_of(tick, obs[j])
        elif obs and self.target is not None:
            for i, track in enumerate(had):
                if track.tid == self.target:
                    probs = asc['p_assign'][i]
                    j = max(range(len(obs)), key=lambda k: (probs[k], -k))
                    if probs[j] >= ANCHOR_MIN_P:
                        self.anchor = anchor_of(tick, obs[j])
                    break
        return asc, had, acquired


class N1SoftPrior(SoftPrior, n3.N3Tracker):
    """N3's shared N1 belief path with queries disabled."""


class N3LSoftPrior(SoftPrior, n3l.N3LTracker):
    """Keep the frozen cache and provisional re-ID path, including delayed replay."""


def replay_tracking(inp, arm, tau, source, reid, hops=None):
    """Run only from frozen observations and inference-side caches."""
    p = dict(n1.PARAMS, tau_show=tau)
    if arm == 'N1' and hops is None:
        return {cid: doc['rows'] for cid, doc in n1.run_all(inp, p).items()}
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, b1 = inp['ticks'][cid], inp['b1'][cid]
        args = (cid, meta['cameras'], inp['graph'], n1.first_acquire(b1))
        if arm == 'N1':
            tracker = N1SoftPrior(*args, None, n3.NullSource(), p=p, hops=hops)
        else:
            cls = n3l.N3LTracker if hops is None else N3LSoftPrior
            kwargs = {} if hops is None else {'hops': hops}
            tracker = cls(*args, appearance.reference_of(b1), source, p=p, reid=reid,
                          lspec=n3l.L_ARMS['N3-L'], **kwargs)
        last = rows[-1]['tick']
        out[cid] = [tracker.step3(row['tick'], row['cands'], row['dets'], last)[0] for row in rows]
    return out


def verify_baseline_rows(arm, rows, frozen):
    if set(rows) != set(frozen):
        raise SystemExit(f'BASELINE_CASES_DIFFER {arm}')
    for cid, case_rows in rows.items():
        if arm == 'N1':
            data = case_rows
            expected = frozen[cid]['rows_sha256']
        else:
            data = {'schema': n3l.SCHEMA, 'case_id': cid, 'arm': arm, 'identity': 'UNCONFIRMED', 'rows': case_rows}
            expected = frozen[cid]['sha256']
        if sha(n1.dump_bytes(data)) != expected:
            raise SystemExit(f'BASELINE_ROWS_DIFFER {arm} {cid}')
    return len(rows)


def load_observations(pack):
    inp = n1.load(pack)
    inp['scene'] = {cid: json.loads(pack.read(meta['scene'])) for cid, meta in inp['cases'].items()}
    inp['cameras'] = json.loads(pack.read('part2/cameras.catalog.json'))['cameras']
    return inp


def rebuild_badge_scores(inp, frozen_doc, frames):
    """Keep all non-badge fields frozen and verify each original badge flag from the pixels."""
    if frozen_doc['gt_read'] is not False or set(frozen_doc['cases']) != set(inp['cases']):
        raise SystemExit('N6_SCORES_INPUT_MISMATCH')
    fields = frozen_doc['det_fields']
    badge_index, lr_index = (fields.index(name) for name in ('badge', 'L_bd'))
    original = {'det_fields': fields, 'cases': {}}
    fixed = {'det_fields': fields, 'cases': {}}
    n_crops = 0
    for cid, rows in sorted(inp['ticks'].items()):
        case = frozen_doc['cases'][cid]
        new_dets = {}
        for row in rows:
            for cam, dets in sorted(row['dets'].items()):
                if not dets:
                    continue
                frame = frames.load(cid, row['tick'], cam)
                for i, det in enumerate(dets):
                    key = appearance.det_key(row['tick'], cam, i)
                    crop = appearance.crop_of(frame, det['bbox'])
                    values = case['dets'][key]
                    if appearance.attributes(crop)['badge'] != values[badge_index]:
                        raise SystemExit(f'ORIGINAL_BADGE_DIFFERS {cid} {key}')
                    new_values = list(values)
                    new_values[badge_index] = fixed_badge(crop)
                    new_values[lr_index] = appearance.attribute_loglr('badge', new_values[badge_index])
                    new_dets[key] = new_values
        if new_dets.keys() != case['dets'].keys():
            raise SystemExit(f'N6_SCORE_KEYS_DIFFER {cid}')
        original['cases'][cid] = {'reference': case['reference'], 'dets': case['dets']}
        fixed['cases'][cid] = {'reference': case['reference'], 'dets': new_dets}
        n_crops += len(new_dets)
    return original, fixed, n_crops


def load_scoring():
    """The only input path that opens GT sidecars."""
    import tracker_stage0 as stage0

    idx = EVIDENCE / 'e8-pack-20261128/mac_index.json'
    f4_report = EVIDENCE / 'f4-658-20261122/report.json'
    gt_roots = [EVIDENCE / 'e3-gt-rebuilt-20261130', EVIDENCE / 'e6-formal-20261127']
    pack = stage0.PinnedPack(PACK, stage0.PACK_MANIFEST_SHA)
    scoring = stage0.load_inputs(pack, pinned_json(idx, stage0.MAC_INDEX_SHA), gt_roots)
    if stage0.check_gt_set(scoring) != 'rebuilt':
        raise SystemExit('EXPECTED_REBUILT_E3_GT')
    stage0.check_tick_coverage(scoring)
    scorer = stage0.load_scorer()
    regime = stage0.regimes(scoring)
    b1 = stage0.score_group(scorer, scoring, scoring['b1'], regime)
    if {k: b1['totals'][k] for k in stage0.E8_B1} != stage0.E8_B1:
        raise SystemExit('FROZEN_B1_SCORE_DIFFERS')
    compared, bad = stage0.f4_case_differences(b1['per_case'], pinned_json(f4_report, stage0.F4_REPORT_SHA))
    if bad or compared != 16:
        raise SystemExit(f'REBUILT_GT_F4_CASES_DIFFER {compared} {bad}')
    return scorer, scoring, regime


def metric_vector(counts, tick_s):
    correct, visible, wrong, wrong_cam, blind, lost = counts.T
    return np.stack((correct / visible, wrong * tick_s, wrong_cam * tick_s,
                     blind * tick_s, (wrong + blind) * tick_s, lost * tick_s), axis=-1)


def score_tracking(scorer, scoring, regime, rows):
    import tracker_stage0 as stage0

    result = stage0.score_group(scorer, scoring, rows, regime)
    families = {meta['family']: Counter() for meta in scoring['cases'].values()}
    for cid, classes in result['classes'].items():
        if tuple(sorted(classes)) != tuple(row['tick'] for row in rows[cid]):
            raise SystemExit(f'SCORER_TICK_COVERAGE_DIFFERS {cid}')
        families[scoring['cases'][cid]['family']].update(classes.values())
    values = []
    for fam in sorted(families):
        counts = families[fam]
        wrong_cam = counts['WRONG_CAMERA']
        values.append((counts['CORRECT'], sum(counts[k] for k in scorer.VISIBLE_CLASSES),
                       counts['WRONG_PERSON'] + wrong_cam, wrong_cam, counts['FALSE_LOCK'], counts['LOST']))
    per_family = np.asarray(values)
    point = metric_vector(per_family.sum(axis=0), n1.PARAMS['dt_s'])
    # Match the frozen scorer's published precision (four decimal places for the follow fraction).
    metrics = {key: round(float(v), 4 if key == 'follow_rate' else 1) for key, v in zip(METRICS, point)}
    return metrics, per_family


def bootstrap_samples(n_families, count, seed):
    rng = random.Random(seed)
    return np.array([[rng.randrange(n_families) for _ in range(n_families)] for _ in range(count)])


def confidence_intervals(samples):
    # Match e3_scoring.cluster_bootstrap's empirical percentile order statistics.
    ordered = np.sort(samples, axis=0)
    low = int(((1 - 0.95) / 2) * len(ordered))
    high = min(int((1 - (1 - 0.95) / 2) * len(ordered)), len(ordered) - 1)
    return {k: [round(float(ordered[j, i]), 6) for j in (low, high)] for i, k in enumerate(METRICS)}


def add_tracking_arm(arms, boot, name, rows, metrics, counts, samples, families):
    boot[name] = metric_vector(counts[samples].sum(axis=1), n1.PARAMS['dt_s'])
    arms[name] = {'metrics': metrics, 'ci95_family_bootstrap': confidence_intervals(boot[name]),
                  'case_rows_sha256': {cid: sha(n1.dump_bytes(data)) for cid, data in sorted(rows.items())},
                  'family_counts': {family: dict(zip(
                      ('correct_ticks', 'visible_ticks', 'wrong_person_ticks', 'wrong_camera_ticks', 'blind_fl_ticks', 'lost_ticks'),
                      map(int, ticks))) for family, ticks in zip(families, counts)},
                  'correct_ticks': int(counts[:, 0].sum()), 'visible_ticks': int(counts[:, 1].sum())}


def badge_ablation(scorer, scoring, regime, inp, docs):
    import tracker_n6_eval as n6_eval

    passive, _, seen = n6_eval.run_arm(inp, inp['graph'], lambda cid: n6_eval.keep_policy)
    if not all(n6_eval.H.b1_reproduced(rows, inp['b1'][cid])['ok'] for cid, rows in passive.items()):
        raise SystemExit('PASSIVE_B1_ROWS_DIFFER')
    asks = n6_eval.ask_table(scorer, scoring, seen)
    frozen = pinned_json(N6_REPORTS / 'single_point.json', PINS['report/tracker/data/n6/single_point.json'])
    reference = frozen['single_point']['all_triggers']
    trigger_counts = dict(sorted(Counter(a['trigger'] for a in asks).items()))
    if len(asks) != 632 or trigger_counts != reference['asks_by_trigger']:
        raise SystemExit('N6_TRIGGER_COHORT_DIFFERS')

    # Closed-loop rows also use only the observation inputs and the appearance score lookup.
    closed_ref = pinned_json(N6_REPORTS / 'closed_loop.json', PINS['report/tracker/data/n6/closed_loop.json'])
    by_method, closed = {}, {}
    for variant, doc in docs.items():
        scores = n6_eval.Scores(doc)
        for name, fields in N6_METHODS.items():
            entry = n6_eval.single_point(scorer, asks, scores, fields, bootstrap=True)
            original = reference['ablations']['badge_only'] if name == 'badge' else reference['methods'][name]
            if variant == 'orig' and any(entry[k] != original[k] for k in ('crops', 'auc_T_vs_A', 'auc_T_vs_B', 'top1')):
                raise SystemExit(f'N6_SINGLE_POINT_BASELINE_DIFFERS {name}')
            by_method[f'{name}_{variant}'] = entry
            if name == 'badge':
                continue
            policy = n6_eval.arm_policy(scores, (name, 'list', {}))
            rows, info, _ = n6_eval.run_arm(inp, inp['graph'], policy)
            metrics, _ = score_tracking(scorer, scoring, regime, rows)
            if variant == 'orig':
                expected = closed_ref['arms'][f'B1+{name}']['totals']
                keys = {'blind_fl_s': 'false_lock_s'}
                if any(v != expected[keys.get(k, k)] for k, v in metrics.items() if k != 'wrong_plus_blind_fl_s'):
                    raise SystemExit(f'N6_CLOSED_LOOP_BASELINE_DIFFERS {name}')
            closed[f'B1+{name}_{variant}'] = {'metrics': metrics, **info}
    rates = {variant: badge_prevalence(scorer, scoring, n6_eval, doc) for variant, doc in docs.items()}
    return {'asks': len(asks), 'asks_by_trigger': trigger_counts, 'single_point': by_method,
            'closed_loop': closed, 'all_crops_badge_prevalence': rates}


def badge_prevalence(scorer, scoring, n6_eval, doc):
    """Evaluate badge trigger rates on all detections, including outside the ask cohort."""
    counts = {label: Counter() for label in ('T', 'A', 'B', 'C', 'NONE')}
    index = doc['det_fields'].index('badge')
    for cid, rows in sorted(scoring['ticks'].items()):
        actors = n6_eval.actors_by_tick(scoring['gt'][cid])
        dets = doc['cases'][cid]['dets']
        for row in rows:
            for key, label in n6_eval.labels_at(scorer, row, actors[row['tick']]).items():
                counts[label][dets[key][index]] += 1
    return {label: {'detected': c[True], 'missing': c[None], 'total': c.total(),
                    'rate_all_boxes': round(c[True] / c.total(), 6) if c else None}
            for label, c in counts.items()}


def main():
    pack = n1.Pack(PACK)
    inp = load_observations(pack)
    families = sorted({meta['family'] for meta in inp['cases'].values()})
    if len(inp['cases']) != 28 or len(families) != 16:
        raise SystemExit('UNEXPECTED_PILOT_COHORT')
    receipts = {rel: pinned_json(ROOT / rel, PINS[rel]) for rel in (
        'report/tracker/data/n1/entry_a.json', 'report/tracker/data/n3-l/arms_report.json')}
    frozen_n1, frozen_n3l = receipts.values()
    cache, reid = n3.CacheSource(CACHE), n3l.ReidScores(N6_SCORES)
    if cache.sha256 != frozen_n3l['source_sha256'] or reid.sha256 != frozen_n3l['reid_sha256']:
        raise SystemExit('N3_L_CACHE_OR_REID_PIN_MISMATCH')
    if reid.sha256 != PINS[str(N6_SCORES.relative_to(ROOT))]:
        raise SystemExit('N6_SCORE_PIN_MISMATCH')
    code_pins = {**frozen_n1['code_sha256'], **frozen_n3l['code_sha256']}
    for rel, digest in code_pins.items():
        if sha((ROOT / rel).read_bytes()) != digest:
            raise SystemExit(f'FROZEN_CODE_DIFFERS {rel}')

    rows_by_arm, baseline_rows = {}, {}
    for name, frozen in (('N1', frozen_n1['per_case']), ('N3-L', frozen_n3l['arms']['N3-L']['cases'])):
        print(f'Replaying frozen {name} baseline', flush=True)
        rows_by_arm[name] = replay_tracking(inp, name, 0.5, cache, reid)
        baseline_rows[name] = verify_baseline_rows(name, rows_by_arm[name], frozen)

    scorer, scoring, regime = load_scoring()
    samples = bootstrap_samples(len(families), scorer.BOOT_N, scorer.BOOT_SEED)
    arms, boot, comparisons = {}, {}, {}
    for name, (path, expected_follow_rate) in BASELINES.items():
        metrics, counts = score_tracking(scorer, scoring, regime, rows_by_arm[name])
        frozen = pinned_json(ROOT / path, PINS[path])['main'][name]['totals']
        expected = {k: frozen[k] for k in ('follow_rate', 'wrong_person_s', 'wrong_camera_s', 'lost_s')}
        expected['blind_fl_s'] = frozen['false_lock_s']
        expected['wrong_plus_blind_fl_s'] = round(frozen['wrong_person_s'] + frozen['false_lock_s'], 1)
        if metrics != expected or metrics['follow_rate'] != expected_follow_rate:
            raise SystemExit(f'BASELINE_METRICS_DIFFER {name} {metrics}')
        add_tracking_arm(arms, boot, name, rows_by_arm[name], metrics, counts, samples, families)
        print(f'Baseline verified {name} {metrics["follow_rate"]:.2%}, {baseline_rows[name]} row hashes', flush=True)

    graph = pinned_json(DT_GRAPH, PINS[str(DT_GRAPH.relative_to(ROOT))])
    hops = camera_hops(graph)
    # Even the re-entry term alone, at the smallest cache/re-ID LR and escape weight,
    # clears the frozen solver's numeric pruning threshold for any color and q.
    p = n1.PARAMS
    minimum_ratio = ((1 - math.exp(-p['kappa_per_s'] * p['dt_s'])) * p['reentry_per_tick']
                     / p['floor_area_m2'] * p['color_mismatch'] / p['lambda_u_per_m2']
                     * ESCAPE_FLOOR * min(1 / n3l.LR_CLAMP, *(v['lr'] for v in cache.entries.values() if v['lr'] is not None)))
    if minimum_ratio <= n1.PRUNE_RATIO:
        raise SystemExit('DT_ESCAPE_WEIGHT_COULD_TRIGGER_NUMERIC_PRUNING')

    for tau in (0.5, 0.2):
        for base in BASELINES:
            suffix = '' if tau == 0.5 else '-tau0.2'
            for use_dt in (False, True):
                name = base + ('+DT_softprior' if use_dt else '') + suffix
                if name in arms:
                    continue
                print(f'Replaying {name}', flush=True)
                rows = replay_tracking(inp, base, tau, cache, reid, hops if use_dt else None)
                metrics, counts = score_tracking(scorer, scoring, regime, rows)
                add_tracking_arm(arms, boot, name, rows, metrics, counts, samples, families)
                print(f'{name} {metrics}', flush=True)
            control, dt = base + suffix, base + '+DT_softprior' + suffix
            comparisons[dt] = {'baseline': control,
                               'delta': {k: round(arms[dt]['metrics'][k] - arms[control]['metrics'][k], 6) for k in METRICS},
                               'paired_ci95_family_bootstrap': confidence_intervals(boot[dt] - boot[control])}

    print('Recomputing frozen badge crops and scoring N6', flush=True)
    frames_path = N6_REPORTS / 'frames.json'
    frames_report = pinned_json(frames_path, PINS[str(frames_path.relative_to(ROOT))])
    n6_doc = pinned_json(N6_SCORES, reid.sha256)
    if (set(frames_report['accepted']) != set(inp['cases'])
            or n6_doc['inputs']['frames_report_sha256'] != PINS[str(frames_path.relative_to(ROOT))]):
        raise SystemExit('N6_FRAMES_RECEIPT_DIFFERS')
    frames = frame_scores.Frames(EVIDENCE, frame_scores.frame_pins(EVIDENCE, frames_report))
    orig, fixed, crops = rebuild_badge_scores(inp, n6_doc, frames)
    badge = badge_ablation(scorer, scoring, regime, inp, {'orig': orig, 'fixed': fixed})
    badge['all_crops_recomputed'] = crops

    summary = {
        'issue': 922, 'exploratory': True, 'evaluation_only': True, 'identity': 'UNCONFIRMED',
        'paid_api_calls': 0, 'cost_usd': 0, 'gt_read_in_inference': False,
        'gt_source': 'rebuilt', 'gt_pinned_to_e8_r1': False, 'gt_source_by_case': scoring['gt_source_by_case'],
        'gt_sha256_by_case': scoring['gt_sha256'], 'gt_list_sha256': scoring['gt_list_sha256'],
        'segments': len(inp['cases']), 'ticks': sum(map(len, inp['ticks'].values())), 'families': families,
        'bootstrap': {'replicates': scorer.BOOT_N, 'seed': scorer.BOOT_SEED, 'level': 0.95, 'cluster': 'family'},
        'inputs_sha256': input_hashes(cache, frames_report),
        'badge_roi_height_fraction': BADGE_ROI, 'badge': badge,
        'dt_prior': {'max_speed_mps': MAX_SPEED_MPS, 'position_tolerance_m': POSITION_TOL_M,
                     'excess_decay_m': EXCESS_DECAY_M, 'escape_floor': ESCAPE_FLOOR,
                     'disconnected_weight': DISCONNECTED_WEIGHT, 'extra_hop_weight': EXTRA_HOP_WEIGHT,
                     'anchor_min_p': ANCHOR_MIN_P, 'minimum_pair_ratio_bound': minimum_ratio},
        'baseline_matching_case_row_hashes': baseline_rows, 'tracking_arms': arms, 'dt_comparisons': comparisons,
    }
    write_reports(summary)
    print(f'Wrote {OUT.relative_to(ROOT)} and {DOC.relative_to(ROOT)}', flush=True)


def input_hashes(cache, frames_report):
    """Hash exact files used by the pilot and the source manifests used to verify payloads."""
    from tracker_stage0 import CODE_FILES as scoring_code, GT_PIN_FILES

    paths = set(PINS) | set(scoring_code) | set(GT_PIN_FILES) | set(n3l.CODE_FILES) | set(frame_scores.CODE_FILES)
    paths.update(str((CACHE / filename).relative_to(ROOT)) for filename in cache.sha256)
    paths.update((
        'local/evidence/e8-pack-20261128/pack/MANIFEST.sha256',
        'local/evidence/e8-pack-20261128/mac_index.json',
        'local/evidence/e3-frames-rebuilt-20261130/MANIFEST.json',
        'local/evidence/e3-gt-rebuilt-20261130/SHA256SUMS',
        'local/evidence/f4-658-20261122/report.json',
        'configs/q1q5/graphs/r004/camera_graph_v3.json',
        'scripts/evaluation/tracker_n6_eval.py',
        'scripts/evaluation/tracker_dt_softprior_pilot.py',
    ))
    for key, (name, _) in frame_scores.FRAME_MANIFESTS.items():
        paths.add(str((EVIDENCE / frame_source.ROOTS[key] / name).relative_to(ROOT)))
    hashes = {rel: sha((ROOT / rel).read_bytes()) for rel in sorted(paths)}
    if hashes['local/evidence/e3-frames-rebuilt-20261130/MANIFEST.json'] != frames_report['rebuilt_manifest_sha256']:
        raise SystemExit('REBUILT_FRAME_MANIFEST_CHANGED')
    return hashes


def render_report(summary, digest):
    badge = summary['badge']
    single = badge['single_point']
    arms = summary['tracking_arms']
    rates = badge['all_crops_badge_prevalence']
    old_a, fixed_a = rates['orig']['A'], rates['fixed']['A']
    lines = [
        '# #922｜胸章 ROI 與數位孿生軟先驗工程先導',
        '',
        '## 結論',
        '',
        f'1. 上胸 ROI 將 A 全部偵測框的胸章觸發率由 {old_a["rate_all_boxes"]:.2%} 改為 {fixed_a["rate_all_boxes"]:.2%}，胸章單項 T/A AUC 由 {single["badge_orig"]["auc_T_vs_A"]:.6f} 改為 {single["badge_fixed"]["auc_T_vs_A"]:.6f}。',
        f'2. 632 次詢問上，N6a 的 T/A、T/B AUC 由 {single["N6a_orig"]["auc_T_vs_A"]:.6f}、{single["N6a_orig"]["auc_T_vs_B"]:.6f} 改為 {single["N6a_fixed"]["auc_T_vs_A"]:.6f}、{single["N6a_fixed"]["auc_T_vs_B"]:.6f}。',
    ]
    for i, base in enumerate(BASELINES, start=3):
        b, a = arms[base]['metrics'], arms[base + '+DT_softprior']['metrics']
        lines.append(
            f'{i}. {base} 逐段重現凍結基線，加入軟先驗後，跟對率由 {b["follow_rate"]:.2%} 改為 {a["follow_rate"]:.2%}，'
            f'錯人加盲區誤鎖由 {b["wrong_plus_blind_fl_s"]:.1f} 秒改為 {a["wrong_plus_blind_fl_s"]:.1f} 秒。'
        )
    lines.extend([
        '5. 本次是 28 段、16 家族的探索性離線評估，E3 以重建 GT 評分、E6 沿用原 GT，身分仍為 `UNCONFIRMED`，產品與研究驗收均未執行。',
        '',
        '## 胸章 ROI',
        '',
        '原版在偵測框高度 18%–52% 間搜尋被有色像素左右包住的亮灰像素，因此會把兩側紅袖之間的灰褲算成胸章。'
        '新版在上胸 18%–32% 間套用同一項像素規則，保留原最低框高、亮度、飽和度、像素數與面積比例門檻。'
        '面積比例以新版 ROI 為分母，色度不足仍記缺測，凍結分數中的色相、背包、re-ID 與參考框照原值使用。',
        '',
        '同一批 Baseline 被動重播觸發包含 LOST 287、AMBIGUOUS 268、SWITCH 77。'
        '單點 AUC 沿用 N6 設定，彙總有 Baseline 參考框段落在觸發 tick 的各鏡頭偵測框，以 GT 在評分端標記 T、A、B。'
        'AUC 同分記半分，方括號為 16 家族 bootstrap 95% 區間。',
        '',
        '| 組別 | T/A AUC | T/B AUC | Top-1 |',
        '| --- | ---: | ---: | ---: |',
    ])
    for method in N6_METHODS:
        for variant in ('orig', 'fixed'):
            name = f'{method}_{variant}'
            entry = single[name]
            auc_cells = []
            for other in ('A', 'B'):
                ci = entry[f'auc_T_vs_{other}_ci95_family_bootstrap']
                auc_cells.append(f'{entry[f"auc_T_vs_{other}"]:.6f} [{ci[0]:.4f}, {ci[1]:.4f}]')
            top = entry['top1']
            lines.append(f'| {name} | {" | ".join(auc_cells)} | {top["correct"]}/{top["asks"]} |')
    lines.extend([
        '',
        f'舊胸章旗標已逐框重算並與凍結分數比對，共 {badge["all_crops_recomputed"]:,} 框。'
        f'其中 A 舊版、新版分別觸發 {old_a["detected"]:,}/{old_a["total"]:,}、{fixed_a["detected"]:,}/{fixed_a["total"]:,} 框，'
        f'分別有 {old_a["missing"]:,}、{fixed_a["missing"]:,} 框缺測。'
        '這裡的觸發率以所有標成 A 的框為分母，單點 AUC 則只使用詢問集合。',
        '',
        '### N6 離線閉迴路',
        '',
        '| 組別 | 跟對率 | 錯人秒 | 錯鏡秒 | 盲區誤鎖秒 | 錯人＋盲區誤鎖秒 | 失聯秒 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |',
    ])
    for name, entry in badge['closed_loop'].items():
        label = 'Baseline' + name[2:] if name.startswith('B1+') else name
        lines.append(metric_row(label, entry['metrics']))
    lines.extend([
        '',
        '## 追蹤消融',
        '',
        'v3.1 有向鏡頭圖只提供連通權重。可同鏡或直接相連的配對為 1，每多一跳乘 0.5，圖上已知但不可達者為 0.25，'
        '圖外鏡頭保留中性權重。融合觀測含多鏡頭時取成員配對中的最大連通權重。'
        '速度項以融合定位點的直線位移計算，扣除 1.5 m 定位容差及 2.5 m/s × 經過秒數後，對超額位移用尺度 1 m 的指數衰減。'
        '連通與速度權重相乘後保留 0.05 下限，再乘進目標列的關聯權重。'
        '使用凍結參數和快取時，即使最小非零權重也高於既有數值剪枝門檻。',
        '',
        '錨點來自凍結 Baseline ACQUIRE 附近的融合觀測，之後只以關聯後驗至少 0.5 的最高權重觀測更新，'
        '失聯時延續最後錨點並增加經過時間。N3-L 回放信念時一併還原錨點，仍沿用 N5 快取的到達時間和凍結 N6 re-ID。'
        '靜態圖與定位點只作推論加權，實體可通行性仍為 `UNKNOWN`。'
        '評分前先重現 N1 和 N3-L 原始輸出，各 28 段逐 tick 列 SHA-256 與凍結收據一致，並通過跟對率及五項秒數核對。',
        '',
        f'全樣本 {summary["ticks"]:,} tick，每 tick 0.2 秒。跟對率分母為目標可見 tick。'
        '沿用凍結評分的「錯人秒」定義，總數已含錯鏡秒，合計欄只另外加盲區誤鎖。'
        '括號為按 16 家族有放回重抽 2,000 次的 95% 區間，秒數區間對應重抽後的總秒數。',
        '',
        '| 組別 | 跟對率 | 錯人秒 | 錯鏡秒 | 盲區誤鎖秒 | 錯人＋盲區誤鎖秒 | 失聯秒 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |',
    ])
    for name, entry in arms.items():
        lines.append(metric_row(name, entry['metrics'], entry['ci95_family_bootstrap']))
    lines.extend([
        '',
        '### 配對差值',
        '',
        '每次以同一份家族重抽樣計算加先驗組減同門檻基線。跟對率差用百分點，其餘用秒。',
        '',
        '| 組別 | 跟對率差 | 錯人秒差 | 錯鏡秒差 | 盲區誤鎖秒差 | 合計秒差 | 失聯秒差 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |',
    ])
    for name, entry in summary['dt_comparisons'].items():
        lines.append(metric_row(name, entry['delta'], entry['paired_ci95_family_bootstrap'], delta=True))
    lines.extend([
        '',
        '## 重現與證據',
        '',
        '執行費用 0 USD，沿用既有的 LOCAL N5 回答與 N6 re-ID 分數。'
        'E3 的 16 段重建 GT 已通過原 F4 逐段 Baseline 評分核對，E6 的 12 段沿用原 GT，整組 `gt_pinned_to_e8_r1: false`。'
        'ROI、加權常數與顯示門檻的結果均來自同一批 28 段，未量測未見過的場景。',
        '',
        '```bash',
        RUN_COMMAND,
        '```',
        '',
        '| 證據 | SHA-256 |',
        '| --- | --- |',
        f'| `report/tracker/data/dt-softprior-pilot/summary.json` | `{digest}` |',
        f'| 按 case ID 排序的評分 GT SHA-256 清單 | `{summary["gt_list_sha256"]}` |',
    ])
    for rel in (str(DT_GRAPH.relative_to(ROOT)), 'local/evidence/e8-pack-20261128/pack/MANIFEST.sha256',
                str(N6_SCORES.relative_to(ROOT)), str((CACHE / 'answers.jsonl').relative_to(ROOT))):
        lines.append(f'| `{rel}` | `{summary["inputs_sha256"][rel]}` |')
    lines.extend(['', '逐段 GT、輸出列與完整輸入雜湊見 [summary.json](../../report/tracker/data/dt-softprior-pilot/summary.json)，'
                  'LOCAL 來源與重建方式見 [MANIFEST.md](../../report/tracker/data/dt-softprior-pilot/MANIFEST.md)。', ''])
    return '\n'.join(lines)


def metric_row(name, metrics, intervals=None, *, delta=False):
    cells = []
    for key in METRICS:
        multiplier = 100 if key == 'follow_rate' else 1
        unit = (' pp' if delta else '%') if key == 'follow_rate' else ''
        precision = 2 if key == 'follow_rate' else 1
        sign = '+' if delta else ''
        value = f'{metrics[key] * multiplier:{sign}.{precision}f}{unit}'
        if intervals is not None:
            a, b = (x * multiplier for x in intervals[key])
            value += f' [{a:{sign}.{precision}f}, {b:{sign}.{precision}f}]'
        cells.append(value)
    return f'| {name} | ' + ' | '.join(cells) + ' |'


def write_reports(summary):
    OUT.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    (OUT / 'summary.json').write_bytes(data)
    report = render_report(summary, sha(data)).encode()
    DOC.write_bytes(report)
    lines = [
        '# #922｜產物與輸入清單',
        '',
        '重播使用凍結偵測、Baseline 記錄、影格、快取外觀分數、N5 既有回答及提交的鏡頭圖。GT 只供評分。',
        '',
        '| 產物 | 位元組 | SHA-256 |',
        '| --- | ---: | --- |',
        f'| `{(OUT / "summary.json").relative_to(ROOT)}` | {len(data)} | `{sha(data)}` |',
        f'| `{DOC.relative_to(ROOT)}` | {len(report)} | `{sha(report)}` |',
        '',
        '上列兩個檔案可由本 pilot 重產。LOCAL 原始輸入留在本機，影格重產與 N6 分數方式見'
        ' [N6 紀錄](../../../../docs/evaluation/TRACKER_N6_N5_20261130.md)，'
        'N5 既有付費回答不可由本次 0 USD 重播重產。',
        '',
        '| 輸入 | 位元組 | SHA-256 |',
        '| --- | ---: | --- |',
    ]
    for rel, digest in summary['inputs_sha256'].items():
        prefix = 'LOCAL ' if rel.startswith('local/') else ''
        lines.append(f'| {prefix}`{rel}` | {(ROOT / rel).stat().st_size} | `{digest}` |')
    lines.extend(['', f'評分側的 28 個 GT 檔案逐檔 SHA-256 及 original／rebuilt 來源記在 summary.json。'
                  f'按 case ID 排序的清單雜湊為 `{summary["gt_list_sha256"]}`。', ''])
    (OUT / 'MANIFEST.md').write_text('\n'.join(lines), encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) != 1:
        raise SystemExit(RUN_COMMAND)
    main()
