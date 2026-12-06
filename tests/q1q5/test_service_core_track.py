"""CX-H6: core tracks retain all local candidates and F3/M1 semantics."""
from copy import deepcopy
from dataclasses import replace

import pytest

from amidst.live_mode.tracker import Projector
from amidst.q1q5.core_query import execute_core_track, CoreRequestError
from amidst.q1q5.cross_camera_demo import Observation, Track
from amidst.q1q5.service_core_track import core_track, projected_handoff_gate
from amidst.q1q5.service_agent_track import ServiceTrackDecider
from test_core_query_regressions import bound_run, track_request
from test_q5_controller import seal_parameters
from test_service_agent_track import Fake


def engineering(run, status='DEMO_DEFAULT'):
    p = deepcopy(run.bindings.parameter_set)
    p['approval'] = {'status': status, 'approval_ref': None, 'approved_by': None}
    for item in p['parameters']:
        if item['name'].startswith('link_'):
            item['status'] = status
    seal_parameters(p)
    return replace(run, bindings=replace(run.bindings, parameter_set=p, parameter_sha256=p['content_sha256']))


def test_demo_default_is_server_opt_in_and_keeps_original_status_and_hash():
    run = engineering(bound_run())
    original = deepcopy(run.bindings.parameter_set)
    assert execute_core_track(track_request(run), run)['status'] == 'UNKNOWN'
    out = core_track(track_request(run), run, demo_default=True)
    assert out['status'] == 'TRACKING' and out['sightings']
    assert run.bindings.parameter_set == original
    assert out['provenance']['parameter_mode'] == 'DEMO_DEFAULT'
    assert out['provenance']['parameter_set_sha256'] == original['content_sha256']
    assert out['provenance']['formal_eligible'] is False


@pytest.mark.parametrize('status', ['UNKNOWN', 'REJECTED', 'PROPOSED'])
def test_engineering_opt_in_does_not_accept_other_statuses(status):
    run = engineering(bound_run(), status)
    assert core_track(track_request(run), run, demo_default=True)['status'] == 'UNKNOWN'


def test_manual_target_is_applied_and_unknown_target_is_rejected():
    run = bound_run()
    base = core_track(track_request(run), run)
    ref = base['sightings'][0]['track_ref']
    chosen = core_track(track_request(run, manual_seed={'track_ref': ref, 'at_us': 0}), run)
    assert chosen['manual_seed']['applied'] is True
    assert chosen['association_audit'][0]['reason'] == 'OPERATOR_SELECTION'
    with pytest.raises(CoreRequestError, match='MANUAL_SEED_UNKNOWN'):
        core_track(track_request(run, manual_seed={'track_ref': 'absent', 'at_us': 0}), run)


def test_same_camera_reacquisition_is_adopted_by_shared_agent_service():
    run = bound_run({'A': {0: 'STRONG', 1: None, 2: None, 3: 'STRONG'}}, frames=4)
    # The gap exceeds the linker's window, so the second box is a new local track.
    p = deepcopy(run.bindings.parameter_set)
    for item in p['parameters']:
        if item['name'] == 'link_max_gap_us':
            item['value'] = 200_000
        if item['name'] == 'link_max_gap_samples':
            item['value'] = 0
    seal_parameters(p)
    run = replace(run, bindings=replace(run.bindings, parameter_set=p, parameter_sha256=p['content_sha256']))
    fake = Fake({'answer': 'SELECT', 'camera_id': 'A', 'detection_id': 'D1', 'confidence': 'medium', 'reason_codes': ['SAME'], 'reason': 'x'})
    d = ServiceTrackDecider(fake, run.bindings.index.records)
    out = core_track(track_request(run, switch_mode='AGENT_SEQUENTIAL'), run, decider=d)
    assert out['agent']['adopted'] == 1 and out['agent']['agent_used'] is True
    assert any(a.get('adopted_track_ref') for a in out['association_audit'])
    core_track(track_request(run, switch_mode='AGENT_SEQUENTIAL'), run, decider=d)
    assert len(fake.bodies) == 1


@pytest.mark.parametrize('status', ['UNKNOWN', 'REJECTED', 'PROPOSED'])
def test_engineering_opt_in_still_refuses_unapproved_individual_rows(status):
    run = engineering(bound_run())
    p = deepcopy(run.bindings.parameter_set)
    next(v for v in p['parameters'] if v['name'] == 'link_min_score')['status'] = status
    seal_parameters(p)
    run = replace(run, bindings=replace(run.bindings, parameter_set=p, parameter_sha256=p['content_sha256']))
    assert core_track(track_request(run), run, demo_default=True)['status'] == 'UNKNOWN'


