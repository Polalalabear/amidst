"""Produce sealed, causal traces without opening evaluation labels or making model calls."""

import argparse
import gzip
import hashlib
import io
import json
import math
import time
from pathlib import Path

import tracker_calibrated_open_vlm as v
import tracker_n6_frames as frames
from tracker_motion import ARMS, Candidate, Tracker, signature


def encoded(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def source_hashes():
    return {
        p.name: v.sha(p.read_bytes())
        for p in (Path(__file__), Path(__file__).with_name("tracker_motion.py"))
    }


def seed_of(baseline, rows, ref):
    start = v.N.first_acquire(baseline)
    if not start:
        if ref is not None:
            raise ValueError("reference without acquisition")
        return None
    tick = start[0]
    track = baseline[tick]["tracking"]
    cam, box = track["active_cam"], track["box"]
    if not ref or (ref["tick"], ref["camera_id"], ref["box"]) != (tick, cam, box):
        raise ValueError("reference differs from first acquisition")
    (colour,) = [d["color"] for d in rows[tick]["dets"][cam] if d["bbox"] == box]
    return tick, cam, box, colour


def candidates(case, row, seed, scores, digest):
    from PIL import Image

    t = row["tick"]
    if not seed or t < seed[0]:
        return []
    group = []
    images = {}
    for obs in row["cands"]:
        cam, name = obs["camera_id"], obs["detection_id"]
        idx = int(name.removeprefix("D")) - 1
        if idx < 0 or name != f"D{idx + 1}":
            raise ValueError(name)
        det = row["dets"][cam][idx]
        if det["color"] != seed[3]:
            continue
        box = det["bbox"]
        if cam not in images:
            data = frames.frame_path(v.EVIDENCE, case, t, cam).read_bytes()
            digest.update(encoded([case, t, cam, v.sha(data)]))
            with Image.open(io.BytesIO(data)) as frame:
                if frame.size != (320, 180):
                    raise ValueError("unexpected frame dimensions")
                images[cam] = frame.convert("RGB")
        cosine = scores[f"{t}|{cam}|{name}"][3]
        if cosine is None:
            cosine = 0.0
        if not math.isfinite(cosine) or box[3] <= box[1] or box[2] <= box[0]:
            raise ValueError("invalid detection")
        group.append(
            Candidate(
                t,
                cam,
                tuple(box),
                *obs["ground_xy"],
                det["score"],
                cosine,
                signature(images[cam], box),
                seed[:3] == (t, cam, box),
            )
        )
    if t == seed[0] and sum(c.seed for c in group) != 1:
        raise ValueError("missing or ambiguous seed")
    return group


def replay(out):
    out.mkdir(parents=True, exist_ok=False)
    inp = v.N.load(v.N.Pack(v.PACK))
    features = json.loads(v.read_pinned(v.REID, v.REID_SHA))
    if features["gt_read"] is not False or features["det_fields"][3] != "cos":
        raise ValueError("unexpected feature schema")
    digest = hashlib.sha256()
    results = {arm: {} for arm in ARMS}
    elapsed = []
    for case, rows in sorted(inp["ticks"].items()):
        entry = features["cases"][case]
        seed = seed_of(inp["b1"][case], rows, entry["reference"])
        trackers = {arm: Tracker(arm) for arm in ARMS}
        for arm in ARMS:
            results[arm][case] = []
        for row in rows:
            group = candidates(case, row, seed, entry["dets"], digest)
            for arm, tracker in trackers.items():
                start = time.perf_counter_ns()
                display = tracker.step(row["tick"], group)
                if arm == "cap2":
                    elapsed.append(time.perf_counter_ns() - start)
                results[arm][case].append(display)
    if len(elapsed) != v.N_TICKS or len(inp["ticks"]) != v.N_SEGMENTS:
        raise ValueError("unexpected coverage")
    meta = dict(
        gt_read=False,
        pack=v.N.PACK_MANIFEST_SHA,
        reid=v.REID_SHA,
        frames=digest.hexdigest(),
        sources=source_hashes(),
        displays={},
    )
    for arm, rows in results.items():
        raw = encoded(rows)
        meta["displays"][arm] = v.sha(raw)
        (out / f"{arm}.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    (out / "association-ns.json").write_bytes(encoded(elapsed))
    (out / "manifest.json").write_bytes(encoded(meta))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    replay(parser.parse_args().out)
