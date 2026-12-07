"""Unit tests for scripts/evaluation/tracker_offline_smoothing.py (#926)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_reid as L  # noqa: E402
import tracker_offline_smoothing as SM  # noqa: E402


def _obs(xy, color='red', cam='C1', did='D1'):
    return {
        'xy': list(xy),
        'color': color,
        'members': [{'camera_id': cam, 'detection_id': did, 'score': 0.9, 'ground_xy': list(xy)}],
    }


def _make_synthetic_case(n_ticks: int = 16, perturb_after: int | None = None):
    """Build a synthetic 2-person case with a target at (0, 0) moving +x and a distractor at (2, 0)."""
    graph = {'cameras': [{'camera_id': 'C1'}], 'transitions': []}
    cameras = ['C1']
    tick_rows = []
    b1_rows = []
    for t in range(n_ticks):
        x0 = 0.1 * t
        x1 = 2.0 + 0.05 * t
        if perturb_after is not None and t > perturb_after:
            # Move observations drastically and add a third person after the causal horizon
            x0 = 50.0 + 0.5 * t
            x1 = -30.0
        cands = [
            {'camera_id': 'C1', 'detection_id': 'D1', 'colors': ['red'], 'ground_xy': [x0, 0.0], 'score': 0.9},
            {'camera_id': 'C1', 'detection_id': 'D2', 'colors': ['red'], 'ground_xy': [x1, 0.0], 'score': 0.85},
        ]
        dets = {
            'C1': [
                {'bbox': [100, 100, 160, 220]},
                {'bbox': [300, 100, 360, 220]},
            ],
        }
        if perturb_after is not None and t > perturb_after:
            cands.append({'camera_id': 'C1', 'detection_id': 'D3', 'colors': ['red'], 'ground_xy': [0.1 * t, 0.0], 'score': 0.95})
            dets['C1'].append({'bbox': [500, 100, 560, 220]})
        tick_rows.append({'tick': t, 'cands': cands, 'dets': dets})

        events = [{'tick': 0, 'type': 'ACQUIRE', 'cam': 'C1', 'detail': {'by': 'TEST'}}] if t == 0 else []
        b1_rows.append({
            'tick': t,
            'tracking': {
                'state': 'TRACKING', 'active_cam': 'C1', 'est_xy': [0.0, 0.0],
                'lost_ticks': 0, 'box': [100.0, 100.0, 160.0, 220.0],
            },
            'ranking': ['C1'],
            'events': events,
        })
    return tick_rows, cameras, graph, b1_rows


class _DictSource:
    """Deterministic in-memory cloud answer source for unit tests."""
    name = 'dict'

    def __init__(self, entries: dict):
        self.entries = entries

    def lookup(self, case_id: str, tick: int, members: tuple):
        return self.entries.get((tick, members))


def test_transition_matrix_row_normalized():
    obs_u = [_obs([0.0, 0.0], 'red', 'C1', 'D1'), _obs([3.0, 0.0], 'blue', 'C1', 'D2')]
    obs_next = [_obs([0.1, 0.0], 'red', 'C1', 'D1'), _obs([3.1, 0.0], 'blue', 'C1', 'D2')]
    A = SM.transition_matrix(obs_u, obs_next, 'red')
    assert A.shape == (3, 3)
    assert np.all(A >= 0.0)
    assert np.allclose(A.sum(axis=1), 1.0, atol=1e-12)
    # Nearby same-color observation should dominate
    assert A[0, 0] > A[0, 1]
    assert A[1, 1] > A[1, 0]

    # Empty next-tick observations -> 100% transition to MISS
    A_empty = SM.transition_matrix(obs_u, [], 'red')
    assert A_empty.shape == (3, 1)
    assert np.allclose(A_empty, 1.0)


def test_backward_smooth_normalization_and_neutral_identity():
    obs_list = [
        [_obs([0.1 * k, 0.0], 'red', 'C1', 'D1'), _obs([4.0 + 0.1 * k, 0.0], 'red', 'C1', 'D2')]
        for k in range(5)
    ]
    alphas = [np.array([0.4, 0.4, 0.2], dtype=np.float64) for _ in range(5)]
    lrs_neutral = [{} for _ in range(5)]
    colors = ['red'] * 5

    gammas = SM.backward_smooth_window(alphas, lrs_neutral, obs_list, colors, return_all=True)
    assert len(gammas) == 5
    for a, g in zip(alphas, gammas):
        assert np.all(g >= 0.0)
        assert abs(float(g.sum()) - 1.0) < 1e-12
        assert np.allclose(g, a, atol=1e-12)


def test_backward_pass_propagates_future_evidence_to_earlier_ticks():
    obs_list = [
        [_obs([0.1 * k, 0.0], 'red', 'C1', 'D1'), _obs([4.0 + 0.1 * k, 0.0], 'red', 'C1', 'D2')]
        for k in range(6)
    ]
    # Forward filter is ambiguous (0.4 vs 0.4 vs 0.2 MISS) at tick 0
    alphas = [np.array([0.4, 0.4, 0.2], dtype=np.float64) for _ in range(6)]
    colors = ['red'] * 6

    # Case 1: Strong positive future cloud evidence on obs 0 at tick 5 (LR=20.0) and negative on obs 1 (LR=0.05)
    lrs_pos = [{} for _ in range(6)]
    lrs_pos[5] = {0: 20.0, 1: 0.05}
    gamma0_pos = SM.backward_smooth_window(alphas, lrs_pos, obs_list, colors, return_all=False)
    assert abs(float(gamma0_pos.sum()) - 1.0) < 1e-12
    assert gamma0_pos[0] > alphas[0][0] + 0.25   # strongly boosted above 0.4
    assert gamma0_pos[1] < alphas[0][1] - 0.25   # strongly suppressed below 0.4

    # Case 2: Strong negative future cloud evidence on obs 0 at tick 5 (LR=0.05)
    lrs_neg = [{} for _ in range(6)]
    lrs_neg[5] = {0: 0.05}
    gamma0_neg = SM.backward_smooth_window(alphas, lrs_neg, obs_list, colors, return_all=False)
    assert abs(float(gamma0_neg.sum()) - 1.0) < 1e-12
    assert gamma0_neg[0] < alphas[0][0] - 0.20   # wrong-person hypothesis rejected backward


def test_fixed_lag_causality_no_future_leakage():
    """Perturbing observations and cloud LRs strictly after tick (t + L) must NOT affect tick t."""
    lag = 3
    t_check = 4
    horizon = t_check + lag  # tick 7

    tick_rows_a, cams, graph, b1_rows = _make_synthetic_case(n_ticks=16, perturb_after=None)
    tick_rows_b, _, _, _ = _make_synthetic_case(n_ticks=16, perturb_after=horizon)

    # Cloud answers: one arriving before horizon (t_e=5, lat=0.2s -> t_a=6 <= 7),
    # and one arriving AFTER horizon in run B only (t_e=10, lat=0.2s -> t_a=11 > 7, plus t_e=5 lat=2.0s -> t_a=15 > 7)
    base_entries = {
        (5, ('C1:D1',)): {'valid': True, 'lr': 10.0, 'lr_raw': 10.0, 'latencies_s': [0.2], 'class': 'SAME_HIGH'},
    }
    perturbed_entries = copy.deepcopy(base_entries)
    perturbed_entries[(10, ('C1:D1',))] = {'valid': True, 'lr': 0.05, 'lr_raw': 0.05, 'latencies_s': [0.2], 'class': 'DIFF_HIGH'}
    perturbed_entries[(10, ('C1:D2',))] = {'valid': True, 'lr': 20.0, 'lr_raw': 20.0, 'latencies_s': [0.2], 'class': 'SAME_HIGH'}

    reid = L.FixedReid(2.0)
    res_a = SM.run_case_smoothing('SYN', tick_rows_a, cams, graph, b1_rows, _DictSource(base_entries), reid, lags=(lag,), taus=(0.5,))
    res_b = SM.run_case_smoothing('SYN', tick_rows_b, cams, graph, b1_rows, _DictSource(perturbed_entries), reid, lags=(lag,), taus=(0.5,))

    # Also check raw tracker posteriors directly
    tr_a = SM.SmoothingN3LTracker('SYN', cams, graph, N.first_acquire(b1_rows), N3.A.reference_of(b1_rows),
                                  _DictSource(base_entries), spec={}, reid=reid, lspec=L.L_ARMS['N3-L'], lags=(lag,))
    tr_b = SM.SmoothingN3LTracker('SYN', cams, graph, N.first_acquire(b1_rows), N3.A.reference_of(b1_rows),
                                  _DictSource(perturbed_entries), spec={}, reid=reid, lspec=L.L_ARMS['N3-L'], lags=(lag,))
    for r in tick_rows_a:
        tr_a.step3(r['tick'], r['cands'], r['dets'], 15)
    for r in tick_rows_b:
        tr_b.step3(r['tick'], r['cands'], r['dets'], 15)

    for t in range(t_check + 1):
        ga = tr_a.lag_posteriors[lag][t]['gamma']
        gb = tr_b.lag_posteriors[lag][t]['gamma']
        assert np.array_equal(ga, gb), f'Causality violated at tick {t} for lag {lag}'

    arm_key = f'N3-L-lag{int(round(lag * N.PARAMS["dt_s"]))}s|tau=0.5'
    # Online rows and fixed-lag rows at ticks <= t_check must be bit-identical
    assert N.dump_bytes(res_a['rows_by_arm'][arm_key][:t_check + 1]) == N.dump_bytes(res_b['rows_by_arm'][arm_key][:t_check + 1])


def test_dropped_target_track_fixed_lag_and_full_sequence():
    """A target track dropped mid-sequence (alpha=None) must not crash fixed-lag or offline smoothing."""
    tick_rows, cams, graph, b1_rows = _make_synthetic_case(n_ticks=12)
    lag = 3
    drop_tick = 6
    tr = SM.SmoothingN3LTracker(
        'SYN_DROP', cams, graph, N.first_acquire(b1_rows), N3.A.reference_of(b1_rows),
        _DictSource({}), spec={}, reid=L.FixedReid(1.0), lspec=L.L_ARMS['N3-L'], lags=(lag,),
    )
    for r in tick_rows:
        if r['tick'] == drop_tick:
            assert tr.target is not None
            tr.tracks = [trk for trk in tr.tracks if trk.tid != tr.target]
        tr.step3(r['tick'], r['cands'], r['dets'], last_tick=len(tick_rows) - 1)

    for t in range(1, drop_tick):
        assert tr._latest_state[t]['alpha'] is not None
    for t in range(drop_tick, len(tick_rows)):
        assert tr._latest_state[t]['has_target'] is True
        assert tr._latest_state[t]['alpha'] is None

    for t in range(drop_tick):
        g = tr.lag_posteriors[lag][t]['gamma']
        assert g is not None
        assert abs(float(g.sum()) - 1.0) < 1e-12
    # Tick immediately before the drop has no valid future ticks in its contiguous window
    assert np.array_equal(tr.lag_posteriors[lag][drop_tick - 1]['gamma'], tr._latest_state[drop_tick - 1]['alpha'])
    for t in range(drop_tick, len(tick_rows)):
        assert tr.lag_posteriors[lag][t]['gamma'] is None

    ticks = [r['tick'] for r in tick_rows]
    full_post = tr.full_sequence_smoothed(ticks)
    assert np.array_equal(full_post[0]['gamma'], tr._latest_state[0]['alpha'])
    valid_prefix = list(range(1, drop_tick))
    expected_prefix = SM.backward_smooth_window(
        [tr._latest_state[u]['alpha'] for u in valid_prefix],
        [tr._latest_state[u]['lr'] for u in valid_prefix],
        [tr._all_obs[u] for u in valid_prefix],
        [tr._latest_state[u]['tgt_color'] for u in valid_prefix],
        p=tr.p, alpha_pow=tr.spec['alpha'], return_all=True,
    )
    for u, exp_g in zip(valid_prefix, expected_prefix):
        assert np.allclose(full_post[u]['gamma'], exp_g, atol=1e-12)
    for t in range(drop_tick, len(tick_rows)):
        assert full_post[t]['gamma'] is None

    for post in (tr.lag_posteriors[lag], full_post):
        rows = SM.rows_from_posteriors(tick_rows, tr._all_obs, post, cams, graph, N.first_acquire(b1_rows), tau_show=0.5)
        assert len(rows) == len(tick_rows)
        assert all(rows[t]['tracking']['box'] is None for t in range(drop_tick, len(tick_rows)))


def test_smoothing_does_not_bridge_alpha_gaps():
    """Smoothing must split at alpha=None or missing-tick gaps and never propagate future LRs across them."""
    _, cams, graph, b1_rows = _make_synthetic_case(n_ticks=8)
    tr = SM.SmoothingN3LTracker(
        'SYN_GAP', cams, graph, N.first_acquire(b1_rows), N3.A.reference_of(b1_rows),
        _DictSource({}), spec={}, reid=L.FixedReid(1.0), lspec=L.L_ARMS['N3-L'], lags=(6,),
    )
    base_alpha = np.array([0.4, 0.4, 0.2], dtype=np.float64)
    for t in range(8):
        tr._all_obs[t] = [
            _obs([0.1 * t, 0.0], 'red', 'C1', 'D1'),
            _obs([4.0 + 0.1 * t, 0.0], 'red', 'C1', 'D2'),
        ]
        lr = {0: 20.0, 1: 0.05} if t == 7 else {}
        if t == 0:
            tr._latest_state[t] = {
                'has_target': True, 'acquired': True,
                'alpha': np.array([1.0, 0.0, 0.0], dtype=np.float64),
                'lr': {}, 'tgt_mu': [0.0, 0.0], 'tgt_color': 'red',
            }
        elif t == 4:
            tr._latest_state[t] = {
                'has_target': True, 'acquired': False, 'alpha': None,
                'lr': {}, 'tgt_mu': None, 'tgt_color': 'red',
            }
        else:
            tr._latest_state[t] = {
                'has_target': True, 'acquired': False, 'alpha': base_alpha.copy(),
                'lr': lr, 'tgt_mu': [0.1 * t, 0.0], 'tgt_color': 'red',
            }

    # Fixed-lag window [2..7] crosses gap at tick 4 -> must stop at [2, 3], no leakage from tick 7
    tr._emit_lag_tick(6, t=2, horizon=7)
    assert np.allclose(tr.lag_posteriors[6][2]['gamma'], base_alpha, atol=1e-12)
    tr._emit_lag_tick(6, t=3, horizon=7)
    assert np.array_equal(tr.lag_posteriors[6][3]['gamma'], base_alpha)
    tr._emit_lag_tick(6, t=4, horizon=7)
    assert tr.lag_posteriors[6][4]['gamma'] is None
    # Fixed-lag window [5..7] is contiguous after the gap -> strong LR at tick 7 must propagate to tick 5
    tr._emit_lag_tick(6, t=5, horizon=7)
    assert tr.lag_posteriors[6][5]['gamma'][0] > base_alpha[0] + 0.20
    assert tr.lag_posteriors[6][5]['gamma'][1] < base_alpha[1] - 0.20

    # Full-sequence smoothing must split into [1, 2, 3] and [5, 6, 7]
    full_post = tr.full_sequence_smoothed(list(range(8)))
    assert full_post[4]['gamma'] is None
    for t in (1, 2, 3):
        assert np.allclose(full_post[t]['gamma'], base_alpha, atol=1e-12)
    expected_post_gap = SM.backward_smooth_window(
        [base_alpha.copy() for _ in (5, 6, 7)],
        [{}, {}, {0: 20.0, 1: 0.05}],
        [tr._all_obs[u] for u in (5, 6, 7)],
        ['red', 'red', 'red'],
        p=tr.p, alpha_pow=tr.spec['alpha'], return_all=True,
    )
    for u, exp_g in zip((5, 6, 7), expected_post_gap):
        assert np.allclose(full_post[u]['gamma'], exp_g, atol=1e-12)
    assert full_post[5]['gamma'][0] > base_alpha[0] + 0.20

    # Missing tick index (tick 4 omitted from ticks) must also split without bridging
    full_omitted = tr.full_sequence_smoothed([0, 1, 2, 3, 5, 6, 7])
    for t in (1, 2, 3):
        assert np.allclose(full_omitted[t]['gamma'], base_alpha, atol=1e-12)
    assert full_omitted[5]['gamma'][0] > base_alpha[0] + 0.20

    # Isolated single valid tick surrounded by gaps keeps its filtered alpha
    tr._latest_state[2]['alpha'] = None
    full_iso = tr.full_sequence_smoothed(list(range(8)))
    assert full_iso[2]['gamma'] is None
    assert np.array_equal(full_iso[1]['gamma'], base_alpha)
    assert np.array_equal(full_iso[3]['gamma'], base_alpha)

    # No non-adjacent transition was ever cached
    assert all(v == u + 1 for (u, v, _) in tr._trans_cache)

    # Restoring contiguous alphas matches full-window backward_smooth_window bit-for-bit
    tr._latest_state[2]['alpha'] = base_alpha.copy()
    tr._latest_state[4]['alpha'] = base_alpha.copy()
    full_contig = tr.full_sequence_smoothed(list(range(8)))
    expected_contig = SM.backward_smooth_window(
        [base_alpha.copy() for _ in range(1, 8)],
        [tr._latest_state[u]['lr'] for u in range(1, 8)],
        [tr._all_obs[u] for u in range(1, 8)],
        ['red'] * 7,
        p=tr.p, alpha_pow=tr.spec['alpha'], return_all=True,
    )
    for u, exp_g in zip(range(1, 8), expected_contig):
        assert np.array_equal(full_contig[u]['gamma'], exp_g)
    assert full_contig[1]['gamma'][0] > base_alpha[0] + 0.15
    assert full_contig[1]['gamma'][1] < base_alpha[1] - 0.15

    # Direct backward_smooth_window rejects None alpha or non-contiguous tick_indices
    for bad_call in (
        lambda: SM.backward_smooth_window(
            [base_alpha.copy(), None], [{}, {}],
            [tr._all_obs[1], tr._all_obs[2]], ['red', 'red'],
        ),
        lambda: SM.backward_smooth_window(
            [base_alpha.copy(), base_alpha.copy()], [{}, {}],
            [tr._all_obs[3], tr._all_obs[5]], ['red', 'red'],
            tick_indices=[3, 5],
        ),
    ):
        try:
            bad_call()
        except ValueError:
            pass
        else:
            raise AssertionError('Expected ValueError for invalid window')


def test_gt_isolation_and_determinism():
    # Importing tracker_offline_smoothing must not pull in scoring/GT modules at module level,
    # and inference function/class bodies must not import scoring/GT modules or touch GT/file-IO symbols.
    import ast
    tree = ast.parse(Path(SM.__file__).read_text('utf-8'))
    forbidden_modules = {'tracker_stage0', 'tracker_n1_eval', 'tracker_n6_eval', 'e3_scoring', 'e8_handoff', 'amidst'}
    top_imports = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top_imports.update(a.name.split('.')[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_imports.add(node.module.split('.')[0])
    for forbidden in forbidden_modules:
        assert forbidden not in top_imports, f'Forbidden scoring module imported at load time: {forbidden}'

    inference_defs = (
        'transition_matrix',
        'emission_vector',
        'backward_smooth_window',
        'SmoothingN3LTracker',
        'rows_from_posteriors',
        'run_case_smoothing',
        'run_inference_all',
    )
    top_defs = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    forbidden_idents = forbidden_modules | {
        'score_group', 'load_scorer', 'load_inputs', 'open', 'read_text', 'read_bytes',
    }

    def _is_forbidden_ident(name: str) -> bool:
        low = name.lower()
        return (
            name in forbidden_idents
            or 'gt' in low.split('_')
            or 'ground_truth' in low
            or 'groundtruth' in low
        )

    for def_name in inference_defs:
        assert def_name in top_defs, f'Missing expected inference definition: {def_name}'
        defn = top_defs[def_name]
        for sub in ast.walk(defn):
            assert not isinstance(sub, (ast.Import, ast.ImportFrom)), (
                f'Unexpected import inside inference definition {def_name}'
            )
            if isinstance(sub, ast.arg):
                assert not _is_forbidden_ident(sub.arg), f'Forbidden arg {sub.arg!r} in {def_name}'
            elif isinstance(sub, ast.Name):
                assert not _is_forbidden_ident(sub.id), f'Forbidden name {sub.id!r} in {def_name}'
            elif isinstance(sub, ast.Attribute):
                assert not _is_forbidden_ident(sub.attr), f'Forbidden attr {sub.attr!r} in {def_name}'
            elif (
                isinstance(sub, ast.Subscript)
                and isinstance(sub.slice, ast.Constant)
                and isinstance(sub.slice.value, str)
            ):
                assert not _is_forbidden_ident(sub.slice.value), (
                    f'Forbidden subscript key {sub.slice.value!r} in {def_name}'
                )

    tick_rows, cams, graph, b1_rows = _make_synthetic_case(n_ticks=12)
    src = _DictSource({
        (5, ('C1:D1',)): {'valid': True, 'lr': 8.0, 'lr_raw': 8.0, 'latencies_s': [0.4], 'class': 'SAME_HIGH'},
        (10, ('C1:D2',)): {'valid': True, 'lr': 0.1, 'lr_raw': 0.1, 'latencies_s': [0.6], 'class': 'DIFF_HIGH'},
    })
    reid = L.FixedReid(1.5)
    r1 = SM.run_case_smoothing('SYN', tick_rows, cams, graph, b1_rows, src, reid, lags=(2, 5), taus=(0.5, 0.2))
    r2 = SM.run_case_smoothing('SYN', tick_rows, cams, graph, b1_rows, src, reid, lags=(2, 5), taus=(0.5, 0.2))
    assert N.dump_bytes(r1) == N.dump_bytes(r2)
    # Online lag=0 tau=0.5 must match direct N3LTracker rows bit-for-bit
    assert N.dump_bytes(r1['rows_by_arm']['N3-L-online|tau=0.5']) == N.dump_bytes(r1['online_direct_rows'])
