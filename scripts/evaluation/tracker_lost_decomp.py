"""#845 descriptive analysis: how many cameras see the target at once, and why the tracker loses it. SCORING SIDE (reads GT).

Descriptive only, nothing is fed back into any arm and no rule is changed. Arms: N1 (recomputed), N3 main (replayed from the N5 answer
cache and checked byte for byte against the frozen ``arms/N3`` rows) and N3-oracle-full (perfect answers for every question, zero
latency; produced here exactly as ``tracker_n3_eval`` does). 0 paid calls, no network, no rendering, no model inference.

Per GT-visible tick (``e3_scoring`` denominator) it records: cameras where GT sees the target, cameras where a detection lies on the
target (``tracker_n6_eval.label_of``), observations (``merge_observations``) holding a target detection, and, for LOST ticks of an arm,
the first matching reason of a fixed order (see ``LOST_REASONS``).

  PYTHONPATH=src python scripts/evaluation/tracker_lost_decomp.py --pack <e8-pack/pack> --mac-index <mac_index.json> \
    --gt-dir <e3 rebuilt root> --gt-dir <e6 root> --n5-run <n5 r1> --arms-dir <tracker-n3 arms> --out <summary.json>

Question reasons are judged as ``tracker_n3.N3Tracker._ask`` judges them: ``TracedN3`` records the pre-question, per-observation
assignment probabilities at every question tick (recording only). Every LOST tick of the scorer gets exactly one reason
(``check_total``); the N3 replay must equal the frozen rows and the answer-free replay must equal N1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_eval as N3E  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_stage0 as T  # noqa: E402

SCHEMA = 'amidst.tracker-lost-decomp.v2'
EXTRA_CODE = ('scripts/evaluation/tracker_lost_decomp.py', 'scripts/evaluation/tracker_n6_eval.py')
# fixed order: the first reason that holds is the one counted. The question reasons follow ``tracker_n3.N3Tracker._ask``: candidates
# are the observations whose own pre-question assignment probability p_T(j) >= min_p, the top ``top_k`` of them are asked.
LOST_REASONS = (
    'PRE_ACQUIRE',          # the tracker has no target yet (before the first Baseline ACQUIRE, or the case never acquires)
    'NOT_DETECTED',         # no detection lies on the target in any camera
    'NOT_OBSERVED',         # detected, but no observation holds it (colour not red/blue, or no ground point)
    'NO_REFERENCE',         # the case has no reference image: no question is ever asked
    'BETWEEN_QUESTIONS',    # not a question tick (questions at 1 Hz)
    'NOT_ASKED_AMBIGUOUS',  # question tick skipped by the 'ambiguous' trigger (N3-amb only)
    'BELOW_MIN_P',          # question tick, no target observation had its own p_T >= min_p
    'NOT_TOP3',             # question tick, a target observation had p_T >= min_p but none was among the top_k candidates
    'TOO_SMALL',            # asked target observations: the best status was TOO_SMALL (crop < 20 rows, not sent)
    'NOT_CACHED',           # ... no cached answer (N1: there is no answer source at all)
    'NO_ANSWER',            # ... invalid / missing answer
    'LATE_DROPPED',         # ... the answer would arrive after the 30 s window
    'ARRIVES_AFTER_END',    # ... the answer would arrive after the last tick of the case
    'ANSWER_PENDING',       # ... answered, but the answer arrives at a later tick
    'ASKED_STILL_BELOW',    # ... answered and applied at this tick, still below tau_show
    'OTHER',                # e.g. the acquisition tick (no question is asked there)
)
# when several target observations were asked at one tick, the status that got furthest decides
STATUS_ORDER = ('ASKED_STILL_BELOW', 'ANSWER_PENDING', 'ARRIVES_AFTER_END', 'LATE_DROPPED', 'NO_ANSWER', 'NOT_CACHED', 'TOO_SMALL')


def target_dets(S, row: dict, actors: dict) -> set:
    """``camera:Dn`` keys of the detections lying on the target (GT label T)."""
    return {f'{cam}:D{i + 1}' for cam, dets in row['dets'].items() for i, d in enumerate(dets)
            if E6.label_of(S, actors, cam, d['bbox']) == 'T'}


def member_key(m: dict) -> str:
    return f"{m['camera_id']}:{m['detection_id']}"


class TracedN3(N3.N3Tracker):
    """``N3Tracker`` that records, at every question tick, the pre-question assignment probability of every observation (the
    ``p_t`` that ``_ask`` sorts). Recording only: ``_ask`` itself is unchanged and its result is returned as is."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.trace: dict[int, dict] = {}

    def _ask(self, tick, obs, asc, had, dets, last_tick):
        n3 = self.n3
        if not (tick % n3['query_stride_ticks'] or self.reference is None):
            ti = next((i for i, t in enumerate(had) if t.tid == self.target), None)
            if ti is None:
                self.trace[tick] = {'state': 'NO_TARGET', 'p': {}}
            else:
                p_t = asc['p_assign'][ti]
                skip = (self.spec['trigger'] == 'ambiguous' and self.prev_shown
                        and max(p_t, default=0.0) >= n3['ambiguous_max_p'])
                self.trace[tick] = {'state': 'SKIPPED_AMBIGUOUS' if skip else 'ASKED',
                                    'p': {N3.members_key(o): p_t[j] for j, o in enumerate(obs)}}
        return super()._ask(tick, obs, asc, had, dets, last_tick)


