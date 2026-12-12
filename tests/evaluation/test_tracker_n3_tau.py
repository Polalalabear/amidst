"""#880 / #845: the N3 display-threshold sweep on synthetic data (no pack, no GT, no model, no network)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))
sys.path.insert(0, str(ROOT / 'tests' / 'evaluation'))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_tau as TAU  # noqa: E402
import tracker_n3_tau_eval as TE  # noqa: E402
from test_tracker_n3 import CAMS, GRAPH, REF, crossing  # noqa: E402


def test_grid_is_the_preregistered_one():
    assert TAU.TAUS == (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9) and TAU.arm_name('N3', 0.5) == 'N3-tau0.5'


def run(tau, frames):
    tr = N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, N3.MockSource(), None, dict(N.PARAMS, tau_show=tau))
    out = [tr.step3(f['tick'], f['cands'], f['dets'], frames[-1]['tick']) for f in frames]
    return tr, out


def test_tau_changes_only_the_display_not_the_belief_or_the_questions():
    frames = [crossing(k) for k in range(120)]
    ref_tr, ref = run(0.5, frames)
    shown = set()
    for tau in TAU.TAUS:
        tr, out = run(tau, frames)
        assert N.dump_bytes(tr.log) == N.dump_bytes(ref_tr.log)
        assert N.dump_bytes([b for _, b in out]) == N.dump_bytes([b for _, b in ref])
        shown.add(sum(r['tracking']['box'] is not None for r, _ in out))
    assert len(shown) > 1                                          # the display does change with tau


def test_gate_g2_flags_a_difference():
    res = {'C1': {'log': {'queries': []}, 'beliefs': [1]}}
    other = {'C1': {'log': {'queries': [{'t_e': 5}]}, 'beliefs': [1]}}
    assert TAU.gate_g2({0.5: res, 0.6: res})['passed']
    g = TAU.gate_g2({0.5: res, 0.6: other})
    assert not g['passed'] and g['differing_cases_by_tau'] == {'0.6': ['C1']}


def c(correct, wrong, fl, visible=100):
    return {'correct': correct, 'visible': visible, 'wrong': wrong, 'false_lock': fl}


def test_choose_tau_rule():
    b1 = {'A': c(80, 10, 10), 'B': c(80, 10, 10)}
    per = {0.2: {'A': c(79, 15, 10), 'B': c(79, 15, 10)},       # best follow rate but errors above Baseline
           0.3: {'A': c(70, 8, 8), 'B': c(70, 8, 8)},           # admissible, best admissible
           0.4: {'A': c(70, 6, 6), 'B': c(70, 6, 6)},           # admissible, same follow rate -> the larger tau wins
           0.5: {'A': c(60, 5, 5), 'B': c(60, 5, 5)}}
    assert TE.choose_tau(per, b1, ['A', 'B']) == 0.4
    worse = {t: {k: c(70, 30, 30) for k in 'AB'} for t in (0.2, 0.3)}
    worse[0.4] = {k: c(60, 25, 30) for k in 'AB'}
    assert TE.choose_tau(worse, b1, ['A', 'B']) == 0.4            # none admissible -> fewest errors
    tie = {t: {k: c(70, 30, 30) for k in 'AB'} for t in (0.2, 0.3)}
    assert TE.choose_tau(tie, b1, ['A', 'B']) == 0.3              # tie in errors -> the larger tau


def test_lofo_chooses_on_the_other_families_only():
    inp = {'cases': {'a1': {'family': 'F1'}, 'b1': {'family': 'F2'}, 'c1': {'family': 'F3'}}}
    b1 = {k: c(80, 10, 10) for k in inp['cases']}
    per = {0.3: {'a1': c(90, 50, 50), 'b1': c(75, 9, 9), 'c1': c(75, 9, 9)},
           0.6: {'a1': c(50, 1, 1), 'b1': c(60, 5, 5), 'c1': c(60, 5, 5)}}
    chosen = TE.lofo(inp, per, b1)
    assert chosen['F1'] == 0.3                                    # F1's own (bad) counts are not used for F1
    assert chosen['F2'] == 0.6 and chosen['F3'] == 0.6            # with F1 in training, 0.3 exceeds Baseline's errors


# ------------------------------------------------------------------------------------------------ gate counterexamples (D481)
import json  # noqa: E402
import types  # noqa: E402

import pytest  # noqa: E402


def write_879_arms(tmp, rows_by_case):
    (tmp / 'N3').mkdir(parents=True)
    rep = {'arms': {'N3': {'cases': {}}}}
    for cid, rows in rows_by_case.items():
        raw = N.dump_bytes({'rows': rows})
        (tmp / 'N3' / f'{cid}.rows.json').write_bytes(raw)
        rep['arms']['N3']['cases'][cid] = {'sha256': TAU.sha_bytes(raw)}
    (tmp / 'arms_report.json').write_text(json.dumps(rep))


def test_gate_g1_passes_only_when_both_references_match(tmp_path, monkeypatch):
    inp = {'cases': {'C1': {}, 'C2': {}}}
    rows = {'C1': [{'tick': 0}], 'C2': [{'tick': 0}, {'tick': 1}]}
    write_879_arms(tmp_path, rows)
    n3 = {c: {'rows': r} for c, r in rows.items()}
    n1 = {c: {'rows': r} for c, r in rows.items()}
    monkeypatch.setattr(TAU, 'N1_MAIN_ROWS_SHA', TAU.all_rows_sha(n1))
    assert TAU.gate_g1(inp, n3, n1, tmp_path)['passed']
    as_float = {**n3, 'C1': {'rows': [{'tick': 0.0}]}}               # equal in Python (0 == 0.0), different bytes
    assert as_float['C1']['rows'] == rows['C1']
    g = TAU.gate_g1(inp, as_float, n1, tmp_path)
    assert not g['passed'] and g['n3_tau0.5_differs_from_879'] == ['C1']
    other = {**n3, 'C2': {'rows': [{'tick': 0}]}}                   # N3-tau0.5 differs from #879 in one case
    g = TAU.gate_g1(inp, other, n1, tmp_path)
    assert not g['passed'] and g['n3_tau0.5_differs_from_879'] == ['C2']
    g = TAU.gate_g1(inp, n3, {**n1, 'C1': {'rows': []}}, tmp_path)   # N1-tau0.5 is not N1
    assert not g['passed'] and not g['n1_tau0.5_equals_n1']
    raw = (tmp_path / 'N3' / 'C1.rows.json').read_bytes()           # a tampered #879 file (SHA no longer matches its report)
    (tmp_path / 'N3' / 'C1.rows.json').write_bytes(raw + b' ')
    assert TAU.gate_g1(inp, n3, n1, tmp_path)['n3_tau0.5_differs_from_879'] == ['C1']


def test_gate_g2_flags_a_belief_difference_too():
    res = {'C1': {'log': {'queries': []}, 'beliefs': [1]}}
    other = {'C1': {'log': {'queries': []}, 'beliefs': [2]}}
    assert TAU.gate_g2({0.5: res, 0.9: other}) == {'passed': False, 'differing_cases_by_tau': {'0.9': ['C1']}}


def test_gate_g3_fails_on_nondeterminism_format_or_causality(monkeypatch):
    inp = {'b1': {'C1': []}, 'ticks': {'C1': []}, 'cases': {'C1': {'cameras': []}}}
    res = {'C1': {'rows': [{'tick': 0}], 'beliefs': [], 'log': {}}}
    monkeypatch.setattr(TAU.N, 'check_format', lambda *a, **k: [])
    monkeypatch.setattr(TAU.N3, 'check_causal', lambda r: [])
    assert TAU.gate_g3_arm(inp, res, res, 'N3')['passed']
    again = {'C1': {'rows': [{'tick': 1}], 'beliefs': [], 'log': {}}}
    assert not TAU.gate_g3_arm(inp, res, again, 'N3')['passed']                  # two replays differ
    monkeypatch.setattr(TAU.N, 'check_format', lambda *a, **k: ['A3_KEYS tick 0'])
    g = TAU.gate_g3_arm(inp, res, res, 'N1')
    assert not g['passed'] and g['format_failures'] == {'C1#1': ['A3_KEYS tick 0'], 'C1#2': ['A3_KEYS tick 0']}
    monkeypatch.setattr(TAU.N, 'check_format', lambda *a, **k: [])
    monkeypatch.setattr(TAU.N3, 'check_causal', lambda r: ['A10_ACCEPT_TIME C1 5'])
    assert not TAU.gate_g3_arm(inp, res, res, 'N3')['passed']
    assert TAU.gate_g3_arm(inp, res, res, 'N1')['passed']                        # A10 applies to N3 arms only


def test_gate_g3_uses_the_real_format_and_causality_checks():
    frames = [crossing(k) for k in range(40)]
    tr, out = run(0.5, frames)
    res = {'C1': {'rows': [r for r, _ in out], 'beliefs': [b for _, b in out], 'log': tr.log}}
    inp = {'b1': {'C1': [r for r, _ in out]}, 'ticks': {'C1': frames}, 'cases': {'C1': {'cameras': CAMS}}}
    assert TAU.gate_g3_arm(inp, res, res, 'N3')['passed']
    bad = json.loads(json.dumps(tr.log))
    bad['duplicates'] = 1
    assert not TAU.gate_g3_arm(inp, {'C1': {**res['C1'], 'log': bad}}, res, 'N3')['passed']
    short = {'C1': {**res['C1'], 'rows': res['C1']['rows'][:-1]}}
    assert not TAU.gate_g3_arm(inp, short, short, 'N3')['passed']                 # A2: ticks differ from the input
    # only the second replay is wrong: same rows, but its beliefs, its log or its causality record differ
    beliefs2 = json.loads(json.dumps(res['C1']['beliefs']))
    beliefs2[-1]['tick'] = -1
    g = TAU.gate_g3_arm(inp, res, {'C1': {**res['C1'], 'beliefs': beliefs2}}, 'N3')
    assert not g['passed'] and not g['deterministic']
    g = TAU.gate_g3_arm(inp, res, {'C1': {**res['C1'], 'log': bad}}, 'N3')
    assert not g['passed'] and not g['deterministic'] and any(b.endswith('#2') for b in g['causal_failures'])
    g = TAU.gate_g3_arm(inp, res, short, 'N3')
    assert not g['passed'] and any(k.endswith('#2') for k in g['format_failures'])


def test_scorer_refuses_a_failed_gt_reading_or_stale_inference_report():
    code = {p: 'x' for p in TAU.CODE_FILES}
    arm = {'passed': True, 'deterministic': True, 'format_failures': {}, 'causal_failures': []}
    all_arms = {TAU.arm_name(m, t): dict(arm) for m in ('N3', 'N1') for t in TAU.TAUS}
    gates = {'G1': {'passed': True}, 'G2': {'passed': True}, 'G3': {'passed': True, 'arms': all_arms}}
    ok = {'gt_read': False, 'passed': True, 'code_sha256': dict(code), 'gates': gates}
    TE.check_tau_report(ok, code)
    detail_false = [{**ok, 'gates': {**gates, g: {**gates[g], 'passed': False}}} for g in ('G1', 'G2', 'G3')]   # top-level still True
    def g3_with(arms):
        return {**ok, 'gates': {**gates, 'G3': {'passed': True, 'arms': arms}}}
    arm_false = g3_with({**all_arms, 'N3-tau0.5': {**arm, 'passed': False}})
    one_missing = g3_with({k: v for k, v in all_arms.items() if k != 'N3-tau0.2'})          # 15 of the 16 arms
    one_extra = g3_with({**all_arms, 'N3-tau0.1': dict(arm)})
    passed_but_nondeterministic = g3_with({**all_arms, 'N3-tau0.2': {**arm, 'deterministic': False}})
    passed_but_a10 = g3_with({**all_arms, 'N3-tau0.2': {**arm, 'causal_failures': ['A10_DUPLICATES C1#1']}})
    passed_but_format = g3_with({**all_arms, 'N1-tau0.9': {**arm, 'format_failures': {'C1#2': ['A3_KEYS tick 0']}}})
    string_flags = [{**ok, 'gates': {**gates, 'G2': {'passed': 'false'}}}, {**ok, 'passed': 'true'},
                    g3_with({**all_arms, 'N1-tau0.2': {**arm, 'passed': 'true'}})]
    no_g3 = {**ok, 'gates': {'G1': gates['G1'], 'G2': gates['G2']}}
    stopped = {**ok, 'stopped': 'G2_FAILED'}
    for bad in ({**ok, 'passed': False}, {**ok, 'gt_read': True}, {**ok, 'code_sha256': {**code, TAU.CODE_FILES[0]: 'y'}},
                *detail_false, arm_false, no_g3, stopped, one_missing, one_extra, passed_but_nondeterministic, passed_but_a10,
                passed_but_format, *string_flags, {**ok, 'gt_read': 'false'}):
        with pytest.raises(SystemExit, match='TAU_ARMS_NOT_PASSED_OR_CODE_DIFFERS'):
            TE.check_tau_report(bad, code)


def test_scorer_refuses_arm_files_that_do_not_match_the_report(tmp_path):
    (tmp_path / 'N3-tau0.5').mkdir()
    raw = N.dump_bytes({'rows': [{'tick': 0}]})
    (tmp_path / 'N3-tau0.5' / 'C1.rows.json').write_bytes(raw)
    report = {'arms': {'N3-tau0.5': {'C1': {'sha256': TAU.sha_bytes(raw)}}}}
    assert TE.load_arm_rows(tmp_path, report, ['C1']) == {'N3-tau0.5': {'C1': [{'tick': 0}]}}
    (tmp_path / 'N3-tau0.5' / 'C1.rows.json').write_bytes(raw + b' ')
    with pytest.raises(SystemExit, match='ARMS_FILE_SHA_MISMATCH'):
        TE.load_arm_rows(tmp_path, report, ['C1'])


def fake_stage0(**over):
    """A stand-in for tracker_stage0 where every stage-0 check passes unless overridden."""
    ns = types.SimpleNamespace(
        load_graph=lambda *a: {}, MAC_INDEX_SHA='m', F4_REPORT_SHA='f', PACK_MANIFEST_SHA='p', B1_GRAPH='g', B1_GRAPH_SHA='gs',
        E8_B1={'k': 1}, read_pinned=lambda path, sha, code: b'{}',
        PinnedPack=lambda path, sha: types.SimpleNamespace(verify_all=lambda: 3), load_scorer=lambda: None,
        load_inputs=lambda pack, idx, gt: {'cases': {'C1': {}}, 'b1': {'C1': []}, 'gt_source_by_case': {'C1': 'rebuilt'}},
        check_gt_set=lambda inp: {}, check_tick_coverage=lambda inp: None, replay_arm=lambda *a: ({'C1': []}, None),
        regimes=lambda inp: {}, score_group=lambda *a: {'totals': {'k': 1}, 'per_case': {}},
        f4_case_differences=lambda per_case, report: (1, []))
    for k, v in over.items():
        setattr(ns, k, v)
    return ns


ARGS = types.SimpleNamespace(mac_index='i', pack='p', gt_dir=[], allow_rebuilt_gt=True, f4_report='r')


def test_stage0_gates_pass_with_clean_inputs(monkeypatch):
    monkeypatch.setattr(TE, 'T', fake_stage0())
    monkeypatch.setattr(TE.H, 'b1_reproduced', lambda rows, b1: {'ok': True})
    gates = TE.gates_and_inputs(ARGS)[5]
    assert gates['G0a_pack_files_verified'] == 3 and gates['G0d_f4_per_case']['rebuilt_cases_identical'] == 1


def g0a_fail(*a):
    raise SystemExit('G0A_PIN_MISMATCH')


@pytest.mark.parametrize('over,b1_ok,args,code', [
    ({'read_pinned': g0a_fail}, True, ARGS, 'G0A_PIN_MISMATCH'),
    ({}, False, ARGS, 'G0B_B1_NOT_REPRODUCED'),
    ({'score_group': lambda *a: {'totals': {'k': 2}, 'per_case': {}}}, True, ARGS, 'G0C_B1_TOTALS_DIFFER'),
    ({'f4_case_differences': lambda pc, r: (1, ['C1'])}, True, ARGS, 'G0D_E3_CASES_DIFFER'),
    ({'f4_case_differences': lambda pc, r: (0, [])}, True, ARGS, 'G0D_E3_CASES_DIFFER'),
    ({}, True, types.SimpleNamespace(**{**vars(ARGS), 'allow_rebuilt_gt': False}), 'GT_REBUILT_NEEDS_DECISION'),
])
def test_stage0_gates_fail_on_each_counterexample(monkeypatch, over, b1_ok, args, code):
    monkeypatch.setattr(TE, 'T', fake_stage0(**over))
    monkeypatch.setattr(TE.H, 'b1_reproduced', lambda rows, b1: {'ok': b1_ok})
    with pytest.raises(SystemExit, match=code):
        TE.gates_and_inputs(args)


def test_stage0_g0a_counterexamples_go_through_the_real_sha_checks(tmp_path, monkeypatch):
    import hashlib
    sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    index = tmp_path / 'mac_index.json'
    index.write_bytes(b'{}')
    pack = tmp_path / 'pack'
    pack.mkdir()
    (pack / 'a.json').write_bytes(b'{"x": 1}')
    manifest = f'{sha(b"{\"x\": 1}")}  a.json\n'.encode()
    (pack / 'MANIFEST.sha256').write_bytes(manifest)
    real = dict(load_inputs=lambda pack, idx, gt: {'cases': {'C1': {}}, 'b1': {'C1': []}, 'gt_source_by_case': {'C1': 'original'}},
                read_pinned=TE.T.read_pinned, PinnedPack=TE.T.PinnedPack, MAC_INDEX_SHA=sha(b'{}'), PACK_MANIFEST_SHA=sha(manifest))
    args = types.SimpleNamespace(**{**vars(ARGS), 'mac_index': index, 'pack': pack})
    monkeypatch.setattr(TE.H, 'b1_reproduced', lambda rows, b1: {'ok': True})
    monkeypatch.setattr(TE, 'T', fake_stage0(**real))
    assert TE.gates_and_inputs(args)[5]['G0a_pack_files_verified'] == 1            # clean inputs pass the real checks
    monkeypatch.setattr(TE, 'T', fake_stage0(**{**real, 'MAC_INDEX_SHA': '0' * 64}))
    with pytest.raises(SystemExit, match='G0A_PIN_MISMATCH mac_index.json'):
        TE.gates_and_inputs(args)
    monkeypatch.setattr(TE, 'T', fake_stage0(**{**real, 'PACK_MANIFEST_SHA': '0' * 64}))
    with pytest.raises(SystemExit, match='G0A_PIN_MISMATCH MANIFEST.sha256'):
        TE.gates_and_inputs(args)
    (pack / 'a.json').write_bytes(b'{"x": 2}')                                       # a pack file no longer matches its manifest
    monkeypatch.setattr(TE, 'T', fake_stage0(**real))
    with pytest.raises(SystemExit, match='PACK_FILE_SHA_MISMATCH a.json'):
        TE.gates_and_inputs(args)


def test_g2_failure_stops_inference_and_the_scorer_refuses_before_reading_gt(tmp_path, monkeypatch):
    inp = {'cases': {'C1': {}}, 'b1': {'C1': []}, 'ticks': {'C1': []}, 'graph': {}}
    monkeypatch.setattr(TAU.N, 'Pack', lambda path: None)
    monkeypatch.setattr(TAU.N, 'load', lambda pack: inp)
    monkeypatch.setattr(TAU.N3, 'CacheSource', lambda path: types.SimpleNamespace(sha256={}))
    monkeypatch.setattr(TAU, 'run_n3', lambda inp, src, tau: {'C1': {'rows': [], 'beliefs': [tau], 'log': {'queries': []}}})
    monkeypatch.setattr(TAU, 'run_n1', lambda inp, tau: {'C1': {'rows': [], 'beliefs': []}})
    monkeypatch.setattr(TAU, 'gate_g1', lambda *a: {'passed': True})
    out = tmp_path / 'arms'
    assert TAU.main(['--pack', 'p', '--n5-run', 'r', '--n3-arms', 'a', '--out', str(out)]) == 1
    report = json.loads((out / 'tau_report.json').read_text())
    assert not report['passed'] and not report['gates']['G2']['passed'] and report['stopped'].startswith('G2_FAILED')
    assert 'G3' not in report['gates'] and report['arms'] == {} and sorted(p.name for p in out.iterdir()) == ['tau_report.json']

    def no_gt(a):
        raise AssertionError('the scorer read GT after a failed G2')
    monkeypatch.setattr(TE, 'gates_and_inputs', no_gt)
    with pytest.raises(SystemExit, match='TAU_ARMS_NOT_PASSED_OR_CODE_DIFFERS'):
        TE.main(['--pack', 'p', '--mac-index', 'i', '--arms-dir', str(out), '--out', str(tmp_path / 'eval')])
    assert not (tmp_path / 'eval').exists()