def test_demo_server_limits_core_adapter_to_registered_runs(monkeypatch):
    import sys
    from pathlib import Path
    from types import SimpleNamespace
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
    from serve_demo_integration import Demo, EIGHTCAM_RUN
    from amidst.q1q5 import service_core_track
    app = Demo.__new__(Demo)
    keys = [('scene', EIGHTCAM_RUN), ('synthetic', 'b05')]
    app.core_track_keys = set(keys)
    app.cross, app.positions = {}, {}
    run = bound_run()
    app.calibrations = {keys[0]: ({}, None)}
    app.api = SimpleNamespace(runs={k: run for k in keys}, call=lambda *args: {'generic': True})
    app.authorize = lambda *args: None
    app.track_decider = lambda *args: (None, 'OFF')
    app.with_estimate = lambda key, doc: dict(doc, display_estimate={'schema_version': 'q-core.display-estimate.v1', 'est_xy': 'UNKNOWN'})
    monkeypatch.setattr(service_core_track, 'core_track', lambda *args, **kw: kw)
    for key in keys:
        out = app.call('q_core_track', {**track_request(run), 'session_ref': 'S', 'scene_id': key[0], 'run_id': key[1]})
        assert out['demo_default'] == (key[1] == EIGHTCAM_RUN)
    assert app.call('q_core_track', {'session_ref': 'S', 'scene_id': 'other', 'run_id': 'unregistered'}) == {'generic': True}


def test_manual_candidates_preserve_a_different_coloured_person_on_the_same_camera():
    from test_core_query_regressions import changed_records
    run = bound_run(frames=2)
    def extra(rows):
        for row in rows:
            other = deepcopy(row['detections'][0])
            other['bbox_xyxy_px'] = [500, 10, 540, 90]
            other['color']['verdicts'].update(red='NONE', blue='STRONG')
            row['detections'].append(other)
    run = changed_records(run, extra)
    base = core_track(track_request(run), run)
    refs = {s['track_ref'] for s in base['sightings']}
    assert len(refs) == 2
    # Both locals survive even if an ambiguous first seed prevents association.
    selected = {s['track_ref'] for s in base['sightings'] if s.get('selected_for_single_view')}
    ref = next(iter(refs - selected))
    out = core_track(track_request(run, manual_seed={'track_ref': ref, 'at_us': 0}), run)
    assert out['manual_seed']['applied'] is True
    assert len({s['track_ref'] for s in out['sightings']}) == 2


def test_blind_display_prediction_uses_selected_target_only(monkeypatch):
    from amidst.q1q5 import service_core_track as module
    run = bound_run({'A': {0: 'STRONG', 1: None, 2: None, 3: None}}, frames=4)
    calls = []
    def predict(run, sightings, stamp, positions):
        calls.append((sightings, positions))
        return {'status': 'UNAVAILABLE', 'reason': 'PREDICTION_UNAVAILABLE', 'estimate': None}
    monkeypatch.setattr(module, '_blind_for_track', predict)
    out = core_track(track_request(run), run, display_positions={'A': {'xy_m': [0, 1]}})
    assert out['single_view'][-1]['kind'] == 'LOST'
    assert calls and all(s.get('selected_for_single_view') for s in calls[-1][0])
    assert calls[-1][1] == {'A': {'xy_m': [0, 1]}}


def test_demo_fallback_rejects_manual_seed_without_silently_delegating():
    import sys
    from pathlib import Path
    from types import SimpleNamespace
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
    from serve_demo_integration import Demo
    app = Demo.__new__(Demo)
    app.core_track_keys, app.cross = set(), {}
    calls = []
    app.api = SimpleNamespace(call=lambda *args: calls.append(args) or {'generic': True})
    app.authorize = lambda *args: None
    payload = {'session_ref': 'S', 'scene_id': 'new-scene', 'run_id': 'new-run'}
    with pytest.raises(ValueError, match='MANUAL_SEED_UNSUPPORTED'):
        app.call('q_core_track', dict(payload, manual_seed={'track_ref': 'local:A', 'at_us': 0}))
    assert calls == []
    assert app.call('q_core_track', payload) == {'generic': True}
    assert calls == [('q_core_track', payload, app.authorize)]



