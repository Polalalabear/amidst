import hashlib
import json
import zipfile

import pytest

from report.data.verify_colab_receipts import verify


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def receipt(root, name, ids):
    path = root / (name + ".zip")
    member = name + ".jsonl"
    raw = b"".join(json.dumps({"pair_id": i, "status": "VALID"}).encode() + b"\n" for i in ids)
    (root / member).write_bytes(raw)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(member, raw)
    return dict(
        local=path.name,
        cohort="test",
        members={member: dict(rows=len(ids), status={"VALID": len(ids)}, **pin(raw))},
        **pin(path.read_bytes()),
    )


def test_checks_archive_and_extracted_file_separately(tmp_path):
    records = {"archives": [receipt(tmp_path, "a", [1, 2]), receipt(tmp_path, "b", [2, 1])]}
    assert verify(tmp_path, records) == ["a.jsonl", "b.jsonl"]
    (tmp_path / "b.jsonl").write_bytes(b"stale")
    with pytest.raises(ValueError, match="Extracted"):
        verify(tmp_path, records)
    (tmp_path / "a.zip").write_bytes(b"failed return")
    with pytest.raises(ValueError, match="Content mismatch"):
        verify(tmp_path, records)


@pytest.mark.parametrize("ids", [[1, 1], [1, 3]])
def test_rejects_duplicate_or_mismatched_pairs(tmp_path, ids):
    records = {"archives": [receipt(tmp_path, "a", [1, 2]), receipt(tmp_path, "b", ids)]}
    with pytest.raises(ValueError, match="repeated pair|Unpaired"):
        verify(tmp_path, records)


def test_no_empty_pass(tmp_path):
    with pytest.raises(ValueError):
        verify(tmp_path, {"archives": []})


def test_unpaired_file_fails(tmp_path):
    with pytest.raises(ValueError, match="two paired"):
        verify(tmp_path, {"archives": [receipt(tmp_path, "a", [1])]})


def test_wp5_checks_payload_even_if_manifest_unchanged(tmp_path):
    from report.data.verify_colab_receipts import verify_wp5

    (tmp_path / "old.zip").write_bytes(b"old")
    item = tmp_path / "item"
    item.write_bytes(b"ok")
    manifest = (pin(b"ok")["sha256"] + "  ./item\n").encode()
    (tmp_path / "manifest").write_bytes(manifest)
    records = {
        "v1_failed_pilot": dict(preserved_local_path="old.zip", **pin(b"old")),
        "v3_1_warn_pilot": dict(
            manifest_local_path="manifest",
            manifest_sha256=pin(manifest)["sha256"],
            verified_payload_files=1,
        ),
    }
    verify_wp5(tmp_path, records)
    item.write_bytes(b"changed")
    with pytest.raises(ValueError, match="WP5 member mismatch"):
        verify_wp5(tmp_path, records)
