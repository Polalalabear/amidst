"""#884 / #845: evidence-channel sweep -- gates with counter-examples (D481), on synthetic data only (no pack, no GT, no model, no network).

Every gate has a test that must FAIL when its condition is wrong (the "counter" half of each test).
"""
from __future__ import annotations

import ast
import json
import math
import random
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import evidence_channel_sim as E  # noqa: E402
import tracker_evidence_sweep as W  # noqa: E402
import tracker_n1 as N  # noqa: E402
import tracker_n1_eval as N1E  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_eval as N3E  # noqa: E402

from amidst.evaluation import e3_scoring as S  # noqa: E402

CAMS = ['CAM_A', 'CAM_B', 'CAM_C']
GRAPH = {'cameras': [{'camera_id': c} for c in CAMS],
         'transitions': [{'from_camera_id': 'CAM_A', 'to_camera_id': 'CAM_B'}, {'from_camera_id': 'CAM_B', 'to_camera_id': 'CAM_C'}]}
REF = {'tick': 0, 'camera_id': 'CAM_A', 'box': [10.0, 10.0, 20.0, 40.0]}
P = dict(N.PARAMS)
CASE = 'CASE'
REF_Q = E.Quality(m=1.9376, c=1.1172, rho=0.7352, w=0.1692)


# ------------------------------------------------------------------------------------------------ synthetic world
def frame(*people, tick=0):
    cands, dets, count = [], {c: [] for c in CAMS}, {}
    for cam, xy in people:
        count[cam] = count.get(cam, 0) + 1
        did = f'D{count[cam]}'
        cands.append({'camera_id': cam, 'detection_id': did, 'ground_xy': list(xy), 'score': 0.9, 'colors': ['red'],
                      'box': [10.0, 10.0, 20.0, 40.0]})
        dets[cam].append({'bbox': [10.0 + count[cam], 10.0, 20.0, 40.0 + 2 * count[cam]], 'color': 'red', 'score': 0.9})
    return {'tick': tick, 'cands': cands, 'dets': dets}


def crossing(k):
    a, b = (0.06 * k, 0.0), (3.0 - 0.06 * k, 0.0)
    if 22 <= k < 30:
        return frame(('CAM_A', (1.5, 0.0)), tick=k)
    return frame(('CAM_A', a), ('CAM_B', b), tick=k)


class FakeScorer:
    """judge_box: primary hit iff the detection box equals the GT body box (enough for label_of)."""
    def judge_box(self, box, body, size):
        same = list(box) == list(body)
        return {'primary': same, 'iou': 1.0 if same else 0.0, 'center_in': same}


FRAMES = [crossing(k) for k in range(120)]
TICKS = {CASE: {f['tick']: f for f in FRAMES}}


def gt_actors(swap=False):
    """T = the first person on CAM_A (always there), A = the person on CAM_B (when present). ``swap`` exchanges the two roles."""
    out = {}
    for f in FRAMES:
        a = {'T': {'present': True, 'gt_visible': ['CAM_A'], 'gt_boxes': {'CAM_A': f['dets']['CAM_A'][0]['bbox']}}}
        if f['dets']['CAM_B']:
            a['A'] = {'present': True, 'gt_visible': ['CAM_B'], 'gt_boxes': {'CAM_B': f['dets']['CAM_B'][0]['bbox']}}
        if swap:
            a = {('A' if k == 'T' else 'T'): v for k, v in a.items()}
        out[f['tick']] = a
    return {CASE: out}


def channel(cov=1.0, p50=0.0, ratio=2.1235, q=REF_Q, rep=1):
    return E.Channel(q, cov, p50, ratio, rep)


def run_n3(source, spec=None):
    tr = N3.N3Tracker(CASE, CAMS, GRAPH, (0, [0.0, 0.0]), REF, source, spec)
    last = FRAMES[-1]['tick']
    out = [tr.step3(f['tick'], f['cands'], f['dets'], last) for f in FRAMES]
    return tr, {'rows': [r for r, _ in out], 'beliefs': [b for _, b in out], 'log': tr.log}


def run_n1():
    tr = N.N1Tracker(CAMS, GRAPH, (0, [0.0, 0.0]), P)
    out = [tr.step(f['tick'], f['cands'], f['dets']) for f in FRAMES]
    return {'rows': [r for r, _ in out], 'beliefs': [b for _, b in out]}


def sim_run(ch, spec=None, swap=False):
    src = W.SimSource(FakeScorer(), gt_actors(swap), TICKS, ch)
    tr, res = run_n3(src, spec)
    return src, tr, {CASE: res}


def oracle_full(perfect_lr=None):
    src = N3E.OracleSource(FakeScorer(), gt_actors(), TICKS, None)
    return {CASE: run_n3(src, N3E.ORACLE['N3-oracle-full']['spec'])[1]}


# ------------------------------------------------------------------------------------------------ degeneracies
def test_perfect_cov1_lat0_equals_n3_oracle_full(monkeypatch):
    _, tr, res = sim_run(channel(q=E.Quality(perfect=True)))
    assert tr.log['queries'] and any(q['status'] == 'ANSWERED' for q in tr.log['queries'])
    assert W.rows_beliefs_equal(res, oracle_full()) == []
    # counter: coverage 0.99 (some questions unanswered) or LR 20 -> 10 must differ
    _, _, r_cov = sim_run(channel(cov=0.0, q=E.Quality(perfect=True)))
    assert W.rows_beliefs_equal(r_cov, oracle_full()) == [CASE]
    monkeypatch.setattr(E, 'PERFECT_LR', 10.0)
    _, _, r_lr = sim_run(channel(q=E.Quality(perfect=True)))
    assert W.rows_beliefs_equal(r_lr, oracle_full()) == [CASE]


