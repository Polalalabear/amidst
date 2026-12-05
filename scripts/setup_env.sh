#!/usr/bin/env bash
# Install locked core Python, product and core-preview browser packages (D133).
# Run from anywhere. This operates on the checkout that contains the script.
set -euo pipefail

RECREATE=0
case "${1-}" in
  "") ;;
  --recreate-venv) RECREATE=1; shift ;;
  -h|--help) echo "Usage: scripts/setup_env.sh [--recreate-venv]"; exit 0 ;;
esac
if [ "$#" -ne 0 ]; then
  echo "Usage: scripts/setup_env.sh [--recreate-venv]" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
WANT="$(tr -d '[:space:]' < .python-version)"
WANT_NODE="$(tr -d '[:space:]' < .node-version)"
WANT_NODE="${WANT_NODE#v}"

command -v uv >/dev/null 2>&1 || { echo "ERROR: uv not found. Install it from https://docs.astral.sh/uv/" >&2; exit 1; }
command -v node >/dev/null 2>&1 || { echo "ERROR: Node.js $WANT_NODE is required (.node-version)." >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "ERROR: npm not found." >&2; exit 1; }
GOT_NODE="$(node --version)"
if [ "${GOT_NODE#v}" != "$WANT_NODE" ] || [ -z "$WANT_NODE" ]; then
  echo "ERROR: Node.js $WANT_NODE is required (.node-version); found $GOT_NODE." >&2
  exit 1
fi

# uv may replace an incompatible environment. Preserve it unless the user opts in.
HAVE=""
if [ -L .venv ]; then
  echo "ERROR: .venv is a symbolic link. Move it aside before setup." >&2
  exit 1
elif [ -e .venv ]; then
  HAVE="unusable"
  if [ -f .venv/pyvenv.cfg ]; then
    HAVE="$(.venv/bin/python -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null)" || HAVE="unusable"
  fi
  if [ "$HAVE" != "$WANT" ] && [ "$RECREATE" -eq 0 ]; then
    echo "ERROR: Existing .venv is $HAVE, expected Python $WANT. Run scripts/setup_env.sh --recreate-venv to keep a backup and install a fresh environment." >&2
    exit 1
  fi
fi

uv python install "$WANT"
if [ -n "$HAVE" ] && [ "$HAVE" != "$WANT" ]; then
  BACKUP="$(mktemp -d "$ROOT/.venv-backup.XXXXXX")"
  mv .venv "$BACKUP/.venv"
  echo "Previous environment kept at ${BACKUP##*/}/.venv. Restore it to .venv to reuse it."
fi
# --frozen installs exactly what uv.lock pins and never rewrites the lock file.
UV_PROJECT_ENVIRONMENT="$ROOT/.venv" uv sync --frozen --python "$WANT" --extra product

GOT="$(.venv/bin/python -c 'import sys;print("%d.%d"%sys.version_info[:2])')"
if [ "$GOT" != "$WANT" ]; then
  echo "ERROR: .venv is Python $GOT, expected $WANT." >&2
  exit 1
fi

# playwright-core installs the client package. The browser is provisioned separately.
for dir in frontend/product tests/browser/core-preview; do
  (cd "$dir" && npm ci --no-audit --no-fund)
done

echo "OK: Python $GOT in .venv, product and core-preview npm packages installed."
echo "Run preflight with: .venv/bin/python scripts/ensure_env.py"
