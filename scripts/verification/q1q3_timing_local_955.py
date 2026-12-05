"""Serve the #955 participant tools and frozen blind-label grid on loopback."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from q1q3_score_timing_955 import CAMERAS, SAFE_SHA, STEP_US, TASKS

HERE = Path(__file__).resolve().parent
TIMING_RUNTIME_PATHS = (
    "frontend/workbench-v2",
    ":(exclude)frontend/workbench-v2/research-replay.*",
    "src",
    "configs/q1q5",
    "scripts/qa_demo_update.py",
    "scripts/serve_demo_integration.py",
    "scripts/demo_dependency_config.py",
    "scripts/demo_eightcam.py",
    "scripts/demo_estimate.py",
    "scripts/run_cross_camera_demo.py",
)
FILES = {
    "/": ("q1q3_timing_955.html", "text/html; charset=utf-8"),
    "/timing": ("q1q3_timing_955.html", "text/html; charset=utf-8"),
    "/q1q3_timing_955.js": ("q1q3_timing_955.js", "text/javascript; charset=utf-8"),
    "/label": ("q1q3_label_955.html", "text/html; charset=utf-8"),
    "/q1q3_label_955.js": ("q1q3_label_955.js", "text/javascript; charset=utf-8"),
}


def pinned(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"PIN_MISMATCH: {path.name}")
    return data


def load_grid(root):
    manifest = json.loads(pinned(root / "SAFE_MANIFEST.json", SAFE_SHA))
    grid = []
    for task_id, (run_id, window) in TASKS.items():
        label = "A4-1" if task_id == "A3" else "B4-1"
        relative = f"runs/{label}.json"
        run = json.loads(pinned(root / relative, manifest["files"][relative]))
        if run["run_id"] != run_id or set(run["camera_ids"]) != CAMERAS or run["fps"] != 5:
            raise ValueError("FROZEN_RUN_SCOPE_MISMATCH")
        frames = {(row["camera_id"], row["source_time_us"]): row for row in run["frames"]}
        for camera in sorted(CAMERAS):
            for stamp in range(*window, STEP_US):
                row = frames[(camera, stamp)]
                expected = row["sha256"]
                ref = f"rgb/{run_id}/{camera}/{row['frame_index']:06d}.png"
                if (
                    ref != row["relative_path"]
                    or row["frame_index"] * STEP_US != stamp
                    or manifest["files"].get(ref) != expected
                ):
                    raise ValueError("FROZEN_FRAME_SCOPE_MISMATCH")
                grid.append(
                    {
                        "task_id": task_id,
                        "run_id": run_id,
                        "camera_id": camera,
                        "source_time_us": stamp,
                        "frame_index": row["frame_index"],
                        "source_relative_path": ref,
                        "source_rgb_sha256": expected,
                    }
                )
    return grid


def candidate_clocks(root):
    manifest = json.loads(pinned(root / "SAFE_MANIFEST.json", SAFE_SHA))
    clocks = {}
    for task, label in (("A3", "A4-1"), ("B1", "B4-1")):
        relative = f"clocks/{label}.json"
        clocks[task] = json.loads(pinned(root / relative, manifest["files"][relative]))
    return clocks


def verify_candidate(port, expected_commit, frozen_clock):
    listeners = subprocess.check_output(
        ["lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], text=True, timeout=4
    ).split()
    if len(set(listeners)) != 1 or not listeners[0].isdigit():
        raise ValueError("CANDIDATE_LISTENER_NOT_UNIQUE")
    cwd_records = subprocess.check_output(
        ["lsof", "-a", "-p", listeners[0], "-d", "cwd", "-Fn"], text=True, timeout=4
    ).splitlines()
    (working_tree,) = [line[1:] for line in cwd_records if line.startswith("n")]
    commit = subprocess.check_output(
        ["git", "-C", working_tree, "rev-parse", "HEAD"], text=True, timeout=4
    ).strip()
    tracked_changes = subprocess.check_output(
        [
            "git",
            "-C",
            working_tree,
            "status",
            "--porcelain",
            "--untracked-files=no",
            "--",
            *TIMING_RUNTIME_PATHS,
        ],
        text=True,
        timeout=4,
    )
    if commit != expected_commit or tracked_changes:
        raise ValueError("CANDIDATE_CHECKOUT_MISMATCH")

    connection = HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        connection.request("GET", "/api/q_bootstrap")
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("CANDIDATE_BOOTSTRAP_UNAVAILABLE")
        bootstrap = json.loads(response.read(4_000_000))
    finally:
        connection.close()
    (run,) = [row for row in bootstrap["runs"] if row["run_id"] == frozen_clock["run_id"]]
    clock = run["clock_mapping"]
    if (
        bootstrap.get("default_switch_mode") != "RULE_ONLY"
        or bootstrap.get("eightcam", {}).get("status") != "READY"
        or run.get("agent_available") is not False
        or set(run["camera_ids"]) != CAMERAS
        or any(
            clock.get(key) != frozen_clock[key]
            for key in ("clock_id", "content_sha256", "wall_origin", "source_duration_us")
        )
    ):
        raise ValueError("CANDIDATE_SOURCE_MISMATCH")
    return {
        "candidate_origin": f"http://127.0.0.1:{port}",
        "candidate_commit": commit,
        "run_id": run["run_id"],
        "clock_id": clock["clock_id"],
        "clock_sha256": clock["content_sha256"],
        "clock_start": clock["wall_origin"][11:19],
        "mode": bootstrap["default_switch_mode"],
    }


def handler_for(root, grid, clocks, candidate_port, candidate_commit):
    catalog = json.dumps({"safe_manifest_sha256": SAFE_SHA, "frames": grid}).encode()

    class Handler(BaseHTTPRequestHandler):
        def send_bytes(self, data, mime):
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):  # noqa: N802
            allowed_hosts = {
                f"127.0.0.1:{self.server.server_port}",
                f"localhost:{self.server.server_port}",
            }
            if self.headers.get("Host") not in allowed_hosts:
                self.send_error(400)
                return
            path = urlsplit(self.path).path
            if path in FILES:
                name, mime = FILES[path]
                self.send_bytes((HERE / name).read_bytes(), mime)
            elif path == "/catalog":
                self.send_bytes(catalog, "application/json")
            elif path.startswith("/preflight/"):
                self.preflight(path.removeprefix("/preflight/"))
            elif path.startswith("/frames/"):
                self.frame(path.removeprefix("/frames/"))
            else:
                self.send_error(404)

        def preflight(self, task):
            if task not in clocks:
                self.send_error(404)
                return
            try:
                result = verify_candidate(candidate_port, candidate_commit, clocks[task])
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                self.send_error(409, "Pinned candidate or run not verified")
                return
            self.send_bytes(json.dumps(result).encode(), "application/json")

        def frame(self, number):
            if not number.isascii() or not number.isdigit() or len(number) > 3:
                self.send_error(404)
                return
            index = int(number)
            if index >= len(grid):
                self.send_error(404)
                return
            row = grid[index]
            source = root / row["source_relative_path"]
            if source.resolve() != source:
                self.send_error(404)
                return
            try:
                image = pinned(source, row["source_rgb_sha256"])
            except FileNotFoundError:
                self.send_error(404)
                return
            except (OSError, ValueError):
                self.send_error(409)
                return
            self.send_bytes(image, "image/png")

        def log_message(self, *_args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--candidate-port", type=int, required=True)
    parser.add_argument("--candidate-commit", required=True)
    args = parser.parse_args()
    protected_ports = {8785, 8791, 8795, 8796}
    if (
        not 1 <= args.candidate_port <= 65535
        or args.candidate_port in protected_ports
        or re.fullmatch("[0-9a-f]{40}", args.candidate_commit) is None
        or not 0 <= args.port <= 65535
        or args.port in protected_ports | {args.candidate_port}
    ):
        parser.error("choose distinct, unprotected loopback ports and a full candidate commit")
    root = args.source_root.resolve(strict=True)
    with ThreadingHTTPServer(
        ("127.0.0.1", args.port),
        handler_for(
            root,
            load_grid(root),
            candidate_clocks(root),
            args.candidate_port,
            args.candidate_commit,
        ),
    ) as server:
        print(f"http://127.0.0.1:{server.server_port}/timing", flush=True)
        print(f"http://127.0.0.1:{server.server_port}/label", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