def test_cov0_equals_n1_rows_and_beliefs():
    n1 = {CASE: run_n1()}
    _, tr, res = sim_run(channel(cov=0.0, p50=8.1))
    assert all(q['status'] == 'NOT_CACHED' for q in tr.log['queries']) and tr.log['queries']
    assert W.rows_beliefs_equal(res, n1) == []


def test_cov0_comparator_detects_an_acting_source():
    n1 = {CASE: run_n1()}
    _, tr, res = sim_run(channel(cov=1.0, q=E.Quality(perfect=True)))      # answers that act on the belief
    assert any(q['status'] == 'ANSWERED' for q in tr.log['queries'])
    assert W.rows_beliefs_equal(res, n1) == [CASE]


# ------------------------------------------------------------------------------------------------ quality and fitting
@pytest.fixture(scope='module')
def samples():
    return E.draw_sample(E.FIT_SEED, 40_000), E.draw_sample(E.TEST_SEED, 40_000)


def test_simulated_quality_matches_targets_on_independent_sample(samples):
    fit_s, test_s = samples
    t = dict(E.REF_TARGET)
    ref = E.fit_quality(fit_s, t, ('m', 'c', 'rho', 'w'))
    assert ref['status'] == 'CONVERGED'
    q = E.Quality(**ref['quality'])
    got = E.sample_metrics(test_s, q)
    assert E.within_tolerance(got, t, ('auc', 'ece', 'consistency', 'answer_rate'))
    for auc in (0.70, 0.90):                                                   # one representative point of the AUC axis
        f = E.fit_quality(fit_s, dict(t, auc=auc), ('m',), start=q)
        assert E.within_tolerance(E.sample_metrics(test_s, E.Quality(**f['quality'])), dict(t, auc=auc), ('auc',))
    f = E.fit_quality(fit_s, dict(t, ece=0.05), ('c',), start=q)
    assert E.within_tolerance(E.sample_metrics(test_s, E.Quality(**f['quality'])), dict(t, ece=0.05), ('ece',))
    # counter: m + 20 % or c + 50 % must fall outside the tolerance
    big_m = E.Quality(**{**q.__dict__, 'm': q.m * 1.2})
    big_c = E.Quality(**{**q.__dict__, 'c': q.c * 1.5})
    assert not E.within_tolerance(E.sample_metrics(test_s, big_m), t, ('auc', 'answer_rate', 'consistency'))
    assert not E.within_tolerance(E.sample_metrics(test_s, big_c), t, ('ece',))


def test_fit_converges_or_marks_infeasible_without_relaxing(samples):
    fit_s, _ = samples
    before = (dict(E.FIT_TOL), dict(E.TEST_TOL), dict(E.REF_TARGET), E.MAX_FIT_SWEEPS)
    ok = E.fit_quality(fit_s, E.REF_TARGET, ('m', 'c', 'rho', 'w'))
    assert ok['status'] == 'CONVERGED'
    for bad in ({'consistency': 0.0}, {'ece': 5.0}):
        t = dict(E.REF_TARGET, **bad)
        res = E.fit_quality(fit_s, t, ('m', 'c', 'rho', 'w'), max_sweeps=3)
        assert res['status'] == 'INFEASIBLE'
        assert t == dict(E.REF_TARGET, **bad)
    assert before == (E.FIT_TOL, E.TEST_TOL, E.REF_TARGET, E.MAX_FIT_SWEEPS)
    # counter: an impossibly tight tolerance gives INFEASIBLE (no silent relaxation to the default)
    tight = E.fit_quality(fit_s, E.REF_TARGET, ('m',), tol={**E.FIT_TOL, 'auc': 1e-12}, max_sweeps=2)
    assert tight['status'] == 'INFEASIBLE'


def test_infeasible_target_is_dropped_not_adjusted(samples):
    fit_s, test_s = samples
    t = dict(E.REF_TARGET, ece=0.2)
    res = E.check_on_test(test_s, E.fit_quality(fit_s, t, ('c',), start=REF_Q, max_sweeps=2), t, ('c',))
    assert res['status'] == 'INFEASIBLE'
    doc = {'fits': {'x': res}, 'infeasible': [{'auc': 0.93, 'ece': 0.2, 'consistency': 0.766}]}
    grid = W.build_grid()
    left = W.feasible_cells(grid, {**doc, 'fits': {}})
    assert all(c['params']['ece'] != 0.2 for c in left.values())
    assert any(c['params']['ece'] == 0.2 for c in grid['cells'].values())
    # counter: a converged fit is never dropped
    assert len(W.feasible_cells(grid, {'fits': {}, 'infeasible': []})) == len(grid['cells'])


