"""Build a local relevance key and a separate unlabeled text-to-image query bank."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import detector_benchmark as detector  # noqa: E402

BASE = ROOT / "local/evidence/model-routing-v12"
MAPPING_SHA = "d92e495e2e26f8dd7c72c385bcb6c34014d3066c7713324bc78ea26fbc10c3dd"
TEXTS = (
    "找出畫面中有穿紅色上衣的人的影像。",
    "找出畫面中有穿藍色上衣的人的影像。",
    "找出紅色上衣和藍色上衣的人同時出現的影像。",
    "找出有紅色上衣的人，且沒有藍色上衣的人的影像。",
    "找出有藍色上衣的人，且沒有紅色上衣的人的影像。",
)
EXPECTED = {"none": 54, "red": 344, "blue": 14, "both": 67}
N_PER_GROUP = 14


def digest(data):
    return hashlib.sha256(data).hexdigest()


def category(actors):
    """Use renderer visibility, never predicted color or model scores."""
    ids = set(actors)
    if ids - {"T", "A", "B", "C"}:
        raise ValueError("Unrecognized synthetic actor")
    red, blue = bool(ids & {"T", "A", "B"}), "C" in ids
    if red and blue:
        return "both"
    if red or blue:
        return "red" if red else "blue"
    return "none"


def relevance(group):
    if group not in EXPECTED:
        raise ValueError("Unknown category")
    return [
        group in ("red", "both"),
        group in ("blue", "both"),
        group == "both",
        group == "red",
        group == "blue",
    ]


def sample(index, references, count=N_PER_GROUP):
    seen, groups = {}, defaultdict(list)
    for (name, _, _, _, _, sha), actors in zip(index, references, strict=True):
        if not re.fullmatch(r"[0-9]{6}\.png", name):
            raise ValueError("Non-numeric image")
        label = category(actors)
        if sha in seen:
            if seen[sha] != label:
                raise ValueError("Label conflict on identical pixels")
            continue
        seen[sha] = label
        groups[label].append((name, sha))
    chosen = []
    for label in EXPECTED:
        group = sorted(groups[label], key=lambda item: digest(("select/" + item[1]).encode()))
        if count <= 0 or len(group) < count:
            raise ValueError("Insufficient distinct views")
        chosen.extend((name, sha, label) for name, sha in group[:count])
    chosen.sort(key=lambda x: digest(("order/" + x[1]).encode()))
    return chosen, dict(Counter(seen.values()))


def build(folder):
    doc = json.loads(detector.verified(folder / "private-map.json", MAPPING_SHA))
    index = doc["index"]
    if len(index) != 2368 or doc["stride_ticks"] != 25:
        raise ValueError("Unexpected sampling clock")
    chosen, census = sample(index, detector.references(detector.EVIDENCE, index))
    if census != EXPECTED:
        raise ValueError("Unexpected deduplicated population")
    expected = {name: sha for name, sha, _ in chosen}
    if len(expected) != 56:
        raise ValueError("Duplicate image")
    for filename, sha in doc["archives"].items():
        archive = folder / filename
        detector.verified(archive, sha)
        with ZipFile(archive) as z:
            for name in z.namelist():
                if name in expected and digest(z.read(name)) != expected.pop(name):
                    raise ValueError("Image content mismatch")
    if expected:
        raise ValueError("Missing images")
    bank = {"queries": list(TEXTS), "images": [name for name, _, _ in chosen]}
    raw = (json.dumps(bank, ensure_ascii=False, indent=2) + "\n").encode()
    private = dict(
        public_sha256=digest(raw),
        mapping_sha256=MAPPING_SHA,
        distinct=census,
        relevance=[relevance(group) for _, _, group in chosen],
    )
    return raw, private


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--detector", type=Path, default=BASE / "detector")
    ap.add_argument("--out", type=Path, default=BASE / "text")
    args = ap.parse_args()
    public, private = build(args.detector)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "text-input.json").write_bytes(public)
    (args.out / "local-labels.json").write_text(json.dumps(private, indent=2) + "\n")
    print(
        digest(public),
        "positives",
        [sum(column) for column in zip(*private["relevance"], strict=True)],
    )