def replay(inp: dict, source, spec: dict) -> dict:
    """``tracker_n3.run_all`` with ``TracedN3`` (same steps as ``tracker_n3.replay_case``)."""
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        b1 = inp['b1'][cid]
        tr = TracedN3(cid, meta['cameras'], inp['graph'], N.first_acquire(b1), N3.A.reference_of(b1), source, spec)
        rows_in = inp['ticks'][cid]
        last = rows_in[-1]['tick'] if rows_in else -1
        rows, beliefs = [], []
        for r in rows_in:
            row, belief = tr.step3(r['tick'], r['cands'], r['dets'], last)
            rows.append(row)
            beliefs.append(belief)
        out[cid] = {'rows': rows, 'beliefs': beliefs, 'log': tr.log, 'trace': tr.trace}
    return out


def question_reason(tick: int, target_keys: set, trace: dict | None, queries: list, n3: dict = N3.N3_PARAMS) -> str:
    """Why a LOST tick with a target observation was not shown, judged as ``_ask`` judges (per observation, before the question)."""
    if tick % n3['query_stride_ticks']:
        return 'BETWEEN_QUESTIONS'
    if trace is None or trace['state'] == 'NO_TARGET':
        return 'OTHER'
    if trace['state'] == 'SKIPPED_AMBIGUOUS':
        return 'NOT_ASKED_AMBIGUOUS'
    p = trace['p']
    if not any(p.get(k, 0.0) >= n3['min_p'] for k in target_keys):
        return 'BELOW_MIN_P'
    cands = sorted((k for k, v in p.items() if v >= n3['min_p']), key=lambda k: (-p[k], k))[:n3['top_k']]
    if not set(cands) & target_keys:
        return 'NOT_TOP3'
    got = set()
    for q in queries:
        if q['t_e'] == tick and tuple(q['members']) in target_keys:
            st = q['status']
            if st == 'ANSWERED':
                st = 'ASKED_STILL_BELOW' if q['t_a'] <= tick else 'ANSWER_PENDING'
            got.add(st)
    return next((st for st in STATUS_ORDER if st in got), 'OTHER')


def lost_reason(tick: int, tracking: dict, tdets: set, obs_t: list, trace: dict | None, queries: list, has_ref: bool) -> str:
    if tracking['state'] == 'SEARCHING':
        return 'PRE_ACQUIRE'
    if not tdets:
        return 'NOT_DETECTED'
    if not obs_t:
        return 'NOT_OBSERVED'
    if not has_ref:
        return 'NO_REFERENCE'
    return question_reason(tick, {N3.members_key(o) for o in obs_t}, trace, queries)


def check_total(reasons: Counter, n_lost: int, arm: str = '') -> None:
    """Every LOST tick of the scorer gets exactly one reason."""
    if sum(reasons.values()) != n_lost:
        raise SystemExit(f'LOST_REASON_TOTAL_MISMATCH {arm} {sum(reasons.values())} != {n_lost}')


def target_cameras(o: dict, tdets: set) -> list:
    """Cameras of the observation's members that lie on the target (other members are ignored)."""
    return [m['camera_id'] for m in o['members'] if member_key(m) in tdets]


def split_kind(obs_t: list, tdets: set) -> str:
    """How the target's own detections are grouped: ONE observation, or SPLIT_SAME_CAM (one camera has two target detections, which
    can never merge) / SPLIT_CROSS (target detections of different cameras ended in different observations). Members of an
    observation that are not on the target are ignored."""
    if len(obs_t) <= 1:
        return 'ONE' if obs_t else 'NONE'
    cams = [c for o in obs_t for c in target_cameras(o, tdets)]
    return 'SPLIT_SAME_CAM' if len(cams) != len(set(cams)) else 'SPLIT_CROSS'


