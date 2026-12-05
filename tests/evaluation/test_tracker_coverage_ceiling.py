"""Focused tests for the scoring-only display ceiling and exclusive funnel."""

import sys
from itertools import product
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/evaluation"
sys.path.insert(0, str(SCRIPTS))
import tracker_coverage_ceiling as audit  # noqa: E402

from amidst.evaluation import e3_scoring as scorer  # noqa: E402


def make_frame(tick, groups, hits, seed=()):
    bboxes = {"A": (0, 0, 20, 30), "B": (0, 0, 20, 50), "C": (0, 0, 20, 50)}
    members = tuple(tuple((cam, 1) for cam in group) for group in groups)
    return audit.Frame(
        tick,
        bool(hits),
        {(cam, 1): box for cam, box in bboxes.items()},
        frozenset((cam, 1) for cam in hits),
        members,
        seed,
    )


def test_camera_selection_sticks_then_prefers_taller_box_and_lexicographical_tie():
    f = make_frame(8, ["ACB"], "A")
    assert audit.camera_pick("A", f.members[0], f.boxes) == ("A", 1)
    assert audit.camera_pick(None, f.members[0], f.boxes) == ("B", 1)
    assert audit.camera_pick("C", f.members[0], f.boxes) == ("C", 1)


def test_seed_selection_uses_radius_and_breaks_ties_by_input_order():
    assert audit.best_seed_observation([{"xy": [1.5, 0]}, {"xy": [0, -1.5]}], [0, 0]) == (0,)
    assert audit.best_seed_observation([{"xy": [0, -1.51]}], [0, 0]) == ()
    assert audit.best_seed_observation([], [0, 0]) == ()


def test_sticky_camera_bound_may_switch_on_blind_tick_but_cannot_change_seed_choice():
    frames = [
        make_frame(0, ["A", "B"], "A"),
        make_frame(1, ["A", "B"], "B", (0,)),
        make_frame(2, ["B"], ""),
        make_frame(3, ["AB"], "B"),
        make_frame(4, ["AB"], "B"),
    ]
    assert audit.sticky_bound(frames, None) == 0
    assert audit.sticky_bound(frames, 1) == 2
    assert audit.sticky_bound(frames[:2] + frames[3:], 1) == 0


def test_dp_matches_exhaustive_action_choices():
    frames = [
        make_frame(0, ["A"], "A", (0,)),
        make_frame(1, ["AB", "C"], "B"),
        make_frame(2, ["CA", "B"], "B"),
        make_frame(3, ["BC"], "C"),
    ]
    scores = []
    choices = [(0,)] + [range(-1, len(f.members)) for f in frames[1:]]
    for sequence in product(*choices):
        score, prev = 0, None
        for frame, action in zip(frames, sequence, strict=True):
            if action >= 0:
                pick = audit.camera_pick(prev, frame.members[action], frame.boxes)
                score += pick in frame.hits
                prev = pick[0]
        scores.append(score)
    assert audit.sticky_bound(frames, 0) == max(scores)


def test_matching_box_is_scoreable_even_when_excluded_from_observations():
    gt = {"present": True, "gt_visible": ["A"], "gt_boxes": {"A": [0, 0, 40, 50]}}
    row = {
        "tick": 0,
        "dets": {"A": [{"bbox": [5, 5, 10, 15]}], "B": [{"bbox": [5, 5, 10, 15]}]},
        "cands": [
            {"camera_id": "A", "detection_id": "D1", "score": 1.0, "colors": [], "ground_xy": None}
        ],
    }
    f = audit.frame_for(scorer, gt, row, (100, 100), None)
    assert f.hits == {("A", 1)}
    assert not f.obs_hits


@pytest.mark.parametrize(
    ("phase", "klass", "position", "raw", "obs", "expected"),
    [
        ("NO_SEED", "LOST", False, True, True, "NO_SEED"),
        ("BEFORE_SEED", "LOST", False, True, True, "BEFORE_SEED"),
        ("POST_SEED", "CORRECT", True, False, False, "CORRECT_POSITION"),
        ("POST_SEED", "CORRECT", False, True, True, "CORRECT_BOX"),
        ("POST_SEED", "WRONG_CAMERA", False, False, False, "NO_CORRECT_FROZEN_DETECTION"),
        ("POST_SEED", "LOST", False, True, False, "NO_CORRECT_OBSERVATION_MEMBER"),
        ("POST_SEED", "WRONG_CAMERA", False, True, True, "WRONG_CAMERA"),
        ("POST_SEED", "WRONG_PERSON", False, True, True, "WRONG_PERSON"),
        ("POST_SEED", "LOST", False, True, True, "LOST"),
        ("POST_SEED", "MISLOCALIZED", True, True, True, "MISLOCALIZED"),
    ],
)
def test_mutually_exclusive_visible_funnel(phase, klass, position, raw, obs, expected):
    assert audit.split(phase, klass, position, raw, obs) == expected


def test_frozen_row_check_rejects_non_matching_digest():
    rows = {"case": [{"tick": 1}]}
    with pytest.raises(ValueError, match="row digest mismatch"):
        audit.checked_rows(rows, {"case": audit.ablation.sha([{"tick": 2}])}, "test")
