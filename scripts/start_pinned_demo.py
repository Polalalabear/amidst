"""Select a restored, pinned 8785 checkout without switching the development tree."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LOCAL = (Path(__file__).resolve().parents[1] / "local").resolve()
EIGHTCAM = LOCAL / "data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe"
DEMO_HOME = LOCAL / "data/demo-owned-v1"
PYTHON = ".venv/bin/python"
LAUNCHER = "launchers/start_445_demo.command"


def select_checkout(name):
    runtimes = LOCAL / "runtime"
    if name is None:
        choices = sorted(p.parent.name for p in runtimes.glob("*/checkout") if p.is_dir())
        if not choices:
            raise ValueError("找不到獨立展示環境，請先依 D522 復原文件準備 checkout。")
        if len(choices) != 1:
            raise ValueError("有多個展示環境，請用 --runtime 指定其中一個：" + ", ".join(choices))
        name = choices[0]
    if name in ("", ".", "..") or Path(name).name != name:
        raise ValueError("--runtime 只接受單一目錄名稱。")
    repo = runtimes / name / "checkout"
    if (
        not repo.is_dir()
        or repo.resolve() != repo
        or not (repo / ".git").is_dir()
        or (repo / ".git").is_symlink()
    ):
        raise ValueError(f"需要獨立的 Git checkout，請核對 {repo}")
    return repo


def verify_checkout(repo, env):
    # Check the external authority before running any code from the selected checkout.
    pin = LOCAL / "demo-pin.json"
    link = repo / "local/demo-pin.json"
    if not pin.is_file() or pin.is_symlink() or not link.is_symlink() or link.resolve() != pin:
        raise ValueError("展示環境的 local/demo-pin.json 必須連到主目錄的原始 pin。")
    approved = json.loads(pin.read_bytes())

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()

    head = git("rev-parse", "HEAD")
    if not isinstance(approved, dict) or approved.get("commit") != head:
        raise ValueError(f"DEMO_PIN_MISMATCH，{repo.parent.name} 的 HEAD {head} 與原始 pin 不符。")
    if Path(git("rev-parse", "--show-toplevel")).resolve() != repo:
        raise ValueError("展示工作目錄與 Git 根目錄不符。")
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("DEMO_PIN_DIRTY_TREE，請先檢查展示環境內的變動。")
    git(
        "ls-files",
        "--error-unmatch",
        "--",
        LAUNCHER,
        "scripts/demo_pin.py",
        "scripts/qa_demo_update.py",
        "scripts/serve_demo_integration.py",
    )
    python = repo / PYTHON
    if not python.is_file() or not python.samefile(DEMO_HOME / "runtime/python/bin/python3.12"):
        raise ValueError("OWNED_PYTHON_BASE_REQUIRED，請用展示套件的 Python 重建專用 .venv。")
    if not EIGHTCAM.is_dir() or not (DEMO_HOME / "state").is_dir():
        raise ValueError("缺少八鏡頭 safe 資料或展示套件的 state 目錄。")
    if not os.access(repo / LAUNCHER, os.X_OK):
        raise ValueError(f"無法執行 {LAUNCHER}，請確認檔案權限。")
    for path in (
        "tests/browser/core-preview/node_modules/playwright-core/index.mjs",
        "frontend/live-mode/node_modules/three/build/three.module.js",
        "local/data/live-assets-20261115/scene.glb",
        "local/data/live-assets-20261115/cameras.three.json",
    ):
        file = repo / path
        if not file.is_file() or file.resolve() != file:
            raise ValueError(f"展示環境缺少實體檔案 {path}")
    subprocess.run(
        [PYTHON, "-I", "-B", "scripts/demo_pin.py", "check"], cwd=repo, env=env, check=True
    )


def main():
    parser = argparse.ArgumentParser(
        description="用原始 pin 核對獨立展示環境，預設啟動 8785。", allow_abbrev=False
    )
    parser.add_argument("--runtime", help="local/runtime 下的名稱，只有一個 checkout 時可省略")
    parser.add_argument("--check", action="store_true", help="只做離線檢查，不啟動 8785")
    args = parser.parse_args()
    repo = select_checkout(args.runtime)
    # Do not inherit QA bypasses, another Git checkout, or paid Agent settings.
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("AMIDST_", "GIT_", "PYTHON", "UV_"))
        and k not in {"OPENAI_API_KEY", "VIRTUAL_ENV"}
    }
    env.update(
        AMIDST_API_ENABLED="0",
        AMIDST_DEMO_HOME=str(DEMO_HOME),
        GIT_OPTIONAL_LOCKS="0",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONNOUSERSITE="1",
        PYTHONPATH=str(repo / "src"),
    )
    verify_checkout(repo, env)
    if not shutil.which("uv") or not os.access(DEMO_HOME / "state", os.W_OK):
        raise ValueError("啟動需要 uv 及可寫入的展示套件 state 目錄。")
    if args.check:
        evidence = repo / "local/evidence"
        if evidence.resolve() != evidence:
            raise ValueError("離線檢查需要展示環境內的實體 local/evidence 目錄。")
        evidence.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=evidence, prefix="offline-") as state:
            subprocess.run(
                [
                    PYTHON,
                    "-B",
                    "scripts/qa_demo_update.py",
                    "--state-parent",
                    state,
                    "dependency",
                    "--smoke",
                    "--root-8cam",
                    str(EIGHTCAM),
                ],
                cwd=repo,
                env=env,
                check=True,
            )
        return
    os.chdir(repo)
    os.execve(LAUNCHER, [LAUNCHER, "--port", "8785", "--root-8cam", str(EIGHTCAM)], env)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"無法執行預錄展示。{error}")
