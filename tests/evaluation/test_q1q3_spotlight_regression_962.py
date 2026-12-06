"""Separate the Spotlight form, result, and coverage regressions in #962."""

import os
from pathlib import Path

import pytest

from scripts.verification.q1q3_search_efficiency import measure_candidates
from scripts.verification.q1q3_spotlight_regression_962 import (
    impact,
    layer_outcomes,
    replay,
    result_summary,
    wall_coverage,
)


def test_no_candidates_and_missing_grid_are_independent():
    measurement = measure_candidates([], [0, 400_000], ["CAM_A"], {("CAM_A", 0)})
    row = {
        "parsed": {"unrecognized": []},
        "executed_intent": {"kind": "search"},
        "spotlight": {
            "status": "PARTIAL",
            "reasons": ["INCOMPLETE_EVIDENCE"],
            "ranked_result_count": 0,
            "measurement": measurement,
        },
    }
    layers = layer_outcomes(row, None)
    assert layers["backend"] == "NO_CANDIDATES"
    assert layers["index_coverage"] == "INCOMPLETE_INFERRED_GRID"
    assert layers["recording_scope"] == "NO_RECORDED_BOUNDARY_ERROR"
    assert measurement["inferred_frames"] == 1
    assert measurement["not_inferred_or_missing_frames"] == 1


def test_parsed_but_rejected_form_does_not_claim_backend_results():
    layers = layer_outcomes(
        {
            "parsed": {"unrecognized": ["西入口"]},
            "executed_intent": None,
            "form_error": "LOCATION_OR_FEATURE_REQUIRED",
            "spotlight": None,
        },
        "UNKNOWN_LOCATION",
    )
    assert layers["parse"] == "UNRECOGNIZED_TOKENS"
    assert layers["form"] == "FORM_REJECTED"
    assert layers["backend"] == "NOT_QUERIED"
    assert layers["index_coverage"] == "UNMEASURED"


def test_recording_clock_intersection_is_not_candidate_footage():
    error = {
        "code": "TIME_SCOPE_PARTIAL",
        "time_scope": {
            "requested": ["2026-11-01T14:00:45+08:00", "2026-11-01T14:01:00+08:00"],
            "available": ["2026-11-01T14:00:00+08:00", "2026-11-01T14:00:50+08:00"],
        },
    }
    coverage = wall_coverage(error, 8)
    assert coverage["intersection_source_range_us"] == [45_000_000, 50_000_000]
    assert coverage["requested_camera_us"] == 120_000_000
    assert coverage["available_camera_us_within_request"] == 40_000_000
    assert wall_coverage({"code": "TIME_EXPRESSION_INVALID"}, 8) is None


def test_search_playback_segment_and_representative_are_separate():
    response = {
        "status": "PARTIAL",
        "reasons": ["PARAMETERS_NOT_APPROVED"],
        "resolved_window_us": [10_000_000, 20_000_000],
        "output_sha256": "model-output",
        "ranked_result_count": 1,
        "observed_result_count": 1,
        "static_location_result_count": 0,
        "playback_start_us": 10_000_000,
        "spotlight_completion_model": "PLAYBACK_START",
        "measurement": None,
        "response_time_coverage_complete": True,
        "not_evaluated_cameras": [],
        "seed_rank_status": None,
    }
    summary = result_summary(
        response,
        {
            "rank_basis": "Q1_CARD_AND_SEGMENT",
            "resolved_scope": {"camera_ids": ["CAM_A"]},
            "ordered": [
                {
                    "segments": [
                        {
                            "observed": True,
                            "range_us": [10_000_000, 11_000_000],
                            "representative": {"source_time_us": 10_400_000},
                        }
                    ]
                }
            ],
        },
    )
    assert summary["first_observed_segment_start_us"] == summary["playback_start_us"] == 10_000_000
    assert summary["first_returned_observation_us"] == 10_400_000
    assert summary["response_time_coverage_complete"] is True
    assert summary["resolved_camera_ids"] == ["CAM_A"]
    assert impact(summary, {"status": "UNSUPPORTED"}) is None
    assert impact(summary, {**summary, "resolved_window_us": [0, 20_000_000]}) is None


