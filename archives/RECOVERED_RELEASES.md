# Recovered release archive set

The checksum manifest records ten historical ZIP filenames across v0.1-v0.7, v0.9, and v1.0 combined; v0.8 was not recovered and is intentionally not fabricated. Four archives (v0.2 and v0.4-v0.6) are tracked in this repository under `archives/` and have passed SHA-256 and ZIP integrity checks. The remaining six files were not available in the integration workspace and are not included in this checkout. A later user inventory reports some of those files recovered elsewhere; verify their actual bytes before treating them as present here.

`SHA256SUMS-recovered.txt` records expected hashes for the recovered set; a checksum entry is not evidence that the corresponding ZIP file is currently present. Consult `README.md` in this directory for the actual tracked-file inventory and availability details.

When the remaining ZIPs are available, place them in a staging directory and use the checksum-pinned helper that matches the supplied set. The root helper expects ten historical ZIPs plus the combined transfer bundle; `scripts/upload_archives_to_github.sh` expects the four-file v0.7/v0.9/v1.0 bundle. Both wrappers now preflight the complete expected set before copying. Do not edit the expected hashes to make an unverified archive pass.
