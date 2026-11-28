#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || {
  echo "Run this script from inside a cloned MCP-N8N-Simulator repository."
  exit 1
}
cd "$REPO_ROOT"

SOURCE_DIR="${1:-$HOME/storage/downloads}"
ARCHIVE_DIR="$REPO_ROOT/archives"

if [[ "$(git branch --show-current)" != "main" ]]; then
  echo "This helper expects branch main. Current branch: $(git branch --show-current)"
  exit 1
fi

if [[ -n "$(git status --porcelain)" ]]; then
  echo "Working tree is not clean. Commit or safely stash your existing changes first."
  git status --short
  exit 1
fi

mkdir -p "$ARCHIVE_DIR"

declare -A EXPECTED=(
  ["MCP-N8N-Simulator-v0.7-source.zip"]="311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881"
  ["MCP-N8N-Simulator-v0.7.zip"]="75e5f13d76c066eea01702641fc55cc33e67fe5346525b7b447e79fe36fb4a68"
  ["MCP-N8N-Simulator-v0.9.zip"]="f7ef26dc9723c05ded8db19583f2a1e98c00fdecea5daa85156c101d8f427716"
  ["MCP-N8N-Simulator-v1.0-Combined.zip"]="ff9e1c974ff7485f737e5df1fb1be826a03f0c73f3333fe222179c164900e5b4"
)

MANIFEST_FILE="$(mktemp)"
trap 'rm -f "$MANIFEST_FILE"' EXIT
for name in "${!EXPECTED[@]}"; do
  printf '%s  %s\n' "${EXPECTED[$name]}" "$name" >> "$MANIFEST_FILE"
done
LC_ALL=C sort -k2,2 "$MANIFEST_FILE" -o "$MANIFEST_FILE"

python3 "$REPO_ROOT/scripts/archive_bundle.py" \
  --source-dir "$SOURCE_DIR" \
  --destination-dir "$ARCHIVE_DIR" \
  --manifest "$MANIFEST_FILE" \
  --copy

git add -- archives/MCP-N8N-Simulator-v0.7-source.zip \
  archives/MCP-N8N-Simulator-v0.7.zip \
  archives/MCP-N8N-Simulator-v0.9.zip \
  archives/MCP-N8N-Simulator-v1.0-Combined.zip \
  archives/README.md

if git diff --cached --quiet; then
  echo "All verified archives are already present; no commit was needed."
  exit 0
fi

git commit -m "Add verified MCP-N8N-Simulator release archives"

echo
echo "Local archive commit created. No push has happened yet."
read -r -p "Push this commit to origin/main now? [y/N] " answer
case "$answer" in
  y|Y|yes|YES)
    git push origin main
    echo "Push completed."
    ;;
  *)
    echo "Not pushed. When ready, run: git push origin main"
    ;;
esac
