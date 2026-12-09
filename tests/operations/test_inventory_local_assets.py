"""Unit tests for scripts/inventory_local_assets.py (#729, D387)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.inventory_local_assets import inventory_local_assets, render_markdown, scan_repo_references


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    snap: dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file():
            snap[rel] = p.read_bytes()
        elif p.is_dir():
            snap[rel + "/"] = b"<DIR>"
    return snap


def _build_synthetic_repo_and_local(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    local = tmp_path / "local"
    (repo / "docs" / "operations").mkdir(parents=True)
    (repo / "docs" / "archive").mkdir(parents=True)
    (repo / "configs" / "reproduce").mkdir(parents=True)

    # Active doc references one evidence folder
    (repo / "docs" / "operations" / "REPORT.md").write_text(
        "Evidence at `local/evidence/e5-kept-run/report.json`.\n",
        encoding="utf-8",
    )
    # Archive-only doc references one archive folder
    (repo / "docs" / "archive" / "OLD_DOC.md").write_text(
        "Old ref `local/evidence/archive-only-ref`.\n",
        encoding="utf-8",
    )
    # Demo integration config
    (repo / "configs" / "demo_integration_local.json").write_text(
        json.dumps({"owned_root": "local/data/demo-owned-v1"}),
        encoding="utf-8",
    )
    # Local path map with OBSOLETE and CITED entries
    (repo / "configs" / "local_path_map_v1.json").write_text(
        json.dumps(
            {
                "entries": [
                    {"old": "~/amidst-artifacts/old-obsolete", "new": "local/archive/old-obsolete", "generation": "OBSOLETE"},
                    {"old": "~/amidst-artifacts/cited-no-ref", "new": "local/evidence/cited-no-ref", "generation": "CITED"},
                ]
            }
        ),
        encoding="utf-8",
    )
    # Reproduce manifest (#728)
    (repo / "configs" / "reproduce" / "artifact_manifest_v1.json").write_text(
        json.dumps({"artifacts": [{"local_path": "local/data/repro-required/cameras.json"}]}),
        encoding="utf-8",
    )

    # Create synthetic local/ contents
    # 1. KEEP: actively referenced evidence with MANIFEST.sha256
    kept_ev = local / "evidence" / "e5-kept-run"
    kept_ev.mkdir(parents=True)
    (kept_ev / "report.json").write_text('{"ok": true}\n', encoding="utf-8")
    (kept_ev / "MANIFEST.sha256").write_text("abc  report.json\n", encoding="utf-8")

    # 2. KEEP: demo owned root
    demo_dir = local / "data" / "demo-owned-v1"
    demo_dir.mkdir(parents=True)
    (demo_dir / "marker.txt").write_text("demo\n", encoding="utf-8")

    # 3. KEEP: required by reproduce manifest
    repro_dir = local / "data" / "repro-required"
    repro_dir.mkdir(parents=True)
    (repro_dir / "cameras.json").write_text("{}\n", encoding="utf-8")

    # 4. KEEP (protected original asset, even though unreferenced!)
    orig_dir = local / "data" / "scene-original-unreferenced"
    orig_dir.mkdir(parents=True)
    (orig_dir / "school_r004.blend").write_bytes(b"BLENDER-FAKE-BYTES")

    # 5. KEEP (protected GT directory, even though unreferenced!)
    gt_dir = local / "data" / "gt_private"
    gt_dir.mkdir(parents=True)
    (gt_dir / "tracks.json").write_text("[]\n", encoding="utf-8")

    # 6. DELETABLE_CANDIDATE + OBVIOUSLY_STALE_OR_BROKEN: empty dir
    (local / "evidence" / "empty-run").mkdir(parents=True)

    # 7. DELETABLE_CANDIDATE + OBVIOUSLY_STALE_OR_BROKEN: rebuildable cache
    cache_dir = local / "evidence" / "uv-cache"
    cache_dir.mkdir(parents=True)
    (cache_dir / "wheel.bin").write_bytes(b"12345")

    # 8. DELETABLE_CANDIDATE + OBVIOUSLY_STALE_OR_BROKEN: failed run marker
    failed_dir = local / "evidence" / "e5-failed-run"
    failed_dir.mkdir(parents=True)
    (failed_dir / "error.log").write_text("boom\n", encoding="utf-8")

    # 9. UNCERTAIN: OBSOLETE in path map without other references
    obs_dir = local / "archive" / "old-obsolete"
    obs_dir.mkdir(parents=True)
    (obs_dir / "x.txt").write_text("old\n", encoding="utf-8")

    # 10. DELETABLE_CANDIDATE (normal unreferenced)
    unref_dir = local / "evidence" / "misc-unreferenced"
    unref_dir.mkdir(parents=True)
    (unref_dir / "notes.txt").write_text("hello\n", encoding="utf-8")

    # 11. UNCERTAIN: referenced only in docs/archive/
    arch_ref = local / "evidence" / "archive-only-ref"
    arch_ref.mkdir(parents=True)
    (arch_ref / "old.json").write_text("{}\n", encoding="utf-8")

    # 12. UNCERTAIN: CITED in path_map without active ref
    cited_dir = local / "evidence" / "cited-no-ref"
    cited_dir.mkdir(parents=True)
    (cited_dir / "data.json").write_text("{}\n", encoding="utf-8")

    # 13. UNCERTAIN: unreferenced item in local/archive/
    arch_item = local / "archive" / "historical-snapshot"
    arch_item.mkdir(parents=True)
    (arch_item / "snap.txt").write_text("snap\n", encoding="utf-8")

    return repo, local


def test_inventory_classifications_and_strict_read_only(tmp_path: Path) -> None:
    repo, local = _build_synthetic_repo_and_local(tmp_path)
    before = _snapshot_tree(local)

    report = inventory_local_assets(repo, local)
    md = render_markdown(report)

    # Strictly read-only: filesystem under local/ must be byte-for-byte identical
    after = _snapshot_tree(local)
    assert after == before
    assert report["read_only"] is True

    by_path = {item["local_path"]: item for item in report["items"]}

    # KEEP checks
    assert by_path["local/evidence/e5-kept-run"]["classification"] == "KEEP"
    assert by_path["local/evidence/e5-kept-run"]["hash_kind"] == "manifest_sha256"
    expected_msha = hashlib.sha256((local / "evidence" / "e5-kept-run" / "MANIFEST.sha256").read_bytes()).hexdigest()
    assert by_path["local/evidence/e5-kept-run"]["sha256"] == expected_msha

    assert by_path["local/data/demo-owned-v1"]["classification"] == "KEEP"
    assert by_path["local/data/repro-required"]["classification"] == "KEEP"

    # Protected original assets MUST be KEEP and NEVER deletable
    assert by_path["local/data/scene-original-unreferenced"]["classification"] == "KEEP"
    assert by_path["local/data/scene-original-unreferenced"]["is_obviously_stale_or_broken"] is False
    assert by_path["local/data/gt_private"]["classification"] == "KEEP"
    assert by_path["local/data/gt_private"]["is_obviously_stale_or_broken"] is False

    # OBVIOUSLY_STALE_OR_BROKEN checks (D387)
    for obvious_path in (
        "local/evidence/empty-run",
        "local/evidence/uv-cache",
        "local/evidence/e5-failed-run",
    ):
        assert by_path[obvious_path]["classification"] == "DELETABLE_CANDIDATE"
        assert by_path[obvious_path]["is_obviously_stale_or_broken"] is True
        assert by_path[obvious_path]["obviously_stale_or_broken_reason"]

    # Normal DELETABLE_CANDIDATE (not obviously broken)
    assert by_path["local/evidence/misc-unreferenced"]["classification"] == "DELETABLE_CANDIDATE"
    assert by_path["local/evidence/misc-unreferenced"]["is_obviously_stale_or_broken"] is False

    # UNCERTAIN checks
    assert by_path["local/evidence/archive-only-ref"]["classification"] == "UNCERTAIN"
    assert by_path["local/archive/old-obsolete"]["classification"] == "UNCERTAIN"
    assert by_path["local/evidence/cited-no-ref"]["classification"] == "UNCERTAIN"
    assert by_path["local/archive/historical-snapshot"]["classification"] == "UNCERTAIN"

    # P2-3: path_map_only_reference tagging in JSON and Markdown
    assert by_path["local/archive/old-obsolete"]["path_map_only_reference"] is True
    assert by_path["local/evidence/cited-no-ref"]["path_map_only_reference"] is True
    assert by_path["local/evidence/e5-kept-run"]["path_map_only_reference"] is False
    assert by_path["local/evidence/misc-unreferenced"]["path_map_only_reference"] is False
    assert "[path_map_only]" in md

    # P2-1: Markdown dedicated D387 section WITHHOLDS deletion commands when external scan was not run
    assert "## 明顯過期或錯誤（Obviously Stale or Broken — D387）" in md
    assert "刪除指令已暫停輸出" in md
    assert "# rm -rf -- \"local/evidence/uv-cache\"" not in md
    assert "local/data/scene-original-unreferenced" not in md.split("## 保留（KEEP）")[0]


def test_inventory_cli_writes_json_and_md(tmp_path: Path) -> None:
    repo, local = _build_synthetic_repo_and_local(tmp_path)
    out_json = tmp_path / "out" / "inv.json"
    out_md = tmp_path / "out" / "inv.md"
    script = Path(__file__).resolve().parents[2] / "scripts" / "inventory_local_assets.py"

    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            "--repo",
            str(repo),
            "--local-root",
            str(local),
            "--json-out",
            str(out_json),
            "--md-out",
            str(out_md),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert out_json.is_file()
    assert out_md.is_file()
    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed["read_only"] is True
    assert parsed["summary"]["OBVIOUSLY_STALE_OR_BROKEN"]["item_count"] == 3
    assert parsed["external_ref_scan"]["github_issues_prs_scanned"] is False
    assert parsed["external_ref_scan"]["open_pr_branches_scanned"] is False
    assert parsed["external_ref_scan"]["warning"]


def test_inventory_resolves_relative_paths_after_local_marker_on_same_line(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    local = tmp_path / "local"
    docs = repo / "docs"
    docs.mkdir(parents=True)
    mock_path = "evidence/" + "mock-605-3d-20261118"
    (docs / "REPORT.md").write_text(
        f"相對 `local/`：`{mock_path}/`。\n"
        "`local/{data,evidence,archive}` 下的 `data/中文目錄`。\n"
        "見 `$AMIDST_ARTIFACTS` 或 `archive/split-archive`。\n"
        "Repo input at `data/foo`.\n"
        "Repo input at `data/before-marker`, then see `local/`.\n"
        "`/usr/local/bin` and repo input `data/system-path`.\n"
        "`local/` and repo input `configs/data/nested`.\n",
        encoding="utf-8",
    )
    # A relative path must not swallow an explicit LOCAL path after a colon (review of #874).
    (docs / "COLON.md").write_text("PYTHONPATH=data/input:local/evidence/kept-run\n", encoding="utf-8")
    expected_refs = {mock_path: 1, "data/中文目錄": 2, "archive/split-archive": 3}
    repo_only = ("data/foo", "data/before-marker", "data/system-path", "data/nested")
    for path in (*expected_refs, *repo_only):
        (local / path).mkdir(parents=True)

    by_path = {item["local_path"]: item for item in inventory_local_assets(repo, local)["items"]}

    for path, line in expected_refs.items():
        canonical_path = f"local/{path}"
        item = by_path[canonical_path]
        assert item["classification"] == "KEEP"
        assert item["active_reference_count"] == 1
        ref, = item["reference_sources"]
        assert (ref["file"], ref["line"], ref["original_ref"]) == ("docs/REPORT.md", line, canonical_path)

    (local / "evidence" / "kept-run").mkdir(parents=True)
    by_path = {item["local_path"]: item for item in inventory_local_assets(repo, local)["items"]}
    kept_run = by_path["local/evidence/kept-run"]
    assert kept_run["classification"] == "KEEP"
    assert [r["file"] for r in kept_run["reference_sources"]] == ["docs/COLON.md"]

    for path in repo_only:
        item = by_path[f"local/{path}"]
        assert item["classification"] == "DELETABLE_CANDIDATE"
        assert item["reference_sources"] == []


def test_git_branch_refs_isolate_content_from_colon_in_filename(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-c", f"core.hooksPath={tmp_path / 'no-hooks'}", *args],
            cwd=repo,
            capture_output=True,
            check=True,
        )

    branch = "inventory-scan"
    git("init", "-b", branch)
    rel_file = "docs/notes:review:local/evidence/branch.md"
    source = repo / rel_file
    source.parent.mkdir(parents=True)
    source.write_text(
        "See `local/evidence/branch-only`.\n"
        "Repo input `data/repo-input` (AMIDST_ARTIFACTS).\n"
        "Under `local/`, see `data/branch-relative`.\n",
        encoding="utf-8",
    )
    git("add", "--", rel_file)
    git(
        "-c", "user.name=Inventory Test", "-c", "user.email=inventory@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "Add branch references",
    )
    source.unlink()  # Only the branch scan should encounter this fixture.

    refs = scan_repo_references(repo, include_git_branches=True)["refs_by_path"]

    assert set(refs) == {"local/evidence/branch-only", "local/data/branch-relative"}
    for path, line in (("local/evidence/branch-only", 1), ("local/data/branch-relative", 3)):
        ref, = refs[path]
        assert (ref["file"], ref["line"], ref["kind"]) == (
            f"git-branch:{branch}:{rel_file}", line, "open_pr_branch"
        )


def test_same_directory_listing_adds_hint_and_preserves_classification(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    local = tmp_path / "local"
    (repo / "REPORT.md").write_text("See `local/evidence/kept`.\n", encoding="utf-8")
    for path, content in (
        ("evidence/kept", b"abc"),
        ("archive/needs-review", b"def"),
        ("evidence/unreferenced", b"ghi"),
    ):
        entry = local / path
        entry.mkdir(parents=True)
        (entry / "payload.txt").write_bytes(content)

    by_path = {item["local_path"]: item for item in inventory_local_assets(repo, local)["items"]}
    kept = by_path["local/evidence/kept"]
    assert kept["classification"] == "KEEP"
    for path, classification in (
        ("local/archive/needs-review", "UNCERTAIN"),
        ("local/evidence/unreferenced", "DELETABLE_CANDIDATE"),
    ):
        item = by_path[path]
        assert item["reference_sources"] == []
        assert item["hash_kind"] == kept["hash_kind"] == "dir_listing_sha256"
        assert item["sha256"] == kept["sha256"]
        assert item["classification"] == classification
        assert "possible_duplicate_by_listing:local/evidence/kept" in item["rationale"]
        assert "duplicate_of:" not in item["rationale"]


@pytest.mark.parametrize("manifest_name", [None, "MANIFEST.sha256", "MANIFEST.json", "EVIDENCE_MANIFEST.json"])
def test_duplicate_match_requires_file_or_sha256_manifest(tmp_path: Path, manifest_name: str | None) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    local = tmp_path / "local"
    kept_path = "data/kept"
    duplicate_path = "archive/copy"
    protected_path = "evidence/calibration"
    (repo / "REPORT.md").write_text(f"See `local/{kept_path}`.\n", encoding="utf-8")
    payload = b"same content"
    for path in (kept_path, duplicate_path, protected_path):
        entry = local / path
        if manifest_name is None:
            entry.parent.mkdir(parents=True, exist_ok=True)
            entry.write_bytes(payload)
        else:
            entry.mkdir(parents=True)
            (entry / "payload.txt").write_bytes(payload)
            manifest_content = (
                f"{hashlib.sha256(payload).hexdigest()}  payload.txt\n"
                if manifest_name == "MANIFEST.sha256" else '{"file": "payload.txt"}\n'
            )
            (entry / manifest_name).write_text(manifest_content, encoding="utf-8")

    by_path = {item["local_path"]: item for item in inventory_local_assets(repo, local)["items"]}
    kept = by_path[f"local/{kept_path}"]
    duplicate = by_path[f"local/{duplicate_path}"]
    protected = by_path[f"local/{protected_path}"]
    assert duplicate["sha256"] == kept["sha256"] == protected["sha256"]
    assert kept["classification"] == protected["classification"] == "KEEP"
    assert protected["protected_reasons"] == ["protected_path_token:calibration"]
    if manifest_name is None:
        assert duplicate["classification"] == "DELETABLE_CANDIDATE"
        assert f"duplicate_of:local/{kept_path}" in duplicate["rationale"]
    elif manifest_name == "MANIFEST.sha256":
        # An identical MANIFEST.sha256 does not prove the files still match it: hint only (#877 review).
        assert duplicate["classification"] == "UNCERTAIN"
        assert "duplicate_of:" not in duplicate["rationale"]
        assert f"possible_duplicate_by_manifest:local/{kept_path}" in duplicate["rationale"]
    else:
        assert duplicate["classification"] == "UNCERTAIN"
        assert "duplicate_of:" not in duplicate["rationale"]


def test_inventory_path_map_only_stays_uncertain(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    local = tmp_path / "local"
    (repo / "configs").mkdir(parents=True)
    obsolete = "d133-playback-proxies"
    mapped_paths = {
        f"local/evidence/{obsolete}": "OBSOLETE",
        "local/evidence/empty-mapped": "CURRENT",
        "local/evidence/protected-mapped": "CITED",
    }
    (repo / "configs" / "local_path_map_v1.json").write_text(
        json.dumps({"entries": [{"new": path, "generation": gen} for path, gen in mapped_paths.items()]}),
        encoding="utf-8",
    )
    (repo / "REPORT.md").write_text("See `local/evidence/kept-proxies`.\n", encoding="utf-8")
    for name in (obsolete, "kept-proxies", "empty-mapped", "protected-mapped"):
        (local / "evidence" / name).mkdir(parents=True)
    for name in (obsolete, "kept-proxies"):
        (local / "evidence" / name / "MANIFEST.sha256").write_text("shared manifest\n", encoding="utf-8")
    (local / "evidence" / "protected-mapped" / "original.blend").write_bytes(b"fixture")

    report = inventory_local_assets(repo, local)
    by_path = {item["local_path"]: item for item in report["items"]}
    kept = by_path["local/evidence/kept-proxies"]
    assert kept["classification"] == "KEEP"
    assert by_path[f"local/evidence/{obsolete}"]["sha256"] == kept["sha256"]
    assert by_path["local/evidence/protected-mapped"]["protected_reasons"] == ["protected_ext:.blend"]
    for path, generation in mapped_paths.items():
        item = by_path[path]
        # Protected original assets stay KEEP (list only, never delete); the rest is UNCERTAIN.
        expected = "KEEP" if item["protected_reasons"] else "UNCERTAIN"
        assert item["classification"] == expected
        assert item["path_map_only_reference"] is True
        assert item["reference_sources"] == []
        assert item["is_obviously_stale_or_broken"] is False
        assert "path_map_only" in item["rationale"]
        assert f"generation={generation}" in item["rationale"]


def test_ancestor_prefix_propagation_and_non_area_local_paths(tmp_path: Path) -> None:
    """PR #738 P1-1: docs referencing local/X/child (e.g. local/runtime/live-main)
    MUST classify local/X (local/runtime) as KEEP with active_reference_count >= 1,
    along with local/manifests, local/logs, and local/.migration-d169.
    """
    repo = tmp_path / "repo"
    local = tmp_path / "local"
    (repo / "docs" / "agents").mkdir(parents=True)
    (repo / "docs" / "operations").mkdir(parents=True)

    # Doc under docs/agents/ references child paths under local/runtime, local/manifests, local/logs, local/.migration-d169
    (repo / "docs" / "agents" / "COORDINATOR_HANDOFF_20261117.md").write_text(
        "\n".join(
            [
                "- Live 8791 runtime lives at `local/runtime/live-main`.",
                "- Manifests live under `~/amidst/local/manifests/run-01.json`.",
                "- Logs written to `./local/logs/server.log`.",
                "- Migration marker: `local/.migration-d169`.",
                "- System path `/usr/local/bin/python3` is a system binary, not a repo asset.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    # Create top-level entries in local/
    (local / "runtime" / "live-main").mkdir(parents=True)
    (local / "runtime" / "live-main" / "state.json").write_text("{}\n", encoding="utf-8")

    (local / "manifests").mkdir(parents=True)
    (local / "manifests" / "run-01.json").write_text("{}\n", encoding="utf-8")

    (local / "logs").mkdir(parents=True)
    (local / "logs" / "server.log").write_text("ok\n", encoding="utf-8")

    (local / ".migration-d169").write_text("done\n", encoding="utf-8")

    # Unreferenced sibling should still be DELETABLE_CANDIDATE
    (local / "bin").mkdir(parents=True)
    (local / "bin" / "unused.txt").write_text("nope\n", encoding="utf-8")

    report = inventory_local_assets(repo, local)
    by_path = {item["local_path"]: item for item in report["items"]}

    for expected_keep in ("local/runtime", "local/manifests", "local/logs", "local/.migration-d169"):
        assert by_path[expected_keep]["classification"] == "KEEP", expected_keep
        assert by_path[expected_keep]["active_reference_count"] >= 1, expected_keep

    # /usr/local/bin must NOT have falsely kept local/bin
    assert by_path["local/bin"]["classification"] == "DELETABLE_CANDIDATE"
    assert by_path["local/bin"]["active_reference_count"] == 0


def test_github_refs_json_keeps_issue_and_pr_branch_referenced_items(tmp_path: Path) -> None:
    """PR #738 P1-2: an item referenced ONLY in a GitHub issue/PR or open PR branch
    via --github-refs-json MUST be classified as KEEP.
    """
    repo = tmp_path / "repo"
    local = tmp_path / "local"
    (repo / "docs").mkdir(parents=True)

    # Item referenced ONLY in a GitHub issue (nowhere in repo checkout)
    gh_only = local / "evidence" / "coordinator-20261109"
    gh_only.mkdir(parents=True)
    (gh_only / "audit.json").write_text('{"ok": true}\n', encoding="utf-8")

    # Item referenced ONLY in an open PR branch
    pr_only = local / "evidence" / "open-pr-experiment"
    pr_only.mkdir(parents=True)
    (pr_only / "metrics.json").write_text('{"ok": true}\n', encoding="utf-8")

    # Truly unreferenced item
    unref = local / "evidence" / "truly-unreferenced"
    unref.mkdir(parents=True)
    (unref / "x.txt").write_text("x\n", encoding="utf-8")

    # Without GitHub refs: coordinator-20261109 is DELETABLE_CANDIDATE and warning is emitted
    base_report = inventory_local_assets(repo, local)
    base_by_path = {item["local_path"]: item for item in base_report["items"]}
    assert base_by_path["local/evidence/coordinator-20261109"]["classification"] == "DELETABLE_CANDIDATE"
    assert base_report["external_ref_scan"]["github_issues_prs_scanned"] is False
    assert base_report["external_ref_scan"]["open_pr_branches_scanned"] is False
    base_md = render_markdown(base_report)
    assert "外部引用掃描未完整警示" in base_md
    assert "刪除前必讀" in base_md

    # With --github-refs-json: both issue-referenced and open-PR-referenced items become KEEP
    gh_json = tmp_path / "gh_refs.json"
    gh_json.write_text(
        json.dumps(
            {
                "external_ref_scan": {
                    "github_issues_prs_scanned": True,
                    "open_pr_branches_scanned": True,
                    "truncated": False,
                },
                "issues_and_prs": [
                    {
                        "source": "github:issue#729",
                        "text": "Please keep local/evidence/coordinator-20261109/audit.json for audit.",
                    }
                ],
                "open_pr_branches": [
                    {
                        "branch": "origin/codex/feat-exp",
                        "source": "github:pr#740:docs/notes.md",
                        "text": "Depends on local/evidence/open-pr-experiment/metrics.json",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    out_json = tmp_path / "inv_gh.json"
    out_md = tmp_path / "inv_gh.md"
    script = Path(__file__).resolve().parents[2] / "scripts" / "inventory_local_assets.py"
    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            "--repo",
            str(repo),
            "--local-root",
            str(local),
            "--github-refs-json",
            str(gh_json),
            "--json-out",
            str(out_json),
            "--md-out",
            str(out_md),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    gh_report = json.loads(out_json.read_text(encoding="utf-8"))
    gh_by_path = {item["local_path"]: item for item in gh_report["items"]}

    assert gh_report["external_ref_scan"]["github_issues_prs_scanned"] is True
    assert gh_report["external_ref_scan"]["open_pr_branches_scanned"] is True
    assert gh_report["external_ref_scan"]["warning"] == ""

    assert gh_by_path["local/evidence/coordinator-20261109"]["classification"] == "KEEP"
    assert gh_by_path["local/evidence/coordinator-20261109"]["active_reference_count"] >= 1
    assert gh_by_path["local/evidence/open-pr-experiment"]["classification"] == "KEEP"
    assert gh_by_path["local/evidence/open-pr-experiment"]["active_reference_count"] >= 1
    assert gh_by_path["local/evidence/truly-unreferenced"]["classification"] == "DELETABLE_CANDIDATE"
    assert gh_report["external_ref_scan"]["truncated"] is False


@pytest.mark.parametrize(
    ("case", "issues_complete", "branches_complete", "truncated"),
    [
        ("complete", True, True, False),
        ("legacy_object", False, False, False),
        ("legacy_list", False, False, False),
        ("metadata_wrong_type", False, True, False),
        ("explicit_truncation", False, False, True),
        ("top_level_truncation", False, False, True),
        ("invalid_scope", True, False, False),
        ("invalid_entry", False, True, False),
        ("invalid_paths_with_body", False, True, False),
    ],
)
def test_offline_snapshot_evidence_is_required_for_removal_checklist(
    tmp_path: Path, case: str, issues_complete: bool, branches_complete: bool, truncated: bool,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    local = tmp_path / "local"
    (local / "evidence").mkdir(parents=True)
    (local / "evidence" / "synth-cited.txt").write_bytes(b"cited")
    (local / "evidence" / "synth-failed.txt").write_bytes(b"stale")
    metadata = {
        "github_issues_prs_scanned": True, "open_pr_branches_scanned": True, "truncated": False,
    }
    issue = {"body": "Keep local/evidence/synth-cited.txt."}
    snapshot = {
        "external_ref_scan": metadata, "issues_and_prs": [issue], "open_pr_branches": [],
    }
    if case == "legacy_object":
        del snapshot["external_ref_scan"]
    elif case == "legacy_list":
        snapshot = [issue]
    elif case == "metadata_wrong_type":
        metadata["github_issues_prs_scanned"] = 1
    elif case == "explicit_truncation":
        metadata["truncated"] = True
    elif case == "top_level_truncation":
        snapshot["truncated"] = True
    elif case == "invalid_scope":
        snapshot["open_pr_branches"] = {"not": "a list"}
    elif case == "invalid_entry":
        snapshot["issues_and_prs"].insert(0, 42)
    elif case == "invalid_paths_with_body":
        issue["paths"] = "local/evidence/not-a-list.txt"

    snapshot_path = tmp_path / "refs.json"
    snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
    report = inventory_local_assets(repo, local, github_refs_json=snapshot_path)
    scan = report["external_ref_scan"]
    assert scan["github_issues_prs_scanned"] is issues_complete
    assert scan["open_pr_branches_scanned"] is branches_complete
    assert scan["truncated"] is truncated
    items = {item["local_path"]: item for item in report["items"]}
    assert items["local/evidence/synth-cited.txt"]["classification"] == "KEEP"

    rendered = render_markdown(report)
    if case == "complete":
        assert not scan["warning"]
        assert '# rm -f -- "local/evidence/synth-failed.txt"' in rendered
    else:
        assert scan["warning"]
        assert "刪除指令已暫停輸出" in rendered
        assert "# rm -f --" not in rendered


def test_archive_references_take_precedence_over_stale_and_duplicate_hints(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "docs" / "history").mkdir(parents=True)
    (repo / "docs" / "history" / "notes.md").write_text(
        "Old references: `local/evidence/synth-failed.txt` and `local/archive/cited-copy.txt`.\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("Current reference: `local/evidence/keep.txt`.\n", encoding="utf-8")
    local = tmp_path / "local"
    for rel, content in (
        ("evidence/keep.txt", b"same content"),
        ("evidence/synth-failed.txt", b"old evidence"),
        ("archive/cited-copy.txt", b"same content"),
        ("archive/unreferenced-copy.txt", b"same content"),
    ):
        path = local / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    snapshot = tmp_path / "refs.json"
    snapshot.write_text(json.dumps({
        "external_ref_scan": {
            "github_issues_prs_scanned": True, "open_pr_branches_scanned": True, "truncated": False,
        },
        "issues_and_prs": [],
        "open_pr_branches": [],
    }), encoding="utf-8")
    report = inventory_local_assets(repo, local, github_refs_json=snapshot)
    assert not report["external_ref_scan"]["warning"]
    rendered = render_markdown(report)
    items = {item["local_path"]: item for item in report["items"]}
    for rel in ("evidence/synth-failed.txt", "archive/cited-copy.txt"):
        item = items[f"local/{rel}"]
        assert item["archive_reference_count"] == 1
        assert item["classification"] == "UNCERTAIN"
        assert item["is_obviously_stale_or_broken"] is False
        assert "referenced_only_in_archive_docs" in item["rationale"]
        assert f'# rm -f -- "local/{rel}"' not in rendered
    assert "matching_file_sha256:local/evidence/keep.txt" in items["local/archive/cited-copy.txt"]["rationale"]
    assert items["local/archive/unreferenced-copy.txt"]["classification"] == "DELETABLE_CANDIDATE"


def test_paginated_gh_api_collection_and_truncation_detection(tmp_path: Path) -> None:
    """PR #738 P1-A & P2-1:
    - Paginated ``gh api --paginate`` extracts refs across multiple pages of issues/PRs,
      comments, and open PR diffs without truncation; when complete, Markdown emits
      commented-out review-only deletion commands.
    - Hitting ``github_limit`` OR a failed/timed-out ``gh`` call sets
      ``github_issues_prs_scanned=False``, ``truncated=True``, emits a non-empty warning,
      and withholds deletion commands in Markdown.
    """
    repo = tmp_path / "repo"
    local = tmp_path / "local"
    (repo / "docs").mkdir(parents=True)

    # Referenced in page 2 of issues/PRs
    p2_issue = local / "evidence" / "impl-605-3d-20261118"
    p2_issue.mkdir(parents=True)
    (p2_issue / "out.json").write_text("{}\n", encoding="utf-8")

    # Referenced in page 2 of issue/PR comments
    p2_comment = local / "evidence" / "coordinator-20261110"
    p2_comment.mkdir(parents=True)
    (p2_comment / "audit.json").write_text("{}\n", encoding="utf-8")

    # Referenced in open PR diff
    pr_diff_item = local / "evidence" / "wb-8cam-grid-20261115"
    pr_diff_item.mkdir(parents=True)
    (pr_diff_item / "grid.json").write_text("{}\n", encoding="utf-8")

    # Obvious stale/cache item (should produce commented rm -rf ONLY when scan is complete)
    cache_dir = local / "evidence" / "uv-cache"
    cache_dir.mkdir(parents=True)
    (cache_dir / "pkg.whl").write_bytes(b"wheel")

    def _mk_proc(returncode: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=["gh"], returncode=returncode, stdout=stdout, stderr=stderr)

    # Concatenated JSON arrays as emitted by `gh api --paginate` across multiple pages
    issues_paginated = (
        json.dumps([{"number": 738, "title": "Recent PR", "body": "no local ref", "pull_request": {}}])
        + "\n"
        + json.dumps([{"number": 605, "title": "Older issue", "body": "See local/evidence/impl-605-3d-20261118/out.json"}])
    )
    comments_paginated = (
        json.dumps([{"id": 1, "issue_url": "https://api.github.com/repos/o/r/issues/700", "body": "LGTM"}])
        + json.dumps([{"id": 2, "issue_url": "https://api.github.com/repos/o/r/issues/500", "body": "Kept at local/evidence/coordinator-20261110/audit.json"}])
    )
    open_prs_paginated = json.dumps([{"number": 740, "head": {"ref": "codex/feat-grid"}}])
    pr_diff_text = "+Ref: local/evidence/wb-8cam-grid-20261115/grid.json\n"

    def ok_runner(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        joined = " ".join(cmd)
        if "issues?state=all" in joined:
            return _mk_proc(0, issues_paginated)
        if "issues/comments" in joined:
            return _mk_proc(0, comments_paginated)
        if "pulls?state=open" in joined:
            return _mk_proc(0, open_prs_paginated)
        if cmd[:3] == ["gh", "pr", "diff"]:
            return _mk_proc(0, pr_diff_text)
        raise AssertionError(f"Unexpected gh command: {cmd}")

    # 1. Full paginated run -> complete, not truncated, deletion checklist emitted (commented-out)
    full_report = inventory_local_assets(repo, local, include_github=True, gh_runner=ok_runner)
    full_ext = full_report["external_ref_scan"]
    assert full_ext["github_issues_prs_scanned"] is True
    assert full_ext["open_pr_branches_scanned"] is True
    assert full_ext["truncated"] is False
    assert full_ext["warning"] == ""

    full_by_path = {i["local_path"]: i for i in full_report["items"]}
    assert full_by_path["local/evidence/impl-605-3d-20261118"]["classification"] == "KEEP"
    assert full_by_path["local/evidence/coordinator-20261110"]["classification"] == "KEEP"
    assert full_by_path["local/evidence/wb-8cam-grid-20261115"]["classification"] == "KEEP"
    assert full_by_path["local/evidence/uv-cache"]["classification"] == "DELETABLE_CANDIDATE"

    full_md = render_markdown(full_report)
    assert '# rm -rf -- "local/evidence/uv-cache"' in full_md
    assert "刪除指令已暫停輸出" not in full_md

    # 2. Explicit --github-limit hit -> truncated=True, scanned=False, warning non-empty, rm withheld
    trunc_report = inventory_local_assets(repo, local, include_github=True, github_limit=2, gh_runner=ok_runner)
    trunc_ext = trunc_report["external_ref_scan"]
    assert trunc_ext["github_issues_prs_scanned"] is False
    assert trunc_ext["truncated"] is True
    assert trunc_ext["warning"]
    trunc_md = render_markdown(trunc_report)
    assert "刪除指令已暫停輸出" in trunc_md
    assert '# rm -rf -- "local/evidence/uv-cache"' not in trunc_md

    # 3. Failed gh call -> truncated=True, scanned=False, warning non-empty, rm withheld
    def failing_runner(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        joined = " ".join(cmd)
        if "issues/comments" in joined:
            return _mk_proc(1, "", "HTTP 403 rate limit exceeded")
        return ok_runner(cmd)

    fail_report = inventory_local_assets(repo, local, include_github=True, gh_runner=failing_runner)
    fail_ext = fail_report["external_ref_scan"]
    assert fail_ext["github_issues_prs_scanned"] is False
    assert fail_ext["truncated"] is True
    assert "rate limit" in fail_ext["warning"]
    fail_md = render_markdown(fail_report)
    assert "刪除指令已暫停輸出" in fail_md
    assert '# rm -rf -- "local/evidence/uv-cache"' not in fail_md


def test_git_branch_scan_reports_incomplete_when_grep_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.inventory_local_assets as inv  # noqa: PLC0415

    real_run = inv.subprocess.run

    def fake_run(cmd, *args, **kwargs):  # type: ignore[no-untyped-def]
        if "for-each-ref" in cmd:
            return inv.subprocess.CompletedProcess(cmd, 0, stdout="main\n", stderr="")
        if "grep" in cmd:
            return inv.subprocess.CompletedProcess(cmd, 128, stdout=b"", stderr=b"fatal")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(inv.subprocess, "run", fake_run)
    ok, warnings = inv._scan_git_branches(tmp_path, lambda *a, **k: None)
    assert ok is False
    assert any("exited 128" in w for w in warnings)
