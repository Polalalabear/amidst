"""E8 adoption-time replay: the pre-registered gate, Mac only (#780; thresholds fixed in issue #780 before any CONFIRMED result).

  python scripts/evaluation/e8_handoff_gate.py --run <r1 zip or dir> <hand-off zip or dir> --pack <pack> --mac-index <mac_index.json> --out <dir>

Compares the test group against the reference group (default: CONFIRMED against IMMEDIATE-RERUN from the same environment) with the
pinned scorer (e3_f4_score.run_scores) and prints the four conditions; all four must hold. ``--ref`` / ``--test`` also accept ``B1``
or the r1 group (the threshold calibration used those). ``--attribution GROUP`` splits that group's wrong-camera seconds against B1
by the kind of the last adopted answer before each tick (needs the ``adoption`` log fields). Exploratory; identity UNCONFIRMED.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import e3_f4_score as F4  # noqa: E402
import e8_score_run as SR  # noqa: E402

from amidst.evaluation import e8_colab_run as RUN  # noqa: E402  (constants only)
from amidst.evaluation import e8_score as S8  # noqa: E402

# fixed before any CONFIRMED result (issue #780, 2026-11-29); do not tune after seeing one
MIN_WRONG_CAMERA_GAIN_S = 68.0     # ref - test, total over the 28 segments
MAX_LOST_INCREASE_S = 33.5         # test - ref, total
LATE_S = 1.0                       # a visible decision point is late when test reaches CORRECT more than this after ref
MAX_LATE_POINTS = 9
MAX_NEW_MISSES = 5                 # ref reaches CORRECT inside [T, T+15] and test does not (gross)
CASES = 28
MISS = S8.EARLY_MISS_TICKS


def gate(totals: dict, points: list[dict]) -> dict:
    """``totals``: {'ref'|'test': {'wrong_camera_s','lost_s'}}; ``points``: visible decision points with first-CORRECT ticks."""
    gain = round(totals['ref']['wrong_camera_s'] - totals['test']['wrong_camera_s'], 3)
    lost = round(totals['test']['lost_s'] - totals['ref']['lost_s'], 3)
    delays = [round((p['test'] - p['ref']) * 0.2, 3) for p in points]
    late = [dict(p, delay_s=d) for p, d in zip(points, delays) if d > LATE_S + 1e-9]
    new = [p for p in points if p['test'] == MISS and p['ref'] < MISS]
    regained = [p for p in points if p['ref'] == MISS and p['test'] < MISS]
    conditions = {
        'wrong_camera_gain_s': {'value': gain, 'threshold': f'>= {MIN_WRONG_CAMERA_GAIN_S}', 'pass': gain >= MIN_WRONG_CAMERA_GAIN_S - 1e-9},
        'lost_increase_s': {'value': lost, 'threshold': f'<= {MAX_LOST_INCREASE_S}', 'pass': lost <= MAX_LOST_INCREASE_S + 1e-9},
        'late_points': {'value': len(late), 'threshold': f'<= {MAX_LATE_POINTS} later than {LATE_S} s', 'pass': len(late) <= MAX_LATE_POINTS},
        'new_misses': {'value': len(new), 'threshold': f'<= {MAX_NEW_MISSES}', 'pass': len(new) <= MAX_NEW_MISSES},
    }
    return {'met': all(c['pass'] for c in conditions.values()), 'conditions': conditions, 'visible_points': len(points),
            'timing': {'earlier': sum(d < 0 for d in delays), 'same': sum(d == 0 for d in delays), 'later': sum(d > 0 for d in delays),
                       'late_points': late, 'new_misses': new, 'regained': regained, 'net_new_misses': len(new) - len(regained)}}


def attribute(log: list[dict], classes: dict, ref_classes: dict) -> Counter:
    """Wrong-camera ticks (+ added, - removed against the reference) keyed by the last adopted answer at or before the tick."""
    changes = []
    for e in log:
        if e.get('applied') in ('SELECT', 'SELECT_CONFIRMED') and 'adoption' in e:
            a = e['adoption']
            changes.append((e['applied_tick'], f"{'cross' if a['cross_camera'] else 'same'}_{'stable' if a['stable'] else 'unstable'}"))
        elif e.get('applied') == 'NOT_VISIBLE':
            changes.append((e['applied_tick'], 'not_visible'))
    changes.sort()
    out: Counter = Counter()
    for t, cls in classes.items():
        d = (cls == 'WRONG_CAMERA') - (ref_classes[t] == 'WRONG_CAMERA')
        if d:
            out[next((k for tt, k in reversed(changes) if tt <= int(t)), 'none')] += d
    return out


def evaluate(runs, pack: Path, mac_index: Path, ref: str, test: str, attribution: str | None = None) -> dict:
    idx = json.loads(mac_index.read_text())
    cases = json.loads((pack / 'part2' / 'cases.json').read_text())
    _, part2 = SR.load_checkpoints(runs)
    groups = {'B1': {cid: json.loads((pack / m['b1_frozen']).read_text()) for cid, m in cases.items()}}
    for res in part2.values():
        if res['latency'] == 'ZERO_LATENCY':
            groups[res['group']] = res['blogs']
    wanted = [ref, test] + ([attribution, 'B1'] if attribution else [])
    for g in wanted:
        if g not in groups:
            raise SystemExit(f'GROUP_MISSING {g}; have {sorted(groups)}')
        if sorted(groups[g]) != sorted(cases) or len(cases) != CASES:
            raise SystemExit(f'CASES_MISMATCH {g}: {len(groups[g])} blogs, {len(cases)} pack cases, expected {CASES}')
    Sc = F4.load_scorer(SR.SCORER)
    totals = {k: {'wrong_camera_s': 0.0, 'lost_s': 0.0} for k in ('ref', 'test')}
    points, attr = [], Counter()
    for cid in cases:
        alog, actors = SR.gt_actors(Path(idx['gt_roots'][cid]), cid)
        dps = [d for d in idx['decision_points'] if d['case_id'] == cid]
        case = {'case_id': cid, 'decision_points': [{'tick': d['tick'], 'type': d['type'], 'timestamp_us': d['tick'] * SR.TICK_US,
                                                     'evaluation_window_us': [d['tick'] * SR.TICK_US, (d['tick'] + 15) * SR.TICK_US]}
                                                    for d in dps]}
        scores = {g: F4.run_scores(Sc, case, alog, groups[g][cid]) for g in dict.fromkeys(wanted)}
        ticks = [r['tick'] for r in groups['B1'][cid]['rows']]
        for g in dict.fromkeys(wanted):
            if [r['tick'] for r in groups[g][cid]['rows']] != ticks:
                raise SystemExit(f'TICKS_MISMATCH {g} {cid}')
        for k, g in (('ref', ref), ('test', test)):
            for m in totals[k]:
                totals[k][m] += scores[g]['primary'][m] or 0.0
        for d in dps:
            regime = d.get('gt_regime_frozen') or S8.regime_from_gt(actors.get(d['tick']))
            if regime == 'VISIBLE':
                points.append({'case_id': cid, 'tick': d['tick'], 'ref': S8.first_correct(scores[ref]['classes'], d['tick']),
                               'test': S8.first_correct(scores[test]['classes'], d['tick'])})
        if attribution:
            attr += attribute(groups[attribution][cid]['e8']['log'], scores[attribution]['classes'], scores['B1']['classes'])
    totals = {k: {m: round(v, 3) for m, v in t.items()} for k, t in totals.items()}
    out = {'schema': 'e8_handoff_gate_v1', 'ref': ref, 'test': test, 'totals': totals, **gate(totals, points),
           'scorer_sha256': F4.SCORER_SHA, 'exploratory': True, 'identity_status': 'UNCONFIRMED'}
    if attribution:
        out['wrong_camera_vs_b1_s'] = {'group': attribution, **{k: round(v * 0.2, 3) for k, v in sorted(attr.items())},
                                       'net': round(sum(attr.values()) * 0.2, 3)}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run', type=Path, required=True, nargs='+', help='run zips or folders; later ones win on duplicates')
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--ref', default=RUN.HANDOFF_GROUPS[0][0])
    ap.add_argument('--test', default=RUN.HANDOFF_GROUPS[1][0])
    ap.add_argument('--attribution', help='group whose wrong-camera seconds against B1 are split by adopted-answer kind')
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        runs = []
        for i, run in enumerate(a.run):
            if run.suffix == '.zip':
                with zipfile.ZipFile(run) as zf:
                    zf.extractall(Path(tmp) / f'run{i}')
                run = Path(tmp) / f'run{i}'
            runs.append(run)
        res = evaluate(runs, a.pack, a.mac_index, a.ref, a.test, a.attribution)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / 'E8_HANDOFF_GATE.json').write_text(json.dumps(res, indent=1, sort_keys=True) + '\n')
    print(json.dumps({k: res[k] for k in ('ref', 'test', 'met', 'conditions', 'visible_points', 'totals', 'wrong_camera_vs_b1_s')
                      if k in res}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