def test_indoor_handoff_uses_projection_sensitivity_and_observation_gap():
    cameras = []
    graph = {'cameras': []}
    observations = {}

    def sample(camera, x, stamp, suffix='', *, bottom=50, outdoor=False):
        if camera not in {row['camera_id'] for row in cameras}:
            cameras.append({
                'camera_id': camera, 'width': 100, 'height': 100,
                'fx': 100, 'fy': 100, 'cx': 50, 'cy': 50,
                'camera_to_world': [[1, 0, 0, x], [0, 1, 0, 0], [0, 0, 1, 20], [0, 0, 0, 1]],
            })
            graph['cameras'].append({
                'camera_id': camera, 'covered_regions': [{'region_id': 'OUT_W'}] if outdoor else [],
            })
        oid = camera + suffix
        observations[oid] = (None, {'bbox_xyxy_px': [45, 25, 55, bottom]})
        return Observation(camera, stamp, oid, .7, frozenset({'red'}))

    source = sample('CAM_W1', 0, 0)
    room = sample('CAM_R101_IN', 4.99, 200_000)
    far = sample('CAM_BRANCH', 12.34, 200_000)
    far_after_gap = sample('CAM_BRANCH', 12.34, 5_000_000, ':late')
    clipped = sample('CAM_R101_IN', 4.99, 200_000, ':clipped', bottom=96)
    outside = sample('CAM_EXT_CLEAR', 4.99, 200_000, outdoor=True)
    gate = projected_handoff_gate({'cameras': cameras}, graph, observations)

    assert gate(source, room, 'ROOM') is None
    assert gate(source, far, 'BRANCH') == 'CROSS_CAMERA_DISPLACEMENT_EXCEEDED'
    assert gate(source, far_after_gap, None) == 'CROSS_CAMERA_TIME_EXTENSION_WITHOUT_EXIT'
    assert gate(source, clipped, 'ROOM') == 'CROSS_CAMERA_PROJECTION_UNKNOWN'
    assert gate(source, outside, 'EXIT') == 'CROSS_CAMERA_DISPLACEMENT_EXCEEDED'
    assert gate(source, outside, None) == 'CROSS_CAMERA_EDGE_UNAVAILABLE'



def test_indoor_handoff_requires_exit_evidence_only_for_the_time_extension(monkeypatch):
    # The projection displacement is 8 m, with no vertical sensitivity in
    # this fixture. The existing 2.5 m/s speed allowance reaches 10 m at 4 s.
    monkeypatch.setattr(Projector, 'ground', lambda self, camera, *args: (0, 0) if camera == 'A' else (8, 0))
    catalog = {'cameras': [
        {'camera_id': cid, 'width': 100, 'height': 100, 'fx': 100, 'fy': 100,
         'cx': 50, 'cy': 50,
         'camera_to_world': [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 1], [0, 0, 0, 1]]}
        for cid in ('A', 'B')
    ]}
    graph = {'cameras': [
        {'camera_id': 'A', 'covered_regions': [], 'exit_zones': [
            {'exit_zone_id': 'A1', 'roi_polygon_px': [[50, 45], [60, 45], [60, 55], [50, 55]]},
            {'exit_zone_id': 'A2', 'roi_polygon_px': [[10, 10], [20, 10], [20, 20], [10, 20]]},
        ]},
        {'camera_id': 'B', 'covered_regions': [], 'exit_zones': [
            # Exit IDs are camera-local. The last camera's A1 would otherwise
            # shadow the matching polygon on the source camera.
            {'exit_zone_id': 'A1', 'roi_polygon_px': [[5, 5], [9, 5], [9, 9], [5, 9]]},
        ]},
    ], 'transitions': [
        {'transition_id': 'MATCHING', 'from_camera_id': 'A', 'via_exit_zone_ids': ['A1']},
        {'transition_id': 'OTHER', 'from_camera_id': 'A', 'via_exit_zone_ids': ['A2']},
    ]}
    observations = {cid: (None, {'bbox_xyxy_px': [45, 25, 55, 50]}) for cid in ('A', 'B')}
    origin = Observation('A', 0, 'A', .7, frozenset({'red'}))
    early = Observation('B', 200_000, 'B', .7, frozenset({'red'}))
    late = Observation('B', 4_000_000, 'B', .7, frozenset({'red'}))

    inclusive = projected_handoff_gate(catalog, graph, observations)
    assert inclusive(origin, early, 'MATCHING') == 'CROSS_CAMERA_DISPLACEMENT_EXCEEDED'
    assert inclusive(origin, late, 'MATCHING') is None
    assert inclusive(origin, late, 'OTHER') == 'CROSS_CAMERA_TIME_EXTENSION_WITHOUT_EXIT'
    assert inclusive(origin, late, None) == 'CROSS_CAMERA_TIME_EXTENSION_WITHOUT_EXIT'
    exclusive = projected_handoff_gate(catalog, graph, observations, exit_boundary_inclusive=False)
    assert exclusive(origin, late, 'MATCHING') == 'CROSS_CAMERA_TIME_EXTENSION_WITHOUT_EXIT'


