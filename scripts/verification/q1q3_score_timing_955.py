"""Score anonymous #955 timing records against a separately frozen reference."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from statistics import median

SAFE_SHA = "0900d151e4e3360741f51d47f3d1a532db31e69818d1c8b1a325495a48bd413d"
LIMIT_MS = 120_000
STEP_US = 200_000
CAMERAS = {
    "CAM_BRANCH",
    "CAM_ENTRY",
    "CAM_EXT_CAR",
    "CAM_EXT_CLEAR",
    "CAM_R101_IN",
    "CAM_W1",
    "CAM_W2",
    "CAM_WIDE",
}
TASKS = {
    "A3": ("r004-4actor-natural-walk-eightcam-20261114-a4-1", [10_000_000, 20_000_000]),
    "B1": ("r004-4actor-natural-walk-eightcam-20261114-b4-1", [0, 10_000_000]),
}
CLOCK_PROOFS = {
    "A3": ("14:00:00", "07a589ed9a69e30eaa66d6c186297421d5ac48db8e38ed2546f929b3223271f0"),
    "B1": ("14:10:00", "a79da1574a82472fcfb6ad875a78cedabddb1f1396ecfdb77bcc99296c8ca846"),
}
ORDERS = {
    "1": [("A3", "manual"), ("B1", "assisted")],
    "2": [("A3", "assisted"), ("B1", "manual")],
    "3": [("B1", "manual"), ("A3", "assisted")],
    "4": [("B1", "assisted"), ("A3", "manual")],
}
OUTCOMES = {"evidence", "not_found", "timeout", "technical_invalid"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def in_window(stamp, window):
    return type(stamp) is int and stamp % STEP_US == 0 and window[0] <= stamp < window[1]


def references(document):
    require(
        document["schema_version"] == "amidst.q1q3-human-reference.v1"
        and document["safe_manifest_sha256"] == SAFE_SHA
        and set(document["tasks"]) == set(TASKS),
        "REFERENCE_SCOPE_MISMATCH",
    )
    result = {}
    for task, row in document["tasks"].items():
        run_id, window = TASKS[task]
        require(
            row["run_id"] == run_id
            and row["window_us"] == window
            and row["independent_review_complete"] is True,
            "REFERENCE_NOT_READY",
        )
        spans = row["positive_ranges"]
        require(bool(spans), "REFERENCE_NO_POSITIVE_EVIDENCE")
        for span in spans:
            start, end = span["range_us"]
            require(
                span["camera_id"] in CAMERAS
                and in_window(start, window)
                and type(end) is int
                and end % STEP_US == 0
                and start < end <= window[1],
                "INVALID_REFERENCE_RANGE",
            )
        result[task] = spans
    return result


def verified_scope(row, commit):
    scope = row.get("preflight")
    if not isinstance(scope, dict):
        return False
    run_id = TASKS[row["task_id"]][0]
    clock_start, clock_sha = CLOCK_PROOFS[row["task_id"]]
    expected = {
        "candidate_commit": commit,
        "run_id": run_id,
        "observed_run_id": run_id,
        "clock_id": f"clock:{run_id}",
        "clock_start": clock_start,
        "observed_clock_start": clock_start,
        "clock_sha256": clock_sha,
        "mode": "RULE_ONLY",
    }
    return all(scope.get(key) == value for key, value in expected.items())


def score_attempt(row, labels, commit):
    extent = TASKS[row["task_id"]]
    time, outcome, evidence = row["elapsed_ms"], row["outcome"], row["evidence"]
    require(
        (row["run_id"], row["window_us"]) == extent
        and type(time) is int
        and 0 <= time <= LIMIT_MS
        and outcome in OUTCOMES,
        "INVALID_ATTEMPT",
    )
    require(
        (outcome == "evidence") == (evidence is not None)
        and (outcome != "timeout" or time == LIMIT_MS),
        "INVALID_ATTEMPT_OUTCOME",
    )
    if not verified_scope(row, commit):
        return dict(row, judged_outcome="technical_invalid", invalid_reason="UNVERIFIED_RUN_SCOPE")
    if evidence is not None:
        stamp, camera = evidence["source_time_us"], evidence["camera_id"]
        require(camera in CAMERAS and in_window(stamp, extent[1]), "INVALID_ATTEMPT_EVIDENCE")
        correct = any(
            camera == label["camera_id"] and label["range_us"][0] <= stamp < label["range_us"][1]
            for label in labels
        )
        outcome = "correct" if correct else "incorrect"
    return dict(row, judged_outcome=outcome)


def group_summary(rows):
    valid = [row for row in rows if row["judged_outcome"] != "technical_invalid"]
    correct = [row["elapsed_ms"] for row in valid if row["judged_outcome"] == "correct"]
    capped = [
        row["elapsed_ms"] if row["judged_outcome"] == "correct" else LIMIT_MS for row in valid
    ]
    return {
        "outcomes": dict(Counter(row["judged_outcome"] for row in rows)),
        "valid_attempts": len(valid),
        "correct_attempts": len(correct),
        "correct_fraction": len(correct) / len(valid) if valid else None,
        "median_correct_ms": median(correct) if correct else None,
        "median_capped_time_to_correct_ms": median(capped) if capped else None,
    }


def savings(manual, assisted):
    return {
        "manual_ms": manual,
        "assisted_ms": assisted,
        "saved_ms": manual - assisted,
        "saved_fraction": (manual - assisted) / manual if manual else None,
    }


def person_comparison(attempts):
    by_arm = {row["condition"]: row for row in attempts}
    both_correct = all(row["judged_outcome"] == "correct" for row in attempts)
    both_valid = all(row["judged_outcome"] != "technical_invalid" for row in attempts)
    raw = [by_arm[condition]["elapsed_ms"] for condition in ("manual", "assisted")]
    capped = [
        by_arm[condition]["elapsed_ms"]
        if by_arm[condition]["judged_outcome"] == "correct"
        else LIMIT_MS
        for condition in ("manual", "assisted")
    ]
    return {
        "both_correct_time": savings(*raw) if both_correct else None,
        "capped_time_to_correct": savings(*capped) if both_valid else None,
    }


def analyze(records, labels):
    participants = {}
    edition = None
    cohorts = Counter()
    for record in records:
        user = record["participant_id"]
        commit = record["candidate_commit"]
        group = record["group"]
        require(
            record["schema_version"] == "amidst.q1q3-human-timing.v1"
            and record["timing_protocol"] == "M955-v1"
            and record["limit_ms"] == LIMIT_MS
            and record["safe_manifest_sha256"] == SAFE_SHA
            and re.fullmatch("[0-9a-f]{16}", user)
            and re.fullmatch("[0-9a-f]{40}", commit)
            and user not in participants
            and group in ORDERS,
            "INVALID_RECORD",
        )
        edition = edition or commit
        require(edition == commit, "MIXED_CANDIDATE_EDITIONS")
        attempts = record["attempts"]
        require(
            [(row["task_id"], row["condition"]) for row in attempts] == ORDERS[group]
            and [row["order"] for row in attempts] == [1, 2],
            "INVALID_ATTEMPT_ORDER",
        )
        judged = [score_attempt(row, labels[row["task_id"]], commit) for row in attempts]
        participants[user] = {"group": group, "attempts": judged, **person_comparison(judged)}
        cohorts[group] += 1

    rows = [row for person in participants.values() for row in person["attempts"]]
    tasks = {}
    for task in TASKS:
        groups = {
            condition: group_summary(
                [r for r in rows if r["task_id"] == task and r["condition"] == condition]
            )
            for condition in ("manual", "assisted")
        }
        manual, assisted = (groups[method]["median_correct_ms"] for method in groups)
        groups["median_correct_time_comparison"] = (
            savings(manual, assisted) if manual is not None and assisted is not None else None
        )
        tasks[task] = groups
    return {
        "schema_version": "amidst.q1q3-human-timing-score.v1",
        "manual_baseline": "M955-v1",
        "candidate_commit": edition,
        "safe_manifest_sha256": SAFE_SHA,
        "status": "DESCRIPTIVE_PILOT" if rows else "UNKNOWN_NO_HUMAN_RECORDS",
        "participant_count": len(participants),
        "cohorts": dict(cohorts),
        "both_correct_pairs": sum(
            p["both_correct_time"] is not None for p in participants.values()
        ),
        "valid_capped_pairs": sum(
            p["capped_time_to_correct"] is not None for p in participants.values()
        ),
        "participants": participants,
        "tasks": tasks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--reference-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("records", nargs="+", type=Path)
    args = parser.parse_args()
    raw = args.reference.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.reference_sha256:
        parser.error("reference SHA-256 mismatch")
    labels = references(json.loads(raw))
    result = analyze([json.loads(path.read_bytes()) for path in args.records], labels)
    result["reference_sha256"] = args.reference_sha256
    with args.out.open("x", encoding="utf-8") as target:
        json.dump(result, target, indent=2, ensure_ascii=False)
        target.write("\n")


if __name__ == "__main__":
    main()
