# Recovered release archive set

The checksum manifest records ten recovered ZIP filenames across v0.1-v0.7, v0.9, and v1.0 combined; v0.8 was not recovered and is intentionally not fabricated. Four archives (v0.2 and v0.4-v0.6) are now tracked in this repository under `archives/` and have passed SHA-256 and ZIP integrity checks. The remaining six files listed by checksum were not available in this workspace during integration and are not included in the repository.

`SHA256SUMS-recovered.txt` records expected hashes for the recovered set; a checksum entry is not evidence that the corresponding ZIP file is currently present. Consult `README.md` in this directory for the actual tracked-file inventory and availability details.

When the remaining ZIPs become available, place them in a staging directory and use a checksum-pinned helper that matches the provided file set. The helper at repository root expects all ten files, while `scripts/upload_archives_to_github.sh` expects the separate four-file v0.7/v0.9/v1.0 bundle. Verify helper inputs against the manifest before use; neither helper should be treated as suitable for a partial set without modification.
