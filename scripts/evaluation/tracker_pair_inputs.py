"""Prepare numeric-only synthetic JPEG pairs from the locally pinned inference bank."""

import hashlib
import io
import json
import zipfile
from pathlib import Path

MANIFEST_SHA = "9d14f3ed58e00c2b891e875403710011dbe42a0920a0fee7225d4f71a19b8941"


def items(source):
    raw = (source / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise ValueError("unexpected pair bank")
    doc = json.loads(raw)
    entries = doc["items"]
    if doc["gt_read"] is not False or len({p["pair_id"] for p in entries}) != 1792:
        raise ValueError("expected 1792 inference pairs")
    return entries


def pack(source, output):
    from PIL import Image

    pairs = items(source)
    with zipfile.ZipFile(output, "x") as archive:
        for i, row in enumerate(pairs):
            data = (source / row["image"]).read_bytes()
            if i != row["idx"] or hashlib.sha256(data).hexdigest() != row["image_sha256"]:
                raise ValueError(f"invalid pair {i}")
            with Image.open(io.BytesIO(data)) as im:
                if (
                    im.format != "JPEG"
                    or im.size != (340, 320)
                    or set(im.info) - {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi"}
                ):
                    raise ValueError(f"unexpected image or metadata at {i}")
                im.verify()
            archive.writestr(zipfile.ZipInfo(f"{i:04}.jpg"), data)
    return hashlib.sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(pack(args.source, args.output))