def test_perfect_mode_returns_exact_oracle_lr_and_ignores_quality_knobs():
    for knobs in ({}, {'c': 3.0}, {'rho': 1.0}, {'kappa': 0.9, 'm': 0.1}):
        ch = channel(q=E.Quality(perfect=True, **knobs))
        for i in range(50):
            y = i % 2
            rec = ch.answer(CASE, i, 'CAM_A:D1', y, 'T' if y else 'A')
            assert rec['lr'] == (20.0 if y else 1 / 20.0)
    # counter: AUC 0.999 is not perfect mode: some LR is strictly inside (1/20, 20)
    q = E.Quality(m=2.0, c=1.0, rho=0.7, w=0.17)
    lrs = [channel(q=q).answer(CASE, i, 'CAM_A:D1', i % 2, 'T')['lr'] for i in range(400)]
    assert any(0.05 < x < 20.0 for x in lrs)


def test_consistency_one_gives_identical_orders():
    for rho, expect_equal in ((1.0, True), (0.5, False)):
        q = E.Quality(m=1.9, c=1.1, rho=rho, w=0.17)
        same = []
        for i in range(600):
            a = E.answer_math(i % 2, q, E.z01(1, 'g', CASE, i), E.z01(1, 'e0', CASE, i), E.z01(1, 'e1', CASE, i))
            same.append(a['cls'][0] == a['cls'][1])
        assert all(same) == expect_equal


# ------------------------------------------------------------------------------------------------ coverage, latency, kappa
def test_realised_coverage_within_tolerance_and_nested():
    keys = [(f'C{i % 7}', i, f'CAM_A:D{i % 3}') for i in range(20_000)]

    def answered(cov):
        ch = channel(cov=cov)
        return {k for k in keys if ch.answer(k[0], k[1], k[2], 1, 'T') is not None}
    a4, a6, a803 = answered(0.4), answered(0.6), answered(0.803)
    assert abs(len(a803) / len(keys) - 0.803) <= 0.01
    assert a4 <= a6 <= a803

    # counter: a hash that depends on the coverage breaks the nesting (common random numbers lost)
    def nested_with(u01_fn):
        orig = E.u01
        try:
            out = []
            for cov in (0.4, 0.6):
                E.u01 = lambda rep, stream, case='', tick='', members='', _c=cov: u01_fn(orig, _c, rep, stream, case, tick, members)
                ch = channel(cov=cov)
                out.append({k for k in keys[:4000] if ch.answer(k[0], k[1], k[2], 1, 'T') is not None})
            return out[0] <= out[1]
        finally:
            E.u01 = orig
    assert nested_with(lambda orig, c, rep, stream, case, tick, members: orig(rep, stream, case, tick, members))
    assert not nested_with(lambda orig, c, rep, stream, case, tick, members: orig(rep, f'{stream}{c}', case, tick, members))


def latency_summary(p50, ratio, n=20_000):
    ch = channel(p50=p50, ratio=ratio)
    L = [max(ch.latency_pair(f'C{i % 7}', i, f'CAM_A:D{i % 3}')) for i in range(n)]
    return E.quantile(L, 0.5), E.quantile(L, 0.95)


def latency_ok(p50, ratio, got, tol=0.03):
    return abs(got[0] / p50 - 1) <= tol and abs(got[1] / (p50 * ratio) - 1) <= tol


def test_latency_quantiles_and_monotone_scaling():
    got = latency_summary(8.1, 2.1235)
    assert latency_ok(8.1, 2.1235, got)
    ch4, ch81 = channel(p50=4.0), channel(p50=8.1)
    for i in range(300):
        k = (CASE, i, 'CAM_A:D1')
        assert max(ch4.latency_pair(*k)) <= max(ch81.latency_pair(*k)) + 1e-12
        a, b = ch81.latency_pair(*k)
        assert min(a, b) >= 0.5 * max(a, b) - 1e-12                               # the other order is L (0.5 + 0.5 u_f)
    # counter: ratio 3.0 does not satisfy the 2.1235 check
    assert not latency_ok(8.1, 2.1235, latency_summary(8.1, 3.0))
    assert channel(p50=0.0).latency_pair(CASE, 1, 'x') == (0.0, 0.0)


def group_corr(q, n_groups=60, n_per=80):
    """Correlation of order-0 scores of two questions of the same (case, label group) for y = 0 (mean 0)."""
    xs, pairs = {}, []
    for g in range(n_groups):
        xs[g] = []
        for t in range(n_per):
            h = E.z01(1, f'h:{CASE}:G{g}')                               # drawn per question, as the channel does
            x0, _ = E.order_scores(0, q, E.z01(1, 'g', CASE, t, f'G{g}'), E.z01(1, 'e0', CASE, t, f'G{g}'), 0.0, h)
            xs[g].append(x0)
    for g in xs:
        v = xs[g]
        pairs += [(v[i], v[i + 1]) for i in range(0, n_per - 1, 2)]
    arr = np.array(pairs)
    return float(np.corrcoef(arr[:, 0], arr[:, 1])[0, 1])


def test_kappa_keeps_marginals_and_correlates_errors_within_group(samples):
    fit_s, _ = samples
    q0, q5 = E.Quality(**{**REF_Q.__dict__, 'kappa': 0.0}), E.Quality(**{**REF_Q.__dict__, 'kappa': 0.5})
    # marginals: the vectorised generator draws h from the same standard normal; AUC / ECE / consistency do not depend on kappa when h ~ N(0, 1)
    rng = np.random.default_rng(0)
    h = rng.standard_normal(len(fit_s['y']))
    m0, m5 = E.sample_metrics(fit_s, q0), E._vec_orders(fit_s, q5, h)
    mk = E.pair_metrics(fit_s['y'], m5[0], m5[1])
    assert abs(m0['auc'] - mk['auc']) < 0.01 and abs(m0['ece'] - mk['ece']) < 0.01 and abs(m0['consistency'] - mk['consistency']) < 0.02
    c0, c5 = group_corr(q0), group_corr(q5)
    assert abs(c0) < 0.08 and c5 > 0.15
    # counter: an h that changes per call (hash with the tick) kills the correlation
    orig = E.z01
    try:
        E.z01 = lambda rep, stream, case='', tick='', members='': orig(rep, stream + str(random.random()) if stream.startswith('h:') else stream,
                                                                   case, tick, members)
        assert group_corr(q5) < 0.1
    finally:
        E.z01 = orig


