"""Prepare de-identified synthetic camera views and locally score detector outputs."""

from __future__ import annotations

import argparse
import io
import json
import math
import random
import statistics
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image

if __package__:
    from . import detector_runner as runner
    from . import tracker_n6_frames as frames
else:
    import detector_runner as runner
    import tracker_n6_frames as frames

from amidst.evaluation.e3_scoring import clip_box, iou

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "local/evidence"
MANIFESTS = {
    "rebuilt": "44ae45c9d3fd84a7c1c58868ae145816ea674ca078e28129ee16750b005a64a6",
    "vega": "fa87372c950d1cb9a45b49abea15bf4a98dbd4f4df7a376ac5cd49bf3df6503f",
    "e6": "e929713224851394bca1adaea0008eb0076169f9b8265528a79131c3eda44efc",
    "labels": "95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e",
}
MODELS = ("rtdetr", "yolo26n", "yolo26s")
STRIDE = 25
MAX_BYTES = 54_000_000


def verified(path, digest):
    data = path.read_bytes()
    if runner.sha(data) != digest:
        raise ValueError(f"Content mismatch: {path.name}")
    return data


def write_json(path, doc):
    with path.open("x", encoding="utf-8") as f:
        json.dump(doc, f, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def pixel_only(raw):
    """Always rebuild from the decoded RGB buffer, removing names, metadata and profiles."""
    with Image.open(io.BytesIO(raw)) as im:
        if im.size != (320, 180):
            raise ValueError("Unexpected source dimensions")
        raster = im.convert("RGB").tobytes()
    output = io.BytesIO()
    Image.frombytes("RGB", (320, 180), raster).save(output, format="PNG")
    return output.getvalue()


def build_assets(evidence, out):
    model = evidence / frames.ROOTS["vega"] / "models/rtdetr"
    source = model / "source/rtdetr_pytorch"
    files = {
        p.relative_to(source).as_posix(): p.read_bytes()
        for p in (source / "src").rglob("*.py")
        if not p.is_symlink()
    }
    files["rtdetr.pth"] = (model / "rtdetr_r18vd_dec3_6x_coco_from_paddle.pth").read_bytes()
    for name in ("yolo26n.pt", "yolo26s.pt"):
        files[name] = (out / name).read_bytes()
    runner.validate_assets(files)
    data = io.BytesIO()
    with ZipFile(data, "w") as archive:
        for name in sorted(files):
            archive.writestr(
                ZipInfo(name), files[name], compress_type=ZIP_DEFLATED, compresslevel=1
            )
    data.seek(0)
    hashes = {}
    while part := data.read(MAX_BYTES):
        dest = out / f"models.{len(hashes) + 1:03d}"
        with dest.open("xb") as f:
            f.write(part)
        hashes[dest.name] = runner.sha(part)
    return hashes


def sample(evidence):
    """Sample only the pinned time axis and camera inventory, independently of labels."""
    pack = frames.Pack(evidence / "e8-pack-20261128/pack")
    cases = pack.cases()
    if set(cases) != set(frames.REBUILT + frames.VEGA + frames.E6):
        raise ValueError("Unexpected case inventory")
    batches = []
    rng = random.Random(1036)
    for cid, case in sorted(cases.items()):
        ticks = [r["tick"] for r in pack.rows(case["ticks"])]
        cameras = case["cameras"]
        if ticks != list(range(len(ticks))) or len(set(cameras)) != runner.BATCH:
            raise ValueError("Incomplete frame inventory")
        for tick in ticks[::STRIDE]:
            batch = [(cid, tick, cam) for cam in cameras]
            rng.shuffle(batch)
            batches.append(batch)
    rng.shuffle(batches)
    return batches


def build_views(evidence, out):
    sources = {}
    for kind, directory in frames.ROOTS.items():
        fname = "SHA256SUMS" if kind == "rebuilt" else "MANIFEST.sha256"
        manifest = evidence / directory / fname
        sources[kind] = {
            s.split(maxsplit=1)[1]: s.split()[0]
            for s in verified(manifest, MANIFESTS[kind]).decode().splitlines()
            if s.strip()
        }
    batches = sample(evidence)
    index = []
    archives = {}
    for part, begin in enumerate(range(0, len(batches), 148), 1):
        dest = out / f"views{part}.zip"
        with ZipFile(dest, mode="x") as archive:
            for batch in batches[begin : begin + 148]:
                for cid, tick, cam in batch:
                    kind, _ = frames.frames_source(cid)
                    file = frames.frame_path(evidence, cid, tick, cam)
                    rel = file.relative_to(evidence / frames.ROOTS[kind]).as_posix()
                    raw = file.read_bytes()
                    if runner.sha(raw) != sources[kind][rel]:
                        raise ValueError("Source hash mismatch")
                    png = pixel_only(raw)
                    key = f"{len(index):06d}.png"
                    archive.writestr(ZipInfo(key), png)
                    index.append([key, cid, tick, cam, runner.sha(raw), runner.sha(png)])
        if dest.stat().st_size > MAX_BYTES:
            raise ValueError("Oversize batch")
        archives[dest.name] = runner.sha(dest.read_bytes())
    return {"stride_ticks": STRIDE, "archives": archives, "index": index}


def prepare(evidence, out):
    out.mkdir(parents=True, exist_ok=True)
    assets = build_assets(evidence, out)
    doc = build_views(evidence, out)
    doc["assets"] = assets
    write_json(out / "private-map.json", doc)
    print(f"{len(doc['index'])} images in {len(doc['archives'])} volumes")


def references(evidence, index):
    """Read synthetic people locally. An identity is used only for matching and coverage."""
    original = evidence / frames.ROOTS["e6"]
    rebuilt = evidence / "e3-gt-rebuilt-20261130"
    e6 = verified(original / "MANIFEST.sha256", MANIFESTS["e6"]).decode().splitlines()
    expected = {line.split(maxsplit=1)[1]: line.split()[0] for line in e6 if line.strip()}
    e3 = json.loads(verified(rebuilt / "MANIFEST.json", MANIFESTS["labels"]))
    expected.update({f["path"]: f["sha256"] for f in e3["outputs"]})
    cases = {}
    answer = []
    for _, cid, tick, cam, *_ in index:
        if cid not in cases:
            folder = original if cid in frames.E6 else rebuilt
            rel = f"gt-boxes/{cid}.a-log.json"
            ticks = json.loads(verified(folder / rel, expected[rel]))["ticks"]
            cases[cid] = {row["tick"]: row["actors"] for row in ticks}
        people = {}
        for actor in cases[cid][tick]:
            if actor["present"] and cam in actor["gt_visible"]:
                box = clip_box(actor["gt_boxes"][cam], (320, 180))
                if box is None or actor["id"] in people:
                    raise ValueError("Invalid person annotation")
                people[actor["id"]] = box
        answer.append(people)
    return answer


def aligned_predictions(document, lines):
    """Reject partial, duplicated, re-ordered or differently configured model runs."""
    metadata = lines[0]
    expected = {
        "archives": document["archives"],
        "models": runner.WEIGHTS,
        "rt_source": runner.TREE_SHA,
        "runner": runner.sha(Path(runner.__file__).read_bytes()),
        "warmup": runner.WARMUP,
        "batch": runner.BATCH,
        "min_score": runner.MIN_SCORE,
        "precision": "FP32",
        "ultralytics": runner.YOLO_VERSION,
    }
    if any(metadata.get(k) != v for k, v in expected.items()):
        raise ValueError("Detector input, model or runtime mismatch")
    if (len(lines) - 1) * runner.BATCH != len(document["index"]):
        raise ValueError("Missing or extra batches")
    records = {name: {"ms": [], "gpu_ms": [], "boxes": []} for name in MODELS}
    for i, row in enumerate(lines[1:]):
        if row["first"] != i * runner.BATCH or set(row["results"]) != set(MODELS):
            raise ValueError("Unpaired predictions")
        for name, result in row["results"].items():
            if not (0 < result["gpu_ms"] <= result["ms"] < math.inf):
                raise ValueError("Invalid latency")
            if len(result["boxes"]) != runner.BATCH:
                raise ValueError("Missing view")
            for view in result["boxes"]:
                for x, y, r, b, p in view:
                    if not (0 <= x < r <= 320 and 0 <= y < b <= 180 and runner.MIN_SCORE <= p <= 1):
                        raise ValueError("Invalid detection")
            for k in ("ms", "gpu_ms"):
                records[name][k].append(result[k])
            records[name]["boxes"].extend(result["boxes"])
    return records


def match_frame(boxes, people, confidence, threshold):
    """Greedy matching by descending prediction score to the best unmatched human box."""
    proposals = sorted((b for b in boxes if b[4] >= confidence), key=lambda b: -b[4])
    available = dict(people)
    matches = {}
    for box in proposals:
        if not available:
            break
        key = max(available, key=lambda actor: iou(box, available[actor]))
        overlap = iou(box, available[key])
        if overlap >= threshold:
            gt = available.pop(key)
            distance = (
                math.hypot(box[0] + box[2] - gt[0] - gt[2], box[1] + box[3] - gt[1] - gt[3]) / 2
            )
            matches[key] = (overlap, distance)
    return len(proposals), matches


def distribution(values):
    values = sorted(values)
    n = len(values)
    return {
        "n": n,
        "p50": statistics.median(values) if n else None,
        "p95": values[math.ceil(n * 0.95) - 1] if n else None,
    }


def ratio(num, den):
    return {"n": num, "total": den, "fraction": num / den if den else None}


def score(boxes, labels, confidence=0.15, threshold=0.5):
    proposals = empty = alarms = 0
    matches = {}
    small, targets, visible = set(), set(), set()
    for i, (view, people) in enumerate(zip(boxes, labels, strict=True)):
        n, matched = match_frame(view, people, confidence, threshold)
        proposals += n
        if not people:
            empty += 1
            alarms += n > 0
        for actor, box in people.items():
            visible.add((i, actor))
            if box[3] - box[1] < 32:
                small.add((i, actor))
            if actor == "T":
                targets.add((i, actor))
        matches.update({(i, actor): v for actor, v in matched.items()})
    hits = set(matches)
    return {
        "confidence": confidence,
        "min_iou": threshold,
        "recall": ratio(len(hits), len(visible)),
        "precision": ratio(len(hits), proposals),
        "empty_view_false_alarm": ratio(alarms, empty),
        "false_positives": proposals - len(hits),
        "small_recall": ratio(len(hits & small), len(small)),
        "target_coverage": ratio(len(hits & targets), len(targets)),
        "matched_iou": distribution(pair[0] for pair in matches.values()),
        "center_error_px": distribution(pair[1] for pair in matches.values()),
    }, hits


def first_pixels(index):
    """Order the independently sampled views by source key, keeping one per PNG digest."""
    unique = {}
    for i in sorted(range(len(index)), key=lambda j: index[j][1:4]):
        unique.setdefault(index[i][-1], i)
    return list(unique.values())


def time_coverage(truth, hits):
    eligible = {i // runner.BATCH for i, actors in enumerate(truth) if "T" in actors}
    covered = {i // runner.BATCH for i, actor in hits if actor == "T"}
    return ratio(len(covered), len(eligible))


def serial_rate(durations):
    """Equivalent single-process rate for sequential full batches, with no queue time."""
    total_s = math.fsum(durations) / 1000
    return {
        "total_s": total_s,
        "images_per_s": len(durations) * runner.BATCH / total_s,
        "over_200_ms": sum(t > 200 for t in durations),
    }


def verified_map(evidence, out):
    doc = json.loads((out / "private-map.json").read_bytes())
    ordered = [row for batch in sample(evidence) for row in batch]
    if len(ordered) != len(doc["index"]) or doc["stride_ticks"] != STRIDE:
        raise ValueError("Sample inventory changed")
    for i, (name, cid, tick, cam, _, _) in enumerate(doc["index"]):
        if name != f"{i:06d}.png" or (cid, tick, cam) != ordered[i]:
            raise ValueError("Private map order changed")
    offset = 0
    for name, digest in sorted(doc["archives"].items()):
        with ZipFile(io.BytesIO(verified(out / name, digest))) as archive:
            for key in archive.namelist():
                row = doc["index"][offset]
                if key != row[0] or runner.sha(archive.read(key)) != row[-1]:
                    raise ValueError("Private map content mismatch")
                offset += 1
    if offset != len(ordered):
        raise ValueError("Incomplete view mapping")
    return doc


def summarize(evidence, out):
    private = out / "private-map.json"
    predictions = out / "detections.jsonl"
    doc = verified_map(evidence, out)
    lines = [json.loads(line) for line in predictions.read_bytes().splitlines()]
    models = aligned_predictions(doc, lines)
    truth = references(evidence, doc["index"])
    unique = first_pixels(doc["index"])
    metrics, paired = {}, {}
    for name, arm in models.items():
        primary, hits = score(arm["boxes"], truth)
        paired[name] = hits
        metrics[name] = {
            "primary": primary,
            "any_view_target_coverage": time_coverage(truth, hits),
            "distinct_views": score([arm["boxes"][i] for i in unique], [truth[i] for i in unique])[
                0
            ],
            "batch_ms": distribution(arm["ms"]),
            "serial": serial_rate(arm["ms"]),
            "device_ms": distribution(arm["gpu_ms"]),
            "sensitivity": [
                score(arm["boxes"], truth, conf, overlap)[0]
                for conf in (0.05, 0.15, 0.30, 0.50)
                for overlap in (0.30, 0.50, 0.75)
            ],
            "vs_rtdetr": {
                "additional": len(hits - paired["rtdetr"]),
                "missed": len(paired["rtdetr"] - hits),
            },
        }
    return {
        "models": metrics,
        "metadata": lines[0],
        "views": len(truth),
        "distinct_views": len(unique),
        "predictions_sha256": runner.sha(predictions.read_bytes()),
        "private_map_sha256": runner.sha(private.read_bytes()),
        "stride_ticks": STRIDE,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "score"))
    parser.add_argument("--folder", type=Path, default=EVIDENCE / "model-routing-v12/detector")
    parser.add_argument("--summary", type=Path, help="New JSON output path for score")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(EVIDENCE, args.folder)
    else:
        result = summarize(EVIDENCE, args.folder)
        write_json(args.summary or args.folder / "detector-summary.json", result)
        for model, r in result["models"].items():
            print(model, r["primary"], r["batch_ms"])