def test_indoor_handoff_waits_for_a_conflicting_concurrent_source_observation(monkeypatch):
    # The candidate lies within the normal 4 m gate but cannot have reached
    # the projected position of the other track within the elapsed time.
    def ground(self, camera, u, v, width, height):
        return (u + v - 50) / 10, v / 10

    monkeypatch.setattr(Projector, 'ground', ground)
    catalog = {'cameras': [
        {'camera_id': cid, 'width': 100, 'height': 100, 'fx': 100, 'fy': 100, 'cx': 50, 'cy': 50,
         'camera_to_world': [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 1], [0, 0, 0, 1]]}
        for cid in ('A', 'B')
    ]}
    graph = {'cameras': [{'camera_id': cid, 'covered_regions': []} for cid in ('A', 'B')]}
    observations = {}
    red = frozenset({'red'})

    def sample(camera, stamp, observation_id, u, colors=red):
        observations[observation_id] = (None, {'bbox_xyxy_px': [u - 5, 25, u + 5, 50]})
        return Observation(camera, stamp, observation_id, .7, colors)

    origin = sample('A', 0, 'origin', 10)
    candidate = sample('B', 400_000, 'candidate', 40)
    alternative = sample('A', 400_000, 'alternative', 39)
    future = sample('A', 600_000, 'future', 39)
    different_colour = sample('A', 400_000, 'different', 39, frozenset({'blue'}))
    reachable_candidate = sample('B', 400_000, 'reachable', 19)
    close_alternative = sample('A', 400_000, 'close-alternative', 19)

    def gate_with(alternative):
        return projected_handoff_gate(
            catalog, graph, observations, local_tracks=[Track('A', 'alt', (alternative,))])

    assert gate_with(alternative)(origin, candidate, 'EDGE') == 'CROSS_CAMERA_CONFLICTING_CONCURRENT_OBSERVATION'
    assert gate_with(future)(origin, candidate, 'EDGE') is None
    assert gate_with(different_colour)(origin, candidate, 'EDGE') is None
    assert gate_with(close_alternative)(origin, reachable_candidate, 'EDGE') is None


def test_indoor_handoff_rejects_when_upward_perturbation_reaches_horizon():
    # A level camera looks along +Y. The ray through v=50 is horizontal.
    camera_to_world = [[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 1], [0, 0, 0, 1]]
    cameras = [
        {'camera_id': camera, 'width': 100, 'height': 100, 'fx': 10, 'fy': 10,
         'cx': 50, 'cy': 50, 'camera_to_world': camera_to_world}
        for camera in ('A', 'B')
    ]
    projector = Projector(cameras)
    assert projector.ground('A', 50, 60, 100, 100) is not None
    assert projector.ground('B', 50, 53, 100, 100) is not None
    assert projector.ground('B', 50, 50, 100, 100) is None  # 53 - 3% of 100
    assert projector.ground('B', 50, 56, 100, 100) is not None

    observations = {
        'A:0': (None, {'bbox_xyxy_px': [45, 25, 55, 60]}),
        'B:1': (None, {'bbox_xyxy_px': [45, 25, 55, 53]}),
    }
    graph = {'cameras': [{'camera_id': camera, 'covered_regions': []} for camera in ('A', 'B')]}
    source = Observation('A', 0, 'A:0', .7, frozenset({'red'}))
    candidate = Observation('B', 200_000, 'B:1', .7, frozenset({'red'}))
    gate = projected_handoff_gate({'cameras': cameras}, graph, observations)

    assert gate(source, candidate, 'A_TO_B') == 'CROSS_CAMERA_PROJECTION_UNKNOWN'


def test_core_track_reports_indoor_handoff_parameters_in_provenance():
    run = bound_run()
    catalog = {'cameras': [{
        'camera_id': 'A', 'width': 100, 'height': 100, 'fx': 100, 'fy': 100, 'cx': 50, 'cy': 50,
        'camera_to_world': [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 20], [0, 0, 0, 1]],
    }]}
    calibration_sha256 = 'a' * 64

    response = core_track(track_request(run), run, handoff_calibration=(catalog, calibration_sha256))

    assert response['status'] == 'TRACKING'
    handoff = response['provenance']['recorded_handoff']
    assert handoff['calibration_sha256'] == calibration_sha256
    assert handoff['indoor_footpoint_height_fraction'] == 0.03
    assert handoff['indoor_gap_allowance_m_s'] == 2.5
    assert handoff['indoor_gap_extension_requires_exit_observation'] is True
    assert handoff['indoor_conflicting_concurrent_observation_blocks_handoff'] is True
