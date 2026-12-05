"""Issue #911 scoring and causal replay contracts on synthetic data."""
from __future__ import annotations

import builtins
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from test_tracker_n3 import CAMS, GRAPH, Fixed, crossing
import tracker_pareto_reid_lat as P


def inputs(ticks=36):
    return {
        'cases': {'CASE': {'cameras': CAMS}},
        'graph': GRAPH,
        'ticks': {'CASE': [crossing(k) for k in range(ticks)]},
        'b1': {'CASE': [{'tick': 0, 'events': [{'type': 'ACQUIRE'}],
                         'tracking': {'state': 'TRACKING', 'active_cam': 'CAM_A', 'lost_ticks': 0,
                                      'est_xy': [0.0, 0.0], 'box': [10.0, 10.0, 20.0, 40.0]}}]},
    }


@pytest.mark.parametrize(('ms', 'ticks'), [(0, 0), (0.000001, 1), (199.99, 1), (200, 1), (201, 2)])
def test_clock_rounds_up_to_first_available_tick(ms, ticks):
    assert P.arrival_delay_ticks(ms, 0.2) == ticks


@pytest.mark.parametrize('ms', [-1, float('nan'), float('inf')])
def test_invalid_latency_fails(ms):
    with pytest.raises(ValueError):
        P.arrival_delay_ticks(ms, 0.2)


def test_delayed_temp_appears_only_at_arrival_and_cloud_wins():
    inp = inputs(16)
    reid = P.L.FixedReid(0.05)
    key = (5, ('CAM_A:D1',))

    def source():
        return Fixed(lr=8.0, latency=0.6, only={key})

    instant = P.replay(inp, source(), reid, 0.5)
    delayed = P.replay(inp, source(), reid, 0.5, {1: 20, 2: 40, 3: 40})
    no_local = P.replay(inp, source(), P.L.FixedReid(None), 0.5)
    rows = delayed['CASE']
    assert rows['log']['local_accepted'][0] == {'t_e': 5, 't_a': 6}
    assert instant['CASE']['beliefs'][5] != no_local['CASE']['beliefs'][5]
    assert rows['beliefs'][:6] == no_local['CASE']['beliefs'][:6]
    assert rows['beliefs'][6:8] == instant['CASE']['beliefs'][6:8]
    assert rows['beliefs'][8:10] == no_local['CASE']['beliefs'][8:10]
    assert not P.N3.check_causal(delayed)
    assert not P.L.check_a14(delayed, stack=False)
    audit = P.schedule_audit(delayed)
    assert audit['scheduled_by_status']['ARRIVES_AFTER_END'] >= 1
    assert audit['accepted_by_delay_ticks'][1] == audit['scheduled_by_status']['QUEUED']


def test_cloud_arriving_before_local_is_never_replaced():
    def source():
        return Fixed(lr=8.0, latency=0.2, only={(5, ('CAM_A:D1',))})

    inp = inputs(10)
    delayed = P.replay(inp, source(), P.L.FixedReid(0.05), 0.5, {1: 250, 2: 250, 3: 250})
    baseline = P.replay(inp, source(), P.L.FixedReid(None), 0.5)
    assert delayed['CASE']['log']['local_accepted'][0] == {'t_e': 5, 't_a': 7}
    assert delayed['CASE']['beliefs'] == baseline['CASE']['beliefs']


def test_zero_ms_uses_frozen_tracker_and_tau_cannot_change_inference():
    inp = inputs()
    reid = P.L.FixedReid(0.05)
    make_source = P.N3.NullSource
    frozen = P.L.run_all(inp, make_source(), reid, lspec=P.L.L_ARMS['N3-L'])
    delayed_zero = P.replay(inp, make_source(), reid, 0.5, {1: 0, 2: 0, 3: 0})
    assert P.N.dump_bytes(P.rows_of(delayed_zero)) == P.N.dump_bytes(P.rows_of(frozen))
    sweep = {tau: P.replay(inp, make_source(), reid, tau) for tau in P.TAUS}
    assert P.TAU.gate_g2(sweep)['passed']
    assert P.N.dump_bytes(sweep[0.5]) == P.N.dump_bytes(frozen)
    assert P.TAU.all_rows_sha(sweep[0.1]) != P.TAU.all_rows_sha(sweep[0.7])


def test_gt_isolation_and_byte_determinism(monkeypatch):
    class Unreadable:
        def __getattribute__(self, key):
            pytest.fail(f'Inference inspected injected GT through {key}')

    real_open = Path.open

    def guard_open(path, *args, **kwargs):
        lower = str(path).lower()
        assert not any(part in lower for part in ('gt-boxes', 'a-log.json', 'gt-rebuilt', 'mac_index'))
        return real_open(path, *args, **kwargs)

    original_import = builtins.__import__

    def guard_import(name, *args, **kwargs):
        assert name not in {'tracker_n1_eval', 'tracker_n3_tau_eval', 'tracker_n6_eval', 'tracker_stage0'}
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', guard_open)
    monkeypatch.setattr(builtins, '__import__', guard_import)
    inp = inputs()
    clean = P.replay(inp, P.N3.NullSource(), P.L.FixedReid(2.0), 0.5, {1: 10, 2: 20, 3: 20})
    inp['gt'] = inp['cases']['CASE']['visibility'] = inp['ticks']['CASE'][5]['depth'] = Unreadable()
    poisoned = P.replay(inp, P.N3.NullSource(), P.L.FixedReid(2.0), 0.5, {1: 10, 2: 20, 3: 20})
    assert P.N.dump_bytes(clean) == P.N.dump_bytes(poisoned)


