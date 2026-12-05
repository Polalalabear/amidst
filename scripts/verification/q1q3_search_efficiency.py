"""Replay #955's frozen question pairs without an HTTP server, model, or image read."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from demo_eightcam import metadata_for, prepare_eightcam  # noqa: E402
from serve_demo_integration import Demo  # noqa: E402

from amidst.q1q5.api import QAPI, APIError  # noqa: E402
from amidst.q1q5.scene_annotations import bind_annotations  # noqa: E402
from amidst.q1q5.scene_graphs import load_scene_graphs  # noqa: E402
from amidst.q1q5.store import canonical_hash  # noqa: E402

PLAN = ROOT / "configs/evaluation/q1q3_search_efficiency_955.json"
UI_MODEL = Path(__file__).with_name("q1q3_search_efficiency_ui.mjs")
PRODUCT_BASE = "ecf6caf1a52f155083cff40976adc8165e0126f1"
STEP_US = 200_000
SECOND_US = 1_000_000
OFFLINE_SESSION = "q1q3-955-offline-evaluation"
# Source-bound form selection for the out-of-vocabulary A4 wording.
REGION_REFERENCE = {"西入口": "OUT_W"}


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def workbench(action: str, **values: Any) -> dict:
    result = subprocess.run(
        ["node", str(UI_MODEL)],
        input=json.dumps({"action": action, **values}, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def load_demo(source_root: Path):
    """Assemble only the approved 8CAM runs using Demo's in-process adapters."""
    bundle, _ = prepare_eightcam(source_root)
    demo = Demo.__new__(Demo)
    graphs = load_scene_graphs("r004")
    runs = {}
    demo.positions, demo.calibrations, demo.cross = {}, {}, {}
    for source in bundle.sources:
        run, _, positions, calibration = Demo.load_eightcam(source, graphs)
        key = run.catalog["scene_id"], run.catalog["run_id"]
        runs[source.label] = bind_annotations(run, ROOT / "configs/q1q5/scene_annotations_v1.json")
        demo.positions[key], demo.calibrations[key] = positions, calibration
    demo.core_track_keys = set(demo.positions)
    demo.scenes = {key[0] for key in demo.core_track_keys}
    # No server is listening. Keep a single authorized in-memory session fixed
    # because the nested Q1 hash also includes its session reference.
    demo.sessions = {OFFLINE_SESSION: demo.scenes}
    demo.api = QAPI(
        runs.values(),
        max_responses=64,
        max_media_refs=4096,
        nl_clients={},
        camera_display_positions=demo.positions,
    )
    run_references = {}
    for source in bundle.sources:
        run = runs[source.label]
        bindings = run.bindings
        descriptor, clock, settings, _, _, index, records = metadata_for(source.label)
        run_references[source.label] = {
            "scene_id": run.catalog["scene_id"],
            "run_id": source.run_id,
            "clock_id": bindings.clock.clock_id,
            "duration_us": bindings.clock.duration_us,
            "camera_ids": run.catalog["camera_ids"],
            "clock_mapping_sha256": bindings.clock_sha256,
            "detection_index_sha256": bindings.index_sha256,
            "parameter_set_sha256": bindings.parameter_sha256,
            "region_graph_sha256": bindings.region_graph_sha256,
            "camera_graph_sha256": bindings.camera_graph_sha256,
            "annotation_set_sha256": run.annotation_set_sha256,
            "source_files": {
                ref: bundle.pins[ref] for ref in (descriptor, clock, settings, index, records)
            },
        }
    return demo, runs, run_references


def interval_union(segments, window, cameras) -> dict:
    """Clip and merge half-open intervals independently on each source camera."""
    grouped = defaultdict(list)
    for camera, (start, end) in segments:
        if camera not in cameras or type(start) is not int or type(end) is not int or end <= start:
            raise ValueError("INVALID_CANDIDATE_INTERVAL")
        left, right = max(start, window[0]), min(end, window[1])
        if left < right:
            grouped[camera].append((left, right))
    merged = {}
    for camera, intervals in sorted(grouped.items()):
        ranges = []
        for start, end in sorted(intervals):
            if ranges and start <= ranges[-1][1]:
                ranges[-1][1] = max(end, ranges[-1][1])
            else:
                ranges.append([start, end])
        merged[camera] = ranges
    return merged


