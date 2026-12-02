"""#887 / #845: P1 + P3 on top of N3. INFERENCE SIDE (``gt_read: false``).

Preregistration: ``docs/evaluation/TRACKER_P1P3_20261201.md`` (confirmed D486, SHA-256 ``ec0e7d26...``). Two changes to the N3 tracker,
both new arms (N1 and N3 are frozen and untouched):

* **P1** (``step3``): before ``merge_observations``, a box of one camera and colour that lies >= ``p1_nest_min`` (0.8) inside a larger
  already-kept box of the same camera and colour is dropped (the larger box stays). Only the candidate list is filtered; ``dets`` is
  passed on unchanged.
* **P3** (``_lr_vector``): the LR of an answered observation j is tempered (``clip(LR, 1/20, 20) ** 0.5``) and also applied to the
  target's edge to observation k when k is the unique, mutual, same-colour, camera-disjoint observation within 3 m of j and k has no
  answer of its own. Only at the evidence tick (stateless: recomputed from the tick's observations and the arrived answers).

Reads the E8 pack only (through ``tracker_n1`` / ``tracker_n3``). Opens no Ground Truth file, imports no scoring module and no network
path. The oracle arms need GT labels, so they are produced by the scoring side (``tracker_p1p3_eval.py``) from this tracker.

  PYTHONPATH=src python scripts/evaluation/tracker_p1p3.py --entry A12 --pack <e8-pack/pack> [--n5-run <run>] --report <json>
  PYTHONPATH=src python scripts/evaluation/tracker_p1p3.py --entry mock --pack <e8-pack/pack> --report <json>
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402

SCHEMA = 'amidst.tracker-p1p3.v1'
CODE_FILES = ('scripts/evaluation/tracker_p1p3.py',) + N3.CODE_FILES

# the preregistered parameters (TRACKER_P1P3 §2.3 / §9 JSON block); a test compares this dict with the document
P1P3_PARAMS = {
    'p1_nest_min': 0.8, 'p1_keep': 'larger_area', 'p1_ground_gate_m': None,
    'p3_radius_m': 3.0, 'p3_weight': 0.5, 'p3_lr_clip': 20.0, 'p3_unique': True, 'p3_mutual': True, 'p3_disjoint_cameras': True,
    'p3_same_colour': True, 'p3_extend_negative': True, 'p3_own_answer_priority': True, 'alpha': N3.N3_PARAMS['alpha'],
}
DEFAULT_PSPEC = {'p1': False, 'p3': False}
# the test arms are the flags below; the baselines are the same tracker with both flags off (= N3)
FLAGS = {'P1': {'p1': True}, 'P3': {'p3': True}, 'P13': {'p1': True, 'p3': True}}
SENSITIVITY = {
    'P1-gate': {'p1': True, 'p1_ground_gate_m': 1.5},
    'P3-w1': {'p3': True, 'p3_weight': 1.0},
    'P3-pos': {'p3': True, 'p3_extend_negative': False},
}
EXT_OUTCOMES = ('EXTENDED', 'NO_OTHER', 'X1', 'X2', 'X3', 'X4', 'X5', 'X6', 'NEG_SKIPPED')


# ------------------------------------------------------------------------------------------------ P1: nested duplicate boxes
def area(box) -> float:
    return max(0.0, float(box[2]) - float(box[0])) * max(0.0, float(box[3]) - float(box[1]))


def nest_fraction(small, big) -> float:
    """area(small ∩ big) / area(small); 0 for an empty ``small``."""
    a = area(small)
    if a <= 0.0:
        return 0.0
    ix = max(0.0, min(small[2], big[2]) - max(small[0], big[0])) * max(0.0, min(small[3], big[3]) - max(small[1], big[1]))
    return ix / a


def eligible(c: dict) -> bool:
    """The candidates ``merge_observations`` looks at (the others pass through P1 untouched)."""
    return bool(c.get('colors')) and c['colors'][0] in N.COLORS and c.get('ground_xy') is not None


def det_box(dets: dict, c: dict):
    return dets[c['camera_id']][int(c['detection_id'][1:]) - 1]['bbox']


def dedup_nested(cands: list[dict], dets: dict, pp: dict = P1P3_PARAMS) -> tuple[list[dict], list[list]]:
    """P1 (§2.1): per (camera, colour), boxes by area (large first; ties: higher score, then detection number). A box is dropped when
    it lies >= ``p1_nest_min`` inside an already KEPT larger box (and, if ``p1_ground_gate_m`` is set, their ground points are within
    that distance); a dropped box absorbs nothing. Returns (kept candidates in the input order, decisions
    ``[camera, colour, kept_id, dropped_id, fraction]`` in a fixed order). A function of the candidates and ``dets`` only."""
    groups: dict[tuple, list[dict]] = {}
    for c in cands:
        if eligible(c):
            groups.setdefault((c['camera_id'], c['colors'][0]), []).append(c)
    gate = pp.get('p1_ground_gate_m')
    dropped, decisions = set(), []
    for key in sorted(groups):
        boxes = {c['detection_id']: det_box(dets, c) for c in groups[key]}
        order = sorted(groups[key], key=lambda c: (-area(boxes[c['detection_id']]), -c['score'], int(c['detection_id'][1:])))
        kept: list[dict] = []
        for b in order:
            hit = None
            for a in kept:
                frac = nest_fraction(boxes[b['detection_id']], boxes[a['detection_id']])
                if frac >= pp['p1_nest_min'] and (gate is None or math.dist(a['ground_xy'], b['ground_xy']) <= gate):
                    hit = (a, frac)
                    break
            if hit is None:
                kept.append(b)
            else:
                dropped.add((key[0], b['detection_id']))
                decisions.append([key[0], key[1], hit[0]['detection_id'], b['detection_id'], round(hit[1], 6)])
    return [c for c in cands if (c['camera_id'], c['detection_id']) not in dropped], decisions


# ------------------------------------------------------------------------------------------------ P3: answer extension
def _cams(o: dict) -> set:
    return {m['camera_id'] for m in o['members']}


def pair_reason(o: dict, k: dict, pp: dict) -> str | None:
    """First failing condition of X1-X3 for the pair (j, k), or None when the pair is a candidate."""
    if pp['p3_same_colour'] and o['color'] != k['color']:
        return 'X1'
    if pp['p3_disjoint_cameras'] and _cams(o) & _cams(k):
        return 'X2'
    if math.dist(o['xy'], k['xy']) > pp['p3_radius_m']:
        return 'X3'
    return None


def candidates_of(obs: list[dict], j: int, pp: dict) -> list[int]:
    return [k for k in range(len(obs)) if k != j and pair_reason(obs[j], obs[k], pp) is None]


def extension_vector(obs: list[dict], base: dict, pp: dict = P1P3_PARAMS) -> tuple[dict, dict]:
    """P3 (§2.2). ``base`` = observation index -> LR of the answers that arrived for this tick. Returns (extension: index -> LR_ext for
    observations that had no answer of their own, outcome per answered index j). A function of the observations and the answers only."""
    ext: dict[int, float] = {}
    outcome: dict[int, str] = {}
    for j in sorted(base):
        lr = base[j]
        if lr == 1.0:
            continue                                            # nothing to extend
        cand = candidates_of(obs, j, pp)
        if not cand:
            others = [(math.dist(obs[j]['xy'], obs[k]['xy']), k) for k in range(len(obs)) if k != j]
            outcome[j] = 'NO_OTHER' if not others else pair_reason(obs[j], obs[min(others)[1]], pp) or 'X4'
            continue
        if pp['p3_unique'] and len(cand) != 1:
            outcome[j] = 'X4'
            continue
        k = cand[0]
        if pp['p3_mutual'] and candidates_of(obs, k, pp) != [j]:
            outcome[j] = 'X5'
            continue
        if pp['p3_own_answer_priority'] and k in base:
            outcome[j] = 'X6'
            continue
        if lr < 1.0 and not pp['p3_extend_negative']:
            outcome[j] = 'NEG_SKIPPED'
            continue
        c = pp['p3_lr_clip']
        v = min(max(lr, 1.0 / c), c) ** pp['p3_weight']
        if v != 1.0:
            ext[k] = v
        outcome[j] = 'EXTENDED'
    return ext, outcome


# ------------------------------------------------------------------------------------------------ the tracker
class P1P3Tracker(N3.N3Tracker):
    """N3 with P1 / P3. With both flags off every output (rows, beliefs, log) is bit-identical to ``N3Tracker``: the log gets its
    extra keys only when a flag is on."""

    def __init__(self, *args, pspec: dict | None = None, **kw):
        super().__init__(*args, **kw)
        self.pp = {**P1P3_PARAMS, **DEFAULT_PSPEC, **(pspec or {})}
        if self.pp['p1']:
            self.log['p1'] = []                  # [tick, camera, colour, kept, dropped, fraction]
            self.log['p1_obs_changed'] = []      # [tick, observations whose member set differs from the undeduplicated merge]
        if self.pp['p3']:
            self.log['p3'] = {}                  # "t_e|j|k" -> [LR_j, LR_ext]; keyed, so a replay overwrites instead of repeating
            self.log['p3_outcome'] = {}          # "t_e|j" -> outcome code

    def step3(self, tick: int, cands: list[dict], dets: dict, last_tick: int):
        if self.pp['p1']:
            kept, decisions = dedup_nested(cands, dets, self.pp)
            if decisions:
                before = {N3.members_key(o) for o in N.merge_observations(cands, self.p)}
                after = {N3.members_key(o) for o in N.merge_observations(kept, self.p)}
                self.log['p1'].extend([tick] + d for d in decisions)
                self.log['p1_obs_changed'].append([tick, len(after - before)])
            cands = kept
        return super().step3(tick, cands, dets, last_tick)

    def _lr_vector(self, tick: int, obs: list[dict]) -> dict:
        out = super()._lr_vector(tick, obs)
        if not self.pp['p3'] or not out:
            return out
        ext, outcome = extension_vector(obs, out, self.pp)
        for j, why in outcome.items():
            self.log['p3_outcome'][f'{tick}|{"+".join(N3.members_key(obs[j]))}'] = why
        for j, lr in out.items():
            if lr == 1.0:
                continue
            for k, v in ext.items():
                if candidates_of(obs, k, self.pp) == [j]:
                    self.log['p3'][f'{tick}|{"+".join(N3.members_key(obs[j]))}|{"+".join(N3.members_key(obs[k]))}'] = [lr, v]
        merged = dict(out)
        merged.update(ext)
        return dict(sorted(merged.items()))


def pspec_of(arm: str) -> dict:
    return dict(FLAGS.get(arm) or SENSITIVITY[arm])


# ------------------------------------------------------------------------------------------------ replay of the 28 cases
def replay_case(case_id: str, rows: list[dict], cameras: list[str], graph: dict, b1_rows: list[dict], source, spec: dict | None = None,
                pspec: dict | None = None):
    tr = P1P3Tracker(case_id, cameras, graph, N.first_acquire(b1_rows), A.reference_of(b1_rows), source, spec, pspec=pspec)
    last = rows[-1]['tick'] if rows else -1
    out_rows, beliefs = [], []
    for r in rows:
        row, belief = tr.step3(r['tick'], r['cands'], r['dets'], last)
        out_rows.append(row)
        beliefs.append(belief)
    return out_rows, beliefs, tr.log


def run_all(inp: dict, source, spec: dict | None = None, pspec: dict | None = None) -> dict:
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, beliefs, log = replay_case(cid, inp['ticks'][cid], meta['cameras'], inp['graph'], inp['b1'][cid], source, spec, pspec)
        out[cid] = {'rows': rows, 'beliefs': beliefs, 'log': log}
    return out


# ------------------------------------------------------------------------------------------------ gates (no GT)
def same_outputs(a: dict, b: dict, *, logs: bool) -> list[str]:
    """Cases whose rows and beliefs (and logs if ``logs``) differ; a case present on one side only is a difference too
    (``CASE_SET_DIFFERS <id>``)."""
    bad = [f'CASE_SET_DIFFERS {cid}' for cid in sorted(set(a) ^ set(b))]
    for cid in sorted(set(a) & set(b)):
        if N.dump_bytes(a[cid]['rows']) != N.dump_bytes(b[cid]['rows']) or N.dump_bytes(a[cid]['beliefs']) != N.dump_bytes(b[cid]['beliefs']):
            bad.append(cid)
        elif logs and N.dump_bytes(a[cid]['log']) != N.dump_bytes(b[cid]['log']):
            bad.append(cid)
    return bad


def check_a14(res: dict) -> list[str]:
    """A14: every extension came from an answer that had been accepted for that evidence tick and observation.

    Known limit (review of PR #903): this checks only that the source answer was accepted at some point for ``(t_e, members)``. The
    log does not record the tick at which an extension was first applied, so an extension applied before its source answer arrived
    would not be caught here. P3 is stateless (recomputed each tick from the answers that have arrived), and its measured effect is
    nil (+0.02 pt), so an early application could only overstate P3 and cannot change the conclusion. Not changed after the run
    (the inference side is frozen once results exist); stated in the results document."""
    bad = []
    for cid, doc in res.items():
        acc = {(x['t_e'], tuple(sorted(x['members']))) for x in doc['log']['accepted']}
        for key in doc['log'].get('p3', {}):
            t_e, j, _ = key.split('|')
            if (int(t_e), tuple(sorted(j.split('+')))) not in acc:
                bad.append(f'A14_EXTENSION_WITHOUT_ACCEPTED_ANSWER {cid} {key}')
    return bad


def check_a15(inp: dict, pp: dict = P1P3_PARAMS) -> list[str]:
    """A15: P1 is a function of one tick's candidates and ``dets`` alone: a second call gives the same decisions, no observation
    holds a dropped box, and nothing but dropped boxes disappears."""
    bad = []
    for cid, frames in inp['ticks'].items():
        for r in frames:
            kept, dec = dedup_nested(r['cands'], r['dets'], pp)
            kept2, dec2 = dedup_nested(r['cands'], r['dets'], pp)
            orig = {(c['camera_id'], c['detection_id']) for c in r['cands']}
            gone = orig - {(c['camera_id'], c['detection_id']) for c in kept}
            if {(c['camera_id'], c['detection_id']) for c in kept} - orig:
                bad.append(f'A15_CANDIDATE_ADDED {cid} {r["tick"]}')
            if dec != dec2 or [c['detection_id'] for c in kept] != [c['detection_id'] for c in kept2]:
                bad.append(f'A15_NOT_DETERMINISTIC {cid} {r["tick"]}')
            if gone != {(d[0], d[3]) for d in dec}:
                bad.append(f'A15_DROPPED_SET_DIFFERS {cid} {r["tick"]}')
            if any(f"{m['camera_id']}:{m['detection_id']}" in {f'{g[0]}:{g[1]}' for g in gone}
                   for o in N.merge_observations(kept, N.PARAMS) for m in o['members']):
                bad.append(f'A15_OBSERVATION_HOLDS_DROPPED_BOX {cid} {r["tick"]}')
    return bad


def a12(inp: dict, sources: dict) -> dict:
    """G1 / G1b / G1c / G1d / G6: the flag-off tracker is N3; the p3-only tracker with LR forced to 1 is N1; P1 with an impossible
    threshold is N3; with LR forced to 1 the P1+P3 tracker equals P1 alone; and P1 is acting (it is not N1)."""
    n1 = N.run_all(inp)
    out = {}
    for name, (source, spec) in sources.items():
        base = N3.run_all(inp, source, spec)
        off = run_all(inp, source, spec, {})
        imp = run_all(inp, source, spec, {'p1': True, 'p1_nest_min': 1.01})
        one = dict(spec, force_lr_one=True)
        p3_one = run_all(inp, source, one, {'p3': True})
        p1_one = run_all(inp, source, one, {'p1': True})
        p13_one = run_all(inp, source, one, {'p1': True, 'p3': True})
        g1, g1c = same_outputs(base, off, logs=True), same_outputs(base, imp, logs=False)
        g1b, g1d = same_outputs(n1, p3_one, logs=False), same_outputs(p1_one, p13_one, logs=False)
        acting = same_outputs(n1, p1_one, logs=False)
        out[name] = {'G1_flags_off_equals_n3_differing': g1, 'G1c_impossible_threshold_equals_n3_differing': g1c,
                     'G1b_p3_lr1_equals_n1_differing': g1b, 'G1d_p13_lr1_equals_p1_lr1_differing': g1d,
                     'p1_lr1_cases_differing_from_n1': len(acting), 'p1_acting': bool(acting),
                     'passed': not (g1 or g1c or g1b or g1d) and bool(acting), 'cases': len(inp['cases'])}
    return out


def format_gates(inp: dict, res: dict) -> dict:
    return {**N3.format_gates(inp, res), 'A14_failures': check_a14(res)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--entry', choices=['A12', 'mock'], required=True)
    ap.add_argument('--pack', type=Path, required=True, help='e8-pack-20261128/pack')
    ap.add_argument('--n5-run', type=Path, help='N5 run directory (A12 only: every cached LR is forced to 1 there)')
    ap.add_argument('--report', type=Path)
    a = ap.parse_args(argv)
    code = {f: N3.sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}
    inp = N.load(N.Pack(a.pack))
    if a.entry == 'A12':
        sources = {'null': (N3.NullSource(), {}), 'mock': (N3.MockSource(), {}),
                   'mock_measured_latency': (N3.MockSource(lr_one=True), {}), 'mock_zero_latency': (N3.MockSource(), {'latency': 'zero'})}
        n5_sha = None
        if a.n5_run:
            cache = N3.CacheSource(a.n5_run)
            sources['n5_cache'] = (cache, {})
            n5_sha = cache.sha256
        report = {'schema': SCHEMA, 'entry': 'A12', 'gt_read': False, 'a12': a12(inp, sources), 'n5_cache_sha256': n5_sha}
        report['passed'] = all(v['passed'] for v in report['a12'].values())
    else:
        arms = {}
        for arm, ps in {**FLAGS, **SENSITIVITY}.items():
            res, again = run_all(inp, N3.MockSource(), None, ps), run_all(inp, N3.MockSource(), None, ps)
            arms[arm] = {'deterministic': N.dump_bytes(res) == N.dump_bytes(again), **format_gates(inp, res),
                         'p1_decisions': sum(len(d['log'].get('p1', [])) for d in res.values()),
                         'p3_extensions': sum(len(d['log'].get('p3', {})) for d in res.values())}
        report = {'schema': SCHEMA, 'entry': 'mock', 'gt_read': False, 'arms': arms, 'A15_failures': check_a15(inp),
                  'note': 'mock answers (hash of the key), pipeline check only: no GT, no score, not a result'}
        report['passed'] = (not report['A15_failures'] and all(v['deterministic'] and not v['A2_A7_format_failures']
                            and not v['A10_causal_failures'] and not v['A14_failures'] for v in arms.values()))
    report['code_sha256'] = code
    report['pack_manifest_sha256'] = N.PACK_MANIFEST_SHA
    if code != {f: N3.sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'code_sha256'}, indent=1, sort_keys=True)[:4000])
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