def test_coverage_precision_and_blind_false_lock_denominators():
    scorer = SimpleNamespace(VISIBLE_CLASSES=('CORRECT', 'WRONG_PERSON', 'LOST'),
                             BLIND_CLASSES=('FALSE_LOCK', 'BLIND_OK'))
    labels = ['CORRECT', 'WRONG_PERSON', 'LOST', 'FALSE_LOCK', 'BLIND_OK', 'GT_UNKNOWN']
    rows = [{'tick': tick, 'tracking': {'shown': label not in {'LOST', 'BLIND_OK'}}}
            for tick, label in enumerate(labels)]
    errors = dict(visible=3, correct=1, wrong=1, false_lock=1, same_color=1, lost=1)
    c = P.display_counts(scorer, rows, dict(enumerate(labels)), errors, lambda t: t['shown'])
    scores = P.metrics(c, 0.2)
    assert scores['visible_tracking_coverage'] == 2 / 3
    assert scores['conditional_display_precision'] == 1 / 3
    assert scores['blind_false_lock_rate'] == 1 / 2
    assert scores['wrong_plus_false_lock_s'] == 0.4
    assert P.divide(0, 0) is None


def test_family_draw_keeps_all_segments_together():
    groups = {'A1': {'runs': 3}, 'A2': {'runs': 4}, 'B': {'runs': 5}}
    total, draws = P.bootstrap_groups(groups, {'A1': 'family_a', 'A2': 'family_a', 'B': 'family_b'},
                                      np.array([[0, 0], [1, 1], [0, 1]]))
    assert total == {'runs': 12}
    assert draws == [{'runs': 14}, {'runs': 10}, {'runs': 12}]


def test_paired_margins_use_baseline_thresholds_and_keep_rate_units():
    b1 = dict(correct=75, visible=100, visible_shown=90, known_shown=95, blind=25,
              wrong=20, wrong_camera=10, false_lock=5, same_color=4, lost=5)
    arm = dict(b1, correct=73, wrong=16, false_lock=6, same_color=3, lost=8)
    paired = P.paired_metrics(arm, b1, 0.2)
    assert paired['C1_wrong_minus_80pct_b1_s'] == pytest.approx(0)
    assert paired['C3_follow_minus_b1_plus_2pt'] == pytest.approx(0)
    assert paired['follow_rate'] == pytest.approx(-0.02)
    assert paired['wrong_plus_false_lock_s'] == pytest.approx(-0.6)


def point(coverage, error, precision=0.5):
    return {'visible_tracking_coverage': coverage, 'conditional_display_precision': precision,
            'blind_false_lock_rate': 0.2, 'follow_rate': coverage / 2, 'wrong_plus_false_lock_s': error}


def test_same_coverage_interpolates_inside_observed_range_only():
    points = {'lo': point(0.3, 10, 0.6), 'hi': point(0.7, 30, 0.8)}
    mid = P.coverage_at(points, 0.5)
    assert mid['mode'] == 'linear_interpolation'
    assert mid['arms'] == ['lo', 'hi']
    assert mid['metrics']['conditional_display_precision'] == pytest.approx(0.7)
    assert P.coverage_at(points, 0.7)['mode'] == 'observed'
    assert P.coverage_at(points, 0.1) == {'mode': 'outside_sampled_range'}


def test_pareto_front_drops_only_dominated_points():
    points = {'efficient': point(0.4, 20), 'dominated': point(0.3, 30), 'more_coverage': point(0.5, 40),
              'tie': point(0.4, 20)}
    arms = {n: {'metrics': {k: {'point': v} for k, v in p.items()}} for n, p in points.items()}
    assert P.pareto_names(arms, 'visible_tracking_coverage') == ['efficient', 'tie', 'more_coverage']


def test_benchmark_summary_uses_batches_to_compute_candidate_throughput():
    result = P.latency_stats([1_000_000, 2_000_000, 3_000_000], 3)
    assert result == {'p50_ms': 2.0, 'p95_ms': pytest.approx(2.9), 'mean_ms': 2.0,
                      'batches_per_s': 500.0, 'candidates_per_s': 1500.0}


def test_latency_policy_uses_measured_batch_size_and_upper_proxy_for_two():
    bench = {'stages': {'1': {'end_to_end': {'p50_ms': 15.0, 'p95_ms': 20.0}},
                        '3': {'end_to_end': {'p50_ms': 35.0, 'p95_ms': 45.0}}}}
    assert P.latency_policy(bench, 'p50_ms') == {1: 15.0, 2: 35.0, 3: 35.0}
    assert P.latency_policy(bench, 'p95_ms') == {1: 20.0, 2: 45.0, 3: 45.0}
