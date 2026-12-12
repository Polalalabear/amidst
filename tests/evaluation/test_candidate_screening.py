import pytest

from amidst.evaluation.candidate_screening import Candidate, shortlist

GROUP = (Candidate(.6, .25, 1), Candidate(.3, 4, 2), Candidate(.1, 1, 1))


def typed(*letters):
    choices = iter(letters)

    def run(state, questions):
        assert set(state) == {"task", "options"}
        assert "appearance" in questions["pick"]["criteria"]["A"]
        return {"answers": {"pick": {"choice": next(choices)}}}
    return run


def test_indices_and_stability():
    assert shortlist(GROUP, "all") == (0, 1, 2)
    assert shortlist(GROUP, "tracker") == (0,)
    assert shortlist(GROUP, "reid") == (1,)
    assert shortlist(GROUP, "reid2") == (1, 2)
    assert shortlist(GROUP, "laya", system_one=typed("A")) == (0,)
    assert shortlist(GROUP, "reversed", system_one=typed("A")) == (2,)
    assert shortlist(GROUP, "stable", system_one=typed("A", "A")) == (0, 1, 2)
    assert shortlist(GROUP, "stable", system_one=typed("A", "C")) == (0,)


def test_abstention_keeps_the_candidate_pool():
    assert shortlist((), "laya") == ()
    assert shortlist(GROUP[:1], "laya") == (0,)
    for run in (typed("C"), typed(None), lambda *_: {}):
        assert shortlist(GROUP[:2], "laya", system_one=run) == (0, 1)
    with pytest.raises(ValueError):
        shortlist(GROUP, "laya")
    with pytest.raises(ValueError):
        shortlist(GROUP * 2, "all")


@pytest.mark.parametrize("values", [(1.1, 1, 1), (0, float("nan"), 1), (1, -1, 2), (1, 1, 0)])
def test_malformed_candidates(values):
    with pytest.raises(ValueError):
        Candidate(*values)


def test_adaptive_shortlist_threshold_ties_and_zero():
    assert shortlist(GROUP, "adaptive", ratio=4) == (1,)
    assert shortlist(GROUP, "adaptive", ratio=4.01) == (1, 2)
    assert shortlist((GROUP[2], GROUP[2]), "adaptive") == (0, 1)
    assert shortlist((Candidate(.5, 0, 1), GROUP[2]), "adaptive") == (1, 0)
    for invalid in (1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            shortlist(GROUP, "adaptive", ratio=invalid)
