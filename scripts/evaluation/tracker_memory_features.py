"""Offline numerical check of the cosine shortcut on the original pinned OSNet."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import tracker_calibrated_open_vlm as model
import tracker_n6_scores as signals
from tracker_memory import DEFAULT, pool, supports

WEIGHTS = model.ROOT / "local/data/reid-osnet-ain-20261130/osnet_ain_x1_0_msmt17.onnx"


def selected_views(rows, start):
    """Pick the most populated template in each segment, breaking ties by input order."""
    available = list(supports(rows, start, 5, True))
    if not available:
        return []
    return max(available, key=lambda item: sum(len(trace) for _, trace in item[1]))[1]


def check_case(case, inp, source, frames, session, full):
    ref = model.A.reference_of(inp["b1"][case])
    if ref is None:
        return {"status": "no_reference"}
    rows = inp["ticks"][case]
    views = selected_views(rows, ref["tick"])
    if not views:
        return {"status": "no_candidate"}
    dets = source["cases"][case]["dets"]
    by_tick = {row["tick"]: row for row in rows}
    keys = sorted(dets if full else {k for _, trace in views for k in trace})
    crops = []
    for key in keys:
        t, cam, did = key.split("|")
        box = by_tick[int(t)]["dets"][cam][int(did[1:]) - 1]["bbox"]
        crops.append(model.A.crop_of(frames.load(case, int(t), cam), box).copy())
    rgb = frames.load(case, ref["tick"], ref["camera_id"])
    crops.append(model.A.crop_of(rgb, ref["box"]).copy())
    embeddings = model.A.reid_embed(session, crops)
    reference = embeddings.pop()
    vectors = dict(zip(keys, embeddings, strict=True))
    cosines = {k: dets[k][3] for k in keys}
    error = max(abs(float(vectors[k] @ reference) - cosines[k]) for k in keys)
    direct = float(pool(views, vectors) @ reference)
    shortcut = pool(views, cosines)
    gap = abs(direct - shortcut)
    if not np.allclose([error, gap], 0.0, atol=1e-5):
        raise ValueError(f"Frozen reference drift in {case}: {error}, {gap}")
    return dict(status="checked", n=len(keys), max_cosine_error=error, pooled_error=gap)


def verify(out, weights, full=False):
    import onnxruntime as ort

    source = json.loads(model.read_pinned(model.REID, model.REID_SHA))
    report = json.loads(
        model.read_pinned(
            model.ROOT / "report/tracker/data/n6/frames.json",
            source["inputs"]["frames_report_sha256"],
        )
    )
    inp = model.N.load(model.N.Pack(model.PACK))
    if set(report["accepted"]) != set(inp["cases"]) or len(report["accepted"]) != 28:
        raise ValueError("Expected all 28 accepted sequences")
    params = ort.SessionOptions()
    params.intra_op_num_threads = params.inter_op_num_threads = 1
    params.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    session = ort.InferenceSession(
        model.read_pinned(weights, signals.WEIGHTS_SHA), params, providers=["CPUExecutionProvider"]
    )
    frames = signals.Frames(model.EVIDENCE, signals.frame_pins(model.EVIDENCE, report))
    summary = {
        "onnxruntime": ort.__version__,
        "weights": signals.WEIGHTS_SHA,
        "full": full,
        "cases": {},
    }
    for case in sorted(inp["cases"]):
        result = check_case(case, inp, source, frames, session, full)
        summary["cases"][case] = result
        print(case, result, flush=True)
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT / "features.json")
    parser.add_argument("--weights", type=Path, default=WEIGHTS)
    parser.add_argument("--full", action="store_true", help="Check all detections in seeded cases")
    args = parser.parse_args()
    verify(args.out, args.weights, args.full)
