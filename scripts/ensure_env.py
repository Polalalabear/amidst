#!/usr/bin/env python3
"""Cross-platform environment self-check CLI for Amidst Q1-Q5 demo.

Checks the project Python constraint, pinned Node.js version, Git, disk space,
and dependencies for the selected profile. It does not install dependencies,
launch Chromium or load model weights.

Exits 0 if all required checks pass, non-zero if any required check fails.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]

PROFILE_MODULES: dict[str, tuple[str, ...]] = {
    "core": (),
    "product": ("imageio_ffmpeg",),
    "browser": (),
    "live": ("torch", "torchvision"),
    "n6": ("onnxruntime",),
}

PROFILE_PACKAGE_FILES = {
    "product": "frontend/product/node_modules/three/package.json",
    "live": "frontend/live-mode/node_modules/three/package.json",
}

REQUIRED_PACKAGES: tuple[str, ...] = (
    "numpy",
    "pydantic",
    "networkx",
    "shapely",
    "PIL",
    "pytest",
)

REQUIRED_DIRS: tuple[str, ...] = (
    "src/amidst/q1q5",
    "frontend/workbench-v2",
    "configs/q1q5",
)


def check_python(repo: Path = REPO) -> dict[str, Any]:
    version = sys.version_info
    actual = f"{version.major}.{version.minor}.{version.micro}"
    suffixes = {"alpha": "a", "beta": "b", "candidate": "rc"}
    if version.releaselevel in suffixes:
        actual += f"{suffixes[version.releaselevel]}{version.serial}"
    result = {"version": actual, "required": None, "passed": False}
    try:
        with (repo / "pyproject.toml").open("rb") as f:
            required = tomllib.load(f)["project"]["requires-python"]
        result["required"] = required
        # packaging is part of the locked core environment. A bare Python still
        # gets a structured failure and the rest of the dependency receipt.
        from packaging.specifiers import SpecifierSet

        result["passed"] = SpecifierSet(required).contains(actual)
    except (ImportError, OSError, ValueError, KeyError, TypeError) as exc:
        result["error"] = str(exc)
    return result


def check_node(repo: Path = REPO) -> dict[str, Any]:
    result = {"available": False, "version": None, "required": None, "passed": False}
    try:
        required = (repo / ".node-version").read_text(encoding="utf-8").strip().removeprefix("v")
        result["required"] = required
        node_bin = shutil.which("node")
        if node_bin is None:
            return result
        proc = subprocess.run(
            [node_bin, "--version"], capture_output=True, text=True, timeout=5, check=False
        )
        if proc.returncode != 0:
            result["error"] = proc.stderr.strip()
            return result
        actual = proc.stdout.strip()
        result.update(
            available=True,
            version=actual,
            passed=bool(required) and actual.removeprefix("v") == required,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        result["error"] = str(exc)
    return result


def check_git() -> dict[str, Any]:
    git_bin = shutil.which("git")
    if not git_bin:
        return {"available": False, "version": None, "passed": False}
    try:
        proc = subprocess.run(
            ["git", "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            return {"available": True, "version": proc.stdout.strip(), "passed": True}
        return {
            "available": False,
            "version": None,
            "passed": False,
            "error": proc.stderr.strip(),
        }
    except Exception as exc:  # pragma: no cover
        return {"available": False, "version": None, "passed": False, "error": str(exc)}


def check_disk(path: Path, min_free_gib: float = 8.0) -> dict[str, Any]:
    probe_dir = path
    while not probe_dir.exists() and probe_dir.parent != probe_dir:
        probe_dir = probe_dir.parent
    try:
        usage = shutil.disk_usage(probe_dir)
        free_gib = usage.free / (1024 ** 3)
        passed = free_gib >= min_free_gib
        return {
            "path": str(probe_dir),
            "free_bytes": usage.free,
            "free_gib": round(free_gib, 3),
            "min_required_gib": float(min_free_gib),
            "passed": passed,
        }
    except Exception as exc:  # pragma: no cover
        return {
            "path": str(probe_dir),
            "free_bytes": 0,
            "free_gib": 0.0,
            "min_required_gib": float(min_free_gib),
            "passed": False,
            "error": str(exc),
        }


def check_package(name: str) -> dict[str, Any]:
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, AttributeError, ValueError) as exc:
        return {"installed": False, "version": None, "error": str(exc), "passed": False}
    if spec is None:
        return {"installed": False, "version": None, "passed": False}
    try:
        mod = importlib.import_module(name)
        ver = getattr(mod, "__version__", "installed")
        return {"installed": True, "version": str(ver), "passed": True}
    except Exception as exc:  # pragma: no cover
        return {"installed": False, "version": None, "error": str(exc), "passed": False}


def check_directories(
    repo: Path, required_dirs: Sequence[str] = REQUIRED_DIRS
) -> dict[str, Any]:
    results: dict[str, bool] = {}
    all_passed = True
    for rel_dir in required_dirs:
        target = repo / rel_dir
        exists = target.is_dir()
        results[rel_dir] = exists
        if not exists:
            all_passed = False
    return {"directories": results, "passed": all_passed}


def check_browser(repo: Path) -> dict[str, Any]:
    result: dict[str, Any] = {"playwright": None, "chromium": None, "passed": False}
    try:
        module_override = os.environ.get("PLAYWRIGHT_CORE_MODULE")
        if module_override:
            module = Path(module_override)
        else:
            config_path = repo / "configs/demo_integration_local.json"
            config = json.loads(config_path.read_text(encoding="utf-8"))
            module = repo / config["node"]["playwright_module"]
        result["playwright"] = str(module)
        if not module.is_file():
            result["error"] = "Playwright module missing"
            return result
        chromium = os.environ.get("CHROME_EXECUTABLE")
        if not chromium:
            proc = subprocess.run(
                [
                    "node", "--input-type=module", "-e",
                    "import {pathToFileURL} from 'node:url'; "
                    "const {chromium} = await import(pathToFileURL(process.argv[1]).href); "
                    "console.log(chromium.executablePath());",
                    str(module),
                ],
                capture_output=True, text=True, timeout=5, check=False,
            )
            if proc.returncode != 0:
                result["error"] = proc.stderr.strip()
                return result
            chromium = proc.stdout.strip()
        result["chromium"] = chromium
        result["passed"] = (
            bool(chromium) and Path(chromium).is_file() and os.access(chromium, os.X_OK)
        )
        if not result["passed"]:
            result["error"] = "Chromium executable missing or not executable"
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        result["error"] = str(exc)
    return result


def module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, AttributeError, ValueError):
        return False


def check_profile(repo: Path, profile: str) -> dict[str, Any]:
    modules = {name: module_available(name) for name in PROFILE_MODULES[profile]}
    package_file = PROFILE_PACKAGE_FILES.get(profile)
    files = {package_file: (repo / package_file).is_file()} if package_file else {}
    browser = check_browser(repo) if profile == "browser" else None
    browser_passed = browser is None or browser["passed"]
    passed = all(modules.values()) and all(files.values()) and browser_passed
    return {"modules": modules, "files": files, "browser": browser, "passed": passed}


def run_env_checks(
    repo: Path | str = ".",
    min_free_gib: float = 8.0,
    required_packages: Sequence[str] = REQUIRED_PACKAGES,
    required_dirs: Sequence[str] = REQUIRED_DIRS,
    profile: str = "core",
) -> dict[str, Any]:
    repo_path = Path(repo).resolve()
    py_info = check_python(repo_path)
    node_info = check_node(repo_path)
    git_info = check_git()
    disk_info = check_disk(repo_path, min_free_gib=min_free_gib)

    pkg_results: dict[str, Any] = {}
    pkgs_passed = True
    for pkg in required_packages:
        res = check_package(pkg)
        pkg_results[pkg] = res
        if not res["passed"]:
            pkgs_passed = False

    dir_info = check_directories(repo_path, required_dirs=required_dirs)
    profile_info = check_profile(repo_path, profile)

    all_passed = (
        py_info["passed"]
        and node_info["passed"]
        and git_info["passed"]
        and disk_info["passed"]
        and pkgs_passed
        and dir_info["passed"]
        and profile_info["passed"]
    )

    return {
        "status": "PASS" if all_passed else "FAIL",
        "profile": profile,
        "profile_dependencies": profile_info,
        "python": py_info,
        "node": node_info,
        "git": git_info,
        "disk": disk_info,
        "packages": pkg_results,
        "packages_passed": pkgs_passed,
        "directories": dir_info["directories"],
        "directories_passed": dir_info["passed"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cross-platform environment self-check for Amidst Q1-Q5 demo."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path.cwd(),
        help="Path to repository root (default: current directory)",
    )
    parser.add_argument(
        "--min-free-gib",
        type=float,
        default=8.0,
        help="Minimum required free disk space in GiB per D118 (default: 8.0)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output deterministic JSON receipt to stdout",
    )
    parser.add_argument("--profile", choices=PROFILE_MODULES, default="core",
                        help="Environment profile to check (default: core)")
    args = parser.parse_args(argv)

    receipt = run_env_checks(repo=args.repo, min_free_gib=args.min_free_gib, profile=args.profile)
    json_output = json.dumps(receipt, indent=2, sort_keys=True)

    if args.json:
        print(json_output)
    else:
        print(f"Amidst Environment Self-Check ({args.profile}): {receipt['status']}")
        print(f"  Python: {receipt['python']['version']} (passed: {receipt['python']['passed']})")
        print(f"  Python required: {receipt['python']['required']}")
        print(f"  Node:   {receipt['node']['version']} (required: {receipt['node']['required']}, "
              f"passed: {receipt['node']['passed']})")
        print(f"  Git:    {receipt['git']['version']} (available: {receipt['git']['available']})")
        disk = receipt["disk"]
        print(f"  Disk:   {disk['free_gib']} GiB free "
              f"(target: >= {disk['min_required_gib']} GiB, passed: {disk['passed']})")
        print("  Packages:")
        for pkg, details in receipt["packages"].items():
            state = f"installed ({details['version']})" if details["installed"] else "MISSING"
            print(f"    - {pkg:10s}: {state}")
        print("  Directories:")
        for d, exists in receipt["directories"].items():
            print(f"    - {d:25s}: {'found' if exists else 'MISSING'}")

        details = receipt["profile_dependencies"]
        for dependency, found in (details["modules"] | details["files"]).items():
            print(f"    - {dependency}: {'found' if found else 'MISSING'}")
        if details["browser"] is not None:
            browser = details["browser"]
            print(f"  Chromium: {browser['chromium']} (passed: {browser['passed']})")
            if browser.get("error"):
                print(f"    - {browser['error']}")

    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