# ------------------------------------------------------------------------------------------------ determinism and isolation
def test_answer_is_a_function_of_key_not_call_order():
    ch = channel(cov=0.8, p50=8.1)
    keys = [(f'C{i % 5}', i, f'CAM_A:D{i % 3}', i % 2, 'T') for i in range(300)]
    first = {k: ch.answer(*k) for k in keys}
    shuffled = keys[:]
    random.Random(1).shuffle(shuffled)
    second = {k: ch.answer(*k) for k in shuffled + keys[:50]}
    assert first == second


def test_deterministic_replay_and_rep_independence():
    a = sim_run(channel(cov=0.8, p50=2.0, rep=1))[2]
    b = sim_run(channel(cov=0.8, p50=2.0, rep=1))[2]
    c = sim_run(channel(cov=0.8, p50=2.0, rep=2))[2]
    assert W.rows_beliefs_equal(a, b) == []
    assert W.rows_beliefs_equal(a, c) == [CASE]
    ch1, ch2 = channel(rep=1), channel(rep=2)
    assert [ch1.answer(CASE, i, 'x', 1, 'T')['lr'] for i in range(50)] != [ch2.answer(CASE, i, 'x', 1, 'T')['lr'] for i in range(50)]


BANNED_IMPORTS = ('tracker_n1', 'tracker_n3', 'tracker_stage0', 'tracker_n6_eval', 'tracker_n1_eval', 'e3_', 'e8_', 'api_budget', 'openai',
                  'urllib', 'requests', 'http')
BANNED_STRINGS = ('gt-boxes', 'a-log', 'ground_truth', 'label_of')


def banned_in(text: str) -> list[str]:
    """Imports and strings the GT-free simulation module must not contain (§6.1)."""
    found = [f'string:{s}' for s in BANNED_STRINGS if s in text]
    for node in ast.walk(ast.parse(text)):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ''] + [a.name for a in node.names] if isinstance(node, ast.ImportFrom) else []
        for n in names:
            if any(n == b or n.startswith(b) or n.split('.')[0] == b for b in BANNED_IMPORTS):
                found.append(f'import:{n}')
    return found


def test_sim_module_imports_nothing_banned():
    text = (ROOT / 'scripts/evaluation/evidence_channel_sim.py').read_text()
    assert banned_in(text) == []


def test_import_checker_flags_banned_sources():
    bad = ('import tracker_n3\nfrom tracker_n6_eval import label_of\nimport openai\nimport urllib.request\n'
           'x = "gt-boxes"\ny = "ground_truth"\nfrom e3_scoring import classify\n')
    got = banned_in(bad)
    for want in ('import:tracker_n3', 'import:tracker_n6_eval', 'import:openai', 'import:urllib.request', 'string:gt-boxes',
                 'string:ground_truth', 'string:label_of', 'import:e3_scoring'):
        assert want in got


def test_label_enters_only_through_y_and_not_in_returned_fields():
    a = sim_run(channel(q=E.Quality(perfect=True)))[0]
    b = sim_run(channel(q=E.Quality(perfect=True)), swap=True)[0]
    la = {(x['y']) for x in a.log}
    assert la == {0, 1}
    assert [x['y'] for x in a.log] != [x['y'] for x in b.log]              # T <-> A swapped: the LR distribution flips
    assert [x['math']['lr'] for x in a.log] != [x['math']['lr'] for x in b.log]
    ch = channel(cov=1.0, p50=3.0)
    rec = ch.answer(CASE, 5, 'CAM_A:D1', 1, 'T')
    assert set(rec) == {'valid', 'lr', 'lr_raw', 'class', 'latencies_s', 'orders'} and rec['class'] == 'SIM'
    assert set(rec['orders'][0]) == {'valid', 'api_s'}
    assert 'T' not in json.dumps(rec).replace('"SIM"', '')                  # no label letter in the record

    # counter: a record that carries a label string is caught by the same whitelist check
    def whitelisted(r):
        return set(r) == {'valid', 'lr', 'lr_raw', 'class', 'latencies_s', 'orders'} and r['class'] == 'SIM'
    assert not whitelisted({**rec, 'class': 'ORACLE_T'})
    assert not whitelisted({**rec, 'label': 'T'})


def test_frozen_files_hash(tmp_path):
    assert W.frozen_hash_gate(ROOT, W.FROZEN) == {}
    f = tmp_path / 'x.py'
    f.write_bytes(b'print(1)\n')
    import hashlib
    table = {'x.py': hashlib.sha256(f.read_bytes()).hexdigest()}
    assert W.frozen_hash_gate(tmp_path, table) == {}
    f.write_bytes(b'print(1) \n')                                           # one extra byte
    assert list(W.frozen_hash_gate(tmp_path, table)) == ['x.py']
    assert list(W.frozen_hash_gate(tmp_path, {'missing.py': 'a' * 64})) == ['missing.py']


