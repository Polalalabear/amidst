"""Exercise the CI and environment shell entry points without Actions or installs."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    os.name != "posix" or not shutil.which("bash"), reason="Bash required",
)


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, text=True, capture_output=True, check=True
    ).stdout.strip()


def commit(repo, path):
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(path)
    git(repo, "add", path)
    git(repo, "commit", "-qm", path)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def history(tmp_path):
    git(tmp_path, "init", "-qb", "base")
    git(tmp_path, "config", "user.name", "CI fixture")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    commit(tmp_path, "README.md")
    return tmp_path


def test_receipt_separates_pr_head_base_and_checkout_and_labels_push(history):
    base = git(history, "rev-parse", "HEAD")
    git(history, "switch", "-qc", "feature")
    head = commit(history, "frontend/product/timeline.mjs")
    git(history, "switch", "-q", "base")
    summary = history / "summary.md"
    github_env = history / "env.txt"

    def check_receipt(event, ref, event_sha, pr_head="", pr_base=""):
        summary.write_text("")
        github_env.write_text("")
        receipt = subprocess.run(
            ["bash", REPO / "scripts/ci_checkout_receipt.sh"], cwd=history,
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary), "GITHUB_ENV": str(github_env),
                 "GITHUB_EVENT_NAME": event, "GITHUB_REF": ref, "GITHUB_SHA": event_sha,
                 "PR_HEAD_SHA": pr_head, "PR_BASE_SHA": pr_base},
            capture_output=True, check=True, text=True,
        )
        checkout = git(history, "rev-parse", "HEAD")
        assert github_env.read_text() == f"CHECKOUT_SHA={checkout}\n"
        assert receipt.stdout == summary.read_text()
        assert f"`CHECKOUT_SHA` (`git rev-parse HEAD`) | `{checkout}`" in receipt.stdout
        assert f"`EVENT_SHA` (`github.sha`) | `{event_sha}`" in receipt.stdout
        if pr_head:
            assert f"`PR_HEAD_SHA` | `{pr_head}`" in receipt.stdout
            assert f"`PR_BASE_SHA` | `{pr_base}`" in receipt.stdout
            assert checkout not in {pr_head, pr_base}
        else:
            assert "PR_HEAD_SHA" not in receipt.stdout and "PR_BASE_SHA" not in receipt.stdout

    for pr_base in (base, None):
        if pr_base is None:
            git(history, "switch", "-qc", "base-advanced", base)
            pr_base = commit(history, "docs/base-advanced.md")
        git(history, "merge", "--no-ff", "-q", "feature")
        checkout = git(history, "rev-parse", "HEAD")
        check_receipt("pull_request", "refs/pull/1/merge", checkout, head, pr_base)

    git(history, "switch", "-q", "feature")
    check_receipt("push", "refs/heads/feature", head)


@pytest.mark.parametrize("changed, workbench, product", [
    ("frontend/workbench-v2/app.mjs", True, False),
    ("frontend/product/timeline.mjs", False, True),
    ("src/amidst/domain/common.py", True, True),
    ("docs/engineering/README.md", False, False),
    (None, True, True),
])
def test_focused_scope_path_selection_and_base_fallback(history, changed, workbench, product):
    before = git(history, "rev-parse", "HEAD")
    checkout = commit(history, changed) if changed else before
    output = history / "scope.txt"
    subprocess.run(
        ["bash", REPO / "scripts/ci_focused_scope.sh", before if changed else "0" * 40,
         checkout, history / "paths.txt"],
        cwd=history, env={**os.environ, "GITHUB_OUTPUT": str(output)}, check=True,
    )
    assert output.read_text().splitlines() == [
        f"workbench={str(workbench).lower()}", f"product={str(product).lower()}",
    ]


def test_focused_scope_runs_both_groups_after_history_replacement(history):
    before = git(history, "rev-parse", "HEAD")
    # Recreate the same tree as an independent root. A tree diff would be empty.
    checkout = git(history, "commit-tree", "HEAD^{tree}", "-m", "new root")
    output = history / "scope.txt"
    subprocess.run(
        ["bash", REPO / "scripts/ci_focused_scope.sh", before, checkout, history / "paths.txt"],
        cwd=history, env={**os.environ, "GITHUB_OUTPUT": str(output)}, check=True,
    )
    assert output.read_text().splitlines() == ["workbench=true", "product=true"]


def doc_advisory(repo, base, head):
    return subprocess.run(
        [sys.executable, REPO / "scripts/ci_doc_sync.py", base, head],
        cwd=repo, capture_output=True, text=True, check=True,
    ).stdout


def test_doc_advisory_uses_pr_diff_and_includes_later_commits(history):
    fork = git(history, "rev-parse", "HEAD")
    git(history, "switch", "-qc", "feature")
    document = "docs/operations/PAID_API_G7_20261120.md"
    first_head = commit(history, "src/amidst/q1q5/api_budget.py")
    commit(history, document)
    head = commit(history, "frontend/workbench-v2/view.mjs\n::warning::UNTRUSTED")

    git(history, "switch", "-q", "base")
    commit(history, "docs/operations/RECORDED_DEMO_UPGRADE_20261205.md")
    base = commit(history, "scripts/ci_base_only.py")
    assert git(history, "merge-base", base, head) == fork
    first = doc_advisory(history, base, first_head)
    assert f"`{document}`。請同步" in first
    assert "錄製 Demo" not in first

    updated = doc_advisory(history, base, head)
    assert f"已同改 `{document}`，請核對" in updated
    assert "RECORDED_DEMO_UPGRADE_20261205.md`。請同步" in updated
    assert "CI 與環境重現" not in updated
    assert "UNTRUSTED" not in updated
    assert "/issues/983" in updated


def test_doc_advisory_covers_renames_and_deletions(history):
    ui_path = "frontend/workbench-v2/view.mjs"
    old_doc = "docs/operations/RECORDED_DEMO_UPGRADE_20261205.md"
    commit(history, ui_path)
    base = commit(history, old_doc)
    git(history, "mv", ui_path, "outside-ui.mjs")
    git(history, "mv", old_doc, "retired-demo.md")
    git(history, "commit", "-qm", "move UI and docs")
    summary = doc_advisory(history, base, git(history, "rev-parse", "HEAD"))
    assert f"`{old_doc}`。請同步" in summary
    assert "已同改" not in summary

    (history / "src/amidst/q1q5").mkdir(parents=True)
    git(history, "mv", "outside-ui.mjs", "src/amidst/q1q5/q1_search.py")
    git(history, "commit", "-qm", "move into search")
    summary = doc_advisory(history, base, git(history, "rev-parse", "HEAD"))
    assert "Q1Q3_SEARCH_EFFICIENCY_20261205.md`。請同步" in summary


def test_doc_advisory_leaves_unrelated_pr_and_invalid_base_nonblocking(history):
    base = git(history, "rev-parse", "HEAD")
    head = commit(history, "tests/unit/test_paths.py")
    summary = doc_advisory(history, base, head)
    assert "未觸發初版文件對照" in summary
    assert "請同步" not in summary

    for invalid in ("::warning::UNTRUSTED", "0" * 40):
        summary = doc_advisory(history, invalid, head)
        assert "待人工檢查" in summary and "/issues/983" in summary
        assert "UNTRUSTED" not in summary

    git(history, "switch", "--orphan", "unrelated")
    unrelated = commit(history, "unrelated.txt")
    assert "待人工檢查" in doc_advisory(history, unrelated, head)


@pytest.mark.parametrize("changed, label, reference", [
    ("tests/q1q5/test_api_budget_shared.py", "ApiGuard", "PAID_API_G7_20261120.md"),
    ("frontend/workbench-v2/monitor-room-view.test.mjs", "錄製 Demo／UI", "RECORDED_DEMO_UPGRADE_20261205.md"),
    ("tests/evaluation/test_offline_scoring_inputs.py", "E6／E8 評分與重現", "E8_REPRO_20261128.md"),
    ("src/amidst/evaluation/tracker_runtime.py", "研究證據與交付", "report/README.md"),
    ("scripts/evaluation/tracker_runtime.py", "研究證據與交付", "report/README.md"),
    ("tests/evaluation/test_tracker_runtime.py", "研究證據與交付", "report/README.md"),
    ("report/README.md", "研究證據與交付", "Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md"),
    ("docs/engineering/Q1Q5_FOLLOW_UP.md", "儲存庫索引與導覽", "Q1Q5_FOLLOW_UP.md"),
    (".github/pull_request_template.md", "儲存庫索引與導覽", "Q1Q5_FOLLOW_UP.md"),
    ("tests/q1q5/test_cross_platform_scripts.py", "CI 與環境重現", "docs/engineering/README.md"),
])
def test_doc_advisory_covers_project_entry_points(history, changed, label, reference):
    base = git(history, "rev-parse", "HEAD")
    summary = doc_advisory(history, base, commit(history, changed))
    assert f"**{label}**" in summary and reference in summary


@pytest.mark.parametrize("document", [
    "docs/operations/RECORDED_DEMO_UPGRADE_20261205.md",
    "docs/operations/PAID_API_G7_20261120.md",
    "docs/operations/E8_REPRO_20261128.md",
])
def test_doc_advisory_checks_related_acceptance_when_operations_guide_changes(history, document):
    base = git(history, "rev-parse", "HEAD")
    summary = doc_advisory(history, base, commit(history, document))
    assert f"已同改 `{document}`" in summary
    assert "若操作文件影響驗收範圍" in summary
    assert "Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md" not in summary


def test_setup_rejects_wrong_node_and_preserves_stale_venv_until_opted_in(tmp_path):
    def executable(path, code):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"#!/bin/bash\n{code}\n")
        path.chmod(0o755)

    scripts = tmp_path / "scripts"
    scripts.mkdir()
    setup = shutil.copy(REPO / "scripts/setup_env.sh", scripts)
    (tmp_path / ".python-version").write_text("3.12\n")
    (tmp_path / ".node-version").write_text("26.0.0\n")
    (tmp_path / "frontend/product").mkdir(parents=True)
    (tmp_path / "tests/browser/core-preview").mkdir(parents=True)
    stubs = tmp_path / "bin"
    executable(stubs / "node", 'echo "$TEST_NODE"')
    executable(stubs / "npm", 'echo npm >> "$TEST_LOG"')
    executable(stubs / "uv", '''echo "$*" >> "$TEST_LOG"
if [ "$1" = sync ]; then
  mkdir -p "$UV_PROJECT_ENVIRONMENT/bin"
  printf '#!/bin/bash\\necho 3.12\\n' > "$UV_PROJECT_ENVIRONMENT/bin/python"
  chmod +x "$UV_PROJECT_ENVIRONMENT/bin/python"
fi''')
    python = tmp_path / ".venv/bin/python"
    executable(python, "echo 3.13")
    (python.parent.parent / "pyvenv.cfg").touch()
    log = tmp_path / "setup.log"

    def run(node, *args):
        return subprocess.run(
            ["bash", setup, *args], cwd=tmp_path.parent, capture_output=True, text=True,
            env={**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}",
                 "TEST_LOG": str(log), "TEST_NODE": node},
        )

    bad_node = run("v18.0.0")
    assert bad_node.returncode == 1 and "26.0.0" in bad_node.stderr
    stale = run("v26.0.0")
    assert stale.returncode == 1 and "--recreate-venv" in stale.stderr
    assert "3.13" in python.read_text() and not log.exists()

    recreated = run("v26.0.0", "--recreate-venv")
    assert recreated.returncode == 0, recreated.stderr
    assert "3.12" in python.read_text()
    (previous,) = tmp_path.glob(".venv-backup.*/.venv/bin/python")
    assert "3.13" in previous.read_text()
    assert log.read_text().splitlines() == [
        "python install 3.12", "sync --frozen --python 3.12 --extra product", "npm", "npm",
    ]
