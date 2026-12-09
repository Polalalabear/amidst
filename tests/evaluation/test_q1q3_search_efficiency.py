"""Focused camera-time accounting and provenance checks for #955."""

import pytest

from scripts.verification.q1q3_search_efficiency import (
    SourceTrace,
    interval_union,
    measure_candidates,
    source_grid,
)


def test_camera_ranges_clip_and_merge_without_cross_camera_deduplication():
    spans = [
        ("A", (0, 400_000)),
        ("A", (300_000, 600_000)),
        ("A", (600_000, 700_000)),
        ("B", (400_000, 1_200_000)),
    ]
    scope = [200_000, 1_000_000]
    cameras = ["A", "B"]
    assert interval_union(spans, scope, cameras) == {
        "A": [[200_000, 700_000]],
        "B": [[400_000, 1_000_000]],
    }
    inferred = {(cam, stamp) for cam in cameras for stamp in source_grid(scope)}
    inferred.remove(("B", 600_000))
    result = measure_candidates(spans, scope, cameras, inferred)
    assert result["candidate_camera_us"] == 1_100_000
    assert result["source_camera_us"] == 1_600_000
    assert result["candidate_grid_frames"] == 6
    assert result["candidate_inferred_frames"] == 5
    assert result["not_inferred_or_missing_frames"] == 1
    assert result["camera_time_reduction"] == pytest.approx(0.3125)
    assert result["grid_frame_reduction"] == pytest.approx(0.25)


def test_empty_candidates_do_not_receive_credit():
    metrics = measure_candidates([], [0, 200_000], ["A"], {("A", 0)})
    assert metrics["candidate_camera_us"] == metrics["candidate_grid_frames"] == 0
    assert metrics["camera_time_reduction"] is None
    assert metrics["grid_frame_reduction"] is None


def test_sample_window_is_half_open_at_non_grid_boundary():
    assert list(source_grid([1, 400_000])) == [200_000]


def test_source_trace_refuses_cross_camera_or_boundary_leaks():
    row = {"frame_ref": "example", "camera_id": "A", "timestamp_us": 400_000}
    instance = SourceTrace.__new__(SourceTrace)
    with pytest.raises(ValueError, match="RESULT_SOURCE_MISMATCH"):
        instance.frame(row, "B", [400_000, 600_000])
    with pytest.raises(ValueError, match="RESULT_SOURCE_MISMATCH"):
        instance.frame(row, "A", [200_000, 400_000])
