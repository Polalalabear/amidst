from scripts.evaluation.tracker_q5_display_confirmation import confirm_display, criteria, shown_camera


def rows(cameras):
    return [
        {'tick': tick, 'tracking': {
            'state': 'TRACKING' if camera else 'LOST',
            'active_cam': camera, 'lost_ticks': 0 if camera else 1,
            'est_xy': [tick, 0] if camera else None, 'box': [tick, 1, tick + 3, 4] if camera else None,
        }}
        for tick, camera in enumerate(cameras)
    ]


def cameras(rows):
    return [shown_camera(row) for row in rows]


def test_confirmation_is_causal_and_does_not_reuse_an_old_box():
    raw = rows(['A', 'B', 'B', 'A', 'B', 'B', 'B'])
    filtered, count = confirm_display(raw, 3, None)
    assert cameras(filtered) == ['A', None, None, 'A', None, None, 'B']
    assert filtered[1]['tracking']['box'] is None
    assert filtered[-1]['tracking']['box'] == raw[-1]['tracking']['box']
    assert confirm_display(raw[:3], 3, None)[0] == filtered[:3]
    assert cameras(raw) == ['A', 'B', 'B', 'A', 'B', 'B', 'B']
    assert count == {'suppressed_ticks': 4, 'confirmed_changes': 1, 'gap_bypasses': 0}


def test_confirmation_resets_when_another_camera_or_empty_row_interrupts():
    filtered, _ = confirm_display(rows(['A', 'B', 'C', None, 'C', 'C']), 2, None)
    assert cameras(filtered) == ['A', None, None, None, None, 'C']


def test_source_clock_gap_cannot_count_toward_confirmation():
    raw = rows(['A', 'B', 'B', 'B'])
    raw[2]['tick'] = 3
    raw[3]['tick'] = 4
    assert cameras(confirm_display(raw, 2, None)[0]) == ['A', None, None, 'B']


def test_gap_bypass_uses_only_consecutive_original_empty_frames():
    filtered, count = confirm_display(rows(['A', None, 'B', None, 'C', None, None, 'D']), 2, 2)
    assert cameras(filtered) == ['A', None, None, None, None, None, None, 'D']
    assert count == {'suppressed_ticks': 2, 'confirmed_changes': 1, 'gap_bypasses': 1}


def test_gates_enforce_extra_moves_and_counts_and_two_point_follow_margin():
    old = {'extra_moves_in_switch_windows': 10, 'reacquire_status': {'HIT': 21}, 'switch_status': {'HIT': 8}}
    new = {**old, 'extra_moves_in_switch_windows': 8}
    tracking = {'known_ticks': 200, 'visible_ticks': 100, 'correct_ticks': 75, 'whole_wrong_lock_ticks': 30}
    at_margin = {**tracking, 'correct_ticks': 73, 'whole_wrong_lock_ticks': 29}
    assert all(criteria(old, new, tracking, at_margin).values())
    smaller = {**new, 'reacquire_status': {'HIT': 20}, 'switch_status': {'HIT': 7}}
    worse = {**tracking, 'correct_ticks': 72, 'whole_wrong_lock_ticks': 31}
    gates = criteria(old, smaller, tracking, worse)
    assert [key for key, passed in gates.items() if passed] == ['fewer_extra_moves']
