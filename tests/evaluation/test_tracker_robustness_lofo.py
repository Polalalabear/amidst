"""Unit tests for #924 controlled perturbation robustness and LOFO generalization."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import tracker_robustness_lofo as R  # noqa: E402


def _sample_ticks():
    return {
        'CASE_A': [
            {
                'tick': t,
                'dets': {
                    'CAM_W1': [
                        {'bbox': [float(i * 10), 0.0, float(i * 10 + 10), 20.0], 'color': 'red', 'score': 0.9}
                        for i in range(5)
                    ]
                },
                'cands': [
                    {'camera_id': 'CAM_W1', 'detection_id': f'D{i+1}', 'ground_xy': [1.0 + i, 2.0],
                     'box': [float(i * 10), 0.0, float(i * 10 + 10), 20.0], 'score': 0.9, 'colors': ['red']}
                    for i in range(5)
                ],
            }
            for t in range(20)
        ]
    }


def test_perturbation_determinism_and_drop():
    ticks = _sample_ticks()
    b1_1, n3_1 = R.perturb_ticks(ticks, 'det_drop_20', seed=924)
    b1_2, n3_2 = R.perturb_ticks(ticks, 'det_drop_20', seed=924)
    assert b1_1 == b1_2 and n3_1 == n3_2
    orig_n = sum(len(r['cands']) for r in ticks['CASE_A'])
    new_n = sum(len(r['cands']) for r in n3_1['CASE_A'])
    new_b1_dets = sum(len(r['dets']['CAM_W1']) for r in b1_1['CASE_A'])
    assert 0 < new_n < orig_n
    assert new_b1_dets == new_n
    for r, r0 in zip(n3_1['CASE_A'], ticks['CASE_A']):
        assert len(r['dets']['CAM_W1']) == len(r0['dets']['CAM_W1'])
        for c in r['cands']:
            idx = int(c['detection_id'][1:]) - 1
            assert 0 <= idx < len(r['dets']['CAM_W1'])


def test_position_jitter_modifies_ground_xy():
    ticks = _sample_ticks()
    _, p = R.perturb_ticks(ticks, 'pos_jitter_05m', seed=924)
    changed = sum(
        1
        for r, r0 in zip(p['CASE_A'], ticks['CASE_A'])
        for c, c0 in zip(r['cands'], r0['cands'])
        if c['ground_xy'] != c0['ground_xy']
    )
    assert changed > 0


def test_scaled_latency_and_noisy_reid_bounds():
    class DummySource:
        def lookup(self, case_id, tick, members):
            return {'valid': True, 'lr': 2.0, 'latencies_s': [4.0], 'orders': [{'valid': True, 'api_s': 4.0}]}

    s2 = R.ScaledLatencySource(DummySource(), 2.0)
    out = s2.lookup('C', 0, ('a',))
    assert out['latencies_s'] == [8.0]
    assert out['orders'][0]['api_s'] == 8.0

    class DummyReid:
        def lr(self, case_id, tick, rep):
            return 15.0

    nr = R.NoisyReidScores(DummyReid(), sigma=0.35, seed=924)
    v1 = nr.lr('C', 5, {'camera_id': 'CAM_W1', 'detection_id': 'D1'})
    v2 = nr.lr('C', 5, {'camera_id': 'CAM_W1', 'detection_id': 'D1'})
    assert v1 == v2
    assert (1.0 / 20.0) <= v1 <= 20.0


def test_lofo_fold_disjointness_and_selection():
    b1_fam = {
        f'F{i}': {'correct': 75, 'visible': 100, 'wrong': 20, 'same_color': 15, 'false_lock': 10, 'lost': 5}
        for i in range(4)
    }
    tau_fam = {
        0.2: {f'F{i}': {'correct': 77, 'visible': 100, 'wrong': 10, 'same_color': 8, 'false_lock': 5, 'lost': 13} for i in range(4)},
        0.5: {f'F{i}': {'correct': 68, 'visible': 100, 'wrong': 6, 'same_color': 5, 'false_lock': 4, 'lost': 26} for i in range(4)},
    }
    res = R.run_lofo(tau_fam, b1_fam)
    assert len(res['folds']) == 4
    assert all(f['train_families_n'] == 3 for f in res['folds'])
    assert all(f['chosen_tau'] == 0.2 for f in res['folds'])
    assert res['held_out_aggregate']['follow_rate'] == 0.77
    assert res['held_out_aggregate']['passes_c1_c5_vs_b1'] is True
