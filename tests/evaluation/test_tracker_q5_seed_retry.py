import pytest

from scripts.evaluation import tracker_q5_seed_retry as trial


def rows(groups_by_tick, *, acq=None):
    observations, baseline = [], []
    for k, groups in groups_by_tick:
        observations.append({'tick': k, 'groups': groups})
        state = 'TRACKING' if k == acq else 'NEEDS_PICK'
        events = [{'type': 'ACQUIRE', 'detail': {'by': 'USER_PICK'}}] if k == acq else []
        baseline.append({'tick': k, 'tracking': {'est_xy': [0.0, 0.0], 'state': state}, 'events': events})
    return observations, baseline


def group(x):
    return {'est_xy': [x, 0.0], 'cam': 'CAM_W1'}


@pytest.fixture(autouse=True)
def frozen_groups(monkeypatch):
    monkeypatch.setattr(trial, 'source_groups', lambda row, tracker: row['groups'])


def test_retry_resets_on_multiple_groups_clock_gap_and_displacement():
    observations, baseline = rows([
        (0, [group(0), group(7)]), (1, [group(0)]), (2, [group(0), group(1)]),
        (3, [group(0)]), (5, [group(0)]), (6, [group(3)]), (7, [group(3)]), (8, [group(3)]),
    ])
    result = trial.retry_seed(observations, baseline, None)
    assert result['groups_at_entry'] == 2
    assert result['max_streak'] == 3
    assert [g['tick'] for g in result['candidate_streak']] == [6, 7, 8]


def test_retry_has_no_lookahead_and_original_pick_has_priority():
    observations, baseline = rows([
        (0, [group(0), group(7)]), (1, [group(0)]), (2, [group(0)]), (3, [group(0)]),
    ])
    assert 'candidate_streak' not in trial.retry_seed(observations[:-1], baseline[:-1], None)
    picked_obs, picked = rows([(r['tick'], r['groups']) for r in observations], acq=3)
    decision = trial.retry_seed(picked_obs, picked, None)
    assert decision['original_acquire_tick'] == 3
    assert 'candidate_streak' not in decision


def test_searching_does_not_enable_retry():
    observations, baseline = rows([(0, [group(0)]), (1, [group(0)]), (2, [group(0)])])
    for row in baseline:
        row['tracking']['state'] = 'SEARCHING'
    assert trial.retry_seed(observations, baseline, None)['entered_needs_pick'] is None


def test_return_bottlenecks_include_cases_with_no_switch_requirement():
    events = [{'arms': {'x': {'reacquire': verdict, 'reappear_camera_tick': tick}}}
              for verdict, tick in [('HIT', 3), ('NOT_RECOVERED', 4), ('NOT_RECOVERED', None),
                                    ('UNKNOWN', None), ('NOT_APPLICABLE', None)]]
    assert trial.reacquire_bottlenecks(events, 'x') == {
        'reacquired': 1, 'reached_destination_without_target': 1,
        'no_destination_display': 1, 'unknown_or_censored': 1,
    }
