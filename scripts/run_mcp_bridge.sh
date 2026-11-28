#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  echo "MCP-N8N-Simulator environment not found at $PYTHON" >&2
  echo "From the repository root, run: bash install.sh --mcp" >&2
  exit 1
fi

cd "$ROOT"
exec "$PYTHON" -m engine.local_bridge "$@"
