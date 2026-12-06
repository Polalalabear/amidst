"""Exercise the sync decisions against a synthetic Git repo without network or services."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/local/sync_main.sh"

# launchd and lockf are host-specific. Stub the lock and network-facing Git commands.
# Real Git handles rev-parse, status and merge-base in the synthetic repository.
RUN_SCRIPT = """
function /usr/bin/lockf() { return 0; }
git() {
  case "$3" in
    fetch) return 0 ;;
    merge) echo "unexpected fast-forward" >&2; return 1 ;;
    *) command git "$@" ;;
  esac
}
source "$1"
"""


@pytest.mark.skipif(not shutil.which("bash") or not shutil.which("git"), reason="requires Bash and Git")
@pytest.mark.parametrize(
    ("git_state", "dirty", "pinned", "expected"),
    [
        ("MERGE_HEAD", False, True, "SKIP merge-or-rebase-in-progress"),
        ("rebase-merge", False, True, "SKIP merge-or-rebase-in-progress"),
        ("rebase-apply", False, True, "SKIP merge-or-rebase-in-progress"),
        (None, True, True, "SKIP local-changes"),
        (None, False, True, "SKIP demo-pinned"),
    ],
)
def test_sync_guards_from_outside_repository(tmp_path, git_state, dirty, pinned, expected):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args, input=None):
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            input=input,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Synthetic")
    git("config", "user.email", "synthetic@example.invalid")
    (repo / ".gitignore").write_text("/local/\n")
    git("add", ".gitignore")
    git("commit", "-qm", "initial")
    start = git("rev-parse", "HEAD")
    ahead = git("commit-tree", "HEAD^{tree}", "-p", start, input="remote commit\n")
    git("update-ref", "refs/remotes/origin/main", ahead)
    if pinned:
        (repo / "local").mkdir()
        (repo / "local/demo-pin.json").write_text("{}")
    if dirty:
        (repo / "dirty.txt").write_text("untracked")
    if git_state == "MERGE_HEAD":
        (repo / ".git" / git_state).write_text(ahead + "\n")
    elif git_state:
        (repo / ".git" / git_state).mkdir()

    if not git_state and not dirty:
        outside_git = tmp_path / ".git"
        outside_git.mkdir()
        (outside_git / "MERGE_HEAD").write_text("This is outside the checkout")
    env = {**os.environ, "AMIDST_ROOT": str(repo), "AMIDST_SYNC_FF_PINNED": "0"}
    result = subprocess.run(
        ["bash", "-c", RUN_SCRIPT, "test-sync", str(SCRIPT)],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    log = (repo / "local/logs/sync-main.log").read_text()
    assert expected in log
    assert git("rev-parse", "HEAD") == start
