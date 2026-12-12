"""Check validation with synthetic pixels and no accelerator."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scripts.evaluation import detector_cuda as exp
from scripts.evaluation import detector_cuda_score as scoring

base = exp.base


@pytest.mark.parametrize("variant", exp.VARIANTS)
def test_geometry(variant):
    im = Image.fromarray(np.random.default_rng(17).integers(0, 256, (180, 320, 3), dtype=np.uint8))
    result = exp.degrade(im, variant)
    assert result.size == im.size and result.mode == "RGB"
    assert result.tobytes() != im.tobytes()
    assert result.tobytes() == exp.degrade(im, variant).tobytes()


def test_order_and_motion():
    assert {exp.order(i)[0] for i in range(3)} == set(exp.ARMS)
    im = Image.new("RGB", (320, 180), (255, 33, 97))
    assert exp.degrade(im, "motion7").tobytes() == im.tobytes()
    with pytest.raises(ValueError):
        exp.degrade(im, "unknown")


def sample():
    doc = dict(archives={"views": "abc"}, index=list(range(8)))
    meta = dict(
        archives=doc["archives"],
        weights=base.WEIGHTS["yolo26s.pt"],
        base=base.sha(Path(base.__file__).read_bytes()),
        runner=base.sha(Path(exp.__file__).read_bytes()),
        batch=8,
        warmup=10,
        ultralytics=base.YOLO_VERSION,
    )
    boxes = [[] for _ in range(8)]
    runs = {k: dict(ms=4, prep_ms=1, gpu_ms=2, post_ms=1, boxes=boxes) for k in exp.ARMS}
    return [meta, dict(first=0, results=runs)] + [
        dict(first=0, variant=k, boxes=boxes) for k in exp.VARIANTS
    ], doc


def test_complete_and_invalid_records():
    rows, doc = sample()
    assert len(scoring.validate(rows, doc)[0]) == 9
    with pytest.raises(ValueError):
        scoring.validate(rows[:-1], doc)
    for idx, change in (
        (0, dict(weights="other")),
        (1, dict(first=8)),
        (2, dict(variant="dark")),
        (3, dict(boxes=[])),
    ):
        rows, doc = sample()
        rows[idx].update(change)
        with pytest.raises(ValueError):
            scoring.validate(rows, doc)
    for change in (dict(ms=6), dict(prep_ms=float("nan")), dict(boxes=[[[0, 0, 1, 2, 3]]] * 8)):
        rows, doc = sample()
        rows[1]["results"]["host"].update(change)
        with pytest.raises(ValueError):
            scoring.validate(rows, doc)