# ------------------------------------------------------------------------------------------------ queue (D487)
def _tracker(mode):
    return N3.N3Tracker(CASE, CAMS, GRAPH, (0, [0.0, 0.0]), REF, N3.NullSource(), {'latency': mode})


def arrival_violations(queue_fn, measured_fn, n=5000, seed=7):
    rnd = random.Random(seed)
    bad = []
    for _ in range(n):
        tick, l0, l1, free = rnd.randrange(0, 600), rnd.uniform(0, 30), rnd.uniform(0, 30), rnd.choice([0.0, rnd.uniform(0, 400)])
        ans = {'latencies_s': [l0, l1], 'orders': [{'valid': True, 'api_s': l0}, {'valid': True, 'api_s': l1}]}
        if queue_fn(tick, ans, free) < measured_fn(tick, ans):
            bad.append((tick, l0, l1, free))
    return bad


def _frozen_arrival(mode):
    def fn(tick, ans, free=0.0):
        tr = _tracker(mode)
        tr.queue_free_s = free
        return tr._arrival(tick, ans)
    return fn


def test_queue_arrival_never_earlier_than_measured():
    q, m = _frozen_arrival('queue'), _frozen_arrival('measured')
    assert arrival_violations(lambda t, a, f: q(t, a, f), lambda t, a: m(t, a)) == []
    one = {'latencies_s': [0.0], 'orders': [{'valid': True, 'api_s': 0.0}]}
    assert q(40, one, 0.0) == m(40, one) == 40                              # empty queue, L = 0, one call: equal
    two = {'latencies_s': [0.0, 0.0], 'orders': [{'valid': True, 'api_s': 0.0}] * 2}
    assert q(40, two, 0.0) == 45 and m(40, two) == 40                        # the second call waits its FIFO slot (1 s = 5 ticks)

    # counter: "ignore the waiting, only add latency" and "infinite rate, latency minus 1 s" pretend queues are caught
    def fake_no_wait(tick, ans, free):
        return tick + math.ceil(round(max(ans['latencies_s']) / 0.2, 9))
    def fake_fast(tick, ans, free):
        return tick + max(0, math.ceil(round((max(ans['latencies_s']) - 1.0) / 0.2, 9)))
    assert arrival_violations(fake_fast, lambda t, a: m(t, a)) != []
    assert arrival_violations(fake_no_wait, lambda t, a: m(t, a) + 0) == []  # equal is allowed ...
    assert arrival_violations(lambda t, a, f: fake_no_wait(t, a, f) - 1, lambda t, a: m(t, a)) != []   # ... earlier is not


def test_queue_points_use_two_fifo_slots_per_answered_pair():
    ans = channel(cov=1.0, p50=3.0).answer(CASE, 5, 'CAM_A:D1', 1, 'T')
    assert len(ans['orders']) == 2
    tr = _tracker('queue')
    tr._queue(10, ans['orders'])
    assert tr.queue_free_s == pytest.approx(10 * 0.2 + 2 * 1.0)             # two slots of 1 s
    one = _tracker('queue')
    one._queue(10, ans['orders'][:1])
    assert one.queue_free_s == pytest.approx(10 * 0.2 + 1.0)
    assert one.queue_free_s != tr.queue_free_s                               # counter: a single-order pair would take one slot, not two
    # a question without an answer (coverage miss) sends no call and takes no slot
    src, tr2, _ = sim_run(channel(cov=0.0, p50=3.0), {'latency': 'queue'})
    assert tr2.queue_free_s == 0.0


# ------------------------------------------------------------------------------------------------ criteria
B1 = {'correct': 750, 'visible': 1000, 'wrong': 100, 'same_color': 50, 'ab_all_wrong': 60, 'false_lock': 40, 'lost': 100}


def totals(**over):
    base = {'correct': 750, 'visible': 1000, 'wrong': 80, 'same_color': 49, 'ab_all_wrong': 60, 'false_lock': 40, 'lost': 100}
    return {**base, **over}


def test_c1_c5_boundaries_via_the_frozen_functions():
    v = lambda **o: N1E.verdict(totals(**o), B1)                             # noqa: E731
    assert v()['verdict'] == 'EFFECTIVE'
    assert v(wrong=81)['C1_wrong_person_le_0.8_b1'] is False and v(wrong=80)['C1_wrong_person_le_0.8_b1'] is True
    assert v(same_color=50)['C2_same_colour_lt_b1'] is False and v(same_color=49)['C2_same_colour_lt_b1'] is True
    assert v(correct=729)['C3_follow_rate_ge_b1_minus_2pt'] is False and v(correct=730)['C3_follow_rate_ge_b1_minus_2pt'] is True
    assert v(false_lock=41)['C4_false_lock_le_b1'] is False and v(false_lock=40)['C4_false_lock_le_b1'] is True
    assert v(wrong=80, false_lock=61)['C5_wrong_plus_false_lock_le_b1'] is False
    assert v(wrong=80, false_lock=60)['C5_wrong_plus_false_lock_le_b1'] is True
    # D459: fewer wrong persons cannot buy extra false locks (C4 alone fails)
    assert v(wrong=10, false_lock=41)['verdict'] != 'EFFECTIVE'


