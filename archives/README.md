# Release archive bundle

This directory preserves original ZIP artifacts when the exact files are available. Archive snapshots are distinct from extracted source trees under `releases/`.

## ZIP artifacts currently tracked in this repository

| Archive | Size | SHA-256 | ZIP integrity | Notes |
|---|---:|---|---|---|
| `MCP-N8N-Simulator-v0.2.zip` | 15,778 bytes | `14a784b5510b22c329029b2aeb4580c1e25bc597f32db033f1b749acd0b01ff0` | Passed | Recovered v0.2 archive |
| `MCP-N8N-Simulator-v0.4.zip` | 22,540 bytes | `683dcb3fc7c8b986a21bebb5367278acf1dfefe4a0a2fed83c77aa400b303f85` | Passed | Recovered v0.4 archive |
| `MCP-N8N-Simulator-v0.5.zip` | 64,265 bytes | `de414deecf4cc3f58330bb1f252c38380c26e130435dd552ef5733040a9a00dd` | Passed | Recovered v0.5 archive |
| `MCP-N8N-Simulator-v0.6.zip` | 31,240 bytes | `0566718c37746fe5a24deeff4e1476bfed90a62b01e720b011f6bd376f861aca` | Passed | Recovered v0.6 archive; editor format used to calibrate the provisional v0.7 adapter |

The four files above were independently checked for SHA-256 and ZIP integrity in the working environment on 2026-11-28. Their full checksums, together with checksums for other recovered versions, are recorded in `SHA256SUMS-recovered.txt`.

## Known but not currently tracked here

The checksum manifest also lists v0.1, v0.3, v0.7 source snapshot, a separate v0.7 package, v0.9, and v1.0 combined archives. Those ZIP files are not present in this checkout, so their recorded checksums should not be interpreted as verification of locally available copies. v0.8 was not recovered and is intentionally not fabricated. The v0.7-to-v1 adapter remains provisional until validated against the actual v0.7 source archive.

To add further ZIPs, use the relevant checksum-pinned upload/import helper and confirm its expected input filenames and hashes against `SHA256SUMS-recovered.txt` before committing. Do not overwrite an existing archive with different bytes.
