"""#882 / #845: score N3-L against Ground Truth. SCORING SIDE.

Reads the rows ``tracker_n3_reid.py --entry arms`` wrote (read-only; nothing is fed back) and applies the preregistered criteria of #882
§3 (confirmed D473): C1-C5 against B1 (as N3 §4.1, with D459), E1 / E2 against N3, and the D459 wording. E2 judges the point estimate of
the (wrong + false lock) change only; its 95 % upper bound is reported, and the text claims "no increase" only when that upper bound is
<= 0 (D473). N3 and N3-0lat rows are reproduced by the inference side and must hash-equal the #879 arms report. The oracle reference arms
are produced here (``tracker_n3_eval.OracleSource``). Same stage-0 gates G0a-G0d. E3 GT is the rebuilt set (``gt_pinned_to_e8_r1:
false``). Exploratory: same 28 segments, no multiple-comparison correction. Identity UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n3_reid_eval.py --pack <pack> --mac-index <mac_index.json> --gt-dir <e3 rebuilt> \
    --gt-dir <e6 root> --allow-rebuilt-gt --f4-report <report.json> --n5-run <run> --n3-arms-report <#879 arms_report.json> \
    --arms-dir <dir> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n1_eval as N1E  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_eval as N3E  # noqa: E402
import tracker_n3_reid as L  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-n3-reid.eval.v1'
CODE_FILES = ('scripts/evaluation/tracker_n3_reid_eval.py', 'scripts/evaluation/tracker_n3_eval.py',
              'scripts/evaluation/tracker_n1_eval.py') + L.CODE_FILES + T.CODE_FILES
MAIN = 'N3-L'
BASE = 'N3'
DESCRIPTIVE = tuple(a for a in L.L_ARMS if a != MAIN)
REFERENCE = ('N3-0lat',) + tuple(N3E.ORACLE)
N_CASES = 28                       # the 28 segments of the frozen pack
# #879 final arms report as merged in main 1e4fe2ec (docs/evaluation/tracker_n3_20261201/arms_report.json, the same bytes as LOCAL
# local/evidence/tracker-n3-20261201/arms/arms_report.json) that N3 / N3-0lat must reproduce case by case
N3_ARMS_REPORT_SHA = '7cdfff56224e4d6f125e26274c42c1fe7de700de9b9aac8f751a4b091031c173'


def versus_n3(S, inp: dict, arm_cases: dict, base_cases: dict) -> dict:
    """E1: follow rate N3-L - N3 > 0 with the 16-family bootstrap lower bound > 0. E2: (wrong + false lock) change, point estimate <= 0;
    its bootstrap interval is reported (not judged)."""
    clusters = {}
    for cid, meta in inp['cases'].items():
        a, b = arm_cases[cid], base_cases[cid]
        if a['visible'] != b['visible']:
            raise SystemExit(f'VISIBLE_TICKS_DIFFER {cid}')
        clusters.setdefault(meta['family'], []).append((a['correct'] - b['correct'], a['visible'],
                                                        a['wrong'] + a['false_lock'] - b['wrong'] - b['false_lock'],
                                                        a['wrong'] - b['wrong'], a['false_lock'] - b['false_lock']))
    cl = {k: sorted(v) for k, v in clusters.items()}

    def rate(vs):
        num, den = sum(x[0] for v in vs for x in v), sum(x[1] for v in vs for x in v)
        return num / den if den else None

    def err(vs):
        return sum(x[2] for v in vs for x in v) * T.TICK_S
    point = rate(list(cl.values()))
    ci = S.cluster_bootstrap(cl, rate)
    d_err = sum(x[2] for v in cl.values() for x in v)
    err_ci = S.cluster_bootstrap(cl, err)
    e1 = point is not None and point > 0 and ci is not None and ci[0] > 0
    e2 = d_err <= 0
    if not e2:
        word = 'TRADES_ERRORS'                 # 以錯人或盲區誤鎖換跟對，不構成改善
    elif e1:
        word = 'IMPROVEMENT_EVIDENCE'          # 暫時證據對 N3 有改善證據
    elif point is not None and point > 0:
        word = 'SAME_DIRECTION_NOT_EVIDENCE'   # 方向一致，未構成改善證據
    else:
        word = 'NO_IMPROVEMENT'                # 沒有改善
    return {'follow_rate_diff': None if point is None else round(point, 6),
            'follow_rate_diff_ci95_family_bootstrap': None if ci is None else [round(x, 6) for x in ci],
            'added_correct_s': T.seconds(sum(x[0] for v in cl.values() for x in v)),
            'added_wrong_s': T.seconds(sum(x[3] for v in cl.values() for x in v)),
            'added_false_lock_s': T.seconds(sum(x[4] for v in cl.values() for x in v)),
            'added_wrong_plus_false_lock_s': T.seconds(d_err),
            'added_wrong_plus_false_lock_ci95_s': None if err_ci is None else [round(x, 1) for x in err_ci],
            'E1_follow_rate_gain_ci_excludes_0': e1, 'E2_wrong_plus_false_lock_point_le_0': e2,
            'no_increase_claimable_upper_le_0': err_ci is not None and err_ci[1] <= 0, 'versus_n3': word}


def summary(verdict_b1: dict, vs: dict) -> dict:
    """#882 §3 wording (D459, D473)."""
    zh_b1 = {'EFFECTIVE': '有效', 'PARTIAL': '部分', 'NOT_EFFECTIVE': '無效'}[verdict_b1['verdict']]
    zh = {'IMPROVEMENT_EVIDENCE': '有改善證據', 'SAME_DIRECTION_NOT_EVIDENCE': '方向一致，未構成改善證據',
          'TRADES_ERRORS': '以錯人或盲區誤鎖換跟對，不構成改善', 'NO_IMPROVEMENT': '沒有改善'}[vs['versus_n3']]
    tail = '' if vs['no_increase_claimable_upper_le_0'] else '（錯人＋盲區誤鎖的區間上界 > 0，不宣稱「不增加錯人」）'
    return {'status': verdict_b1['verdict'], 'text': f'依預登門檻{zh_b1}；暫時證據對 N3{zh}{tail}'}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--n3-arms-report', type=Path, required=True, help='#879 arms_report.json (N3 / N3-0lat row hashes)')
    ap.add_argument('--arms-dir', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    arms_report = json.loads((a.arms_dir / 'arms_report.json').read_bytes())
    if arms_report['gt_read'] or arms_report['code_sha256'] != {p: code[p] for p in L.CODE_FILES}:
        raise SystemExit('ARMS_NOT_INFERENCE_SIDE_OR_CODE_DIFFERS')
    if not all(v['deterministic'] and not v['A2_A7_format_failures'] and not v['A10_causal_failures'] and not v.get('A14_failures')
               for v in arms_report['arms'].values()):
        raise SystemExit('ARMS_GATES_NOT_PASSED')
    cache = N3.CacheSource(a.n5_run)
    if arms_report['source_sha256'] != cache.sha256:
        raise SystemExit('N5_CACHE_DIFFERS_FROM_ARMS')
    n3_report = json.loads(T.read_pinned(a.n3_arms_report, N3_ARMS_REPORT_SHA, 'N3_ARMS_REPORT_PIN_MISMATCH'))
    n3_repro = {}
    for arm in (BASE, 'N3-0lat'):
        ours, ref = arms_report['arms'][arm]['cases'], n3_report['arms'][arm]['cases']
        if set(ours) != set(ref) or len(ref) != N_CASES:
            raise SystemExit(f'N3_CASE_SET_DIFFERS {arm} ours={len(ours)} ref={len(ref)}')
        if any(ours[c]['sha256'] != ref[c]['sha256'] for c in sorted(ref)):
            raise SystemExit(f'N3_NOT_REPRODUCED {arm}')
        n3_repro[arm] = len(ref)
    # stage-0 gates (same as tracker_n3_eval)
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
    if set(inp['cases']) != set(n3_report['arms'][BASE]['cases']):
        raise SystemExit('N3_CASE_SET_NOT_THE_PACK')
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1['classes'])
    n_inp = N.load(N.Pack(a.pack))
    n1 = N.run_all(n_inp)
    rows_by_arm = {'N1': {c: n1[c]['rows'] for c in sorted(n1)}}
    for arm in arms_report['arms']:
        rows_by_arm[arm] = {}
        for cid in sorted(inp['cases']):
            raw = (a.arms_dir / arm / f'{cid}.rows.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != arms_report['arms'][arm]['cases'][cid]['sha256']:
                raise SystemExit(f'ARMS_FILE_SHA_MISMATCH {arm} {cid}')
            rows_by_arm[arm][cid] = json.loads(raw)['rows']
    gt_actors = {cid: E6.actors_by_tick(inp['gt'][cid]) for cid in inp['cases']}
    ticks = {cid: {r['tick']: r for r in n_inp['ticks'][cid]} for cid in n_inp['cases']}
    for arm, o in N3E.ORACLE.items():
        res = N3.run_all(n_inp, N3E.OracleSource(S, gt_actors, ticks, cache if o['mask'] else None), o['spec'])
        rows_by_arm[arm] = {c: res[c]['rows'] for c in sorted(res)}
    for arm, rbc in rows_by_arm.items():
        if any(len(rbc[c]) != len(inp['b1'][c]) for c in rbc):
            raise SystemExit(f'ARM_ROW_COUNT_DIFFERS {arm}')
    res = N1E.evaluate(S, inp, graph, rows_by_arm, b1, b1_counts, regime_of)
    for arm in res:
        if arm not in ('N1', BASE):
            res[arm]['versus_n3'] = versus_n3(S, inp, res[arm]['per_case_ticks'], res[BASE]['per_case_ticks'])
        if arm != 'N1':
            res[arm]['versus_n1'] = N3E.versus_n1(S, inp, res[arm]['per_case_ticks'], res['N1']['per_case_ticks'])
    meta = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True, 'evaluation_only': True,
            'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(inp['cases']), 'G0c_b1_totals': got,
                      'G0d_f4_per_case': g0d, 'arms_gates_passed_same_code': True, 'n3_reproduced_cases': n3_repro},
            'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'mac_index_sha256': T.MAC_INDEX_SHA, 'gt_source': gt_set,
                       'gt_source_by_case': inp['gt_source_by_case'], 'gt_pinned_to_e8_r1': gt_set == 'original',
                       'gt_list_sha256': inp['gt_list_sha256'], 'scorer_sha256': T.F4.SCORER_SHA, 'n5_cache_sha256': cache.sha256,
                       'reid_sha256': arms_report['reid_sha256'],
                       'n3_arms_report_sha256': hashlib.sha256(a.n3_arms_report.read_bytes()).hexdigest(),
                       'arms_report_sha256': hashlib.sha256((a.arms_dir / 'arms_report.json').read_bytes()).hexdigest()},
            'code_sha256': code, 'n1_parameters': N.PARAMS, 'n3_parameters': N3.N3_PARAMS, 'lr_clamp': L.LR_CLAMP,
            'questions': {arm: v['questions'] for arm, v in arms_report['arms'].items()},
            'temp': {arm: v['temp'] for arm, v in arms_report['arms'].items() if 'temp' in v}}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    b1_doc = {**{k: b1[k] for k in ('totals', 'per_case', 'per_family')}, 'ticks': b1_counts['total'],
              'seconds': {**E6.seconds_of(b1_counts['total']),
                          'wrong_plus_false_lock_s': T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock'])}}
    main_doc = {**res[MAIN], 'summary': summary(res[MAIN]['verdict'], res[MAIN]['versus_n3'])}
    N1E.dump(a.out / 'entry_b.json', {**meta, 'b1': b1_doc, 'n1': res['N1'], 'n3': res[BASE], 'main': {MAIN: main_doc},
                                      'description_only': {k: res[k] for k in DESCRIPTIVE},
                                      'reference': {k: res[k] for k in REFERENCE}})
    print(json.dumps({'summary': main_doc['summary'], 'verdict': res[MAIN]['verdict'], 'versus_n3': res[MAIN]['versus_n3']},
                     indent=1, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