def test_feasible_requires_all_repeats_and_mean():
    good, weak = totals(), totals(correct=725)                               # weak fails C3 on its own; the mean (737.5) passes
    ver = W.cell_verdict([good, weak], B1)
    assert ver['mean']['verdict'] == 'EFFECTIVE' and not ver['all_repeats_effective']
    ci = {'wrong_plus_false_lock_minus_b1_s': [-30.0, -5.0]}
    assert W.classify(ver, ci)['feasible'] is False
    ver2 = W.cell_verdict([good, totals()], B1)
    assert W.classify(ver2, ci)['feasible'] is True
    # counter: the mean failing makes every repeat-set infeasible even when one repeat is fine
    ver3 = W.cell_verdict([good, totals(correct=700)], B1)
    assert ver3['mean']['verdict'] != 'EFFECTIVE' and W.classify(ver3, ci)['feasible'] is False


def test_safe_requires_upper_bound_le_zero():
    ver = W.cell_verdict([totals(), totals()], B1)
    assert W.classify(ver, {'wrong_plus_false_lock_minus_b1_s': [-30.0, 0.0]}) == {'feasible': True, 'safe_feasible': True}
    assert W.classify(ver, {'wrong_plus_false_lock_minus_b1_s': [-30.0, 0.2]}) == {'feasible': True, 'safe_feasible': False}
    assert W.classify(ver, {'wrong_plus_false_lock_minus_b1_s': None})['safe_feasible'] is False


def test_axis_brackets_report_adjacent_values_without_interpolation():
    pts = [{'value': v, 'feasible': f} for v, f in ((0.2, False), (0.4, False), (0.6, True), (0.8, True))]
    assert W.axis_brackets(pts) == [{'between': [0.4, 0.6], 'passing': 0.6, 'failing': 0.4}]
    assert W.axis_brackets([{'value': 1, 'feasible': False}, {'value': 2, 'feasible': False}]) == []


# ------------------------------------------------------------------------------------------------ grid and aggregation
def prereg_block():
    text = (ROOT / W.PREREG).read_text()
    return json.loads(re.search(r'```json\n(\{\n  "master_seed".*?\n\})\n```', text, re.S).group(1))


def test_grid_and_constants_equal_the_preregistration_block():
    import hashlib
    assert hashlib.sha256((ROOT / W.PREREG).read_bytes()).hexdigest() == W.PREREG_SHA
    assert W.SWEEP_PARAMS == prereg_block()
    sp = W.SWEEP_PARAMS
    ent = W.grid_entries()
    assert len(ent['one_d']) == 66 and len(ent['queue']) == 2 and sum(len(v) for v in ent['maps'].values()) == 75
    g = W.build_grid()
    c = g['counts']
    # the preregistration lists 59 one-dimensional cells (25 + 34); two cells coincide across the two sides (R0 latency 0 = S coverage 0.803,
    # R0 coverage 1.0 = S latency 8.1), so the unique count is 57 (documented in the result document)
    assert (c['unique_one_d_by_parameters'], c['queue'], c['map_only']) == (57, sp['queue_cells'], sp['map_new_cells'])
    assert c['unique_total'] == 100 and c['replays'] == 57 * 5 - 4 + 2 * 5 + 41 * 3
    # counter: changing one value or deleting one cell changes the grid
    sp2 = json.loads(json.dumps(sp))
    sp2['sweeps_from_R0']['coverage'][3] = 0.55
    assert W.build_grid(sp2)['counts'] != c or W.build_grid(sp2)['cells'].keys() != g['cells'].keys()
    sp3 = json.loads(json.dumps(sp))
    sp3['sweeps_from_S']['kappa'].pop()
    assert W.build_grid(sp3)['counts']['unique_total'] == c['unique_total'] - 1
    sp4 = json.loads(json.dumps(sp))
    sp4['ref']['coverage'] = 0.8
    assert sp4 != prereg_block()


def test_repeat_mean_and_family_bootstrap_are_deterministic():
    fam = {f'c{i}': f'F{i % 16}' for i in range(32)}
    rnd = random.Random(3)
    arm = {c: {'correct': rnd.randrange(50, 90), 'visible': 100, 'wrong': rnd.randrange(0, 10), 'false_lock': rnd.randrange(0, 10),
               'same_color': 0, 'ab_all_wrong': 0, 'lost': 0} for c in fam}
    b1 = {c: {**v, 'correct': v['correct'] - rnd.randrange(0, 9), 'wrong': v['wrong'] + rnd.randrange(0, 4)} for c, v in arm.items()}
    a = W.intervals(S, fam, arm, b1)
    b = W.intervals(S, fam, arm, b1)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    sp = json.loads(json.dumps(W.SWEEP_PARAMS))
    sp['bootstrap']['seed'] = 661
    assert W.intervals(S, fam, arm, b1, sp) != a                              # counter: another seed gives other intervals
    m = W.mean_cases([arm, arm])
    assert m == {c: {k: float(v) for k, v in arm[c].items()} for c in arm}


# ------------------------------------------------------------------------------------------------ 0 USD, no network
def test_no_network_or_apiguard_import_and_ledger_unchanged(tmp_path):
    for rel in W.CODE_FILES:
        found = banned_in((ROOT / rel).read_text())
        assert not [x for x in found if any(b in x for b in ('openai', 'api_budget', 'urllib', 'requests', 'http'))]
    assert W.ledger_gate(5, 5) == [] and W.ledger_gate(5, 6) != [] and W.ledger_gate(None, 5) != []
    led = tmp_path / 'usage.jsonl'
    led.write_text('{"a":1}\n{"a":2}\n')
    assert W.ledger_rows(led) == 2 and W.ledger_rows(tmp_path / 'none.jsonl') is None
    # counter: the checker reports an openai import
    assert banned_in('import openai\n') == ['import:openai']


