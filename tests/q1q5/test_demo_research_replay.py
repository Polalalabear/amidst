from pathlib import Path

import pytest

from scripts import demo_research_replay as replay


def test_tracks_retain_only_display_state_and_suppress_stale_boxes(monkeypatch):
    monkeypatch.setattr(replay, 'TICKS', 2)
    tracking = {'active_cam': 'CAM_W1', 'state': 'TRACKING', 'lost_ticks': 0,
                'est_xy': [1, 1], 'box': [4, 2, 20, 30]}
    row = {'decision_source': 'N1_JOINT', 'tracking': tracking, 'ranking': ['unused'], 'events': ['unused']}
    rows = replay.project([{**row, 'tick': 0}, {**row, 'tick': 1, 'tracking': {**tracking, 'lost_ticks': 1}}])
    assert rows == [{'camera': 'CAM_W1', 'state': 'TRACKING', 'box': [4, 2, 20, 30], 'decision': 'N1_JOINT'},
                    {'camera': None, 'state': 'TRACKING', 'box': None, 'decision': 'N1_JOINT'}]
    assert replay.changes(rows) == [{'tick': 0, 'camera': 'CAM_W1', 'kind': 'BOX'},
                                    {'tick': 1, 'camera': None, 'kind': 'NO_OUTPUT'}]
    with pytest.raises(ValueError, match='RESEARCH_OUTPUT_CLOCK'):
        replay.project([{**row, 'tick': 0}, {**row, 'tick': 0}])


def test_same_camera_box_changes_are_evidence_entries():
    row = {'camera': 'CAM_W1', 'box': [0, 0, 5, 5]}
    without_box = {**row, 'box': None}
    assert replay.changes([row, without_box, without_box, row]) == [
        {'tick': 0, 'camera': 'CAM_W1', 'kind': 'BOX'},
        {'tick': 1, 'camera': 'CAM_W1', 'kind': 'NO_BOX'},
        {'tick': 3, 'camera': 'CAM_W1', 'kind': 'BOX'},
    ]


def test_frame_index_accepts_only_fixed_case_camera_and_grid(tmp_path, monkeypatch):
    monkeypatch.setattr(replay, 'TICKS', 1)
    monkeypatch.setattr(replay, 'CAMERAS', ('CAM_W1',))
    frame = {'path': 'pixels/E6-S03/00000-CAM_W1.jpg', 'cam': 'CAM_W1', 'bytes': 4, 'sha256': 'f' * 64}
    wire = [{'tick': 0, 'frames': [frame]}, {'tick': 1, 'frames': []}]
    approved = replay.frame_index(tmp_path, wire)
    assert list(approved) == [(0, 'CAM_W1')]
    assert approved[0, 'CAM_W1'].path == tmp_path / frame['path']
    frame['path'] = 'gt-boxes/E6-S03.a-log.json'
    with pytest.raises(ValueError, match='RESEARCH_RGB_FRAME_SCOPE'):
        replay.frame_index(tmp_path, wire)


def test_frame_serving_verifies_hash_and_shared_camera_emits_once(tmp_path):
    path = tmp_path / 'wire.jpg'
    raw = b'\xff\xd8\xff\x00'
    path.write_bytes(raw)
    frame = replay.Frame(path, replay.digest(raw), len(raw))
    demo = object.__new__(replay.ResearchReplay)
    row = {'camera': 'CAM_W1', 'box': None}
    demo.arms = {'b1': ({}, [row]), 'n3-l': ({}, [row])}
    demo.frames = {(0, 'CAM_W1'): frame}
    payload = demo.at_tick(0, 'n3-l')
    assert payload['case_id'] == replay.CASE and len(payload['frames']) == 1
    assert payload['frames']['CAM_W1']['data_url'].startswith('data:image/jpeg;base64,')
    path.write_bytes(b'changed')
    assert demo.at_tick(0, 'n3-l')['frames'] == {'CAM_W1': {'status': 'MISSING'}}
    with pytest.raises(ValueError, match='RESEARCH_REQUEST_SCOPE'):
        demo.at_tick(150, 'n3-l')


def test_source_json_rejects_nonmatching_bytes(tmp_path):
    target = Path('source.json')
    raw = b'{"case":"E6-S03"}'
    (tmp_path / target).write_bytes(raw)
    assert replay.pinned_json(tmp_path, target.as_posix(), replay.digest(raw)) == {'case': 'E6-S03'}
    with pytest.raises(ValueError, match='RESEARCH_SOURCE_PIN_MISMATCH'):
        replay.pinned_json(tmp_path, target.as_posix(), '0' * 64)