def source_grid(window):
    start, end = window
    return range(-(-start // STEP_US) * STEP_US, end, STEP_US)


def measure_candidates(segments, window, cameras, inferred) -> dict:
    ranges = interval_union(segments, window, cameras)
    duration = sum(end - start for spans in ranges.values() for start, end in spans)
    camera_us = len(cameras) * (window[1] - window[0])
    grid = {(camera, t) for camera in cameras for t in source_grid(window)}
    candidates = {
        (c, t) for c, spans in ranges.items() for span in spans for t in source_grid(span)
    }
    return {
        "source_camera_us": camera_us,
        "source_frames": len(grid),
        "inferred_frames": len(grid & inferred),
        "not_inferred_or_missing_frames": len(grid - inferred),
        "candidate_camera_us": duration,
        "candidate_grid_frames": len(candidates),
        "candidate_inferred_frames": len(candidates & inferred),
        "camera_time_reduction": 1 - duration / camera_us if duration and camera_us else None,
        "grid_frame_reduction": 1 - len(candidates) / len(grid) if candidates and grid else None,
    }


class SourceTrace:
    def __init__(self, run):
        records = run.bindings.index.records
        self.frames = {row["frame_ref"]: row for row in records}
        self.observations = {
            observation["observation_id"]: row
            for row in records
            for observation in row["detections"] or ()
        }
        self.inferred = {
            (row["camera_id"], row["timestamp_us"])
            for row in records
            if row["frame_state"] == "INFERRED"
        }

    def frame(self, row, camera, window) -> dict:
        time = row["timestamp_us"]
        if row["camera_id"] != camera or not window[0] <= time < window[1]:
            raise ValueError("RESULT_SOURCE_MISMATCH")
        return {
            "camera_id": camera,
            "source_time_us": time,
            "frame_ref": row["frame_ref"],
            "frame_index": row["frame_index"],
            "source_rgb_sha256": row["rgb_file_sha256"],
        }

    def search(self, response) -> list[dict]:
        ranked = []
        for expected_rank, hit in enumerate(response["hits"], 1):
            if hit["rank"] != expected_rank:
                raise ValueError("INVALID_SEARCH_RESULT_ORDER")
            segments = []
            camera = hit["camera_id"]
            for segment in hit["segments"]:
                frame = segment["representative"]
                row = self.frames[frame["frame_ref"]]
                observations = frame["observation_ids"]
                if any(self.observations[ref] is not row for ref in observations):
                    raise ValueError("RESULT_OBSERVATION_MISMATCH")
                segments.append(
                    {
                        "range_us": segment["range_us"],
                        "observed": bool(observations),
                        "matched_frames": segment["matched_frames"],
                        "representative": self.frame(row, camera, segment["range_us"]),
                        "observation_ids": observations,
                    }
                )
            ranked.append(
                {
                    "rank": hit["rank"],
                    "camera_id": camera,
                    "source_range_us": hit["source_range_us"],
                    "basis_kinds": sorted({basis["kind"] for basis in hit["basis"]}),
                    "basis": hit["basis"],
                    "segments": segments,
                }
            )
        return ranked

    def track(self, response) -> list[dict]:
        ranked = []
        for rank, sight in enumerate(response["sightings"], 1):
            camera, window = sight["camera_id"], sight["range_us"]
            observations = [
                dict(self.frame(self.observations[ref], camera, window), observation_id=ref)
                for ref in sight["observation_ids"]
            ]
            ranked.append(
                {
                    "rank": rank,
                    "camera_id": camera,
                    "range_us": window,
                    "track_ref": sight["track_ref"],
                    "association_state": sight.get("association_state"),
                    "link_kind": sight.get("link_kind"),
                    "selected_for_single_view": sight.get("selected_for_single_view", False),
                    "observations": observations,
                }
            )
        return ranked


def expected_intent(case, run):
    if "control" in case:
        return None
    catalog = run.catalog
    alias = case.get("region_alias")
    region = [REGION_REFERENCE[alias]] if alias else []
    if not set(region) <= set(catalog["region_ids"]):
        raise ValueError("FROZEN_REFERENCE_REGION_MISSING")
    return {
        "kind": case["kind"],
        "region_ids": region,
        "class_label": case.get("class_label"),
        "color": case.get("color"),
        "window_us": [second * SECOND_US for second in case["window_s"]],
    }


def request_semantics(request, clock) -> dict:
    feature = request["feature"] or {}
    wall_origin = datetime.fromisoformat(clock.document["wall_origin"])
    stamps = []
    for value in request["time"]["wall_range"]:
        delta = datetime.fromisoformat(value) - wall_origin
        stamps.append((delta.days * 86_400 + delta.seconds) * SECOND_US + delta.microseconds)
    if clock.document["rate"] != 1 or clock.document["t0_us"] != 0:
        raise ValueError("UNEXPECTED_FROZEN_CLOCK")
    return {
        "kind": "track" if request["schema_version"] == "q-core.track-request.v1" else "search",
        "region_ids": request["region_ids"],
        "class_label": feature.get("class_label"),
        "color": feature.get("color_label"),
        "window_us": stamps,
    }


def report_request(demo, token, request, run, trace, intended_window, *, spotlight_plan=None):
    if request is None:
        return None
    request = {key: value for key, value in request.items() if key != "session_ref"}
    kind = "track" if request["schema_version"] == "q-core.track-request.v1" else "search"
    try:
        response = demo.call(f"q_core_{kind}", dict(request, session_ref=token))
    except APIError as error:
        return {"request": request, "error": error.code}, None

    output_hash = canonical_hash(response, exclude=("output_sha256", "stats"))
    if output_hash != response["output_sha256"]:
        raise ValueError("RESPONSE_HASH_MISMATCH")
    if response["identity_verdict"] != "UNCONFIRMED" or response["provenance"]["gt_read"]:
        raise ValueError("RESPONSE_EVIDENCE_SCOPE_MISMATCH")
    returned_window = response["resolved_time"]["source_range_us"]
    if kind == "search":
        ranked = trace.search(response)
        segments = [
            (hit["camera_id"], seg["range_us"])
            for hit in ranked
            for seg in hit["segments"]
            if seg["observed"]
        ]
        static_count = sum("LOCATION" in hit["basis_kinds"] for hit in ranked)
    else:
        ranked = trace.track(response)
        segments = [(s["camera_id"], s["range_us"]) for s in ranked]
        static_count = 0

    cameras = run.catalog["camera_ids"]
    window = intended_window if intended_window is not None else returned_window
    measured = measure_candidates(segments, window, cameras, trace.inferred) if window else None
    start, completion = None, None
    if spotlight_plan is not None:
        if spotlight_plan["classLabel"]:
            start = workbench("playback", kind=kind, response=response)["start_us"]
            completion = "PLAYBACK_START" if start is not None else "NO_MATCH"
        else:
            completion = "RESULTS" if ranked else "NO_MATCH"
    return {
        "request": request,
        "status": response["status"],
        "reasons": response["reasons"],
        "output_sha256": output_hash,
        "query_id": response.get("query_id"),
        "resolved_window_us": returned_window,
        "ranked_result_count": len(ranked),
        "observed_result_count": (
            sum(any(seg["observed"] for seg in h["segments"]) for h in ranked)
            if kind == "search"
            else len(ranked)
        ),
        "static_location_result_count": static_count,
        "playback_start_us": start,
        "spotlight_completion_model": completion,
        "identity_verdict": response["identity_verdict"],
        "response_time_coverage_complete": response["resolved_time"].get("coverage_complete"),
        "not_evaluated_cameras": response.get("not_evaluated_cameras"),
        "seed_rank_status": "UNKNOWN_NO_ORDERED_SEED_LIST" if kind == "track" else None,
        "measurement": measured,
        "first_correct_rank": None,
        "miss_rate": None,
        "ranking_truth_status": "UNKNOWN_NO_INDEPENDENT_LABELS",
    }, {
        "resolved_scope": response["resolved_scope"],
        "output_sha256": output_hash,
        "rank_basis": "Q1_CARD_AND_SEGMENT" if kind == "search" else "Q2_SIGHTINGS_RESPONSE_ORDER",
        "ordered": ranked,
        "as_of_us": response.get("as_of_us"),
        "single_view": response.get("single_view"),
    }


def control_observation(case, parse_error, projected, actual):
    control = case.get("control")
    if not control:
        return None
    if control in {"OUT_OF_RANGE", "TIME_SCOPE_PARTIAL", "REVERSED_WINDOW"}:
        expected_code = {
            "OUT_OF_RANGE": "OUT_OF_RANGE",
            "TIME_SCOPE_PARTIAL": "TIME_SCOPE_PARTIAL",
            "REVERSED_WINDOW": "TIME_EXPRESSION_INVALID",
        }[control]
        return (
            "EXPECTED_TIME_REJECTION"
            if parse_error and parse_error["code"] == expected_code
            else "TIME_GUARD_DIVERGED"
        )
    if control == "UNSUPPORTED_CLASS" and actual and actual["class_label"] == "giraffe":
        return "PREMISE_INVALID_GIRAFFE_IN_VOCABULARY"
    if actual:
        if control == "UNSUPPORTED_TRACK_LOCATION" and not actual["region_ids"]:
            return (
                "LOCATION_NOT_APPLIED"
                if not projected["plan"]["notes"]
                else "LOCATION_NOT_APPLIED_WITH_NOTICE"
            )
        return "QUERY_EXECUTED_DESPITE_UNRESOLVED_SEMANTICS"
    return "NO_QUERY_SUBMITTED"


def evaluate(case, demo, token, run, trace, ui_run):
    expected = expected_intent(case, run)
    scope = {"scene_id": run.catalog["scene_id"], "run_ids": [run.catalog["run_id"]]}
    parse_error = None
    parse = None
    try:
        raw = demo.call(
            "nl_query_parse",
            {
                "session_ref": token,
                "context": scope,
                "text": case["text"],
                "mode": "RULES",
            },
        )
        parse = {
            k: raw[k] for k in ("action", "location", "target", "time", "unrecognized", "parser")
        }
        if raw["parser"] != "RULES" or raw["cost_usd"] != 0:
            raise ValueError("OFFLINE_RULES_REQUIRED")
    except APIError as error:
        parse_error = {"code": error.code}
        if error.time_scope:
            parse_error["time_scope"] = error.time_scope

    projection = workbench("project", run=ui_run, parsed=parse, intent=expected)
    projected = projection["spotlight"] or {}
    spotlight = projected.get("request")
    structured = projection["structured"]
    clock = run.bindings.clock
    if structured is not None and request_semantics(structured, clock) != expected:
        raise ValueError("STRUCTURED_REFERENCE_REQUEST_MISMATCH")
    window = expected["window_us"] if expected else None
    natural, natural_trace = (
        report_request(demo, token, spotlight, run, trace, window, spotlight_plan=projected["plan"])
        if spotlight
        else (None, None)
    )
    manual, manual_trace = (
        report_request(demo, token, structured, run, trace, window) if structured else (None, None)
    )
    actual = request_semantics(spotlight, clock) if spotlight else None
    if expected:
        disposition = "SEMANTIC_MATCH"
        if parse_error:
            disposition = "PARSER_REJECTED"
        elif not spotlight:
            disposition = "FORM_REJECTED"
        elif actual != expected:
            disposition = "SEMANTICS_CHANGED"
        elif natural.get("error") or manual.get("error"):
            disposition = "BACKEND_REJECTED"
        elif natural["output_sha256"] != manual["output_sha256"]:
            disposition = "BACKEND_DIVERGED"
    elif spotlight:
        warned = bool(projected["plan"]["notes"])
        disposition = "CONTROL_SUBMITTED_WITH_NOTICE" if warned else "CONTROL_SUBMITTED"
    else:
        disposition = "CONTROL_NOT_SUBMITTED"

    return {
        "id": case["id"],
        "run": case["run"],
        "text": case["text"],
        "control": case.get("control"),
        "expected": expected,
        "parsed": parse,
        "parse_error": parse_error,
        "form_error": projected.get("error"),
        "workbench_plan": projected.get("plan"),
        "executed_intent": actual,
        "disposition": disposition,
        "spotlight": natural,
        "structured": manual,
    }, {"id": case["id"], "spotlight": natural_trace, "structured": manual_trace}


def run(source_root, plan):
    demo, runs, references = load_demo(source_root)
    ui_runs = {row["run_id"]: row for row in demo.api.bootstrap()["runs"]}
    for loaded in runs.values():
        ui = ui_runs[loaded.catalog["run_id"]]
        ui["region_graph"] = loaded.bindings.graphs.region
        ui["core_tracking"] = {"color_filter": True, "select_observation": True}
    traces = {label: SourceTrace(loaded) for label, loaded in runs.items()}
    token = OFFLINE_SESSION
    rows, detailed = [], []
    for case in plan["cases"]:
        label = case["run"]
        loaded = runs[label]
        ui = ui_runs[loaded.catalog["run_id"]]
        result, evidence = evaluate(case, demo, token, loaded, traces[label], ui)
        rows.append(result)
        detailed.append(evidence)
    counts = dict(Counter(row["disposition"] for row in rows))
    provenance = {
        "product_base_commit": PRODUCT_BASE,
        "plan_sha256": file_sha256(PLAN),
        "runner_sha256": file_sha256(Path(__file__)),
        "ui_adapter_sha256": file_sha256(UI_MODEL),
        "preregistration": plan["preregistration"],
        "safe_manifest_sha256": plan["safe_manifest_sha256"],
        "runs": references,
        "model_calls": 0,
        "cost_usd": 0,
        "gt_read": False,
        "manual_operator_time_measured": False,
    }
    report = {
        "schema_version": "amidst.q1q3-search-efficiency-summary.v1",
        "provenance": provenance,
        "counts": counts,
        "cases": rows,
    }
    details = {
        "schema_version": "amidst.q1q3-search-efficiency-source-trace.v1",
        "provenance": provenance,
        "cases": detailed,
    }
    return report, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    source = args.source_root.resolve(strict=True)
    output = args.out.resolve()
    if output.is_relative_to(source):
        parser.error("output must be outside the frozen source bundle")
    if file_sha256(source / "SAFE_MANIFEST.json") != plan["safe_manifest_sha256"]:
        parser.error("frozen safe manifest hash mismatch")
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
    output.mkdir(parents=True, exist_ok=False)
    summary, details = run(source, plan)
    for name, artifact in (("summary.json", summary), ("source-trace.json", details)):
        path = output / name
        path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary["counts"], ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
