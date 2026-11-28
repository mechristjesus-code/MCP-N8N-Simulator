#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

INSTALL_MCP=0

usage() {
  cat <<'EOF'
Usage: bash install.sh [--mcp] [--help]

Create the local virtual environment and required data directories without
installing packages or contacting remote services. Add --mcp to install the
optional MCP SDK from the configured Python package index (network required).

Set PYTHON_BIN to choose a Python interpreter, for example PYTHON_BIN=python3.
EOF
}

while (($#)); do
  case "$1" in
    --mcp) INSTALL_MCP=1 ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if [[ -n "${PYTHON_BIN:-}" ]]; then
  if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "Python interpreter not found: $PYTHON_BIN" >&2
    exit 1
  fi
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python)"
else
  echo "Python is required. On Termux, install it with: pkg install python" >&2
  exit 1
fi

if [[ -e .venv ]]; then
  if [[ ! -x .venv/bin/python ]]; then
    echo "An existing .venv is incomplete or unusable; inspect it before retrying." >&2
    exit 1
  fi
else
  if ! "$PYTHON_BIN" -m venv .venv; then
    echo "Could not create .venv. Ensure this Python installation includes venv support; no packages were installed." >&2
    exit 1
  fi
fi

VENV_PYTHON="$ROOT/.venv/bin/python"
mkdir -p storage/executions workflows

if [[ "$INSTALL_MCP" == 1 ]]; then
  echo "Installing the optional MCP SDK from the configured package index (network required)."
  "$VENV_PYTHON" -m pip install -r requirements-mcp.txt
fi

printf 'Prepared MCP-N8N-Simulator %s\n' "$(cat VERSION 2>/dev/null || echo development)"
echo "No remote services were configured or contacted by default."
echo "Run tests: .venv/bin/python -m unittest discover -s tests -v"
if [[ "$INSTALL_MCP" == 0 ]]; then
  echo "Optional MCP server dependency: rerun with bash install.sh --mcp (requires network access)."
fi
