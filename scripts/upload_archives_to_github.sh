#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || {
  echo "Run this script from inside a cloned MCP-N8N-Simulator repository."
  exit 1
}
cd "$REPO_ROOT"

SOURCE_DIR="${1:-$HOME/storage/downloads}"
ARCHIVE_DIR="$REPO_ROOT/archives"

if ! command -v sha256sum >/dev/null 2>&1; then
  echo "Missing sha256sum. Install it with: pkg install coreutils"
  exit 1
fi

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

for name in "${!EXPECTED[@]}"; do
  src="$SOURCE_DIR/$name"
  dest="$ARCHIVE_DIR/$name"
  if [[ ! -f "$src" ]]; then
    echo "Missing archive: $src"
    echo "Download all four ZIPs into: $SOURCE_DIR"
    exit 1
  fi
  actual="$(sha256sum "$src" | awk '{print $1}')"
  if [[ "$actual" != "${EXPECTED[$name]}" ]]; then
    echo "Checksum mismatch: $name"
    echo "Expected: ${EXPECTED[$name]}"
    echo "Actual:   $actual"
    exit 1
  fi
  if [[ -e "$dest" ]]; then
    existing="$(sha256sum "$dest" | awk '{print $1}')"
    if [[ "$existing" != "$actual" ]]; then
      echo "Refusing to overwrite different existing archive: $dest"
      exit 1
    fi
  else
    cp "$src" "$dest"
  fi
  echo "Verified: $name"
done

python - <<'PY'
from pathlib import Path
from zipfile import ZipFile
for p in sorted(Path("archives").glob("MCP-N8N-Simulator-*.zip")):
    with ZipFile(p) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit(f"ZIP integrity failure: {p}: {bad}")
    print(f"ZIP integrity OK: {p.name}")
PY

git add -- archives/MCP-N8N-Simulator-v0.7-source.zip \
  archives/MCP-N8N-Simulator-v0.7.zip \
  archives/MCP-N8N-Simulator-v0.9.zip \
  archives/MCP-N8N-Simulator-v1.0-Combined.zip \
  archives/README.md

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
