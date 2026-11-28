# Compatibility matrix

Status definitions: **Implemented** means present in preserved code and covered by tests; **Partial** means limited subset; **Simulated** means no real external effect; **Not implemented** means unsupported.

| Capability | Status | Notes |
|---|---|---|
| Mobile visual workflow editor | Partial | Preserved in v0.7; not yet integrated with v0.9 DAG engine. |
| Workflow validation/execution | Implemented (separate versions) | v0.7 sequential and v0.9 multi-input DAG runtimes remain isolated. |
| n8n JSON import | Partial | v0.7 importer supports a subset, not full schema or credential migration. |
| MCP client/server | Partial | v0.7 local prototype; live calls require explicit approval and trusted configuration. |
| HTTP node | Simulated | v0.9 mock only; no network request. |
| Schedule/webhook triggers | Partial / simulated | No durable production scheduler or public webhook receiver. |
| Multi-input merge | Implemented in v0.9 | Explicit parent-completion semantics. |
| Retries | Implemented in v0.9 | Bounded attempts and capped delay. |
| Execution history | Implemented | Local JSONL; not a distributed database. |
| Credentials vault / OAuth | Not implemented | Never store secrets in workflow JSON. |
| Queue workers / distributed execution | Not implemented | Local single-process runtime only. |
| Durable pause/resume/cancel | Not implemented | Process interruption recovery is not guaranteed. |
| Full n8n node catalog | Not implemented | Independent simulator, not feature parity. |

The v1.1 documentation establishes an integration boundary; it does not silently replace either historical runtime.
