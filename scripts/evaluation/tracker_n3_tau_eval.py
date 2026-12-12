"""#880 / #845: score the N3 / N1 display-threshold sweep. SCORING SIDE.

Preregistration: issue #880 (D472). Main output: a descriptive trade-off curve (follow rate vs wrong + false-lock seconds) for N3 and N1 at
tau_show in {0.2, ..., 0.9}, with Baseline as a point and 16-family cluster-bootstrap intervals; C1-C5 per tau are description only. The only
"chosen threshold" is leave-one-family-out (§5): for each family, tau is chosen on the other 15 (wrong + false lock <= Baseline there, then the
highest follow rate, ties to the larger tau; none -> the fewest wrong + false lock, ties to the larger tau), and the held-out family uses
it; the 28 held-out cases are scored with C1-C5 against Baseline and D1 / D2 against N1. Same stage-0 gates as N1 / N3. Exploratory.

  PYTHONPATH=src python scripts/evaluation/tracker_n3_tau_eval.py --pack ... --mac-index ... --gt-dir ... --gt-dir ... --allow-rebuilt-gt \
    --f4-report ... --arms-dir <tracker_n3_tau.py --out> --out <dir> [--figure <svg>]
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
import tracker_n3_eval as N3E  # noqa: E402
import tracker_n3_tau as TAU  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-n3-tau.eval.v1'
CODE_FILES = ('scripts/evaluation/tracker_n3_tau_eval.py', 'scripts/evaluation/tracker_n3_eval.py',
              'scripts/evaluation/tracker_n1_eval.py') + TAU.CODE_FILES + T.CODE_FILES


# ------------------------------------------------------------------------------------------------ curve points (§4)
def point_with_ci(S, inp: dict, arm_cases: dict, b1_cases: dict) -> dict:
    """Follow rate and (wrong + false lock) seconds, their differences to Baseline, each with the 16-family bootstrap interval."""
    clusters = {}
    for cid, meta in inp['cases'].items():
        a, b = arm_cases[cid], b1_cases[cid]
        clusters.setdefault(meta['family'], []).append((a['correct'], a['visible'], a['wrong'] + a['false_lock'],
                                                        b['correct'], b['wrong'] + b['false_lock']))

    def agg(i, j=None, rate=False):
        def f(vs):
            num = sum(x[i] - (x[j] if j is not None else 0) for v in vs for x in v)
            if rate:
                den = sum(x[1] for v in vs for x in v)
                return num / den if den else None
            return T.seconds(num)
        return f
    out = {}
    for name, fn in (('follow_rate', agg(0, rate=True)), ('wrong_plus_false_lock_s', agg(2)),
                     ('follow_rate_minus_b1', agg(0, 3, rate=True)), ('wrong_plus_false_lock_minus_b1_s', agg(2, 4))):
        ci = S.cluster_bootstrap({k: sorted(v) for k, v in clusters.items()}, fn)
        pt = fn(list(clusters.values()))
        out[name] = {'point': None if pt is None else round(pt, 6), 'ci95_family_bootstrap': None if ci is None else [round(x, 6) for x in ci]}
    return out


# ------------------------------------------------------------------------------------------------ leave-one-family-out (§5)
def choose_tau(per_tau_cases: dict, b1_cases: dict, case_ids: list[str]) -> float:
    """§5 rule on the given cases (the 15 training families)."""
    b1_err = sum(b1_cases[c]['wrong'] + b1_cases[c]['false_lock'] for c in case_ids)
    stats = {}
    for tau, cases in per_tau_cases.items():
        err = sum(cases[c]['wrong'] + cases[c]['false_lock'] for c in case_ids)
        vis = sum(cases[c]['visible'] for c in case_ids)
        stats[tau] = (err, Fraction(sum(cases[c]['correct'] for c in case_ids), vis) if vis else Fraction(0))
    ok = [t for t, (err, _) in stats.items() if err <= b1_err]
    if ok:
        return max(ok, key=lambda t: (stats[t][1], t))
    return min(stats, key=lambda t: (stats[t][0], -t))


def lofo(inp: dict, per_tau_cases: dict, b1_cases: dict) -> dict:
    fams = sorted({m['family'] for m in inp['cases'].values()})
    chosen = {}
    for f in fams:
        train = sorted(c for c, m in inp['cases'].items() if m['family'] != f)
        chosen[f] = choose_tau(per_tau_cases, b1_cases, train)
    return chosen


# ------------------------------------------------------------------------------------------------ program
def check_tau_report(report: dict, code: dict) -> None:
    """The inference-side report must have passed G1-G3 (every gate's own record and the overall flag, which must agree), read no
    GT and come from the same code as this scorer sees."""
    gates = report.get('gates') or {}
    each = [(gates.get(g) or {}).get('passed') is True for g in ('G1', 'G2', 'G3')]
    g3_arms = (gates.get('G3') or {}).get('arms') or {}
    expected = {TAU.arm_name(m, t) for m in ('N3', 'N1') for t in TAU.TAUS}
    arm_ok = set(g3_arms) == expected and all(
        v.get('passed') is True and v.get('deterministic') is True and v.get('format_failures') == {}
        and v.get('causal_failures') == [] for v in g3_arms.values())
    if (report['gt_read'] is not False or report['passed'] is not True or not all(each) or report.get('stopped')
            or not arm_ok or report['code_sha256'] != {p: code[p] for p in TAU.CODE_FILES}):
        raise SystemExit('TAU_ARMS_NOT_PASSED_OR_CODE_DIFFERS')


def load_arm_rows(arms_dir: Path, report: dict, case_ids: list[str]) -> dict:
    """Read every arm's rows, each file checked against the SHA-256 the inference side recorded."""
    rows_by_arm = {}
    for arm, cases in report['arms'].items():
        rows_by_arm[arm] = {}
        for cid in case_ids:
            raw = (arms_dir / arm / f'{cid}.rows.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != cases[cid]['sha256']:
                raise SystemExit(f'ARMS_FILE_SHA_MISMATCH {arm} {cid}')
            rows_by_arm[arm][cid] = json.loads(raw)['rows']
    return rows_by_arm


def gates_and_inputs(a):
    """Stage-0 gates G0a-G0d (as tracker_n1_eval / tracker_n3_eval)."""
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
    gates = {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(inp['cases']), 'G0c_b1_totals': got, 'G0d_f4_per_case': g0d}
    return S, inp, graph, regime_of, b1, gates, gt_set


def figure(points: dict, b1_point: dict, path: Path) -> None:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.5, 5.0))
    for model, color in (('N1', '#8a8f98'), ('N3', '#2f6fd6')):
        xs, ys = [], []
        for tau in TAU.TAUS:
            pt = points[TAU.arm_name(model, tau)]
            x, y = pt['wrong_plus_false_lock_s'], pt['follow_rate']
            xs.append(x['point'])
            ys.append(100 * y['point'])
            ax.errorbar(x['point'], 100 * y['point'], xerr=[[x['point'] - x['ci95_family_bootstrap'][0]], [x['ci95_family_bootstrap'][1] - x['point']]],
                        yerr=[[100 * (y['point'] - y['ci95_family_bootstrap'][0])], [100 * (y['ci95_family_bootstrap'][1] - y['point'])]],
                        fmt='none', ecolor=color, alpha=0.35, lw=1)
            ax.annotate(f'{tau:.1f}', (x['point'], 100 * y['point']), textcoords='offset points', xytext=(4, 4), fontsize=7, color=color)
        ax.plot(xs, ys, '-o', color=color, ms=4, lw=1.5, label=f'{model} (τ_show 0.2–0.9)')
    ax.plot([b1_point['wrong_plus_false_lock_s']], [100 * b1_point['follow_rate']], 'D', color='#d1495b', ms=7, label='Baseline')
    ax.axhline(100 * b1_point['follow_rate'] - 2.0, color='#d1495b', ls=':', lw=1, label='C3 threshold (Baseline − 2 pt)')
    ax.axvline(b1_point['wrong_plus_false_lock_s'], color='#d1495b', ls='--', lw=1, label='C5 threshold (Baseline)')
    ax.set_xlabel('wrong person + blind-zone false lock (s)')
    ax.set_ylabel('follow rate (%)')
    ax.set_title('N3 display-threshold sweep (28 segments; bars: 16-family bootstrap 95%)', fontsize=10)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, loc='lower right')
    fig.tight_layout()
    with plt.rc_context({'svg.hashsalt': 'amidst-tau-sweep'}):
        fig.savefig(path, format='svg', metadata={'Date': None})
    path.write_text('\n'.join(line.rstrip() for line in path.read_text().splitlines()) + '\n')
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--arms-dir', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--figure', type=Path)
    a = ap.parse_args(argv)
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    report = json.loads((a.arms_dir / 'tau_report.json').read_bytes())
    check_tau_report(report, code)
    S, inp, graph, regime_of, b1, gates, gt_set = gates_and_inputs(a)
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1['classes'])
    rows_by_arm = load_arm_rows(a.arms_dir, report, sorted(inp['cases']))
    res = N1E.evaluate(S, inp, graph, rows_by_arm, b1, b1_counts, regime_of)
    n3_cases = {tau: res[TAU.arm_name('N3', tau)]['per_case_ticks'] for tau in TAU.TAUS}
    chosen = lofo(inp, n3_cases, b1_counts['per_case'])
    lofo_rows = {cid: rows_by_arm[TAU.arm_name('N3', chosen[m['family']])][cid] for cid, m in inp['cases'].items()}
    res_lofo = N1E.evaluate(S, inp, graph, {'N3-LOFO': lofo_rows}, b1, b1_counts, regime_of)['N3-LOFO']
    n1_main = res[TAU.arm_name('N1', 0.5)]['per_case_ticks']
    res_lofo['versus_n1'] = N3E.versus_n1(S, inp, res_lofo['per_case_ticks'], n1_main)
    points = {arm: point_with_ci(S, inp, r['per_case_ticks'], b1_counts['per_case']) for arm, r in res.items()}
    points['N3-LOFO'] = point_with_ci(S, inp, res_lofo['per_case_ticks'], b1_counts['per_case'])
    b1_point = {'follow_rate': b1['totals']['follow_rate'],
                'wrong_plus_false_lock_s': T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock'])}
    curve = {arm: {'tau': float(arm.rsplit('tau', 1)[1]), 'totals': r['totals'], 'seconds': r['seconds'],
                   'verdict_description_only': r['verdict'], 'point': points[arm]} for arm, r in res.items()}
    v = res_lofo['verdict']
    zh = {'EFFECTIVE': '有效', 'PARTIAL': '部分', 'NOT_EFFECTIVE': '無效'}[v['verdict']]
    zh_n1 = {'IMPROVEMENT_EVIDENCE': '有改善證據', 'SAME_DIRECTION_NOT_EVIDENCE': '方向一致，未構成改善證據',
             'NO_IMPROVEMENT': '沒有改善'}[res_lofo['versus_n1']['versus_n1']]
    doc = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True, 'evaluation_only': True,
           'gates': {**gates, 'tau_arms': report['gates']},
           'inputs': {'gt_source': gt_set, 'gt_source_by_case': inp['gt_source_by_case'], 'gt_pinned_to_e8_r1': gt_set == 'original',
                      'gt_list_sha256': inp['gt_list_sha256'], 'scorer_sha256': T.F4.SCORER_SHA,
                      'tau_report_sha256': hashlib.sha256((a.arms_dir / 'tau_report.json').read_bytes()).hexdigest()},
           'code_sha256': code, 'b1': {'totals': b1['totals'], 'ticks': b1_counts['total'], 'point': b1_point},
           'curve_description_only': curve,
           'lofo': {'chosen_tau_by_family': {f: t for f, t in sorted(chosen.items())},
                    'chosen_tau_counts': {f'{t:.1f}': sum(1 for x in chosen.values() if x == t) for t in sorted(set(chosen.values()))},
                    'totals': res_lofo['totals'], 'seconds': res_lofo['seconds'], 'ticks': res_lofo['ticks'], 'verdict': v,
                    'versus_n1': res_lofo['versus_n1'], 'point': points['N3-LOFO'],
                    'wrong_person_reduction': res_lofo.get('wrong_person_reduction'),
                    'wrong_person_reduction_ci95_family_bootstrap': res_lofo.get('wrong_person_reduction_ci95_family_bootstrap'),
                    'wrong_plus_false_lock_vs_b1': res_lofo['wrong_plus_false_lock_vs_b1'],
                    'false_lock_composition': res_lofo['false_lock_composition'], 'per_case_ticks': res_lofo['per_case_ticks'],
                    'summary': f'留一家族選門檻的成績，依預登門檻{zh}；對 N1{zh_n1}'}}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    N1E.dump(a.out / 'tau_eval.json', doc)
    if a.figure:
        figure(points, b1_point, a.figure)
    print(json.dumps({'lofo': {k: doc['lofo'][k] for k in ('chosen_tau_counts', 'summary', 'verdict')},
                      'curve': {k: (c['totals']['follow_rate'], c['seconds']['wrong_plus_false_lock_s']) for k, c in curve.items()}},
                     indent=1, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
