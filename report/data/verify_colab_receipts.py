"""Verify frozen Colab returns without extracting, scoring or calling a model."""

import argparse
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

RECEIPTS = Path(__file__).with_name("colab_receipts.json")


def check_bytes(data, expected, label):
    if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
        raise ValueError(f"Content mismatch: {label}")


def verify_wp5(root, wp5):
    old = wp5["v1_failed_pilot"]
    check_bytes((root / old["preserved_local_path"]).read_bytes(), old, "WP5 v1")
    later = wp5["v3_1_warn_pilot"]
    manifest = root / later["manifest_local_path"]
    raw = manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != later["manifest_sha256"]:
        raise ValueError("WP5 manifest mismatch")
    seen = set()
    for line in raw.decode().splitlines():
        digest, name = line.split(maxsplit=1)
        path = (manifest.parent / name).resolve()
        if not path.is_relative_to(manifest.parent.resolve()) or path in seen:
            raise ValueError(f"Invalid WP5 member: {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"WP5 member mismatch: {name}")
        seen.add(path)
    if not seen or len(seen) != later["verified_payload_files"]:
        raise ValueError("Incomplete WP5 manifest")


def verify(root, records):
    archives = records["archives"]
    if not archives or len({a["local"] for a in archives}) != len(archives):
        raise ValueError("Missing or duplicate archive records")
    groups = {}
    checked = []
    counts = Counter()
    for archive in archives:
        path = root / archive["local"]
        if not path.is_file() and archive.get("optional_history"):
            continue
        check_bytes(path.read_bytes(), archive, path.name)
        members = archive.get("members")
        if members is None:
            if not archive.get("optional_history"):
                raise ValueError(f"No expected members: {path.name}")
            continue
        if not members:
            raise ValueError("Empty member inventory")
        with zipfile.ZipFile(path) as z:
            if sorted(z.namelist()) != sorted(members):
                raise ValueError(f"Member inventory mismatch: {path.name}")
            for name, expected in members.items():
                if Path(name).name != name:
                    raise ValueError(f"Expected flat member: {name}")
                raw = z.read(name)
                check_bytes(raw, expected, name)
                if (path.parent / name).read_bytes() != raw:
                    raise ValueError(f"Extracted file differs: {name}")
                if name.endswith(".jsonl"):
                    rows = [json.loads(line) for line in raw.splitlines()]
                    ids = {r["pair_id"]: r.get("set") for r in rows}
                    if not rows or len(ids) != len(rows) or len(rows) != expected["rows"]:
                        raise ValueError(f"Invalid row count or repeated pair: {name}")
                    if Counter(r["status"] for r in rows) != expected["status"]:
                        raise ValueError(f"Unexpected raw status counts: {name}")
                    if "sets" in expected and Counter(ids.values()) != expected["sets"]:
                        raise ValueError(f"Unexpected set counts: {name}")
                    if groups.setdefault(archive["cohort"], ids) != ids:
                        raise ValueError(f"Unpaired ID or set: {name}")
                    counts[archive["cohort"]] += 1
                    checked.append(name)
    if not checked:
        raise ValueError("No answer files checked")
    if any(count != 2 for count in counts.values()):
        raise ValueError("Expected two paired answer files per cohort")
    if "wp5" in records:
        verify_wp5(root, records["wp5"])
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Project root containing local/evidence",
    )
    args = parser.parse_args()
    result = verify(args.root, json.loads(RECEIPTS.read_text(encoding="utf-8")))
    print(
        f"Verified {len(result)} answer files and WP5 receipts: {', '.join(result)}"
    )
