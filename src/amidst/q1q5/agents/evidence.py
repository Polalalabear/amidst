"""Prepare input evidence shared by the tracking and camera handoff controllers."""

from __future__ import annotations

import hashlib
import io
import json


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def body_sha256(body: dict) -> str:
    return _sha(json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode())


def colors_of(observation: dict) -> tuple:
    verdicts = (observation.get('color') or {}).get('verdicts') or {}
    return tuple(sorted(k for k, v in verdicts.items() if v in ('STRONG', 'WEAK')))


def iou(a, b) -> float:
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def annotate(png_or_jpeg: bytes, boxes, label: str) -> bytes:
    """Current frame with numbered boxes (the ids the Agent answers with) -> JPEG. Rendered synthetic frames only (D340)."""
    from PIL import Image, ImageDraw
    im = Image.open(io.BytesIO(png_or_jpeg)).convert('RGB')
    dr = ImageDraw.Draw(im)
    for cid, box in boxes:
        dr.rectangle(box, outline=(255, 220, 0), width=2)
        dr.rectangle((box[0], box[1], box[0] + 26, box[1] + 14), fill=(255, 220, 0))
        dr.text((box[0] + 3, box[1] + 1), cid, fill=(0, 0, 0))
    dr.rectangle((0, 0, 150, 14), fill=(0, 0, 0))
    dr.text((3, 1), label, fill=(255, 255, 255))
    out = io.BytesIO()
    im.save(out, 'JPEG', quality=85)
    return out.getvalue()


def crop_jpeg(png_or_jpeg: bytes, box) -> bytes:
    from PIL import Image
    im = Image.open(io.BytesIO(png_or_jpeg)).convert('RGB')
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    c = im.crop((max(0, x0 - .15 * w), max(0, y0 - .1 * h), min(im.width, x1 + .15 * w), min(im.height, y1 + .1 * h)))
    out = io.BytesIO()
    c.save(out, 'JPEG', quality=90)
    return out.getvalue()