def bucket(n: int) -> str:
    return str(n) if n < 3 else '3+'


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--arms-dir', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    idx = json.loads(T.read_pinned(a.mac_index, T.MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack = T.PinnedPack(a.pack, T.PACK_MANIFEST_SHA)
    S = T.load_scorer()
    inp = T.load_inputs(pack, idx, a.gt_dir)
    gt_set = T.check_gt_set(inp)
    T.check_tick_coverage(inp)
    regime_of = T.regimes(inp)
    n_inp = N.load(N.Pack(a.pack))
    gt_actors = {cid: E6.actors_by_tick(inp['gt'][cid]) for cid in inp['cases']}
    ticks = {cid: {r['tick']: r for r in n_inp['ticks'][cid]} for cid in n_inp['cases']}
    cache = N3.CacheSource(a.n5_run)
    arms = {'N1': replay(n_inp, N3.NullSource(), {}),
            'N3': replay(n_inp, cache, {}),
            'N3-oracle-full': replay(n_inp, N3E.OracleSource(S, gt_actors, ticks, None), N3E.ORACLE['N3-oracle-full']['spec'])}
    n1 = N.run_all(n_inp)                       # with no answers the traced replay must be N1 (A12)
    if any(N.dump_bytes(arms['N1'][c]['rows']) != N.dump_bytes(n1[c]['rows']) for c in n1):
        raise SystemExit('N1_REPLAY_DIFFERS')
    report = json.loads((a.arms_dir / 'arms_report.json').read_bytes())
    for cid in sorted(inp['cases']):           # the replayed N3 rows must be the frozen ones
        raw = N.dump_bytes({'schema': N3.SCHEMA, 'case_id': cid, 'arm': 'N3', 'identity': 'UNCONFIRMED', 'rows': arms['N3'][cid]['rows']})
        if hashlib.sha256(raw).hexdigest() != report['arms']['N3']['cases'][cid]['sha256']:
            raise SystemExit(f'N3_REPLAY_DIFFERS {cid}')
    has_ref = {cid: N3.A.reference_of(inp['b1'][cid]) is not None for cid in inp['cases']}

    # arm-independent: cameras seeing / detecting the target, observations holding it
    vis_hist, det_hist, det_given_vis, obs_hist, obs_cams = Counter(), Counter(), Counter(), Counter(), Counter()
    split_hist, split_gap, nested = Counter(), Counter(), Counter()
    per_tick = {}
    for cid in sorted(inp['cases']):
        for r in n_inp['ticks'][cid]:
            act = gt_actors[cid].get(r['tick'], {})
            tgt = act.get(T.TARGET) or {}
            vis = set(tgt.get('gt_visible') or []) if tgt.get('present') else set()
            tdets = target_dets(S, r, act)
            obs = N.merge_observations(r['cands'], N.PARAMS)
            obs_t = [o for o in obs if any(f"{m['camera_id']}:{m['detection_id']}" in tdets for m in o['members'])]
            for cam, dets in r['dets'].items():      # same-camera pairs of target boxes: is the smaller one nested in the larger?
                tb = [dets[int(k.split(':D')[1]) - 1]['bbox'] for k in sorted(tdets) if k.split(':')[0] == cam]
                if len(tb) >= 2:
                    small, big = sorted(tb[:2], key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
                    ix = (max(0, min(small[2], big[2]) - max(small[0], big[0]))
                          * max(0, min(small[3], big[3]) - max(small[1], big[1])))
                    frac = ix / max(1e-9, (small[2] - small[0]) * (small[3] - small[1]))
                    nested['>=0.8' if frac >= .8 else '0.5-0.8' if frac >= .5 else '<0.5'] += 1
            per_tick[(cid, r['tick'])] = (vis, tdets, obs_t)
    out = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True, 'descriptive_only': True, 'paid_calls': 0,
           'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'gt_source': gt_set, 'gt_source_by_case': inp['gt_source_by_case'],
                      'gt_list_sha256': inp['gt_list_sha256'], 'n5_cache_sha256': cache.sha256,
                      'n3_arms_report_sha256': hashlib.sha256((a.arms_dir / 'arms_report.json').read_bytes()).hexdigest()},
           'code_sha256': {p: T.sha_file(ROOT / p) for p in sorted(set(EXTRA_CODE + N3E.CODE_FILES))},
           'arms': {}}
    classes_by_arm = {}
    for arm, res in arms.items():
        sc = T.score_group(S, inp, {c: res[c]['rows'] for c in sorted(res)}, regime_of)
        classes_by_arm[arm] = sc['classes']
        out['arms'][arm] = {'totals': {k: sc['totals'][k] for k in ('follow_rate', 'lost_s', 'visible_ticks')}}
    vis_ticks = 0
    for (cid, tick), (vis, tdets, obs_t) in per_tick.items():
        if classes_by_arm['N1'][cid].get(tick) not in S.VISIBLE_CLASSES:
            continue
        vis_ticks += 1
        tcams = {k.split(':')[0] for k in tdets}
        vis_hist[bucket(len(vis))] += 1
        det_hist[bucket(len(tcams))] += 1
        det_given_vis[f'{bucket(len(vis))}|{bucket(len(tcams))}'] += 1
        obs_hist[str(len(obs_t))] += 1
        split_hist[split_kind(obs_t, tdets)] += 1
        if split_kind(obs_t, tdets) == 'SPLIT_CROSS':
            xs = [o['xy'] for o in obs_t]
            gap = max(((xs[i][0] - xs[j][0]) ** 2 + (xs[i][1] - xs[j][1]) ** 2) ** .5 for i in range(len(xs)) for j in range(i))
            split_gap[('<=3m' if gap <= 3 else '<=5m' if gap <= 5 else '>5m')] += 1
        if len(obs_t) == 1:
            obs_cams[bucket(len(set(target_cameras(obs_t[0], tdets))))] += 1
    out['visible'] = {'ticks': vis_ticks, 'gt_cameras': dict(sorted(vis_hist.items())),
                      'detected_cameras': dict(sorted(det_hist.items())), 'gt_by_detected': dict(sorted(det_given_vis.items())),
                      'target_observations': dict(sorted(obs_hist.items())), 'cameras_in_single_target_observation': dict(sorted(obs_cams.items())),
                      'target_grouping': dict(sorted(split_hist.items())), 'split_cross_max_gap': dict(sorted(split_gap.items())),
                      'same_camera_target_box_pairs_all_ticks_nested_share': dict(sorted(nested.items()))}
    for arm, res in arms.items():
        reasons, lost_vis, lost_det, lost_split = Counter(), Counter(), Counter(), Counter()
        per_case = {}
        for cid in sorted(res):
            rows = {r['tick']: r for r in res[cid]['rows']}
            bel = {b['tick']: b for b in res[cid]['beliefs']}
            pc = Counter()
            for tick, cls in sorted(classes_by_arm[arm][cid].items()):
                if cls != 'LOST':
                    continue
                vis, tdets, obs_t = per_tick[(cid, tick)]
                why = lost_reason(tick, rows[tick]['tracking'], tdets, obs_t, res[cid]['trace'].get(tick), res[cid]['log']['queries'],
                                  has_ref[cid])
                reasons[why] += 1
                pc[why] += 1
                lost_vis[bucket(len(vis))] += 1
                lost_det[bucket(len({k.split(':')[0] for k in tdets}))] += 1
                if obs_t and rows[tick]['tracking']['state'] != 'SEARCHING':
                    keys = {N3.members_key(o) for o in obs_t}
                    ps = [a_['p'] for a_ in ((bel[tick].get('target') or {}).get('assign') or [])
                          if tuple(sorted(a_['members'])) in keys]
                    tau = N.PARAMS['tau_show']
                    tag = 'SUM_ABOVE_TAU' if sum(ps) >= tau else 'SUM_BELOW_TAU'
                    lost_split[f'{why}|{split_kind(obs_t, tdets)}|{tag}'] += 1
            per_case[cid] = {k: T.seconds(v) for k, v in sorted(pc.items())}
        n = sum(reasons.values())
        n_lost = sum(Counter(classes_by_arm[arm][c].values())['LOST'] for c in classes_by_arm[arm])
        check_total(reasons, n_lost, arm)
        if T.seconds(n_lost) != out['arms'][arm]['totals']['lost_s']:
            raise SystemExit(f'LOST_SECONDS_DIFFER {arm}')
        out['arms'][arm].update({
            'lost_ticks': n, 'lost_s': T.seconds(n),
            'lost_reasons_s': {k: T.seconds(reasons[k]) for k in LOST_REASONS if reasons[k]},
            'lost_reasons_share': {k: round(reasons[k] / n, 4) for k in LOST_REASONS if reasons[k]} if n else {},
            'lost_by_gt_cameras_s': {k: T.seconds(v) for k, v in sorted(lost_vis.items())},
            'lost_by_detected_cameras_s': {k: T.seconds(v) for k, v in sorted(lost_det.items())},
            'lost_by_reason_grouping_psum_s': {k: T.seconds(v) for k, v in sorted(lost_split.items())},
            'lost_reasons_per_case_s': per_case, 'questions': N3.query_counts(res)})
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, sort_keys=True, indent=1, ensure_ascii=False, allow_nan=False) + '\n')
    print(json.dumps({k: out[k] for k in ('visible',)} | {arm: {k: v for k, v in d.items() if k not in ('lost_reasons_per_case_s',)}
                                                          for arm, d in out['arms'].items()}, indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
