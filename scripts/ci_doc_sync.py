#!/usr/bin/env python3
"""Render an advisory from the PR's changed paths without echoing those paths."""

import os
import re
import subprocess
import sys
from fnmatch import fnmatchcase

HANDOFF = "[文件對照與後續交接 #983](https://github.com/Polalalabear/amidst/issues/983)"
DEMO_GUIDE = "docs/operations/RECORDED_DEMO_UPGRADE_20261205.md"
API_GUIDE = "docs/operations/PAID_API_G7_20261120.md"
E8_GUIDE = "docs/operations/E8_REPRO_20261128.md"
CLAUDE_ENTRY = "docs/operations/ORAL_PRESENTATION.md"  # D529: v19 oral handbook replaces CLAUDE_SLIDES_START_HERE.md
FOLLOW_UP = "docs/engineering/Q1Q5_FOLLOW_UP.md"
GROUPS = (
    ("錄製 Demo／UI", (
        "frontend/workbench-v2/*", "frontend/event-viewer/*", "frontend/product/*",
        "scripts/demo_gate*", "scripts/demo_research_replay.py", "scripts/serve_demo_integration.py",
        "src/amidst/q1q5/api.py", "src/amidst/workbench/controlled_scene*",
        "tests/browser/*", "tests/operations/test_demo_gate.py", DEMO_GUIDE,
    ), (DEMO_GUIDE,)),
    ("ApiGuard", (
        "src/amidst/q1q5/api_budget.py", "src/amidst/q1q5/agent_providers.py",
        "src/amidst/q1q5/openai_gateway.py", "src/amidst/q1q5/llm_provider.py",
        "scripts/api_budget_estimate.py", "tests/q1q5/test_api_budget*.py",
        "tests/q1q5/test_api_guard_g7.py", API_GUIDE,
    ), (API_GUIDE,)),
    ("E6／E8 評分與重現", (
        "scripts/evaluation/*e[68]*", "scripts/evaluation/check_offline_scoring_inputs.py",
        "src/amidst/evaluation/e[68]*", "tests/evaluation/*e[68]*",
        "tests/evaluation/test_offline_scoring_inputs.py", "tests/live_mode/test_e6_*",
        "configs/evaluation/*e[68]*", "notebooks/e8*", "report/data/e[68]*", E8_GUIDE,
    ), (E8_GUIDE, "docs/evaluation/E6_EXECUTION_RECORD_V1.md")),
    ("Q1–Q3 查找與解析", (
        "src/amidst/q1q5/api.py", "src/amidst/q1q5/core_query.py",
        "src/amidst/q1q5/nl_query_parse.py", "src/amidst/q1q5/q1_search.py",
        "src/amidst/q1q5/q3_parse.py", "src/amidst/q1q5/q3_rules.py",
        "src/amidst/q1q5/query_alias.py", "src/amidst/q1q5/service_core_track.py",
        "frontend/workbench-v2/*spotlight*", "configs/evaluation/q1q3*",
        "scripts/verification/q1q3*", "tests/evaluation/*q1q3*",
        "tests/q1q5/test_core_search_track_t.py", "tests/q1q5/test_nl_query_parse.py",
        "tests/q1q5/test_q1_search.py", "tests/q1q5/test_q3_parse.py",
    ), ("docs/evaluation/Q1Q3_SEARCH_EFFICIENCY_20261205.md",)),
    ("研究證據與交付", (
        "docs/evaluation/*", "docs/engineering/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md", CLAUDE_ENTRY,
        "src/amidst/evaluation/tracker_*", "scripts/evaluation/tracker_*",
        "tests/evaluation/test_tracker_*", "notebooks/*", "report/*",
    ), (CLAUDE_ENTRY, "docs/evaluation/Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md")),
    ("CI 與環境重現", (
        ".github/workflows/*", ".github/ci-*", ".node-version", ".python-version",
        "pyproject.toml", "uv.lock", "scripts/ci_*", "scripts/ensure_env.py",
        "scripts/setup_env.sh", "scripts/verify_clean_clone.py", "tests/operations/test_ci_environment.py",
        "tests/q1q5/test_cross_platform_scripts.py",
    ), ("docs/engineering/README.md",)),
    ("儲存庫索引與導覽", (
        "docs/index/*", "docs/engineering/REPOSITORY_AUDIT_20261205.md",
        "docs/engineering/data/repository_audit_coverage.csv", ".github/pull_request_template.md",
        FOLLOW_UP, "scripts/check_local_artifact_refs.py",
        "scripts/build_q1q5_pinned_index.py", "src/amidst/engineering/local_index.py",
        "tests/engineering/test_local_index.py",
    ), ("docs/index/README.md", "docs/index/CLEANUP_LEDGER.md", FOLLOW_UP)),
)


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def changed_paths(base, head):
    if not all(re.fullmatch("[0-9a-fA-F]{40}", sha) for sha in (base, head)):
        raise ValueError("Expected full commit SHAs")
    merge_bases = git("merge-base", "--all", f"{base}^{{commit}}", f"{head}^{{commit}}").splitlines()
    if len(merge_bases) != 1:
        raise ValueError("Expected one merge base")
    # A rename is a delete and an add. A removed document cannot count as updated.
    fields = git("diff", "--no-ext-diff", "--no-renames", "--name-status", "-z",
                 merge_bases[0].decode("ascii"), head, "--").split(b"\0")
    return {os.fsdecode(path): status for status, path in zip(fields[::2], fields[1::2])}


def advisory(base, head):
    lines = ["## 文件同步提醒", "", HANDOFF, ""]
    try:
        changes = changed_paths(base, head)
    except (ValueError, OSError, subprocess.CalledProcessError):
        lines.append("待人工檢查。CI 無法確認 PR 差異基準，請按交接表核對受影響文件。")
        return "\n".join(lines)

    for label, patterns, documents in GROUPS:
        if not any(fnmatchcase(path, pattern) for path in changes for pattern in patterns):
            continue
        updated = [doc for doc in documents if doc in changes and changes[doc] != b"D"]
        references = "、".join(f"`{doc}`" for doc in documents)
        if updated:
            listed = "、".join(f"`{doc}`" for doc in updated)
            message = f"已同改 {listed}，請核對內容及其餘適用文件。"
        else:
            message = "請同步適用文件或在 PR 說明理由。"
        lines.append(f"- **{label}** · {references}。{message}")

    if len(lines) == 4:
        lines.append("這次 PR 的路徑未觸發初版文件對照。")
    if changes.keys() & {DEMO_GUIDE, API_GUIDE, E8_GUIDE}:
        lines.extend(("", "若操作文件影響驗收範圍、狀態或入口，請依交接表核對相關驗收文件與導覽。"))
    return "\n".join(lines)


if __name__ == "__main__":
    print(advisory(*sys.argv[1:]))
