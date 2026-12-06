"""Diagnostic replay of the production recorded workbench, without a listener."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys

parser = ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path, help="Clean checkout of the product commit under test.")
parser.add_argument("bundle", type=Path, help="Approved 8CAM safe bundle.")
parser.add_argument("output", type=Path, help="New directory outside the source bundle.")
parser.add_argument("--label", choices=("A4-1", "B4-1"), default="B4-1")
args = parser.parse_args()
source_tree = args.source.resolve(strict=True)
bundle = args.bundle.resolve(strict=True)
out = args.output.resolve()
if out.is_relative_to(bundle) or out.exists():
    parser.error("Specify a fresh output directory outside the bundle.")
def git(*argv):
    return subprocess.check_output(["git", "-C", str(source_tree), *argv], text=True).strip()
if git("status", "--porcelain", "--untracked-files=no"):
    parser.error("The product checkout has tracked changes.")
head = git("rev-parse", "HEAD")
sys.path[:0] = [str(source_tree / "scripts"), str(source_tree / "src"), str(source_tree)]
from demo_eightcam import RECEIPT, metadata_for, prepare_eightcam
from serve_demo_integration import Demo, QAPI, REPO, bind_annotations, load_scene_graphs
if REPO.resolve() != source_tree:
    parser.error("Product imports do not match the requested source.")

approved_reads = {str(bundle / rel) for rel in metadata_for(args.label)}
actual_reads = set()
# The demo bundle convention is $PROJECT/local/data/<release>/bundle/safe.
# Scope local-artifact guards to those roots; system installations can live in /usr/local.
local_roots = {source_tree / "local"}
local_roots.update(p for p in bundle.parents if p.name == "local" and (p / "data").is_dir())


def isolation(event, values):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo"}:
        raise RuntimeError(f"Forbidden network during replay {event}")
    if event == "open" and isinstance(values[0], (str, bytes)):
        name = Path(values[0] if isinstance(values[0], str) else values[0].decode()).absolute()
        if name.is_relative_to(bundle):
            if str(name) not in approved_reads or values[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
                raise RuntimeError("Replay read exceeds safe metadata allowlist")
            actual_reads.add(str(name))
        if any(part in {"gt_private", "gt_scoring", "scoring_only"} for part in name.parts):
            raise RuntimeError("Scoring input is not allowed during product replay")
        if any(name.is_relative_to(root) for root in local_roots) and not (
            name.is_relative_to(bundle) or name.is_relative_to(out)
            or any(name.is_relative_to(REPO / rel) for rel in ("src", "scripts", "configs", "docs", "data"))
        ):
            raise RuntimeError(f"Unexpected local artifact during replay: {name}")


manifest_sha = sha256((bundle / "SAFE_MANIFEST.json").read_bytes()).hexdigest()
sys.addaudithook(isolation)
source, reason = prepare_eightcam(bundle)
assert reason is None, reason
selected = next(s for s in source.sources if s.label == args.label)
graphs = load_scene_graphs("r004")
run, (interval, frames, clock_id), positions, calibration = Demo.load_eightcam(selected, graphs)
run = bind_annotations(run, REPO / "configs/q1q5/scene_annotations_v1.json")
key = (run.catalog["scene_id"], run.catalog["run_id"])
app = Demo.__new__(Demo)
app.sessions, app.scenes = {}, {key[0]}
app.core_track_keys, app.cross = {key}, {}
app.positions, app.calibrations = {key: positions}, {key: calibration}
app.api = QAPI([run], max_responses=512, max_media_refs=4096,
               camera_display_positions=app.positions, track_estimator=app.estimate)
clock = run.bindings.clock
session = app.call("session", {"role": "demo"})["session_ref"]
request = {
    "schema_version": "q-core.track-request.v1", "session_ref": session, "scene_id": key[0], "run_id": key[1],
    "feature": {"class_label": "person", "color_label": None}, "region_ids": [], "switch_mode": "RULE_ONLY",
    "time": {"kind": "WALL", "timezone": "Asia/Taipei",
             "wall_range": [clock.source_to_wall(0), clock.source_to_wall(clock.duration_us)]},
}
doc = app.call("q_core_track", request)
assert doc["resolved_time"]["source_range_us"] == [0, clock.duration_us]
assert doc["identity_verdict"] == "UNCONFIRMED"
assert doc["physical_navigation"] == "UNKNOWN" and doc["provenance"]["gt_read"] is False
ids = sorted({oid for s in doc["sightings"] for oid in s["observation_ids"]})
boxes = {}
for offset in range(0, len(ids), 128):
    result = app.call("q_track_boxes", {"session_ref": session, "scene_id": key[0], "run_id": key[1],
                                     "observation_ids": ids[offset:offset + 128]})
    boxes.update(result["observations"])
rgb_pins = {camera: [cam_frames[i][1] for i in sorted(cam_frames)] for camera, cam_frames in sorted(frames.items())}
source_info = {
    "production_source_sha": head, "case": args.label, "input_run_label": args.label,
    "rgb_frame_serialization": "sorted-key compact JSON, camera ID to PNG-file SHA-256 list ordered by 0-based source frame index",
    "rgb_frames_manifest_sha256": sha256(json.dumps(rgb_pins, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    "safe_bundle_manifest_sha256": manifest_sha,
    "pinned_git_receipt_sha256": sha256(RECEIPT.read_bytes()).hexdigest(),
    "clock_id": clock_id, "duration_us": clock.duration_us, "interval_us": interval,
    "metadata_pins_sha256": {rel: selected.pins[rel] for rel in metadata_for(args.label)},
    "actual_safe_metadata_reads": sorted(str(Path(n).relative_to(bundle)) for n in actual_reads),
    "observations_content_sha256": run.bindings.index_sha256, "clock_content_sha256": clock.content_sha256,
    "camera_graph_content_sha256": run.bindings.camera_graph_sha256, "parameter_content_sha256": run.bindings.parameter_sha256,
    "camera_geometry": {r["camera_id"]: {"width": r["width"], "height": r["height"]} for r in calibration[0]["cameras"]},
    "media_bytes_read": 0, "network_access": False, "model_calls": 0,
}
out.mkdir(parents=True)
request["session_ref"] = "ephemeral demo session"
for filename, obj in {"request.json": request, "response.json": doc, "boxes.json": boxes,
                      "inputs.json": source_info, "rgb-pins.json": rgb_pins}.items():
    (out / filename).write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
print("RULE_ONLY", head, doc["output_sha256"], len(ids), "observations")
