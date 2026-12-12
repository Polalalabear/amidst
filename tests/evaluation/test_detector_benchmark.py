"""Same-frame detector scoring and packaging tests with synthetic pixels and predictions."""

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, PngImagePlugin

from scripts.evaluation import detector_benchmark as bench
from scripts.evaluation import detector_runner as runner


def test_transfer_png_contains_only_pixels():
    source = Image.new("RGB", (320, 180), color=(15, 32, 201))
    annotated = PngImagePlugin.PngInfo()
    annotated.add_text("Origin", "private-sample-value")
    image = io.BytesIO()
    source.save(image, format="PNG", pnginfo=annotated)
    clean = bench.pixel_only(image.getvalue())
    assert b"private-sample-value" not in clean
    with Image.open(io.BytesIO(clean)) as decoded:
        assert not decoded.info
        assert decoded.tobytes() == source.tobytes()


def test_inverse_letterbox_and_class_filter_agree_with_input_transform():
    frame = runner.letterbox(Image.new("RGB", (320, 180), "red"))
    assert frame.getpixel((0, 139)) == (114, 114, 114)
    assert frame.getpixel((0, 140)) == (255, 0, 0)
    assert frame.getpixel((639, 499)) == (255, 0, 0)
    assert frame.getpixel((639, 500)) == (114, 114, 114)
    pred = np.array(
        [
            [-10, 100, 660, 510, 0.95, 0],
            [10, 160, 50, 200, 0.05, 0],
            [10, 160, 50, 200, 0.04, 0],
            [10, 160, 50, 200, 0.99, 1],
            [10, 80, 50, 120, 0.99, 0],
        ]
    )
    assert runner.people(pred) == [[0, 0, 320, 180, 0.95], [5, 10, 25, 30, 0.05]]


@pytest.mark.parametrize("bad_name", ["../metadata.json", "src/../model.py", "frames/000000.png"])
def test_only_source_and_weights_can_enter_the_model_volume(bad_name):
    with pytest.raises(ValueError, match="source"):
        runner.validate_assets({bad_name: b""})


def test_higher_confidence_takes_precedence_and_matching_is_one_to_one():
    truth = {"T": (0, 0, 10, 10)}
    proposals = [[0, 0, 10, 10, 0.16], [0, 0, 5, 10, 0.9], [0, 0, 10, 10, 0.14]]
    n, matched = bench.match_frame(proposals, truth, 0.15, 0.5)
    assert n == 2 and matched == {"T": (0.5, 2.5)}
    assert bench.match_frame(proposals, truth, 0.15, 0.75)[1] == {"T": (1, 0)}
    assert truth == {"T": (0, 0, 10, 10)}


def test_background_alarm_counts_views_while_precision_counts_boxes():
    fp = [10, 10, 30, 30, 0.5]
    labels = [{}, {}, {"T": (0, 0, 20, 20), "A": (100, 0, 120, 40)}]
    scores, hits = bench.score([[fp, fp], [], [[0, 0, 20, 20, 0.15]]], labels)
    assert hits == {(2, "T")}
    assert scores["empty_view_false_alarm"] == {"n": 1, "total": 2, "fraction": 0.5}
    assert scores["recall"]["fraction"] == 0.5
    assert scores["precision"]["fraction"] == 1 / 3
    assert scores["small_recall"]["fraction"] == scores["target_coverage"]["fraction"] == 1
    assert bench.score([[]], [{}])[0]["recall"]["fraction"] is None


def predictions():
    doc = {"archives": {"views1.zip": "frozen"}, "index": [None] * 8}
    meta = {
        "archives": doc["archives"],
        "models": runner.WEIGHTS,
        "rt_source": runner.TREE_SHA,
        "runner": runner.sha(Path(runner.__file__).read_bytes()),
        "warmup": runner.WARMUP,
        "batch": 8,
        "min_score": 0.05,
        "precision": "FP32",
        "ultralytics": runner.YOLO_VERSION,
    }
    row = {
        "first": 0,
        "results": {
            key: {"ms": 12, "gpu_ms": 9, "boxes": [[] for _ in range(8)]} for key in bench.MODELS
        },
    }
    return doc, [meta, row]


def test_aligned_outputs_require_exact_coverage_and_paired_times():
    doc, rows = predictions()
    records = bench.aligned_predictions(doc, rows)
    assert len(records["rtdetr"]["boxes"]) == 8
    assert records["yolo26s"]["ms"] == [12]
    for invalid in (rows[:1], [*rows, rows[1]]):
        with pytest.raises(ValueError, match="batches"):
            bench.aligned_predictions(doc, invalid)
    rows[1]["first"] = 8
    with pytest.raises(ValueError, match="Unpaired"):
        bench.aligned_predictions(doc, rows)


@pytest.mark.parametrize(
    "bad", [(-1, 0, 1, 1, 0.95), (1, 0, 1, 1, 0.95), (1, 1, 3, 4, float("nan"))]
)
def test_bad_boxes_are_rejected(bad):
    doc, rows = predictions()
    rows[1]["results"]["rtdetr"]["boxes"][0] = [bad]
    with pytest.raises(ValueError, match="Invalid detection"):
        bench.aligned_predictions(doc, rows)


def test_changed_precision_is_rejected():
    doc, rows = predictions()
    rows[0]["precision"] = "FP16"
    with pytest.raises(ValueError, match="mismatch"):
        bench.aligned_predictions(doc, rows)


def test_batch_percentiles_keep_nearest_rank_p95():
    assert bench.distribution(range(1, 297)) == {"n": 296, "p50": 148.5, "p95": 282}


def test_repeated_pixels_have_one_reference_without_conditioning_on_detections():
    index = [
        ["000000.png", "E3-A1", 25, "B", "src", "same"],
        ["000001.png", "E3-A1", 0, "B", "src", "same"],
        ["000002.png", "E3-A2", 0, "A", "src", "different"],
    ]
    assert bench.first_pixels(index) == [1, 2]


def test_two_cameras_showing_target_count_as_one_covered_instant():
    truth = [{"T": (1, 1, 2, 2)}] * 16
    rates = bench.time_coverage(truth, {(0, "T"), (1, "T"), (9, "A")})
    assert rates == {"n": 1, "total": 2, "fraction": 0.5}


def test_serial_capacity_uses_total_time_not_percentile():
    perf = bench.serial_rate([100, 200, 300, 400])
    assert perf == {"total_s": 1.0, "images_per_s": 32.0, "over_200_ms": 2}
