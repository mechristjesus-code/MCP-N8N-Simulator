# Compatibility matrix

Status definitions: **Implemented** means present in preserved code and covered by tests; **Partial** means limited subset; **Simulated** means no real external effect; **Not implemented** means unsupported.

| Capability | Status | Notes |
|---|---|---|
| Mobile visual workflow editor | Not available in root app | The documented v0.7 source is not present in this checkout; no interactive editor is included in the MVP. |
| Workflow validation/execution | Partial | Root CLI validates canonical JSON and simulates it through a facade to the preserved v0.9 multi-input DAG runtime; v0.7 sequential engine remains separate. |
| n8n JSON import | Partial | Root CLI provides a read-only audit; the historical v0.7 importer is not integrated and full schema/credential migration is unsupported. |
| MCP client/server | Partial / simulated | A v0.7 prototype is documented; root `mcp_tool` only simulates. No live calls are exposed by the MVP. |
| HTTP node | Simulated | v0.9 mock only; no network request. |
| Schedule/webhook triggers | Partial / simulated | No durable production scheduler or public webhook receiver. |
| Multi-input merge | Implemented in v0.9 | Explicit parent-completion semantics. |
| Canonical v1 validation | Implemented | Schema-aligned validator; offline simulation is separately exposed through the root CLI facade. |
| v0.7 editor adapter | Partial / provisional | Calibrated on the recovered v0.6 editor dialect; synthetic fixtures; not yet verified against v0.7 source. |
| Custom n8n node classification | Implemented | Package, namespace and risk classification with registry, allowlist and strict modes. |
| v0.7 archive verification | Implemented | Checksum, size, 35-file manifest, path safety and staged extraction. |
| Retries | Implemented in v0.9 | Bounded attempts and capped delay. |
| Execution history | Implemented locally | Root MVP writes JSONL to ignored `storage/executions/history.jsonl`; not a distributed database. |
| Local CLI MVP | Implemented (initial slice) | Validate, convert supported editor files, audit n8n JSON, simulate canonical workflows, and view local history. |
| Credentials vault / OAuth | Not implemented | Never store secrets in workflow JSON. |
| Queue workers / distributed execution | Not implemented | Local single-process runtime only. |
| Durable pause/resume/cancel | Not implemented | Process interruption recovery is not guaranteed. |
| Full n8n node catalog | Not implemented | Independent simulator, not feature parity. |

The root local CLI uses the preserved v0.9 runtime through a simulation-only facade and leaves that historical source snapshot unchanged. It does not connect the unavailable v0.7 editor to a live MCP bridge or claim broad n8n feature parity.
