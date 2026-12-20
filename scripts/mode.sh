#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if command -v uv >/dev/null 2>&1 && [[ -f "$ROOT_DIR/pyproject.toml" ]]; then
  exec uv run --quiet python scripts/code_mode.py "$@"
else
  exec python3 scripts/code_mode.py "$@"
fi
