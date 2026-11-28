# v0.7 archive verification and extraction

`scripts/verify_v07_archive.py` verifies the recovered v0.7 source archive against the values recorded in [releases/v0.7/README.md](../releases/v0.7/README.md), then extracts it safely. It never pushes to a remote.

Pinned expectations:

| Property | Value |
|---|---|
| SHA-256 | `311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881` |
| Size | 32,177 bytes |
| Files | 35 |
| Manifest | The inventory in `releases/v0.7/README.md` |

## Usage

```bash
# Verify only, write nothing
python3 scripts/verify_v07_archive.py MCP-N8N-Simulator-v0.7-source.zip --dry-run

# Verify and extract to releases/v0.7/project
python3 scripts/verify_v07_archive.py MCP-N8N-Simulator-v0.7-source.zip

# Extract, run the recovered tests, then offer to create a local commit
python3 scripts/verify_v07_archive.py MCP-N8N-Simulator-v0.7-source.zip --run-tests --commit

# Inventory any archive without enforcing the v0.7 pins
python3 scripts/verify_v07_archive.py some-other-release.zip --describe
```

The Termux wrapper keeps the old entry point:

```bash
bash scripts/import_v07_archive.sh
bash scripts/import_v07_archive.sh ~/storage/downloads/MCP-N8N-Simulator-v0.7-source.zip --dry-run
```

The first argument is the archive; remaining arguments are passed through.

## Checks

| Check | Fails when |
|---|---|
| `exists` | The path is not a file. |
| `sha256` | The digest differs from the pin. |
| `size` | The byte size differs from the pin. |
| `zip_open` | The file is not a readable ZIP. |
| `zip_integrity` | Any member fails CRC validation. |
| `paths_safe` | A member is absolute, uses `..`, contains a backslash or NUL, or has a drive prefix. |
| `no_symlinks` | A member is a symbolic link. |
| `no_cache_artifacts` | A member is under `__pycache__` or ends in `.pyc`. |
| `unique_names` | Two members share a name. |
| `member_limit` | More than 500 members. |
| `size_limits` | Uncompressed size exceeds 5 MiB or the compression ratio exceeds 200. |
| `file_count` | The file count differs from 35. |
| `manifest` | Any expected path is missing or any unexpected path is present. |
| `target_available` | The destination is a non-empty directory and `--force` was not given. |
| `extracted_manifest` | Files written differ from the verified manifest. |

A single wrapping directory is normalized when every member shares it and the expected manifest does not. The report records the stripped prefix.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Verified, and extracted when requested. |
| 1 | Missing file, unreadable ZIP, or corrupt member. |
| 2 | SHA-256 mismatch. |
| 3 | Size mismatch. |
| 4 | File count or manifest mismatch. |
| 5 | Unsafe archive: path traversal, absolute path, symlink, cache artifact or size limit. |
| 6 | Destination is non-empty and `--force` was not given. |
| 7 | Extraction succeeded but the recovered tests failed. |

## Safety model

- The archive is untrusted input. Every check is read-only until the report is clean.
- Extraction writes to a temporary sibling directory, verifies the written manifest, and only then moves it into place.
- An existing non-empty destination is never overwritten silently. `--force` renames it to `<target>.bak-<timestamp>` first.
- Extracted files are normalized to mode `0644`, or `0755` when the archive marks them executable.
- `--commit` creates a local commit only. The script prints the push command but never runs it.
- No network access and no credential handling.

## Current status

The v0.7 archive has not been uploaded to this repository yet. Running the verifier against any other archive fails at the checksum and size checks by design; use `--describe` to inventory those without enforcing the v0.7 pins.

## Multi-archive upload preflight

`scripts/archive_bundle.py` checks every manifest entry, ZIP CRC, existing archive destination, and optional destination-manifest conflict before writing archive files. Its default mode is check-only. The two upload wrappers call it with `--copy`; all source files are staged and reverified before any is published, and existing files are never replaced. The checksum manifest is added only if absent or byte-identical. A failure during source or destination preflight leaves the archive directory unchanged.

The upload wrappers create a local commit only after successful verification and ask before pushing. They do not fetch, rebase, or synchronize the branch for you. Run them from a clean `main` checkout and review the staged changes before approving publication.
