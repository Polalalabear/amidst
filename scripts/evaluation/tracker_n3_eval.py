"""#876 / #845, tracking-architecture step 8b: score N3 against Ground Truth. SCORING SIDE.

Reads the rows ``tracker_n3.py --entry arms`` wrote (read-only; nothing is fed back) and applies the preregistered criteria of #876 §4
(confirmed D469): C1-C5 against B1 (TRACKER_N1 §7.3 with D459), D1 / D2 against N1, the coverage gate, and the D459 wording. The two
oracle reference arms are produced here, because their answers need GT labels: the representative box of every question is labelled
(``tracker_n6_eval.label_of``) and answered LR 20 if it is the target, 1/20 otherwise. Same stage-0 gates G0a-G0d as N1. E3 GT is the
rebuilt set (``gt_pinned_to_e8_r1: false``). Exploratory: same 28 segments, no multiple-comparison correction. Identity UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n3_eval.py --pack <e8-pack/pack> --mac-index <mac_index.json> --gt-dir <e6 root> \
    --gt-dir <e3 rebuilt root> --allow-rebuilt-gt --f4-report <report.json> --n5-run <run> --arms-dir <dir> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n1_eval as N1E  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-n3.eval.v1'
CODE_FILES = ('scripts/evaluation/tracker_n3_eval.py', 'scripts/evaluation/tracker_n1_eval.py') + N3.CODE_FILES + T.CODE_FILES
MAIN = 'N3'
DESCRIPTIVE = tuple(a for a in N3.ARMS if a != MAIN)
ORACLE = {'N3-oracle': {'mask': True, 'spec': {}}, 'N3-oracle-full': {'mask': False, 'spec': {'latency': 'zero'}}}
D2_RATIO = 2                       # §4.2: each added second of (wrong + false lock) must buy at least two seconds of correct display
COVERAGE_MIN = Fraction(1, 2)      # §4.3
ORACLE_LR = 20.0


# ------------------------------------------------------------------------------------------------ oracle answers (§3; scoring side)
class OracleSource:
    """LR 20 when the representative box of the question is the target (GT label T), 1/20 otherwise. ``base`` (the N5 cache) masks the
    questions that had no valid cached answer and supplies their measured latencies; without it every question is answered at once."""
    name = 'oracle'

    def __init__(self, S, gt_actors: dict, ticks: dict, base=None):
        self.S, self.gt, self.ticks, self.base = S, gt_actors, ticks, base

    def lookup(self, case_id: str, tick: int, members: tuple):
        lat = [0.0]
        if self.base is not None:
            hit = self.base.lookup(case_id, tick, members)
            if hit is None:
                return None
            if not hit['valid'] or not hit['latencies_s']:
                return {'valid': False, 'lr': 1.0, 'lr_raw': 1.0, 'class': None, 'latencies_s': []}
            lat = hit['latencies_s']
        rep = N3.representative(members, self.ticks[case_id][tick]['dets'])
        label = E6.label_of(self.S, self.gt[case_id].get(tick, {}), rep['camera_id'], rep['box'])
        lr = ORACLE_LR if label == 'T' else 1 / ORACLE_LR
        return {'valid': True, 'lr': lr, 'lr_raw': lr, 'class': f'ORACLE_{label}', 'latencies_s': lat}


# ------------------------------------------------------------------------------------------------ criteria (§4)
def versus_n1(S, inp: dict, n3_cases: dict, n1_cases: dict) -> dict:
    """D1: follow rate N3 - N1 > 0 with the 16-family bootstrap lower bound > 0. D2: added correct ticks >= 2 x added (wrong + false lock)
    ticks (passes when the latter is <= 0 and the former > 0)."""
    clusters = {}
    for cid, meta in inp['cases'].items():
        a, b = n3_cases[cid], n1_cases[cid]
        if a['visible'] != b['visible']:
            raise SystemExit(f'VISIBLE_TICKS_DIFFER {cid}')
        clusters.setdefault(meta['family'], []).append((a['correct'] - b['correct'], a['visible'],
                                                        a['wrong'] + a['false_lock'] - b['wrong'] - b['false_lock']))

    def rate(vs):
        num, den = sum(x[0] for v in vs for x in v), sum(x[1] for v in vs for x in v)
        return num / den if den else None
    point = rate(list(clusters.values()))
    ci = S.cluster_bootstrap({k: sorted(v) for k, v in clusters.items()}, rate)
    d_correct = sum(x[0] for v in clusters.values() for x in v)
    d_err = sum(x[2] for v in clusters.values() for x in v)
    d1 = point is not None and point > 0 and ci is not None and ci[0] > 0
    d2 = d_correct > 0 and (d_err <= 0 or d_correct >= D2_RATIO * d_err)
    if d1 and d2:
        word = 'IMPROVEMENT_EVIDENCE'          # 閉迴路對 N1 有改善證據
    elif point is not None and point > 0:
        word = 'SAME_DIRECTION_NOT_EVIDENCE'   # 方向一致，未構成改善證據
    else:
        word = 'NO_IMPROVEMENT'                # 沒有改善
    return {'follow_rate_diff': None if point is None else round(point, 6),
            'follow_rate_diff_ci95_family_bootstrap': None if ci is None else [round(x, 6) for x in ci],
            'added_correct_s': T.seconds(d_correct), 'added_wrong_plus_false_lock_s': T.seconds(d_err),
            'D1_follow_rate_gain_ci_excludes_0': d1, 'D2_trade_ratio_ge_2': d2, 'versus_n1': word}


def coverage_gate(questions: dict) -> dict:
    asked = questions['questions_excluding_too_small']
    valid = asked - questions['status'].get('NOT_CACHED', 0) - questions['status'].get('NO_ANSWER', 0)
    ok = asked > 0 and Fraction(valid, asked) >= COVERAGE_MIN
    return {'questions': asked, 'valid_answers': valid, 'coverage': round(valid / asked, 6) if asked else None,
            'arrives_after_end': questions['status'].get('ARRIVES_AFTER_END', 0), 'late_dropped': questions['status'].get('LATE_DROPPED', 0),
            'passed': ok}


def summary(verdict_b1: dict, vs_n1: dict, gate: dict) -> dict:
    """§4.4 wording (D459)."""
    zh_b1 = {'EFFECTIVE': '有效', 'PARTIAL': '部分', 'NOT_EFFECTIVE': '無效'}[verdict_b1['verdict']]
    zh_n1 = {'IMPROVEMENT_EVIDENCE': '有改善證據', 'SAME_DIRECTION_NOT_EVIDENCE': '方向一致，未構成改善證據',
             'NO_IMPROVEMENT': '沒有改善'}[vs_n1['versus_n1']]
    if not gate['passed']:
        return {'status': 'UNDETERMINED_LOW_COVERAGE', 'text': f'UNDETERMINED（答案覆蓋不足，覆蓋率 {gate["coverage"]}，不作判定）；'
                f'僅供描述的機械套用結果：B1 判準 {verdict_b1["verdict"]}；對 N1 {vs_n1["versus_n1"]}'}
    return {'status': verdict_b1['verdict'], 'text': f'依預登門檻{zh_b1}；對 N1{zh_n1}'}


# ------------------------------------------------------------------------------------------------ program
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--arms-dir', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    arms_report = json.loads((a.arms_dir / 'arms_report.json').read_bytes())
    here = {p: code[p] for p in N3.CODE_FILES}
    if arms_report['gt_read'] or arms_report['code_sha256'] != here:
        raise SystemExit('ARMS_NOT_INFERENCE_SIDE_OR_CODE_DIFFERS')
    if not all(v['deterministic'] and not v['A2_A7_format_failures'] and not v['A10_causal_failures'] for v in arms_report['arms'].values()):
        raise SystemExit('ARMS_GATES_NOT_PASSED')
    cache = N3.CacheSource(a.n5_run)
    if arms_report['source_sha256'] != cache.sha256:
        raise SystemExit('N5_CACHE_DIFFERS_FROM_ARMS')
    # stage-0 gates (same as tracker_n1_eval)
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
    if not all(H.b1_reproduced(rows[c], inp['b1'][c])['ok'] for c in sorted(inp['cases'])):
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
    # rows: N1 (recomputed, deterministic), the N3 arms (files, hash-checked) and the oracle arms (produced here)
    n_inp = N.load(N.Pack(a.pack))
    n1 = N.run_all(n_inp)
    rows_by_arm = {'N1': {c: n1[c]['rows'] for c in sorted(n1)}}
    for arm in (MAIN,) + DESCRIPTIVE:
        rows_by_arm[arm] = {}
        for cid in sorted(inp['cases']):
            raw = (a.arms_dir / arm / f'{cid}.rows.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != arms_report['arms'][arm]['cases'][cid]['sha256']:
                raise SystemExit(f'ARMS_FILE_SHA_MISMATCH {arm} {cid}')
            rows_by_arm[arm][cid] = json.loads(raw)['rows']
    gt_actors = {cid: E6.actors_by_tick(inp['gt'][cid]) for cid in inp['cases']}
    ticks = {cid: {r['tick']: r for r in n_inp['ticks'][cid]} for cid in n_inp['cases']}
    oracle_questions = {}
    for arm, o in ORACLE.items():
        res = N3.run_all(n_inp, OracleSource(S, gt_actors, ticks, cache if o['mask'] else None), o['spec'])
        rows_by_arm[arm] = {c: res[c]['rows'] for c in sorted(res)}
        oracle_questions[arm] = N3.query_counts(res)
    for arm, rbc in rows_by_arm.items():
        if any(len(rbc[c]) != len(inp['b1'][c]) for c in rbc):
            raise SystemExit(f'ARM_ROW_COUNT_DIFFERS {arm}')
    res = N1E.evaluate(S, inp, graph, rows_by_arm, b1, b1_counts, regime_of)
    for arm in res:
        if arm != 'N1':
            res[arm]['versus_n1'] = versus_n1(S, inp, res[arm]['per_case_ticks'], res['N1']['per_case_ticks'])
    gate = coverage_gate(arms_report['arms'][MAIN]['questions'])
    meta = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True, 'evaluation_only': True,
            'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(inp['cases']), 'G0c_b1_totals': got,
                      'G0d_f4_per_case': g0d, 'arms_gates_passed_same_code': True, 'coverage': gate},
            'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'mac_index_sha256': T.MAC_INDEX_SHA, 'gt_source': gt_set,
                       'gt_source_by_case': inp['gt_source_by_case'], 'gt_pinned_to_e8_r1': gt_set == 'original',
                       'gt_list_sha256': inp['gt_list_sha256'], 'scorer_sha256': T.F4.SCORER_SHA, 'n5_cache_sha256': cache.sha256,
                       'arms_report_sha256': hashlib.sha256((a.arms_dir / 'arms_report.json').read_bytes()).hexdigest()},
            'code_sha256': code, 'n1_parameters': N.PARAMS, 'n3_parameters': N3.N3_PARAMS,
            'questions': {**{arm: v['questions'] for arm, v in arms_report['arms'].items()}, **oracle_questions}}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    b1_doc = {**{k: b1[k] for k in ('totals', 'per_case', 'per_family')}, 'ticks': b1_counts['total'],
              'seconds': {**E6.seconds_of(b1_counts['total']),
                          'wrong_plus_false_lock_s': T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock'])}}
    main_doc = {**res[MAIN], 'summary': summary(res[MAIN]['verdict'], res[MAIN]['versus_n1'], gate)}
    N1E.dump(a.out / 'entry_b.json', {**meta, 'b1': b1_doc, 'n1': res['N1'], 'main': {MAIN: main_doc},
                                      'description_only': {k: res[k] for k in DESCRIPTIVE},
                                      'oracle_reference': {k: res[k] for k in ORACLE}})
    print(json.dumps({'summary': main_doc['summary'], 'verdict': res[MAIN]['verdict'], 'versus_n1': res[MAIN]['versus_n1'],
                      'coverage': gate}, indent=1, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
