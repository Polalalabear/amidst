"""#845 / #861, tracking-architecture step 2, entry B: score the N1 tracker against Ground Truth. SCORING SIDE.

Reads the rows ``tracker_n1.py --entry arms`` wrote (read-only inputs; no parameter is decided by or fed back from GT) and applies the
preregistered thresholds C1-C5 of ``docs/evaluation/TRACKER_N1_20261130.md`` §7.3, with the stage-0 gates G0a-G0d (B1 replay, E8 r1 totals,
frozen F4 E3 report) and the entry-A gate under the same program hash. The GT for E3 is the rebuilt set (``gt_pinned_to_e8_r1: false``).
Exploratory: same 28 segments, no multiple-comparison correction. Identity stays UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n1_eval.py --pack <e8-pack/pack> --mac-index <mac_index.json> --gt-dir <e6 root> \
    --gt-dir <e3 rebuilt root> --allow-rebuilt-gt --f4-report <report.json> --arms-dir <dir> --entry-a-report <entry_a.json> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-n1.eval.v1'
CODE_FILES = ('scripts/evaluation/tracker_n1_eval.py', 'scripts/evaluation/tracker_n1.py') + T.CODE_FILES
WRONG_RATIO, FOLLOW_DROP = Fraction(4, 5), Fraction(1, 50)      # §7.3 C1, C3
MAIN, DESCRIPTIVE = 'N1', ('N1-nox', 'N1-tau0.4', 'N1-tau0.6')


def verdict(arm: dict, b1: dict) -> dict:
    """§7.3 on exact tick counts. C1-C3 improve the wrong person; C4-C5 must not add blind-zone false locks (D459)."""
    if arm['visible'] != b1['visible'] or not b1['visible']:
        raise SystemExit('VISIBLE_TICKS_DIFFER')
    c = {'C1_wrong_person_le_0.8_b1': arm['wrong'] <= WRONG_RATIO * b1['wrong'] and b1['wrong'] > 0,
         'C2_same_colour_lt_b1': arm['same_color'] < b1['same_color'],
         'C3_follow_rate_ge_b1_minus_2pt': Fraction(arm['correct'] - b1['correct'], b1['visible']) >= -FOLLOW_DROP,
         'C4_false_lock_le_b1': arm['false_lock'] <= b1['false_lock'],
         'C5_wrong_plus_false_lock_le_b1': arm['wrong'] + arm['false_lock'] <= b1['wrong'] + b1['false_lock']}
    improve = c['C1_wrong_person_le_0.8_b1'] and c['C2_same_colour_lt_b1'] and c['C3_follow_rate_ge_b1_minus_2pt']
    safe = c['C4_false_lock_le_b1'] and c['C5_wrong_plus_false_lock_le_b1']
    return {**c, 'improves_wrong_person_C1_C3': improve, 'no_extra_false_lock_C4_C5': safe,
            'verdict': 'EFFECTIVE' if improve and safe else 'PARTIAL' if improve or safe else 'NOT_EFFECTIVE'}


def false_lock_composition(S, inp: dict, rows_by_case: dict, classes: dict) -> dict:
    on, origin = Counter(), Counter()
    for cid in sorted(inp['cases']):
        gt = E6.actors_by_tick(inp['gt'][cid])
        for r in T.false_lock_ticks(S, rows_by_case[cid], classes[cid], gt):
            on[r['locked_on']] += 1
            origin[r['origin']] += 1
    n = sum(on.values())
    return {'seconds': T.seconds(n), 'locked_on': T.tally(on, n), 'origin': T.tally(origin, n)}


def bootstrap_c5(S, inp: dict, arm_ticks: dict, b1_ticks: dict) -> list | None:
    """16-family cluster bootstrap of (wrong + false lock) seconds, N1 minus B1 (description)."""
    clusters = {}
    for cid, meta in inp['cases'].items():
        a, b = arm_ticks[cid], b1_ticks[cid]
        clusters.setdefault(meta['family'], []).append((a['wrong'] + a['false_lock'], b['wrong'] + b['false_lock']))

    def diff(vs):
        return T.seconds(sum(a - b for v in vs for a, b in v))
    point = diff(list(clusters.values()))
    ci = S.cluster_bootstrap({k: sorted(v) for k, v in clusters.items()}, diff)
    return {'point_s': point, 'ci95_family_bootstrap_s': None if ci is None else [round(x, 1) for x in ci]}


def load_rows(arms_dir: Path, report: dict, arm: str, cases: dict) -> dict:
    out = {}
    for cid in sorted(cases):
        raw = (arms_dir / arm / f'{cid}.rows.json').read_bytes()
        if hashlib.sha256(raw).hexdigest() != report['arms'][arm][cid]['sha256']:
            raise SystemExit(f'ARMS_FILE_SHA_MISMATCH {arm} {cid}')
        out[cid] = json.loads(raw)['rows']
    return out


def evaluate(S, inp: dict, graph_b1: dict, rows_by_arm: dict, b1_scored: dict, b1_counts: dict, regime_of: dict) -> dict:
    res = {}
    for arm, rows in rows_by_arm.items():
        scored = T.score_group(S, inp, rows, regime_of)
        counts = E6.error_counts(S, inp, rows, scored['classes'])
        res[arm] = {**{k: scored[k] for k in ('totals', 'per_case', 'per_family')}, **T.gain(S, inp, scored, b1_scored),
                    'ticks': counts['total'], 'seconds': {**E6.seconds_of(counts['total']),
                    'wrong_plus_false_lock_s': T.seconds(counts['total']['wrong'] + counts['total']['false_lock'])},
                    'per_case_ticks': counts['per_case'], 'verdict': verdict(counts['total'], b1_counts['total']),
                    'false_lock_composition': false_lock_composition(S, inp, rows, scored['classes']),
                    'wrong_plus_false_lock_vs_b1': bootstrap_c5(S, inp, counts['per_case'], b1_counts['per_case'])}
    return res


def dump(path: Path, doc) -> None:
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--arms-dir', type=Path, required=True)
    ap.add_argument('--entry-a-report', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    entry_a = json.loads(a.entry_a_report.read_bytes())
    arms_report = json.loads((a.arms_dir / 'arms_report.json').read_bytes())
    here = {'scripts/evaluation/tracker_n1.py': code['scripts/evaluation/tracker_n1.py']}
    if not entry_a['passed'] or entry_a['code_sha256'] != here or arms_report['code_sha256'] != here or arms_report['gt_read']:
        raise SystemExit('ENTRY_A_NOT_PASSED_OR_CODE_DIFFERS')
    graph = T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)
    idx = json.loads(T.read_pinned(a.mac_index, T.MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack = T.PinnedPack(a.pack, T.PACK_MANIFEST_SHA)
    n_files = pack.verify_all()
    S = T.load_scorer()
    inp = T.load_inputs(pack, idx, a.gt_dir)
    gt_set = T.check_gt_set(inp)
    T.check_tick_coverage(inp)
    rebuilt = sorted(c for c, s in inp['gt_source_by_case'].items() if s == 'rebuilt')
    if rebuilt and not (a.allow_rebuilt_gt and a.f4_report):
        raise SystemExit(f'GT_REBUILT_NEEDS_DECISION_AND_F4_REPORT {rebuilt}')
    rows, _ = T.replay_arm(S, inp, graph, None, None)
    gate_b = {cid: H.b1_reproduced(rows[cid], inp['b1'][cid]) for cid in sorted(inp['cases'])}
    if not all(r['ok'] for r in gate_b.values()):
        raise SystemExit('G0B_B1_NOT_REPRODUCED')
    regime_of = T.regimes(inp)
    b1 = T.score_group(S, inp, inp['b1'], regime_of)
    got = {k: b1['totals'][k] for k in T.E8_B1}
    if got != T.E8_B1:
        raise SystemExit(f'G0C_B1_TOTALS_DIFFER {got} != {T.E8_B1}')
    g0d = None
    if rebuilt:
        report = json.loads(T.read_pinned(a.f4_report, T.F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
        compared, bad = T.f4_case_differences(b1['per_case'], report)
        if bad or compared != len(rebuilt):
            raise SystemExit(f'G0D_E3_CASES_DIFFER compared {compared} of {len(rebuilt)}: {bad}')
        g0d = {'f4_report_sha256': T.F4_REPORT_SHA, 'rebuilt_cases_identical': compared}
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1['classes'])
    rows_by_arm = {arm: load_rows(a.arms_dir, arms_report, arm, inp['cases']) for arm in (MAIN,) + DESCRIPTIVE}
    for arm, rbc in rows_by_arm.items():
        if any(len(rbc[c]) != len(inp['b1'][c]) for c in rbc):
            raise SystemExit(f'ARM_ROW_COUNT_DIFFERS {arm}')
    res = evaluate(S, inp, graph, rows_by_arm, b1, b1_counts, regime_of)
    n_ticks = sum(len(r) for r in rows_by_arm[MAIN].values())
    trunc = {arm: sum(c['beam_truncated_ticks'] for c in cs.values()) for arm, cs in arms_report['arms'].items()}
    meta = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True, 'evaluation_only': True,
            'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(gate_b), 'G0c_b1_totals': got,
                      'G0d_f4_per_case': g0d, 'entry_a_passed_same_code': True},
            'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'mac_index_sha256': T.MAC_INDEX_SHA, 'gt_source': gt_set,
                       'gt_source_by_case': inp['gt_source_by_case'], 'gt_pinned_to_e8_r1': gt_set == 'original',
                       'gt_list_sha256': inp['gt_list_sha256'], 'scorer_sha256': T.F4.SCORER_SHA, 'b1_graph_sha256': T.B1_GRAPH_SHA,
                       'arms_report_sha256': hashlib.sha256((a.arms_dir / 'arms_report.json').read_bytes()).hexdigest(),
                       'entry_a_report_sha256': hashlib.sha256(a.entry_a_report.read_bytes()).hexdigest()},
            'code_sha256': code, 'parameters': N.PARAMS,
            'beam_truncation': {'ticks': n_ticks, 'truncated_ticks_by_arm': trunc,
                                'main_share': trunc[MAIN] / n_ticks if n_ticks else None}}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    b1_doc = {**{k: b1[k] for k in ('totals', 'per_case', 'per_family')}, 'ticks': b1_counts['total'],
              'seconds': {**E6.seconds_of(b1_counts['total']),
                          'wrong_plus_false_lock_s': T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock'])},
              'false_lock_composition': false_lock_composition(S, inp, inp['b1'], b1['classes'])}
    dump(a.out / 'entry_b.json', {**meta, 'b1': b1_doc, 'main': {MAIN: res[MAIN]}, 'description_only': {k: res[k] for k in DESCRIPTIVE}})
    print(json.dumps({'b1': b1['totals'], 'N1': res[MAIN]['totals'], 'N1_ticks': res[MAIN]['ticks'], 'verdict': res[MAIN]['verdict'],
                      'seconds': res[MAIN]['seconds'], 'ci': [res[MAIN]['wrong_person_reduction_ci95_family_bootstrap'],
                                                              res[MAIN]['wrong_plus_false_lock_vs_b1']],
                      'description': {k: res[k]['verdict'] for k in DESCRIPTIVE}, 'truncation': meta['beam_truncation']},
                     indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
