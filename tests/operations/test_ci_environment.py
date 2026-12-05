"""Exercise the CI and environment shell entry points without Actions or installs."""

import os
import shutil
import subprocess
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
