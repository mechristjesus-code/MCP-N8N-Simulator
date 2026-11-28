# Recovered release archive set

Ten original ZIP archives are present in the companion transfer bundle and have passed ZIP integrity checks. The set includes v0.1-v0.6, v0.7 source snapshot, v0.7 package, v0.9, and v1.0 combined. v0.8 was not recovered and is intentionally not fabricated.

SHA-256 checksums are recorded in `SHA256SUMS-recovered.txt`. The binary ZIPs themselves still need to be copied into this repository's `archives/` directory and pushed from a local clone. Run `bash upload_all_releases.sh /path/to/mcp-n8n-archives` from a clean `main` checkout; the helper verifies every checksum and asks before pushing.