# ------------------------------------------------------------------------------------------------ #906 review: receipts, G4/G5/G7, rounding, whitelist
def test_safe_decision_uses_unrounded_bootstrap_bound():
    """+0.04 s must be unsafe: the old per-resample rounding to one decimal turned it into 0.0 s (safe)."""
    fam = {f'c{i}': f'F{i}' for i in range(16)}
    d = 0.0125                                                              # ticks per segment; 16 segments -> 0.2 ticks = 0.04 s
    arm = {c: {'correct': 50, 'visible': 100, 'wrong': 5 + d, 'false_lock': 5, 'same_color': 0, 'ab_all_wrong': 0, 'lost': 0} for c in fam}
    b1 = {c: {**v, 'wrong': 5} for c, v in arm.items()}
    ci = W.intervals(S, fam, arm, b1)
    lo, hi = ci['wrong_plus_false_lock_minus_b1_s']
    assert 0 < hi < 0.05 and hi == pytest.approx(0.04)
    ver = W.cell_verdict([totals(), totals()], B1)
    assert W.classify(ver, ci)['safe_feasible'] is False
    # counter: the same interval after the old rounding would have passed
    assert round(hi, 1) <= 0
    # and a genuinely negative bound is safe
    assert W.classify(ver, {'wrong_plus_false_lock_minus_b1_s': [-1.0, -0.04]})['safe_feasible'] is True


def test_sim_record_whitelist_is_applied_on_the_path_the_tracker_reads():
    ch = channel(cov=1.0, p50=3.0)
    src = W.SimSource(FakeScorer(), gt_actors(), TICKS, ch)
    members = ('CAM_A:D1',)
    assert src.lookup(CASE, 5, members)['class'] == 'SIM'
    orig = ch.answer_with_math
    for bad in ({'class': 'ORACLE_T'}, {'label': 'T'}):
        def poisoned(*a, _bad=bad, **k):
            rec, m = orig(*a, **k)
            return {**rec, **_bad}, m
        src2 = W.SimSource(FakeScorer(), gt_actors(), TICKS, ch)
        src2.channel = type('Poison', (), {'answer_with_math': staticmethod(poisoned)})()
        with pytest.raises(SystemExit):
            src2.lookup(CASE, 5, members)
    with pytest.raises(SystemExit):
        W.assert_record_clean({'valid': True, 'lr': 1.0, 'lr_raw': 1.0, 'class': 'SIM', 'latencies_s': [1.0], 'orders': [], 'extra': 1})


def _full_rec(belief=0.5, g4=True, log='a'):
    return {'cell': 'x', 'rep': 1, 'tau': None, 'rows_sha256': 'h', 'per_case': {}, 'seconds': {'replay': 1.0},
            'A2_A7_format_failures': {} if g4 else {'c': ['bad']}, 'A10_causal_failures': [],
            '_full': {'res': {'c': {'rows': [1], 'beliefs': [belief], 'log': {'queries': [log]}}}, 'sim_log': [1]}}


def test_g5_compares_the_complete_output_and_applies_g4_to_both():
    assert W.g5_check(_full_rec(), _full_rec()) == {'identical_full_output': True, 'g4_both_runs_clean': True}
    assert W.g5_check(_full_rec(), _full_rec(belief=0.6))['identical_full_output'] is False      # a belief the old check never saw
    assert W.g5_check(_full_rec(), _full_rec(log='b'))['identical_full_output'] is False         # a per-question log
    assert W.g5_check(_full_rec(), _full_rec(g4=False))['g4_both_runs_clean'] is False           # G4 on the second run
    r = _full_rec()
    r['seconds'] = {'replay': 99.0}
    assert W.g5_check(_full_rec(), r)['identical_full_output'] is True                           # wall clock is not output


def test_g0_g4_g8_g7_entry_counterexamples(tmp_path):
    ok = dict(n_repro=28, n_cases=28, totals_equal=True, f4_compared=16, n_rebuilt=16, b1_ticks_ok=True, n1_ticks_ok=True)
    assert W.g0_check(**ok) == []
    assert W.g0_check(**{**ok, 'n_repro': 27}) == ['G0B_B1_NOT_REPRODUCED']
    assert W.g0_check(**{**ok, 'totals_equal': False}) == ['G0C_B1_TOTALS_DIFFER']
    assert W.g0_check(**{**ok, 'f4_compared': None}) == ['G0D_E3_CASES_DIFFER']
    assert W.g0_check(**{**ok, 'b1_ticks_ok': False, 'n1_ticks_ok': False}) == ['B1_TICKS_NE_PUBLISHED', 'N1_TICKS_NE_PUBLISHED']
    recs = [_full_rec(), _full_rec(g4=False)]
    assert W.g4_summary(recs)['failures'] == 1 and W.g4_summary(recs[:1])['failures'] == 0
    assert W.g8_projection(409, 100.0, 4)['ladder_needed'] is False
    assert W.g8_projection(4000, 100.0, 4)['ladder_needed'] is True
    assert W.disk_ok(tmp_path) is True and W.disk_ok(tmp_path, 10 ** 9) is False


