"""Exercise the public launcher against a disposable Git repo and inert entry points."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ENTRY = "launchers/start_pinned_demo.command"
CHECKOUT = "local/runtime/demo/checkout"
HOME = "local/data/demo-owned-v1"
SAFE = "local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe"
THREE = "frontend/live-mode/node_modules/three/build/three.module.js"
PROBE = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
checkout = Path(__file__).resolve().parents[1]
(checkout / "local/called").touch()
assert Path.cwd() == checkout
env = {k: v for k, v in os.environ.items()
       if k.startswith(("AMIDST_", "GIT_")) or k == "OPENAI_API_KEY"}
print(json.dumps([Path(__file__).name, sys.argv[1:], env]))
if "--state-parent" in sys.argv:
    assert sys.executable == str(Path.cwd() / ".venv/bin/python")
    assert "-B" in sys.orig_argv
    (Path(sys.argv[2]) / "probe").touch()
    if (checkout / "local/fail-check").exists():
        sys.exit(7)
"""


@pytest.fixture
def root(tmp_path):
    root = tmp_path.resolve() / "demo project"
    checkout = root / CHECKOUT
    for path in (ENTRY, "scripts/start_pinned_demo.py"):
        (root / path).parent.mkdir(parents=True)
        shutil.copy(REPO / path, root / path)
    (root / SAFE).mkdir(parents=True)
    (root / HOME / "state").mkdir(parents=True)
    base = root / HOME / "runtime/python/bin/python3.12"
    base.parent.mkdir(parents=True)
    base.symlink_to(sys.executable)
    python = checkout / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.symlink_to(base)
    for path in (
        THREE,
        "tests/browser/core-preview/node_modules/playwright-core/index.mjs",
        "local/data/live-assets-20261115/scene.glb",
        "local/data/live-assets-20261115/cameras.three.json",
    ):
        (checkout / path).parent.mkdir(parents=True, exist_ok=True)
        (checkout / path).touch()
    for path in (
        "scripts/qa_demo_update.py",
        "scripts/serve_demo_integration.py",
        "launchers/start_445_demo.command",
    ):
        (checkout / path).parent.mkdir(parents=True, exist_ok=True)
        (checkout / path).write_text(PROBE)
        (checkout / path).chmod(0o755)
    shutil.copy(REPO / "scripts/demo_pin.py", checkout / "scripts")
    (checkout / ".gitignore").write_text("/local/\n/.venv/\nnode_modules/\n")
    (root / "uv").write_text("#!/bin/sh\nexit 99\n")
    (root / "uv").chmod(0o755)

    def git(*args):
        return subprocess.check_output(
            ["git", *args],
            cwd=checkout,
            text=True,
            env={"HOME": str(tmp_path), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"},
        ).strip()

    git("init", "-q")
    git("add", ".gitignore", "scripts", "launchers")
    git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "demo")
    pin = root / "local/demo-pin.json"
    pin.write_text(json.dumps({"commit": git("rev-parse", "HEAD")}))
    (checkout / "local/demo-pin.json").symlink_to(pin)
    return root


def invoke(root, *args):
    return subprocess.run(
        [root / ENTRY, *args],
        cwd=root.parent,
        capture_output=True,
        text=True,
        timeout=15,
        env={
            "HOME": str(root.parent),
            "PATH": f"{root}:{os.environ['PATH']}",
            "GIT_DIR": "wrong",
            "AMIDST_ROOT": "wrong",
            "AMIDST_DEMO_HOME": "wrong",
            "AMIDST_RECORDED_AGENT": "1",
            "AMIDST_DEMO_ALLOW_UNPINNED": "1",
            "AMIDST_API_ENABLED": "1",
            "OPENAI_API_KEY": "fake",
        },
    )


@pytest.mark.parametrize("check", [False, True])
def test_only_the_selected_entry_runs_with_clean_environment(root, check):
    if check:
        (root / "local/runtime/other/checkout").mkdir(parents=True)
    result = invoke(root, "--check", "--runtime", "demo") if check else invoke(root)
    assert result.returncode == 0, result.stderr
    entry, args, env = json.loads(result.stdout)
    assert env == {
        "AMIDST_API_ENABLED": "0",
        "AMIDST_DEMO_HOME": str(root / HOME),
        "GIT_OPTIONAL_LOCKS": "0",
    }
    assert args[-2:] == ["--root-8cam", str(root / SAFE)]
    if check:
        assert entry == "qa_demo_update.py"
        state = Path(args[1])
        assert args[:-2] == ["--state-parent", str(state), "dependency", "--smoke"]
        assert state.parent == root / CHECKOUT / "local/evidence"
        assert not state.exists()
    else:
        assert entry == "start_445_demo.command"
        assert args[:-2] == ["--port", "8785"]


def assert_refused(root, *args):
    result = invoke(root, *args)
    assert result.returncode != 0
    assert not (root / CHECKOUT / "local/called").exists()


@pytest.mark.parametrize(
    "missing",
    [
        "local/demo-pin.json",
        f"{CHECKOUT}/local/demo-pin.json",
        f"{CHECKOUT}/.venv/bin/python",
        f"{CHECKOUT}/{THREE}",
        SAFE,
    ],
)
def test_offline_check_requires_complete_runtime(root, missing):
    path = root / missing
    path.rename(path.with_name("absent"))
    assert_refused(root, "--check")


@pytest.mark.parametrize("case", ["copied-pin", "wrong-head", "dirty", "ambiguous"])
def test_refuses_unsafe_checkout(root, case):
    checkout = root / CHECKOUT
    pin = root / "local/demo-pin.json"
    if case == "copied-pin":
        link = checkout / "local/demo-pin.json"
        link.unlink()
        shutil.copy(pin, link)
    elif case == "wrong-head":
        pin.write_text(json.dumps({"commit": "0" * 40}))
    elif case == "dirty":
        (checkout / "untracked").touch()
    elif case == "ambiguous":
        (root / "local/runtime/other/checkout").mkdir(parents=True)
    assert_refused(root)


@pytest.mark.parametrize("args", [("--runtime", "../runtime/demo"), ("--port", "8786")])
def test_rejects_runtime_traversal_and_port_override(root, args):
    assert_refused(root, *args)


def test_failed_offline_check_cleans_state_and_never_falls_back_to_launch(root):
    (root / CHECKOUT / "local/fail-check").touch()
    result = invoke(root, "--check")
    assert result.returncode != 0
    entry, args, _ = json.loads(result.stdout)
    assert entry == "qa_demo_update.py"
    assert not Path(args[1]).exists()


def test_development_python_cannot_replace_the_owned_runtime(root):
    python = root / CHECKOUT / ".venv/bin/python"
    python.unlink()
    python.symlink_to(root / "uv")
    result = invoke(root)
    assert result.returncode != 0
    assert "OWNED_PYTHON_BASE_REQUIRED" in result.stderr
    assert not (root / CHECKOUT / "local/called").exists()


def test_no_runtime_never_uses_the_parent_checkout(root):
    checkout = root / CHECKOUT
    checkout.rename(checkout.with_name("parked"))
    result = invoke(root)
    assert result.returncode != 0
    assert not (checkout.parent / "parked/local/called").exists()
