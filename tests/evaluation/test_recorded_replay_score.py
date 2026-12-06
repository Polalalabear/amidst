"""Focused scorer regression checks with synthetic boxes and clocks."""
from copy import deepcopy

import pytest

from scripts.evaluation.recorded_replay.score import classify, compact, digest, score, target_visibility


def tiny_input():
    cameras = ['C0', 'C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'CAM_ENTRY']
    sha_by_cam = {camera: digest(camera.encode()) for camera in cameras}
    rgb_pin = digest(compact({camera: [sha_by_cam[camera]] for camera in cameras}))
    grid_rows = [
        {
            'camera': camera, 'tick_index': 0, 'rgb_sha256': sha_by_cam[camera],
            'visibility': 'VISIBLE' if camera == 'C0' else 'NOT_VISIBLE_AT_THRESHOLD',
            'body_boxes': {}, 'pixel_support': {},
        }
        for camera in cameras
    ]
    labels = {'meta': {'clock_id': 'tiny', 'duration_us': 200_000, 'rgb_pins_sha256': rgb_pin}, 'rows': grid_rows}
    box = [1, 2, 3, 4]
    shown = {
        'active_camera_id': 'C0', 'lock_state': 'ON_CAMERA',
        'timestamp_us': 0, 'tick_index': 0, 'frame_index': 0,
        'frame_rgb_file_sha256': sha_by_cam['C0'], 'bbox_xyxy': box,
        'box_timestamp_us': 0, 'box_camera_id': 'C0', 'stale': False,
        'detection_id': 'obs:tiny:0:0',
    }
    trace = {
        'rows': [shown], 'rgb_frames_manifest_sha256': rgb_pin,
        'duration_us': 200_000, 'interval_us': 200_000, 'clock_id': 'tiny',
        'camera_geometry': {camera: {'width': 8, 'height': 8} for camera in cameras},
    }
    observations = {'obs:tiny:0:0': ('C0', 0, sha_by_cam['C0'], box)}
    review_key = compact([sha_by_cam['C0'], 'obs:tiny:0:0', box])
    reviewed = {review_key: {'camera': 'C0', 'tick_index': 0, 'actor': 'T'}}
    return labels, trace, reviewed, observations


def test_exact_grid_box_and_review_are_required():
    labels, trace, reviewed, observations = tiny_input()
    outcome = score(labels, trace, reviewed, observations, require_review=True)
    assert outcome['all8']['summary']['follow_ticks'] == 1
    assert outcome['tracking7']['summary'] == outcome['all8']['summary']
    cropped = deepcopy(labels)
    cropped['rows'].pop()
    with pytest.raises(ValueError, match='exact eight-camera frame grid'):
        score(cropped, trace, reviewed, observations, require_review=True)
    mutated = deepcopy(trace)
    mutated['rows'][0]['bbox_xyxy'] = [0, 2, 3, 4]
    with pytest.raises(ValueError, match='indexed box'):
        score(labels, mutated, reviewed, observations, require_review=True)
    with pytest.raises(ValueError, match='visual annotation'):
        score(labels, trace, {}, observations, require_review=True)


def test_target_below_threshold_does_not_become_wrong_actor():
    labels, trace, reviewed, _ = tiny_input()
    grid = {(row['camera'], 0): row for row in labels['rows']}
    grid['C0', 0]['visibility'] = 'NOT_VISIBLE_AT_THRESHOLD'
    result = classify(trace['rows'][0], grid, list(trace['camera_geometry']), reviewed)
    assert result['classification'] == 'TARGET_BELOW_VISIBILITY_THRESHOLD'
    assert result['reviewed_actor'] == 'T'


def test_shared_red_requires_uncertainty_instead_of_false_blind():
    row = {'body_inside_fraction': 0.75, 'exclusive_red': 10, 'shared_red': 6}
    assert target_visibility(row) == 'UNKNOWN_OVERLAP'
    assert target_visibility({**row, 'exclusive_red': 15}) == 'VISIBLE'
    assert target_visibility({**row, 'shared_red': 4}) == 'NOT_VISIBLE_AT_THRESHOLD'