def test_queue_ignore_the_wait_pseudo_implementation_fails_the_two_call_check():
    two = {'latencies_s': [0.0, 0.0], 'orders': [{'valid': True, 'api_s': 0.0}] * 2}

    def passes(fn):
        return fn(40, two, 0.0) == 45
    assert passes(_frozen_arrival('queue'))
    assert not passes(lambda t, a, f: t + math.ceil(round(max(a['latencies_s']) / 0.2, 9)))        # "ignore the waiting"
    assert not passes(lambda t, a, f: _frozen_arrival('measured')(t, a))


def _plan_fixture(tmp_path, bind):
    grid = W.build_grid()
    cells = W.feasible_cells(grid, {'fits': {}, 'infeasible': []})
    cell = cells[W.sim_config(grid, 'S')['id']]
    item = {'cell': cell['id'], 'rep': 2, 'tau': None, 'path': str(tmp_path / 'r.json')}
    rec = {'schema': W.SCHEMA, 'cell': cell['id'], 'rep': 2, 'tau': None, 'params': cell['params'], 'binding': bind,
           'A2_A7_format_failures': {}, 'A10_causal_failures': []}
    return cells, cell, item, rec


def test_receipt_validation_rejects_every_kind_of_mismatch(tmp_path):
    bind = {'code_sha256': {'a': '1'}, 'fit_json_sha256': 'f', 'gt_list_sha256': 'g', 'scorer_sha256': 's'}
    cells, cell, item, rec = _plan_fixture(tmp_path, bind)
    assert W.validate_receipt(rec, item, cell, bind) == []
    assert 'IDENTITY' in W.validate_receipt({**rec, 'rep': 1}, item, cell, bind)                      # rep 1 saved as rep 2
    assert 'IDENTITY' in W.validate_receipt({**rec, 'tau': 0.2}, item, cell, bind)
    assert 'PARAMS' in W.validate_receipt({**rec, 'params': {**cell['params'], 'coverage': 0.5}}, item, cell, bind)
    for k in ('code_sha256', 'fit_json_sha256', 'gt_list_sha256', 'scorer_sha256'):
        other = {**bind, k: 'x' if k != 'code_sha256' else {'a': '2'}}
        assert 'BINDING' in W.validate_receipt(rec, item, cell, other)
    assert 'G4' in W.validate_receipt({**rec, 'A10_causal_failures': ['x']}, item, cell, bind)


def test_missing_or_failed_receipts_stop_the_plan_and_g4_fail_files_are_never_skipped(tmp_path):
    bind = {'code_sha256': {}, 'fit_json_sha256': 'f', 'gt_list_sha256': 'g', 'scorer_sha256': 's'}
    cells, cell, item, rec = _plan_fixture(tmp_path, bind)
    assert W.verify_plan([item], cells, bind)['missing'] == [item['path']]
    Path(item['path']).write_text(json.dumps({**rec, 'A10_causal_failures': ['x']}))
    v = W.verify_plan([item], cells, bind)
    assert v['invalid'] and v['g4']['failures'] == 1 and v['valid'] == 0
    Path(item['path']).write_text(json.dumps(rec))
    assert W.verify_plan([item], cells, bind)['valid'] == 1
    assert W.earlier_g4_failures(tmp_path) == []
    (tmp_path / 'r.g4fail.json').write_text('{}')
    assert W.earlier_g4_failures(tmp_path) == [str(tmp_path / 'r.g4fail.json')]
    with pytest.raises(SystemExit):
        W.read_reps(tmp_path, {'id': 'nope', 'reps': 3})


def test_worker_never_leaves_a_receipt_for_a_g4_failure(tmp_path, monkeypatch):
    bad = {**_full_rec(g4=False), 'binding': {}}
    monkeypatch.setattr(W, 'replay_record', lambda *a, **k: bad)
    W._WORLD['W'], W._WORLD['binding'] = None, {}
    item = {'cell': 'x', 'rep': 1, 'tau': None, 'path': str(tmp_path / 'c' / 'rep1.json')}
    out = W._worker((item, {'id': 'x', 'params': {}}))
    assert out['g4_failed'] and not Path(item['path']).exists() and (tmp_path / 'c' / 'rep1.g4fail.json').exists()
    monkeypatch.setattr(W, 'replay_record', lambda *a, **k: {**_full_rec(), 'binding': {}})
    assert not W._worker((item, {'id': 'x', 'params': {}}))['g4_failed'] and Path(item['path']).exists()


def test_plan_has_main_sweep_and_the_tau_k_set():
    grid = W.build_grid()
    cells = W.feasible_cells(grid, {'fits': {}, 'infeasible': [{'auc': 0.93, 'ece': 0.2, 'consistency': 0.766}]})
    plan = W.build_plan(cells, grid, Path('/x'))
    main = [x for x in plan if x['tau'] is None]
    k = [x for x in plan if x['tau'] == W.TAU_K]
    assert len(main) == 409 and len(k) == 45 * 3 and len({x['path'] for x in plan}) == len(plan)
    assert W.plan_sha(plan) == W.plan_sha(list(plan))
    assert W.plan_sha(plan) != W.plan_sha(plan[:-1])                                                  # counter: a missing item changes the plan hash
    assert {sim for sim in (W.sim_config(grid, k_)['id'] for k_ in ('R0', 'S', 'perfect_S'))} <= W.k_set_ids(grid)
