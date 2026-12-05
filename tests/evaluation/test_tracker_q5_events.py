import pytest

from amidst.evaluation import e3_scoring as scorer
from scripts.evaluation.tracker_q5_events import (
    Anchor,
    display_changes,
    event_window,
    frozen_anchors,
    score_window,
)


def anchor(kind='reappear', tick=3):
    return Anchor('e', 'c', kind, tick, 'EVENT')


def visible(*cameras):
    return frozenset(cameras)


def tick(k, camera, cameras=(), box=None, body=(0, 0, 10, 10)):
    return scorer.Tick(k * 200_000, camera, (box,) if box else (), visible(*cameras), body)


def test_display_changes_ignore_initial_acquisition_and_same_camera_return():
    assert display_changes({0: None, 1: 'A', 2: None, 3: 'A', 4: None, 5: 'B', 6: 'C'}) == {
        5: ('A', 'B'), 6: ('B', 'C'),
    }


def test_frozen_anchors_follow_e6_detector_kind_and_require_unique_index_match():
    p = {'case_id': 'c', 'tick': 3, 'type': 'CAMERA_HANDOFF', 'base_id': 'id'}
    catalog = {'formal_cases': [{'case_id': 'c', 'actual_decision_points': [
        {'type': p['type'], 'tick': p['tick'], 'placement': 'GT_DETECTOR_handoff'},
        {'type': 'OUTDOOR_REACQUIRE', 'tick': 20, 'placement': 'GT_DETECTOR_visible'},
    ]}]}
    assert frozen_anchors([p], [], catalog) == {
        'c': [Anchor('id', 'c', 'handoff', 3, 'CAMERA_HANDOFF')],
    }
    with pytest.raises(ValueError, match='T5_NOT_IN_E8_INDEX'):
        frozen_anchors([], [], catalog)
    with pytest.raises(ValueError, match='E8_INDEX_DUPLICATE_ANCHOR'):
        frozen_anchors([p, p], [], catalog)


def test_handoff_uses_established_exiting_camera_even_in_overlap():
    gt = {k: visible('A', 'B') if k == 10 else visible('A') for k in range(11)}
    gt[11] = visible('B')
    event = event_window(anchor('handoff', tick=11), 26, gt, set(gt))
    assert event.origins == visible('A')
    assert event.destinations == visible('B')
    assert event.requires_switch and event.gap_ticks == 0 and event.unknown is None


def test_switch_matches_once_and_recovery_waits_for_correct_target():
    gt = {0: visible('A'), 1: visible(), 2: visible()}
    gt.update({k: visible('B') for k in range(3, 19)})
    event = event_window(anchor(), 18, gt, set(gt))
    assert event.requires_switch and event.gap_ticks == 2
    scored = {k: tick(k, None, cams) for k, cams in gt.items()}
    scored.update({0: tick(0, 'A', ('A',)), 3: tick(3, 'B', ('B',), (20, 20, 30, 30)),
                   4: tick(4, 'C', ('B',)), 5: tick(5, 'B', ('B',), (0, 0, 10, 10))})
    changes = display_changes({k: t.shown_camera for k, t in scored.items()})
    result = score_window(event, scored, gt, changes, scorer)
    assert (result['camera_tick'], result['switch_tick'], result['extra_moves']) == (3, 3, 2)
    assert (result['reacquire'], result['reacquire_tick'], result['reacquire_box_tick']) == ('HIT', 5, 5)


@pytest.mark.parametrize('prior_camera,status', [(None, 'MISSED'), ('B', 'ALREADY_AT_DESTINATION')])
def test_initial_display_is_not_prepositioned(prior_camera, status):
    gt = {0: visible('A'), 1: visible(), 2: visible()}
    gt.update({k: visible('B') for k in range(3, 19)})
    event = event_window(anchor(), 18, gt, set(gt))
    scored = {k: tick(k, prior_camera if k < 3 else 'B', cams) for k, cams in gt.items()}
    changes = display_changes({k: t.shown_camera for k, t in scored.items()})
    result = score_window(event, scored, gt, changes, scorer)
    assert (result['camera_tick'], result['switch']) == (3, status)
    assert result['switch_tick'] is None


def test_missing_gt_body_and_short_window_separate_unknown_and_censoring():
    gt = {0: visible('A'), 1: visible(), 2: visible(), 3: visible('A'), 4: visible('A')}
    event = event_window(anchor(), 4, gt, set(gt))
    assert event.shortened and not event.requires_switch
    scored = {k: tick(k, None, cams) for k, cams in gt.items()}
    assert score_window(event, scored, gt, {}, scorer)['reacquire'] == 'CENSORED'
    scored[4] = tick(4, 'A', ('A',), (0, 0, 10, 10), body=None)
    assert score_window(event, scored, gt, {}, scorer)['reacquire'] == 'UNKNOWN'
