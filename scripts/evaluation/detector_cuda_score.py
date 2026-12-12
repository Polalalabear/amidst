"""Validate label-free GPU output before mapping it back to local camera annotations."""

import argparse
import json
import math
from pathlib import Path

if __package__:
    from . import detector_benchmark as bench
    from . import detector_cuda as cuda
else:
    import detector_benchmark as bench
    import detector_cuda as cuda

base = cuda.base


def check_boxes(views):
    if len(views) != base.BATCH:
        raise ValueError("Expected exactly one complete batch")
    for view in views:
        for x, y, r, b, p in view:
            if not (0 <= x < r <= 320 and 0 <= y < b <= 180 and base.MIN_SCORE <= p <= 1):
                raise ValueError("Invalid detection")


def validate(records, doc):
    meta = records[0]
    expected = dict(
        archives=doc["archives"],
        weights=base.WEIGHTS["yolo26s.pt"],
        base=base.sha(Path(base.__file__).read_bytes()),
        runner=base.sha(Path(cuda.__file__).read_bytes()),
        batch=base.BATCH,
        warmup=base.WARMUP,
        ultralytics=base.YOLO_VERSION,
    )
    if any(meta.get(k) != val for k, val in expected.items()):
        raise ValueError("Incompatible source, weights or views")
    n, remainder = divmod(len(doc["index"]), base.BATCH)
    if remainder or not n or len(records) != 1 + n * (1 + len(cuda.VARIANTS)):
        raise ValueError("Incomplete experiment")
    boxes = {key: [] for key in cuda.ARMS + cuda.VARIANTS}
    time_fields = ("ms", "prep_ms", "gpu_ms", "post_ms")
    times = {key: {t: [] for t in time_fields} for key in cuda.ARMS}
    for i, row in enumerate(records[1:]):
        block, j = divmod(i, n)
        if row["first"] != j * base.BATCH:
            raise ValueError("Unexpected frame order")
        if block:
            k = cuda.VARIANTS[block - 1]
            if row["variant"] != k:
                raise ValueError("Unexpected variant")
            check_boxes(row["boxes"])
            boxes[k].extend(row["boxes"])
            continue
        if tuple(row["results"]) != cuda.order(j):
            raise ValueError("Expected paired rotating arms")
        for k, res in row["results"].items():
            check_boxes(res["boxes"])
            boxes[k].extend(res["boxes"])
            for field in time_fields:
                t = res[field]
                if not 0 < t < math.inf:
                    raise ValueError("Invalid timing")
                times[k][field].append(t)
            if not math.isclose(sum(res[t] for t in time_fields[1:]), res["ms"], abs_tol=1e-6):
                raise ValueError("Timing phases do not sum to total")
    return boxes, times


def run(folder, file, digest, output):
    raw = bench.verified(file, digest)
    records = [json.loads(line) for line in raw.splitlines()]
    doc = bench.verified_map(bench.EVIDENCE, folder)
    boxes, times = validate(records, doc)
    truth = bench.references(bench.EVIDENCE, doc["index"])
    unique = bench.first_pixels(doc["index"])
    results = {}
    for k, views in boxes.items():
        metrics, hits = bench.score(views, truth)
        metrics["coverage"] = bench.time_coverage(truth, hits)
        metrics["unique"] = bench.score([views[i] for i in unique], [truth[i] for i in unique])[0]
        metrics["changed_views"] = sum(v != r for v, r in zip(views, boxes["host"], strict=True))
        if k in times:
            metrics["latency"] = {t: bench.distribution(v) for t, v in times[k].items()}
            metrics["rate"] = bench.serial_rate(times[k]["ms"])
            metrics["faster_batches"] = sum(
                a < b for a, b in zip(times[k]["ms"], times["host"]["ms"], strict=True)
            )
        results[k] = metrics
    bench.write_json(output, dict(meta=records[0], sha256=digest, results=results))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("file", type=Path)
    ap.add_argument("digest")
    ap.add_argument("output", type=Path)
    run(**vars(ap.parse_args()))
