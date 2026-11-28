#!/data/data/com.termux/files/usr/bin/bash
# Import the recovered v0.7 source snapshot into the GitHub checkout.
# This script never pushes. It verifies the archive, copies source, runs tests,
# and asks before creating a local commit.

set -euo pipefail

EXPECTED_SHA="311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881"
EXPECTED_FILES=35
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || {
  echo "ERROR: Run this script from inside the cloned MCP-N8N-Simulator repository."
  exit 1
}
ARCHIVE="${1:-$HOME/storage/downloads/MCP-N8N-Simulator-v0.7-source.zip}"
TARGET="$REPO_ROOT/releases/v0.7/project"

if [ ! -f "$ARCHIVE" ]; then
  echo "ERROR: Archive not found: $ARCHIVE"
  echo "Download MCP-N8N-Simulator-v0.7-source.zip and pass its path as the first argument."
  exit 1
fi

if ! command -v python >/dev/null 2>&1; then
  echo "ERROR: Python is required. Run: pkg install python"
  exit 1
fi

ACTUAL_SHA="$(sha256sum "$ARCHIVE" | awk '{print $1}')"
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
  echo "ERROR: Archive SHA-256 mismatch."
  echo "Expected: $EXPECTED_SHA"
  echo "Actual:   $ACTUAL_SHA"
  exit 1
fi

if [ -d "$TARGET" ] && [ -n "$(find "$TARGET" -type f -print -quit)" ]; then
  echo "ERROR: Target already contains files: $TARGET"
  echo "Nothing was overwritten. Review the existing files before retrying."
  exit 1
fi

if [ -n "$(git -C "$REPO_ROOT" status --porcelain)" ]; then
  echo "ERROR: Git working tree is not clean. Commit or back up existing changes first."
  git -C "$REPO_ROOT" status --short
  exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

python - "$ARCHIVE" "$TMP/extracted" "$EXPECTED_FILES" <<'PY'
import pathlib, sys, zipfile
archive = pathlib.Path(sys.argv[1])
destination = pathlib.Path(sys.argv[2])
expected = int(sys.argv[3])
destination.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(archive) as z:
    bad = z.testzip()
    if bad:
        raise SystemExit(f"Corrupt ZIP member: {bad}")
    members = [i for i in z.infolist() if not i.is_dir()]
    if len(members) != expected:
        raise SystemExit(f"Expected {expected} files, found {len(members)}")
    for item in members:
        path = pathlib.PurePosixPath(item.filename)
        if path.is_absolute() or ".." in path.parts:
            raise SystemExit(f"Unsafe archive path: {item.filename}")
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            raise SystemExit(f"Unexpected generated cache file: {item.filename}")
    z.extractall(destination)
print(f"Archive verified: {len(members)} files")
PY

mkdir -p "$TARGET"
cp -R "$TMP/extracted/." "$TARGET/"

echo
echo "Running recovered v0.7 tests..."
(
  cd "$TARGET"
  python -m unittest discover -s tests -v
)

echo
echo "Source copied to: $TARGET"
echo "Review changes:"
git -C "$REPO_ROOT" status --short

echo
read -r -p "Create a local Git commit for v0.7 source? [y/N] " ANSWER
case "$ANSWER" in
  y|Y|yes|YES)
    git -C "$REPO_ROOT" add releases/v0.7/project
    git -C "$REPO_ROOT" commit -m "Add recovered v0.7 visual editor and MCP source"
    echo
    echo "Local commit created. No push was performed."
    echo "After reviewing the commit, push explicitly with:"
    echo "  git push origin $(git -C "$REPO_ROOT" branch --show-current)"
    ;;
  *)
    echo "Files are staged nowhere and no commit was created."
    echo "Review them, then use git add/commit when ready."
    ;;
esac
