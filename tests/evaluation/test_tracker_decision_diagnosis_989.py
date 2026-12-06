"""The tracking audit keeps frozen output, scores and sampled counterfactuals distinct."""

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/evaluation"
sys.path.insert(0, str(SCRIPTS))
import tracker_decision_diagnosis_989 as audit  # noqa: E402


def candidate(p, label, *, correct_member=False, without_dt=None, key="A:D1"):
    return {
        "p": p,
        "p_without_current_dt": p if without_dt is None else without_dt,
        "has_correct_member": correct_member,
        "scorer_class": label,
        "members": [key],
    }


def test_threshold_abstention_does_not_imply_wrong_ranking():
    candidates = [candidate(0.199, "CORRECT", correct_member=True), candidate(0.12, "WRONG_CAMERA")]
    decision = audit.explain_decision("LOST", candidates, None, False)
    assert decision.primary == "DISPLAY_THRESHOLD"
    assert decision.top_class == "CORRECT"
    assert decision.policy_correct == 1
    assert decision.policy_correct_at_threshold == 0


def test_selected_member_priority_preserves_coexisting_alternative():
    candidates = [
        candidate(0.51, "WRONG_PERSON", correct_member=True),
        candidate(0.31, "CORRECT", correct_member=True),
    ]
    decision = audit.explain_decision("WRONG_PERSON", candidates, 0, False)
    assert decision.primary == "MEMBER_SELECTION"
    assert decision.policy_correct == decision.policy_correct_at_threshold == 1


def test_ranked_out_correct_candidate_may_clear_or_miss_display_threshold():
    candidates = [
        candidate(0.51, "WRONG_PERSON", without_dt=0.1),
        candidate(0.15, "CORRECT", correct_member=True, without_dt=0.45),
    ]
    decision = audit.explain_decision("WRONG_PERSON", candidates, 0, False)
    assert decision.primary == "OBSERVATION_RANKING"
    assert decision.policy_correct == 1
    assert decision.policy_correct_at_threshold == 0
    assert decision.without_current_dt == "CORRECT"


@pytest.mark.parametrize("selected,p", [(0, 0.199), (1, 0.49), (None, 0.20)])
def test_inconsistent_association_trace_rejected(selected, p):
    candidates = [candidate(p, "WRONG_CAMERA"), candidate(0.20, "WRONG_CAMERA")]
    with pytest.raises(ValueError, match="(argmax|abstention)"):
        audit.explain_decision("WRONG_CAMERA", candidates, selected, False)


def test_seed_uses_a_different_decision_path():
    obs = [candidate(None, "WRONG_PERSON"), candidate(None, "CORRECT", correct_member=True)]
    assert audit.explain_decision("WRONG_PERSON", obs, 0, True).primary == "SEED_OBSERVATION"


def test_question_gate_uses_probabilities_before_current_tick_evidence():
    candidates = [
        candidate(0.49, "CORRECT", correct_member=True),
        candidate(0.40, "WRONG_CAMERA", key="B:D1"),
    ]
    trace = {"query_probs": [0.01, 0.45], "queries": []}
    assert audit.question_gate(trace, candidates) == "CORRECT_OBSERVATION_BELOW_QUERY_THRESHOLD"
    trace["query_probs"] = [0.02, 0.45]
    assert audit.question_gate(trace, candidates) == "CORRECT_OBSERVATION_OUTSIDE_QUERY_TOP_K"
    trace["queries"] = [{"members": ["A:D1"], "status": "ANSWERED"}]
    assert audit.question_gate(trace, candidates) == "ANSWERED"


def test_receipt_binds_probabilities_when_rows_are_unchanged(tmp_path, monkeypatch):
    path = tmp_path / "replay.json"
    frozen = {
        "schema": audit.SCHEMA,
        "gt_read": False,
        "cases": {"mock": {"rows": [{"tick": 1}], "trace": [{"p": 0.25}]}},
    }
    path.write_bytes(audit.N.dump_bytes(frozen) + b"\n")
    monkeypatch.setattr(audit, "INFERENCE_SHA", audit.N.sha_bytes(path.read_bytes()))
    assert audit.read_receipted_replay(path) == frozen

    path.write_bytes(path.read_bytes().replace(b"0.25", b"0.19"))
    with pytest.raises(SystemExit, match="PIN_MISMATCH"):
        audit.read_receipted_replay(path)


def test_without_dt_pairing_uses_baseline_buckets_and_case_tick_keys(monkeypatch):
    monkeypatch.setattr(audit, "FAILURES", {"LOST": 1, "WRONG_CAMERA": 1})
    baseline = {
        ("E3-A1", 55): {"funnel_bucket": "LOST"},
        ("E6-S03", 55): {"funnel_bucket": "WRONG_CAMERA"},
        ("E6-S03", 56): {"funnel_bucket": "NO_CORRECT_OBSERVATION_MEMBER"},
    }
    without_dt = {
        ("E6-S03", 56): {"scorer_class": "CORRECT"},
        ("E6-S03", 55): {"scorer_class": "WRONG_PERSON"},
        ("E3-A1", 55): {"scorer_class": "CORRECT"},
    }
    assert audit.pair_without_dt(baseline, without_dt) == {
        "LOST": {"correct": 1, "total": 1},
        "WRONG_CAMERA": {"correct": 0, "total": 1},
    }

    del without_dt["E3-A1", 55]
    with pytest.raises(ValueError, match="different case/tick coverage"):
        audit.pair_without_dt(baseline, without_dt)