@pytest.mark.skipif(not os.environ.get("AMIDST_ROOT_8CAM"), reason="pinned 8CAM bundle required")
def test_frozen_spotlight_regressions():
    report = replay(Path(os.environ["AMIDST_ROOT_8CAM"]).resolve())
    cases = {row["id"]: row for row in report["cases"]}
    assert len(cases) == 20
    assert report["model_calls"] == 0
    assert report["gt_read"] is False

    assert cases["N1"]["executed_intent"]["color"] == "red"
    assert cases["N2"]["parsed"]["target"] == ["person", "red", "blue"]
    assert cases["N2"]["executed_intent"]["color"] == "red"
    assert cases["N4"]["executed_intent"] == cases["B3"]["executed_intent"]
    assert cases["N3"]["layers"]["backend"] == "NO_CANDIDATES"
    assert cases["N3"]["layers"]["index_coverage"] == "INFERRED_GRID_COMPLETE"
    assert cases["N5"]["recording_intersection"]["available_camera_us_within_request"] == 0
    assert cases["N6"]["layers"]["backend"] == "NOT_QUERIED"
    assert cases["N6"]["typed_comparison"]["explicit_partial_consent"]
    assert cases["N6"]["typed_comparison"]["result"]["playback_start_us"] == 45_000_000
    assert cases["N7"]["parse_error"]["code"] == "TIME_EXPRESSION_INVALID"
    assert cases["A4"]["layers"]["form"] == "FORM_REJECTED"

    q1 = cases["A3"]["response"]
    assert q1["playback_start_us"] == 10_000_000
    assert q1["first_returned_observation_us"] == 10_400_000
    q2 = cases["B3"]["response"]
    assert q2["first_returned_observation_us"] == 0
    assert q2["playback_start_us"] == 200_000
    assert cases["X1"]["typed_comparison"]["execution"] == "NO_CANDIDATES"
    assert cases["X1"]["difference_natural_minus_typed"]["ranked_result_count"] == 31
    assert cases["X1"]["difference_natural_minus_typed"]["playback_start_us"] is None
    assert cases["X2"]["difference_natural_minus_typed"]["playback_start_us"] == 0

    assert cases["X3"]["executed_intent"]["color"] is None
    assert cases["X3"]["typed_comparison"]["result"]["error"] == "UNSUPPORTED_CONDITION"
    assert cases["X4"]["executed_intent"]["class_label"] == "person"
    assert cases["X4"]["typed_comparison"]["result"]["status"] == "UNSUPPORTED"
    assert cases["X4"]["difference_natural_minus_typed"] is None
    assert cases["X5"]["executed_intent"]["class_label"] == "person"
    assert cases["X5"]["typed_comparison"]["result"]["error"] == "UNSUPPORTED_CLASS"
    for key in ("X6", "X7"):
        assert cases[key]["parsed"]["time"] is None
        assert cases[key]["executed_intent"]["window_us"] == [0, 42_000_000]
    assert cases["X8"]["executed_intent"]["window_us"] == [5_000_000, 6_000_000]
    assert cases["X9"]["layers"]["backend"] == "STATIC_ONLY"
    assert cases["X9"]["response"]["static_location_result_count"] == 2
    assert cases["X10"]["executed_intent"]["region_ids"] == []
    assert cases["X10"]["typed_comparison"]["request"]["region_ids"] == ["R101"]
    assert cases["X10"]["difference_natural_minus_typed"]["ranked_result_count"] == 7
    # The historical receipt at 98074f1b predates the eligible first-camera
    # rule (#1001). Check both clocks so a common shift cannot pass unnoticed.
    assert cases["X10"]["response"]["playback_start_us"] == 200_000
    assert cases["X10"]["typed_comparison"]["result"]["playback_start_us"] == 11_800_000
    assert cases["X10"]["difference_natural_minus_typed"]["playback_start_us"] == -11_600_000
    assert cases["X10"]["difference_natural_minus_typed"]["candidate_camera_us"] == 2_400_000
