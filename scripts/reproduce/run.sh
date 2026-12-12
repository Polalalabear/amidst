#!/bin/sh
set -eu
dir=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)
if [ -n "${AMIDST_PYTHON:-}" ]; then
    exec "$AMIDST_PYTHON" -I -B -X utf8 "$dir/reproduce.py" "$@"
elif command -v python3.12 >/dev/null 2>&1; then
    exec python3.12 -I -B -X utf8 "$dir/reproduce.py" "$@"
else
    exec python3 -I -B -X utf8 "$dir/reproduce.py" "$@"
fi
