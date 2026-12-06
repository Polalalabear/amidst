"""Replay #962's Spotlight counterexamples without changing the product or #955 inputs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.verification.q1q3_search_efficiency import (  # noqa: E402
    OFFLINE_SESSION,
    PLAN,
    PRODUCT_BASE,
    ROOT,
    UI_MODEL,
    SourceTrace,
    evaluate,
    file_sha256,
    load_demo,
    report_request,
    request_semantics,
    workbench,
)

CASES = ROOT / "configs/evaluation/q1q3_spotlight_regression_962.json"
CLOCK_SCOPE_ERRORS = {
    "OUT_OF_RANGE": "OUTSIDE_RECORDING",
    "TIME_SCOPE_PARTIAL": "PARTIAL_RECORDING",
}
MICROSECOND = timedelta(microseconds=1)
COMPARE_FIELDS = ("ranked_result_count", "observed_result_count", "playback_start_us")


def coverage_outcome(measurement):
    if measurement is None:
        return "UNMEASURED"
    if not measurement["source_frames"]:
        return "NO_SAMPLE_CELLS"
    if measurement["not_inferred_or_missing_frames"]:
        return "INCOMPLETE_INFERRED_GRID"
    return "INFERRED_GRID_COMPLETE"


def evidence_outcome(response):
    if response is None:
        return "NOT_QUERIED"
    if response.get("error"):
        return "BACKEND_REJECTED"
    if response["status"] in {"UNKNOWN", "OUT_OF_RANGE", "UNSUPPORTED"}:
        return "BACKEND_UNAVAILABLE"
    if not response["ranked_result_count"]:
        return "NO_CANDIDATES"
    if not response["observed_result_count"]:
        return "STATIC_ONLY"
    return "OBSERVED_CANDIDATES"


def layer_outcomes(row, intent_issue):
    parse_error, parsed = row.get("parse_error"), row["parsed"]
    response = row["spotlight"]
    code = parse_error["code"] if parse_error else None
    if parse_error:
        parsing = "PARSER_REJECTED"
    elif parsed and parsed["unrecognized"]:
        parsing = "UNRECOGNIZED_TOKENS"
    else:
        parsing = "PARSED"
    condition = "NOT_SENT"
    if row["executed_intent"]:
        condition = "CONDITION_CHANGED" if intent_issue else "NO_ISSUE_IN_FIXTURE"
    form = "REQUEST_BUILT"
    if not row["executed_intent"]:
        form = "FORM_REJECTED" if row.get("form_error") else "NOT_REACHED"
    return {
        "parse": parsing,
        "form": form,
        "condition": condition,
        "backend": evidence_outcome(response),
        "recording_scope": CLOCK_SCOPE_ERRORS.get(code, "NO_RECORDED_BOUNDARY_ERROR"),
        "index_coverage": coverage_outcome(response.get("measurement") if response else None),
    }


def wall_coverage(parse_error, camera_count):
    """Count the effective intersection for an explicitly rejected wall-clock scope."""
    if not parse_error or "time_scope" not in parse_error:
        return None
    scope = parse_error["time_scope"]
    start, end = map(datetime.fromisoformat, scope["requested"])
    available_start, available_end = map(datetime.fromisoformat, scope["available"])
    left, right = max(start, available_start), min(end, available_end)
    requested_us = (end - start) // MICROSECOND
    intersection_us = (right - left) // MICROSECOND if left < right else 0
    source_window = None
    if intersection_us:
        source_window = [(edge - available_start) // MICROSECOND for edge in (left, right)]
    return {
        "requested_wall_range": scope["requested"],
        "available_wall_range": scope["available"],
        "intersection_source_range_us": source_window,
        "requested_camera_us": requested_us * camera_count,
        "available_camera_us_within_request": intersection_us * camera_count,
    }


def typed_request(case, run):
    """A diagnostic Core request, potentially rejected by the product validator."""
    return {
        "schema_version": f"q-core.{case['kind']}-request.v1",
        "scene_id": run.catalog["scene_id"],
        "run_id": run.catalog["run_id"],
        "region_ids": case.get("region_ids", []),
        "feature": {
            "class_label": case["class_label"],
            "color_label": case.get("color"),
        },
        "time": {
            "kind": "WALL",
            "timezone": run.bindings.clock.document["timezone"],
            "wall_range": [run.bindings.clock.source_to_wall(us) for us in case["window_us"]],
        },
    }


def result_summary(response, trace):
    if response is None:
        return None
    if response.get("error"):
        return {"error": response["error"]}
    first_segment = None
    if trace["rank_basis"] == "Q1_CARD_AND_SEGMENT":
        observed = [
            segment
            for card in trace["ordered"]
            for segment in card["segments"]
            if segment["observed"]
        ]
        first_segment = min((segment["range_us"][0] for segment in observed), default=None)
        first_observation = min(
            (segment["representative"]["source_time_us"] for segment in observed),
            default=None,
        )
    else:
        first_observation = min(
            (
                obs["source_time_us"]
                for sighting in trace["ordered"]
                for obs in sighting["observations"]
            ),
            default=None,
        )
    return {
        key: response[key]
        for key in (
            "status",
            "reasons",
            "output_sha256",
            "resolved_window_us",
            "ranked_result_count",
            "observed_result_count",
            "static_location_result_count",
            "playback_start_us",
            "spotlight_completion_model",
            "measurement",
            "response_time_coverage_complete",
            "not_evaluated_cameras",
            "seed_rank_status",
        )
    } | {
        "first_observed_segment_start_us": first_segment,
        "first_returned_observation_us": first_observation,
        "resolved_camera_ids": trace["resolved_scope"].get("camera_ids"),
    }


def impact(observed, counterpart):
    """Compare two responses, leaving deltas undefined when a result is missing."""
    if observed is None or counterpart is None or "error" in observed or "error" in counterpart:
        return None
    if any(evidence_outcome(r) == "BACKEND_UNAVAILABLE" for r in (observed, counterpart)):
        return None
    if observed["resolved_window_us"] != counterpart["resolved_window_us"]:
        return None
    deltas = {}
    for field in (*COMPARE_FIELDS, "first_returned_observation_us"):
        a, b = observed[field], counterpart[field]
        deltas[field] = a - b if a is not None and b is not None else None
    for field in ("source_camera_us", "candidate_camera_us", "candidate_grid_frames"):
        a, b = observed["measurement"], counterpart["measurement"]
        deltas[field] = a[field] - b[field] if a is not None and b is not None else None
    return deltas


def compare_request(comparison, case, run, ui_run, demo):
    if comparison["label"] != "EXPLICIT_INTERSECTION":
        return typed_request(comparison, run), {"classLabel": comparison["class_label"]}
    # Replay the same sentence with the explicit consent accepted by the parser.
    parsed = demo.call(
        "nl_query_parse",
        {
            "session_ref": OFFLINE_SESSION,
            "context": {
                "scene_id": run.catalog["scene_id"],
                "run_ids": [run.catalog["run_id"]],
            },
            "text": case["text"],
            "mode": "RULES",
            "accept_partial": True,
        },
    )
    if parsed["parser"] != "RULES" or parsed["cost_usd"] != 0:
        raise ValueError("OFFLINE_RULES_REQUIRED")
    projected = workbench("project", run=ui_run, parsed=parsed, intent=None)["spotlight"]
    request = projected["request"]
    if (
        request is None
        or request_semantics(request, run.bindings.clock)["window_us"] != comparison["window_us"]
    ):
        raise ValueError("EXPLICIT_INTERSECTION_MISMATCH")
    return request, projected["plan"]


def evaluate_case(entry, frozen, demo, runs, traces, ui_runs):
    case = (
        frozen[entry["frozen_case"]]
        if "frozen_case" in entry
        else {
            "id": entry["id"],
            "run": entry["run"],
            "text": entry["text"],
            "control": "FOLLOWUP",
        }
    )
    label = case["run"]
    run = runs[label]
    trace = traces[label]
    ui_run = ui_runs[run.catalog["run_id"]]
    row, raw_trace = evaluate(case, demo, OFFLINE_SESSION, run, trace, ui_run)
    current = result_summary(row["spotlight"], raw_trace["spotlight"])
    counterpart = None
    if comparison := entry.get("comparison"):
        request, plan = compare_request(comparison, case, run, ui_run, demo)
        response, comparison_trace = report_request(
            demo,
            OFFLINE_SESSION,
            request,
            run,
            trace,
            None,
            spotlight_plan=plan,
        )
        counterpart = {
            "label": comparison["label"],
            "execution": evidence_outcome(response),
            "request": request_semantics(request, run.bindings.clock),
            "explicit_partial_consent": comparison["label"] == "EXPLICIT_INTERSECTION",
            "result": result_summary(response, comparison_trace),
        }
    return {
        "id": entry["id"],
        "run": label,
        "text": case["text"],
        "intent_issue": entry.get("intent_issue"),
        "layers": layer_outcomes(row, entry.get("intent_issue")),
        "parsed": row["parsed"],
        "parse_error": row.get("parse_error"),
        "form_error": row.get("form_error"),
        "executed_intent": row["executed_intent"],
        "recording_intersection": wall_coverage(
            row.get("parse_error"), len(run.catalog["camera_ids"])
        ),
        "response": current,
        "typed_comparison": counterpart,
        "difference_natural_minus_typed": impact(current, counterpart["result"])
        if counterpart
        else None,
    }


def replay(root):
    registry = json.loads(PLAN.read_bytes())
    if file_sha256(root / "SAFE_MANIFEST.json") != registry["safe_manifest_sha256"]:
        raise ValueError("FROZEN_SAFE_MANIFEST_HASH_MISMATCH")
    fixture = json.loads(CASES.read_bytes())
    frozen = {case["id"]: case for case in registry["cases"]}
    demo, runs, references = load_demo(root)
    ui_runs = {row["run_id"]: row for row in demo.api.bootstrap()["runs"]}
    for run in runs.values():
        ui = ui_runs[run.catalog["run_id"]]
        ui["region_graph"] = run.bindings.graphs.region
        ui["core_tracking"] = {"color_filter": True, "select_observation": True}
    traces = {label: SourceTrace(run) for label, run in runs.items()}
    rows = [evaluate_case(case, frozen, demo, runs, traces, ui_runs) for case in fixture["cases"]]
    return {
        "issue": fixture["issue"],
        "source_issue_comment": fixture["source_issue_comment"],
        "product_base_commit": PRODUCT_BASE,
        "fixture_sha256": file_sha256(CASES),
        "frozen_955_plan_sha256": file_sha256(PLAN),
        "safe_manifest_sha256": registry["safe_manifest_sha256"],
        "runner_sha256": file_sha256(Path(__file__)),
        "reused_runner_sha256": file_sha256(Path(__file__).with_name("q1q3_search_efficiency.py")),
        "ui_adapter_sha256": file_sha256(UI_MODEL),
        "runs": references,
        "model_calls": 0,
        "cost_usd": 0,
        "gt_read": False,
        "case_count": len(rows),
        "layer_counts": {
            layer: dict(Counter(row["layers"][layer] for row in rows))
            for layer in (
                "parse",
                "form",
                "condition",
                "backend",
                "recording_scope",
                "index_coverage",
            )
        },
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New JSON evidence file")
    args = parser.parse_args()
    source = args.source_root.resolve(strict=True)
    out = args.out.resolve()
    if out.is_relative_to(source):
        parser.error("output must be outside the frozen source bundle")
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            "--quiet",
            PRODUCT_BASE,
            "--",
            "src",
            "frontend/workbench-v2",
            "configs/q1q5",
            "scripts/demo_eightcam.py",
            "scripts/serve_demo_integration.py",
            "scripts/demo_dependency_config.py",
            "scripts/demo_estimate.py",
            "scripts/run_cross_camera_demo.py",
            "docs/operations/R004_V2_4ACTOR_BUNDLE_MANIFEST.json",
        ],
        cwd=ROOT,
        check=True,
    )
    result = replay(source)
    with out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(result["layer_counts"], sort_keys=True))


if __name__ == "__main__":
    main()
