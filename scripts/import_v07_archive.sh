#!/usr/bin/env bash
# Compatibility wrapper around scripts/verify_v07_archive.py.
#
# The first argument is the archive path; any remaining arguments are passed to
# the Python verifier (--dry-run, --force, --run-tests, --commit, --yes, --json,
# --report). This script never pushes to a remote.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARCHIVE="${1:-$HOME/storage/downloads/MCP-N8N-Simulator-v0.7-source.zip}"
if [ "$#" -gt 0 ]; then
  shift
fi

exec python3 "$HERE/verify_v07_archive.py" "$ARCHIVE" "$@"
