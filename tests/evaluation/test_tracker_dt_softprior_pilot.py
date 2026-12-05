"""Synthetic tests for the offline #922 pilot."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import tracker_dt_softprior_pilot as pilot
from test_tracker_n3 import CAMS, GRAPH, REF, Fixed, crossing


@pytest.fixture
def red_crop():
    crop = np.zeros((100, 24, 3), dtype=np.uint8)
    crop[:] = (200, 20, 20)
    return crop


@pytest.mark.parametrize('first,last,old', [(33, 46, True), (51, 85, True), (65, 85, False)])
def test_badge_ignores_waist_and_lower_half(red_crop, first, last, old):
    red_crop[first:last, 5:19] = (235, 235, 230)
    assert pilot.appearance.attributes(red_crop)['badge'] is old
    assert pilot.fixed_badge(red_crop) is False


def test_badge_accepts_upper_chest_and_ignores_unbounded_background(red_crop):
    red_crop[20:24, :5] = (235, 235, 230)
    assert pilot.fixed_badge(red_crop) is False
    red_crop[20:24, 10:14] = (235, 235, 230)
    assert pilot.fixed_badge(red_crop) is True


def test_badge_keeps_missing_distinct_from_absent(red_crop):
    assert pilot.fixed_badge(red_crop[:39]) is None
    assert pilot.fixed_badge(red_crop[:, :0]) is None
    red_crop[18:32] = (180, 180, 180)
    assert pilot.fixed_badge(red_crop) is None


HOPS = {'CAM_A': {'CAM_A': 0, 'CAM_B': 1, 'CAM_C': 2}, 'CAM_B': {'CAM_B': 0, 'CAM_C': 1},
        'CAM_C': {'CAM_C': 0}, 'CAM_D': {'CAM_D': 0}}


def test_camera_graph_uses_directed_paths_and_retains_isolated_nodes():
    graph = {
        'cameras': [{'camera_id': cam} for cam in HOPS],
        'transitions': [{'from_camera_id': src, 'to_camera_id': dst}
                        for src, dst in [('CAM_A', 'CAM_B'), ('CAM_B', 'CAM_C')]],
    }
    assert pilot.camera_hops(graph) == HOPS


def test_topology_weights_disconnected_and_unknown_are_soft():
    a = pilot.Anchor(0, (0.0, 0.0), ('CAM_A',))
    weights = [
        pilot.transition_weight(HOPS, a, pilot.Anchor(1, (1.0, 0.0), cams), 0.2)
        for cams in (('CAM_A',), ('CAM_B',), ('CAM_C',), ('CAM_D',), ('CAM_ENTRY',), ('CAM_A', 'CAM_D'))
    ]
    assert weights == [1, 1, pilot.EXTRA_HOP_WEIGHT, pilot.DISCONNECTED_WEIGHT, 1, 1]


def test_speed_uses_elapsed_ticks_and_never_hard_zeros():
    a = pilot.Anchor(0, (0.0, 0.0), ('CAM_A',))
    at = lambda tick, x: pilot.Anchor(tick, (x, 0.0), ('CAM_B',))
    assert pilot.transition_weight(HOPS, None, at(1, 1000), 0.2) == 1.0
    assert pilot.transition_weight(HOPS, a, at(1, 2.0), 0.2) == 1.0
    assert 0 < pilot.transition_weight(HOPS, a, at(1, 3.0), 0.2) < 1
    assert pilot.transition_weight(HOPS, a, at(3, 3.0), 0.2) == 1.0
    assert pilot.transition_weight(HOPS, a, at(1, 1000), 0.2) == pilot.ESCAPE_FLOOR


def make_run(tracker, frames):
    end = frames[-1]['tick']
    return [tracker.step3(r['tick'], r['cands'], r['dets'], end) for r in frames]


@pytest.mark.parametrize('tau', [0.5, 0.2])
def test_n1_adapter_matches_frozen_n1_with_neutral_weights(monkeypatch, tau):
    monkeypatch.setattr(pilot, 'transition_weight', lambda *args: 1.0)
    rows = [crossing(tick) for tick in range(60)]
    acq, params = (0, [0.0, 0.0]), dict(pilot.n1.PARAMS, tau_show=tau)
    native = pilot.n1.replay_case(rows, CAMS, GRAPH, acq, params)
    adapter = pilot.N1SoftPrior('CASE', CAMS, GRAPH, acq, None, pilot.n3.NullSource(), p=params, hops=HOPS)
    adapted = make_run(adapter, rows)
    assert pilot.n1.dump_bytes(adapted) == pilot.n1.dump_bytes(list(zip(*native)))
    assert not adapter.log['queries']


def test_n3l_weight_multiplies_cached_lr_and_anchor_restores():
    tracker = pilot.N3LSoftPrior('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, pilot.n3.NullSource(),
                                reid=pilot.n3l.FixedReid(None), hops=HOPS)
    tracker.anchor = pilot.Anchor(0, (0.0, 0.0), ('CAM_A',))
    old = tracker._snapshot()
    tracker.anchor = pilot.Anchor(3, (10.0, 0.0), ('CAM_C',))
    tracker._restore(old)
    obs = [{'xy': [1.0, 0.0], 'members': [{'camera_id': 'CAM_C', 'detection_id': 'D1'}]}]
    tracker.temp[1] = {('CAM_C:D1',): 4.0}
    assert tracker._lr_vector(1, obs) == {0: 4.0 * pilot.EXTRA_HOP_WEIGHT}
    tracker.arrived[1] = {('CAM_C:D1',): 2.0}
    assert tracker._lr_vector(1, obs) == {0: 2.0 * pilot.EXTRA_HOP_WEIGHT}
    assert tracker.anchor == old[1]


def test_n3l_replay_and_bootstrap_are_deterministic():
    rows = [crossing(tick) for tick in range(60)]

    def run():
        tracker = pilot.N3LSoftPrior('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(lr=8.0, latency=2.0),
                                    reid=pilot.n3l.FixedReid(0.5), hops=HOPS)
        out = make_run(tracker, rows)
        assert tracker.log['replays'] > 0
        assert tracker.anchor is not None
        assert not pilot.n3.check_causal({'CASE': {'log': tracker.log, 'rows': [row for row, _ in out]}})
        return pilot.n1.dump_bytes([out, tracker.log])

    assert run() == run()
    a = pilot.bootstrap_samples(16, 2000, 660)
    assert a.shape == (2000, 16) and a.min() == 0 and a.max() == 15
    np.testing.assert_array_equal(a, pilot.bootstrap_samples(16, 2000, 660))


@pytest.mark.parametrize('arm', ['N1', 'N3-L'])
def test_inference_reads_no_gt_files_or_attached_labels(monkeypatch, red_crop, arm):
    rows = [crossing(tick) for tick in range(15)]
    seed = [{'tick': 0, 'events': [{'type': 'ACQUIRE'}],
             'tracking': {'est_xy': [0.0, 0.0], 'box': REF['box'], 'active_cam': REF['camera_id']}}]

    def forbidden(*args, **kwargs):
        pytest.fail('inference attempted to open a file or access GT')

    monkeypatch.setattr(Path, 'read_bytes', forbidden)
    monkeypatch.setattr(Path, 'open', forbidden)
    monkeypatch.setattr(pilot, 'load_scoring', forbidden)

    class ObservationInput(dict):
        def __getitem__(self, key):
            if key not in ('cases', 'ticks', 'graph', 'b1'):
                forbidden()
            return super().__getitem__(key)

    inp = ObservationInput(cases={'CASE': {'cameras': CAMS}}, ticks={'CASE': rows}, graph=GRAPH, b1={'CASE': seed},
                           gt=object())
    reid = pilot.n3l.FixedReid(2.0)
    got = pilot.replay_tracking(inp, arm, 0.5, pilot.n3.NullSource(), reid, HOPS)
    inp['gt'] = {'CASE': {'ticks': [{'actors': [{'id': 'counterfactual'}]}]}}
    assert got == pilot.replay_tracking(inp, arm, 0.5, pilot.n3.NullSource(), reid, HOPS)
    assert pilot.fixed_badge(red_crop) is False
