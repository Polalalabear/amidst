#!/bin/bash
# Use the approved runtime's own launcher. --check only runs its offline smoke test.
set -euo pipefail
umask 077
repo="$(cd "$(dirname "$0")/.." && pwd -P)"
export PATH="$PATH:/opt/homebrew/bin"
exec python3 -I -B "$repo/scripts/start_pinned_demo.py" "$@"
