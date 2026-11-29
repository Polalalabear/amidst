#!/usr/bin/env python3
"""Crop the LOCAL workbench captures into the poster and slide JPGs and record their provenance.

Raw PNGs come from capture_screenshots.mjs and stay LOCAL. Run from the repository root:

    AMIDST_ARTIFACTS=<checkout>/local/evidence python3 report/poster/build_screenshots.py

Writes report/poster/screenshots/*.jpg, the slide deck's shot_*.jpg assets and screenshots/manifest.json. Only crops, scaling and plain margins; no content is edited.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw

POSTER_DIR = Path(__file__).resolve().parent
REPO_ROOT = POSTER_DIR.parents[1]
OUT_DIR = POSTER_DIR / "screenshots"
CAPTURE_REL = "poster-screens-20261129/raw"
DEMO_COMMIT = "0c4906d4b5c0fff07380239441f51a7a180058ad"
OUTPUT_SIZE = (1200, 818)
MAX_BYTES = 300_000

# output name -> list of (raw capture, crop box in source pixels); two entries are stacked top to bottom.
PANELS: dict[str, list[tuple[str, tuple[int, int, int, int]]]] = {
    "1_query": [("query-parse.png", (300, 106, 1140, 413)), ("query-results.png", (0, 90, 1440, 540))],
    "2_eight_cameras": [("eight-cameras.png", (0, 68, 2100, 1430))],
    "3_camera_switch": [("camera-switch.png", (0, 68, 1440, 1050))],
    "4_evidence_review": [("evidence-review.png", (0, 68, 1440, 1050))],
}
DIVIDER = 6
SLIDE_DIR = REPO_ROOT / "report" / "slides" / "slides" / "amidst-q1q5" / "assets"
# slide asset -> (parts, output width). Height follows the crop's own aspect; nothing is scaled up.
# the eight frames of the camera wall, without each tile's header bar; laid out 4 x 2 in the wall's own order
SCENE_FRAMES = [("camera-wall.png", (x, y, x + 335, y + 187)) for y in (222, 438) for x in (40, 382, 724, 1065)]
GRIDS = {"shot_scene": 4}  # panels arranged as a grid with this many columns instead of stacked
SLIDE_PANELS: dict[str, tuple[list[tuple[str, tuple[int, int, int, int]]], int]] = {
    "shot_scene": (SCENE_FRAMES, 1358),
    "shot_query": (PANELS["1_query"], 1440),
    "shot_eight_cameras": (PANELS["2_eight_cameras"], 1600),
    "shot_camera_switch": (PANELS["3_camera_switch"], 1440),
    "shot_evidence_review": (PANELS["4_evidence_review"], 1440),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def grid(crops: list[Image.Image], columns: int) -> Image.Image:
    width, height = crops[0].size
    rows = (len(crops) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * width + (columns - 1) * DIVIDER, rows * height + (rows - 1) * DIVIDER), "white")
    for index, crop in enumerate(crops):
        canvas.paste(crop, ((index % columns) * (width + DIVIDER), (index // columns) * (height + DIVIDER)))
    return canvas


def compose(raw_dir: Path, parts: list[tuple[str, tuple[int, int, int, int]]], columns: int | None = None) -> Image.Image:
    """Crop each part, then stack them at a common width (or arrange equal crops as a grid)."""
    crops = [Image.open(raw_dir / name).convert("RGB").crop(box) for name, box in parts]
    if columns:
        return grid(crops, columns)
    width = max(c.width for c in crops)
    scaled = [c.resize((width, round(c.height * width / c.width)), Image.LANCZOS) for c in crops]
    height = sum(c.height for c in scaled) + DIVIDER * (len(scaled) - 1)
    canvas = Image.new("RGB", (width, height), "white")
    top = 0
    for index, crop in enumerate(scaled):
        canvas.paste(crop, (0, top))
        top += crop.height
        if index < len(scaled) - 1:
            ImageDraw.Draw(canvas).rectangle([0, top, width, top + DIVIDER - 1], fill=(201, 200, 193))
            top += DIVIDER
    return canvas


def fit(image: Image.Image) -> Image.Image:
    """Scale to the panel size without distortion; any remaining margin takes the capture's own background colour."""
    scale = min(OUTPUT_SIZE[0] / image.width, OUTPUT_SIZE[1] / image.height)
    resized = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    panel = Image.new("RGB", OUTPUT_SIZE, image.getpixel((2, image.height - 2)))
    panel.paste(resized, ((OUTPUT_SIZE[0] - resized.width) // 2, (OUTPUT_SIZE[1] - resized.height) // 2))
    return panel


def main() -> int:
    root = Path(os.environ.get("AMIDST_ARTIFACTS") or REPO_ROOT / "local" / "evidence")
    raw_dir = root / CAPTURE_REL
    capture = raw_dir / "capture.json"
    if not capture.is_file():
        print(f"ERROR: raw captures not found under {CAPTURE_REL}; run capture_screenshots.mjs first.", file=sys.stderr)
        return 2
    OUT_DIR.mkdir(exist_ok=True)

    def write(target: Path, image: Image.Image, parts) -> dict:
        for quality in (88, 84, 80, 74, 68):
            image.save(target, "JPEG", quality=quality, optimize=True)
            if target.stat().st_size < MAX_BYTES:
                break
        else:
            raise ValueError(f"{target.name} stays above {MAX_BYTES} bytes")
        return {
            "file": target.name, "bytes": target.stat().st_size, "sha256": sha256(target),
            # each recorded path carries its SHA-256 two lines below
            "sources": [{"path": f"local/evidence/{CAPTURE_REL}/{raw}",  # local-ref-ignore
                         "bytes": (raw_dir / raw).stat().st_size,
                         "sha256": sha256(raw_dir / raw), "crop_box": list(box)} for raw, box in parts],
        }

    panels = [write(OUT_DIR / f"{name}.jpg", fit(compose(raw_dir, parts)), parts) for name, parts in PANELS.items()]
    slide_panels = []
    for name, (parts, width) in SLIDE_PANELS.items():
        image = compose(raw_dir, parts, GRIDS.get(name))
        width = min(width, image.width)
        image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
        slide_panels.append(write(SLIDE_DIR / f"{name}.jpg", image, parts))
    record = json.loads(capture.read_text(encoding="utf-8"))
    manifest = {
        "schema": "poster_screenshots_v1",
        "demo_commit": DEMO_COMMIT,
        "captured_at": record["captured_at"],
        "capture_script": "report/poster/capture_screenshots.mjs",
        "capture_receipt": {"path": f"local/evidence/{CAPTURE_REL}/capture.json",  # local-ref-ignore
                            "sha256": sha256(capture)},
        "api_requests": record["posts"],
        "identity_status": "UNCONFIRMED",
        "panels": panels,
        "slide_panels": slide_panels,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                                           newline="\n")
    for panel in panels + slide_panels:
        print(f"{panel['file']}: {panel['bytes']} bytes {panel['sha256'][:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
