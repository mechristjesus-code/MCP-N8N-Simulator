#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo 'Run from inside the cloned MCP-N8N-Simulator repo.'; exit 1; }
cd "$ROOT"
SRC="${1:-$HOME/storage/downloads/mcp-n8n-archives}"
DEST="$ROOT/archives"
BRANCH="$(git branch --show-current)"
[[ "$BRANCH" == main ]] || { echo "Expected main branch; found $BRANCH"; exit 1; }
[[ -z "$(git status --porcelain)" ]] || { echo 'Working tree is not clean. Commit/stash existing work first.'; git status --short; exit 1; }
command -v sha256sum >/dev/null || { echo 'Install coreutils: pkg install coreutils'; exit 1; }
MANIFEST_FILE="$(mktemp)"
trap 'rm -f "$MANIFEST_FILE"' EXIT
cat > "$MANIFEST_FILE" <<'SUMS'
e0859c962b70e8e058670eb212703ef86d1a0cfc9141262d20441f1b1637485e  MCP-N8N-Simulator-v0.1.zip
14a784b5510b22c329029b2aeb4580c1e25bc597f32db033f1b749acd0b01ff0  MCP-N8N-Simulator-v0.2.zip
51ac382562fb77d7f30d4b5517d0fdd0834429774d9a1fe7db39f648ed214b7c  MCP-N8N-Simulator-v0.3.zip
683dcb3fc7c8b986a21bebb5367278acf1dfefe4a0a2fed83c77aa400b303f85  MCP-N8N-Simulator-v0.4.zip
de414deecf4cc3f58330bb1f252c38380c26e130435dd552ef5733040a9a00dd  MCP-N8N-Simulator-v0.5.zip
0566718c37746fe5a24deeff4e1476bfed90a62b01e720b011f6bd376f861aca  MCP-N8N-Simulator-v0.6.zip
311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881  MCP-N8N-Simulator-v0.7-source.zip
75e5f13d76c066eea01702641fc55cc33e67fe5346525b7b447e79fe36fb4a68  MCP-N8N-Simulator-v0.7.zip
f7ef26dc9723c05ded8db19583f2a1e98c00fdecea5daa85156c101d8f427716  MCP-N8N-Simulator-v0.9.zip
ff9e1c974ff7485f737e5df1fb1be826a03f0c73f3333fe222179c164900e5b4  MCP-N8N-Simulator-v1.0-Combined.zip
24a5bbc01fdcd1e5d6a5c6fa2ba208f1b28a464fe1b8faf064570a6ac89f9cba  MCP-N8N-Simulator-Recovered-Releases-v0.1-to-v1.0.zip
SUMS
python3 "$ROOT/scripts/archive_bundle.py" \
  --source-dir "$SRC" \
  --destination-dir "$DEST" \
  --manifest "$MANIFEST_FILE" \
  --destination-manifest SHA256SUMS.txt \
  --copy
git add archives/SHA256SUMS.txt archives/MCP-N8N-Simulator-v0.*.zip archives/MCP-N8N-Simulator-v1.0-Combined.zip archives/MCP-N8N-Simulator-Recovered-Releases-v0.1-to-v1.0.zip
if git diff --cached --quiet; then
  echo 'All verified archives are already present; no commit was needed.'
  exit 0
fi
git commit -m 'Add recovered MCP-N8N-Simulator release archives and transfer bundle'
echo 'Local commit created; no push has happened yet.'
read -r -p 'Push this commit to origin/main? [y/N] ' answer
case "$answer" in y|Y|yes|YES) git push origin main ;; *) echo 'Not pushed. Run git push origin main when ready.' ;; esac
