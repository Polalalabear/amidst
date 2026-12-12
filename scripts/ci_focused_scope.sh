#!/usr/bin/env bash
# Select synthetic test groups by paths in the actual checkout being tested.
set -euo pipefail

base="${1:?provide the base SHA or an all-zero placeholder}"
checkout="${2:?provide the checkout SHA}"
paths_file="${3:?provide the changed paths output file}"
workbench=false
product=false

# A missing or rewritten push base cannot bound this checkout. Run both groups.
if git merge-base --is-ancestor "$base" "$checkout" 2>/dev/null &&
   git diff --no-renames --name-only -z "$base" "$checkout" > "$paths_file"; then
  while IFS= read -r -d '' path; do
    case "$path" in
      .github/*|.node-version|.python-version|pyproject.toml|uv.lock|scripts/ci_*.sh|scripts/ensure_env.py|scripts/setup_env.sh|tests/conftest.py|src/amidst/*)
        workbench=true
        product=true
        ;;
      frontend/workbench-v2/*|scripts/office_demo_backend.py|scripts/serve_q1q5_linked_workbench.py|tests/workbench/*|tests/boundary/*|data/mock/*|configs/*)
        workbench=true
        ;;
      frontend/product/*|tests/product/*)
        product=true
        ;;
    esac
  done < "$paths_file"
else
  workbench=true
  product=true
fi

printf 'workbench=%s\nproduct=%s\n' "$workbench" "$product" >> "$GITHUB_OUTPUT"
