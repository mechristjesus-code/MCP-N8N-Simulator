#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
command -v python >/dev/null 2>&1 || { echo "Python required: pkg install python"; exit 1; }
if [ ! -d .venv ]; then python -m venv .venv || { echo "venv unavailable; install Termux python-virtualenv"; exit 1; }; fi
. .venv/bin/activate
python -m pip install --upgrade pip
if [ -f requirements.txt ]; then python -m pip install -r requirements.txt; fi
mkdir -p storage/executions workflows
printf 'Installed MCP-N8N-Simulator %s\n' "$(cat VERSION 2>/dev/null || echo development)"
echo "No remote services were configured or contacted."
echo "Run tests: .venv/bin/python -m unittest discover -s tests -v"
