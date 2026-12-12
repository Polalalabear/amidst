"""Causal OSNet template averaging on the unchanged calibrated Qwen + DT replay.

Only inference-side scores and detections enter this stage. A weighted average of
unit embeddings dotted with the fixed reference equals the same weighted average
of frozen cosines. We deliberately do not re-normalize after averaging.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import tracker_calibrated_open_vlm as model
from tracker_evidence_policy import CONTROLS, load_frozen
from tracker_screening import ANSWERS_SHA

A = model.A
DEFAULT = model.EVIDENCE / "model-routing-v12/memory"
ANSWERS = (
    model.ROOT / "report/tracker/data/calibrated-open-vlm-qwen25vl/qwen25vl_full_answers.jsonl"
)
TAU = 0.20
ARMS = {"single": (1, False), "time": (5, False), "views": (1, True), "both": (5, True)}


def det_id(tick, member):
    return f"{tick}|{member['camera_id']}|{member['detection_id']}"


def backward(rows, tick, camera, index, start, length):
    """Trace a unique reciprocal IoU link backwards, stopping on ambiguity or a gap."""
    trace = [A.det_key(tick, camera, index)]
    while len(trace) < length and tick > start and tick - 1 in rows:
        now = rows[tick]["dets"][camera]
        old = rows[tick - 1]["dets"].get(camera, [])
        matches = [
            i for i, d in enumerate(old) if A.iou(d["bbox"], now[index]["bbox"]) >= A.CHAIN_IOU
        ]
        if len(matches) != 1:
            break
        index = matches[0]
        if sum(A.iou(old[index]["bbox"], d["bbox"]) >= A.CHAIN_IOU for d in now) != 1:
            break
        tick -= 1
        trace.append(A.det_key(tick, camera, index))
    return tuple(trace)


def supports(rows, start, length, multiview):
    """For each query candidate, use exactly the tracker observation's own cameras."""
    by_tick = {r["tick"]: r for r in rows}
    for tick, row in by_tick.items():
        if tick < start or tick % model.N3.N3_PARAMS["query_stride_ticks"]:
            continue
        for obs in model.N.merge_observations(row["cands"]):
            members = model.N3.members_key(obs)
            rep = model.N3.representative(members, row["dets"])
            if model.N3.crop_rows(rep["box"]) < model.N3.N3_PARAMS["min_crop_rows"]:
                continue
            views = []
            for det in obs["members"] if multiview else [rep]:
                camera, index = det["camera_id"], int(det["detection_id"][1:]) - 1
                height = model.N3.crop_rows(row["dets"][camera][index]["bbox"])
                if height >= model.N3.N3_PARAMS["min_crop_rows"]:
                    views.append((height, backward(by_tick, tick, camera, index, start, length)))
            yield det_id(tick, rep), views


def pool(views, cosine):
    """Mean within a view, then weight each retained view by current crop height."""
    if not views or any(weight <= 0 or not trace for weight, trace in views):
        raise ValueError("Missing or empty contributing view")
    if len(views) == 1 and len(views[0][1]) == 1:
        return cosine[views[0][1][0]]
    merged = sum(h * (sum(cosine[k] for k in trace) / len(trace)) for h, trace in views)
    return merged / sum(h for h, _ in views)


class Memory:
    def __init__(self, inputs, frozen, length, multiview):
        self.scores = {}
        self.used = Counter()
        if frozen["gt_read"] is not False or frozen["det_fields"][3] != "cos":
            raise ValueError("Invalid inference features")
        for cid, case in inputs["cases"].items():
            ref = A.reference_of(inputs["b1"][cid])
            src = frozen["cases"][cid]
            if ref is None:
                if src["reference"] is not None:
                    raise ValueError("Unexpected seed")
                continue
            if (
                any(src["reference"][k] != v for k, v in ref.items())
                or src["family"] != case["family"]
            ):
                raise ValueError("Appearance source mismatch")
            cosine = {k: x[3] for k, x in src["dets"].items()}
            cal = frozen["calibration"][src["family"]]["reid"]
            for key, views in supports(inputs["ticks"][cid], ref["tick"], length, multiview):
                score = pool(views, cosine)
                if not math.isfinite(score) or (cid, key) in self.scores:
                    raise ValueError("Non-finite or duplicate appearance evidence")
                lr = math.exp(A.loglr(cal, score))
                clamp = model.N3L.LR_CLAMP
                self.scores[cid, key] = (
                    max(1 / clamp, min(lr, clamp)),
                    any(len(t) > 1 for _, t in views),
                    len(views) > 1,
                )

    def lr(self, case_id, tick, rep):
        result, history, views = self.scores[case_id, det_id(tick, rep)]
        self.used.update(queries=1, temporal=int(history), multiview=int(views))
        return result


def run_arm(arm, output):
    inputs, source, _, hops = load_frozen(ANSWERS)
    frozen = json.loads(model.read_pinned(model.REID, model.REID_SHA))
    evidence = Memory(inputs, frozen, *ARMS[arm])
    result = model.replay_arm(inputs, source, evidence, "lr", TAU, hops)
    rows = {cid: r["rows"] for cid, r in result.items()}
    digest = model.sha(model.N.dump_bytes(rows))
    if arm == "single" and digest != CONTROLS["all"]:
        raise ValueError("Unmodified display differs from the frozen Qwen + DT control")
    counts = model.N3.query_counts(result)
    if evidence.used["queries"] != counts["questions_excluding_too_small"]:
        raise ValueError("Unequal evidence and query counts")
    service, accepted = {}, {}
    for cid, run in result.items():
        for q in run["log"]["queries"]:
            if q["status"] in ("TOO_SMALL", "NOT_CACHED", "NO_ANSWER"):
                continue
            key = (cid, q["t_e"], tuple(q["members"]))
            service[json.dumps(key)] = max(source.lookup(*key)["latencies_s"])
            if q["status"] == "ANSWERED":
                accepted[json.dumps(key)] = (q["t_a"] - q["t_e"]) / 5
    raw = model.N.dump_bytes({"rows": rows, "service": service, "adopt": accepted})
    (output / f"{arm}.json.gz").write_bytes(gzip.compress(raw, compresslevel=3, mtime=0))
    print(arm, digest, counts, dict(evidence.used), flush=True)
    return {
        "arm": arm,
        "sha256": model.sha(raw),
        "display_sha256": digest,
        "counts": counts,
        "support": dict(evidence.used),
    }


def run(output, workers):
    output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(run_arm, name, output) for name in ARMS]
        records = [job.result() for job in jobs]
    doc = dict(
        arms=records,
        gt_read=False,
        tau=TAU,
        reid=model.REID_SHA,
        answers=ANSWERS_SHA,
        pairs=model.PAIRS_SHA,
        pack=model.N.PACK_MANIFEST_SHA,
        graph=model.DT_GRAPH_SHA,
    )
    (output / "manifest.json").write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT / "replay")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    run(args.out, args.workers)
