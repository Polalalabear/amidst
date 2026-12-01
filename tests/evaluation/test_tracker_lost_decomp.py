"""#885 counter-examples for the descriptive LOST decomposition (scripts/evaluation/tracker_lost_decomp.py). Synthetic data only."""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import tracker_lost_decomp as D  # noqa: E402

K1, K2, KO = ('CAM_A:D1',), ('CAM_B:D1',), ('CAM_C:D1',)


def asked(p: dict) -> dict:
    return {'state': 'ASKED', 'p': p}


def test_a_two_target_observations_each_below_min_p_are_below_min_p():
    # each target observation has p_T 0.012 < 0.02 on its own; their sum 0.024 must not make them candidates
    trace = asked({K1: 0.012, K2: 0.012, KO: 0.9})
    assert D.question_reason(5, {K1, K2}, trace, []) == 'BELOW_MIN_P'


def test_b_not_cached_is_not_asked_still_below():
    trace = asked({K1: 0.4, KO: 0.5})
    q = [{'t_e': 5, 'members': list(K1), 'status': 'NOT_CACHED', 'p_T': 0.4}]
    assert D.question_reason(5, {K1}, trace, q) == 'NOT_CACHED'


def test_answer_arriving_later_is_pending_and_applied_answer_is_still_below():
    trace = asked({K1: 0.4})
    late = [{'t_e': 5, 'members': list(K1), 'status': 'ANSWERED', 't_a': 40, 'p_T': 0.4}]
    now = [{'t_e': 5, 'members': list(K1), 'status': 'ANSWERED', 't_a': 5, 'p_T': 0.4}]
    assert D.question_reason(5, {K1}, trace, late) == 'ANSWER_PENDING'
    assert D.question_reason(5, {K1}, trace, now) == 'ASKED_STILL_BELOW'


def test_too_small_does_not_hide_an_answered_target_observation():
    trace = asked({K1: 0.3, K2: 0.3})
    q = [{'t_e': 5, 'members': list(K1), 'status': 'TOO_SMALL', 'p_T': 0.3},
         {'t_e': 5, 'members': list(K2), 'status': 'ANSWERED', 't_a': 5, 'p_T': 0.3}]
    assert D.question_reason(5, {K1, K2}, trace, q) == 'ASKED_STILL_BELOW'


def test_not_top3_and_ambiguous_skip_and_between_questions():
    trace = asked({K1: 0.03, ('X:D1',): 0.5, ('X:D2',): 0.4, ('X:D3',): 0.3})
    assert D.question_reason(5, {K1}, trace, []) == 'NOT_TOP3'
    assert D.question_reason(5, {K1}, {'state': 'SKIPPED_AMBIGUOUS', 'p': {K1: 0.4}}, []) == 'NOT_ASKED_AMBIGUOUS'
    assert D.question_reason(6, {K1}, trace, []) == 'BETWEEN_QUESTIONS'


def obs(*members):
    return {'xy': [0.0, 0.0], 'color': 'red',
            'members': [{'camera_id': c, 'detection_id': d, 'score': 0.5, 'ground_xy': [0.0, 0.0]}
                        for c, d in (m.split(':') for m in members)]}


def test_c_non_target_members_do_not_make_a_same_camera_split():
    # target boxes on CAM_A and CAM_B, each merged with a different non-target box of CAM_C
    tdets = {'CAM_A:D1', 'CAM_B:D1'}
    obs_t = [obs('CAM_A:D1', 'CAM_C:D1'), obs('CAM_B:D1', 'CAM_C:D2')]
    assert D.split_kind(obs_t, tdets) == 'SPLIT_CROSS'
    assert D.target_cameras(obs('CAM_A:D1', 'CAM_C:D1'), tdets) == ['CAM_A']


def test_same_camera_target_duplicates_are_a_same_camera_split():
    tdets = {'CAM_A:D1', 'CAM_A:D2'}
    assert D.split_kind([obs('CAM_A:D1'), obs('CAM_A:D2', 'CAM_B:D1')], tdets) == 'SPLIT_SAME_CAM'


def test_d_total_mismatch_fails():
    D.check_total(Counter({'NOT_DETECTED': 2, 'BETWEEN_QUESTIONS': 3}), 5)
    with pytest.raises(SystemExit, match='LOST_REASON_TOTAL_MISMATCH'):
        D.check_total(Counter({'NOT_DETECTED': 2, 'BETWEEN_QUESTIONS': 3}), 6)
