"""Serve the #955 participant tools and frozen blind-label grid on loopback."""

from __future__ import annotations

import argparse
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from q1q3_score_timing_955 import CAMERAS, SAFE_SHA, STEP_US, TASKS

HERE = Path(__file__).resolve().parent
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


def handler_for(root, grid):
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
            elif path.startswith("/frames/"):
                self.frame(path.removeprefix("/frames/"))
            else:
                self.send_error(404)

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
    args = parser.parse_args()
    if not 0 <= args.port <= 65535 or args.port in {8785, 8791, 8795, 8796, 56070}:
        parser.error("choose an unused independent loopback port")
    root = args.source_root.resolve(strict=True)
    with ThreadingHTTPServer(
        ("127.0.0.1", args.port), handler_for(root, load_grid(root))
    ) as server:
        print(f"http://127.0.0.1:{server.server_port}/timing", flush=True)
        print(f"http://127.0.0.1:{server.server_port}/label", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
