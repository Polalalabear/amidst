"""Test timing scoring with fabricated operator records only."""

import pytest

from scripts.verification.q1q3_score_timing_955 import (
    CLOCK_PROOFS,
    LIMIT_MS,
    ORDERS,
    SAFE_SHA,
    TASKS,
    analyze,
)

LABELS = {
    task: [{"camera_id": "CAM_W1", "range_us": window}] for task, (_, window) in TASKS.items()
}


def record(group, participant, outcomes, commit="1" * 40):
    attempts = []
    for order, ((task, mode), outcome) in enumerate(zip(ORDERS[group], outcomes, strict=True), 1):
        run_id, window = TASKS[task]
        clock_start, clock_sha = CLOCK_PROOFS[task]
        evidence = (
            {
                "camera_id": "CAM_W1" if outcome == "correct" else "CAM_W2",
                "source_time_us": window[0],
            }
            if outcome in {"correct", "incorrect"}
            else None
        )
        attempts.append(
            {
                "task_id": task,
                "run_id": run_id,
                "window_us": window,
                "condition": mode,
                "order": order,
                "outcome": "evidence" if evidence else outcome,
                "elapsed_ms": LIMIT_MS
                if outcome == "timeout"
                else 30_000
                if mode == "manual"
                else 12_000,
                "evidence": evidence,
                "preflight": {
                    "candidate_commit": commit,
                    "run_id": run_id,
                    "observed_run_id": run_id,
                    "clock_id": f"clock:{run_id}",
                    "clock_start": clock_start,
                    "observed_clock_start": clock_start,
                    "clock_sha256": clock_sha,
                    "mode": "RULE_ONLY",
                },
            }
        )
    return {
        "schema_version": "amidst.q1q3-human-timing.v1",
        "timing_protocol": "M955-v1",
        "safe_manifest_sha256": SAFE_SHA,
        "limit_ms": LIMIT_MS,
        "group": group,
        "candidate_commit": commit,
        "participant_id": participant,
        "attempts": attempts,
    }


def test_wrong_or_missing_time_does_not_count_as_fast_success():
    one = record("1", "0" * 16, ["correct", "incorrect"])
    result = analyze([one], LABELS)
    pair = result["participants"]["0" * 16]
    assert pair["both_correct_time"] is None
    assert pair["capped_time_to_correct"]["saved_ms"] == -90_000
    assert result["tasks"]["B1"]["assisted"]["correct_fraction"] == 0


def test_counts_correct_and_reports_technical_invalid_separately():
    one = record("2", "1" * 16, ["correct", "correct"])
    two = record("3", "2" * 16, ["technical_invalid", "timeout"])
    result = analyze([one, two], LABELS)
    assert result["both_correct_pairs"] == result["valid_capped_pairs"] == 1
    assert result["participants"]["1" * 16]["both_correct_time"]["saved_fraction"] == 0.6
    assert result["tasks"]["B1"]["manual"]["outcomes"] == {
        "correct": 1,
        "technical_invalid": 1,
    }


def test_results_from_another_product_commit_are_not_pooled():
    one = record("1", "1" * 16, ["not_found", "timeout"])
    two = record("2", "2" * 16, ["not_found", "timeout"], commit="2" * 40)
    with pytest.raises(ValueError, match="MIXED_CANDIDATE_EDITIONS"):
        analyze([one, two], LABELS)


def test_preflight_absent_or_wrong_run_is_technical_invalid():
    one = record("1", "0" * 16, ["correct", "correct"])
    one["attempts"][0]["preflight"]["observed_run_id"] = "B-05"
    del one["attempts"][1]["preflight"]
    result = analyze([one], LABELS)
    rows = result["participants"]["0" * 16]["attempts"]
    assert all(row["invalid_reason"] == "UNVERIFIED_RUN_SCOPE" for row in rows)
    assert result["both_correct_pairs"] == result["valid_capped_pairs"] == 0
