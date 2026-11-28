# Release archive bundle

These are original ZIP artifacts, preserved as downloadable release snapshots. They are not substitutes for the extracted source tree under the corresponding release directories.

| Archive | Size | SHA-256 | ZIP integrity | Notes |
|---|---:|---|---|---|
| `MCP-N8N-Simulator-v0.7-source.zip` | 32,177 bytes | `311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881` | Passed | Clean recovered 35-file v0.7 source snapshot |
| `MCP-N8N-Simulator-v0.7.zip` | 38,353 bytes | `75e5f13d76c066eea01702641fc55cc33e67fe5346525b7b447e79fe36fb4a68` | Passed | Separate 49-member v0.7 package; preserved as a distinct archive |
| `MCP-N8N-Simulator-v0.9.zip` | 13,590 bytes | `f7ef26dc9723c05ded8db19583f2a1e98c00fdecea5daa85156c101d8f427716` | Passed | v0.9 DAG runtime snapshot |
| `MCP-N8N-Simulator-v1.0-Combined.zip` | 75,031 bytes | `ff9e1c974ff7485f737e5df1fb1be826a03f0c73f3333fe222179c164900e5b4` | Passed | Combined v1.0 archive preserving v0.7 and v0.9 release materials |

All four ZIPs were verified in the working environment on 2026-11-28. The v0.9 ZIP appeared twice in separate local folders but was byte-identical, so it is listed once.

**Availability limitation:** historical v0.1-v0.6 and v0.8 ZIPs were referenced in earlier work but were not present in the current workspace during this upload preparation. They are not included in this bundle.

Run `scripts/upload_archives_to_github.sh` from the cloned repository after placing the four archives in Android Downloads. The script checks SHA-256 and ZIP integrity, refuses to overwrite different existing archives, creates a local commit, and asks before pushing.
