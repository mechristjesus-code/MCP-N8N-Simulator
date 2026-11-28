# Release history and provenance

This document distinguishes recovered source code from historical milestone descriptions. A feature described for an early milestone is not proof that its original standalone source archive is available today.

## Version timeline

| Version | Purpose and major additions | Source provenance |
|---|---|---|
| v0.1 | Initial Python workflow foundation: JSON workflows, node definitions, basic execution, CLI, storage, MCP server starting point, tests and installer. | Historical milestone description; standalone source snapshot not currently recovered. |
| v0.2 | Initial browser workflow editor, node/connection representation, MCP client groundwork, n8n import mapping, tool chaining and execution feedback. | Historical milestone description; exact standalone snapshot not currently recovered. |
| v0.3 | Connected visual editor and Python web backend, workflow execution, import/export and browser feedback. | Historical milestone description; exact standalone snapshot not currently recovered. |
| v0.4 | Local workflow persistence, save/open behavior, validation and safer filenames. | Historical milestone description; exact standalone snapshot not currently recovered. |
| v0.5 | MCP client protocol operations including initialize, tools/list and tools/call; configured servers, timeouts, process cleanup and explicit CLI approval. | Historical milestone description; corresponding tests are included in the recovered v0.7 snapshot. |
| v0.6 | MCP workflow node, per-call approval, preflight checks and web approval controls. | Historical milestone description; corresponding tests are included in the recovered v0.7 snapshot. |
| v0.7 | Consolidated visual editor, Python web server, sequential workflow engine, n8n import subset, MCP client/server prototype, examples and tests. | Recovered 35-file source ZIP; SHA-256 recorded in `releases/v0.7/README.md`. Original test run: 27 passed. |
| v0.8 | Reliability milestone described in the handoff: bounded retries, error handling/routing, failure records and JSONL history. | Original source ZIP unavailable. Treat as a historical feature description, not a recovered source release. |
| v0.9 | Separate deterministic DAG runtime with multi-input joins, IF/Switch routing, bounded retries, traces, JSONL history, CLI and parallel-merge example. HTTP/MCP nodes are simulation-only. | Source snapshot committed under `releases/v0.9/project/`; 6 tests reported passing. |
| v1.0 | Combined release assembly preserving v0.7 and v0.9 boundaries plus compatibility/roadmap/assembly notes. | Local combined archive was recovered. It did not mean the two runtimes had been integrated. |
| v1.1 | GitHub foundation: import auditor, compatibility and release documentation, installer scaffold, root tests and isolated v0.9 snapshot. | Current repository root release line. |

## Important test-count qualification

Historical handoff notes report test counts for v0.1-v0.6, but those original per-version source trees are not currently present for independent reruns. The 27-test result belongs to the recovered v0.7 snapshot, whose test suite includes tests covering earlier milestones. The 6-test result belongs to the isolated v0.9 runtime. Do not add these counts together as if they were one unified test suite.

## Architecture boundaries

- v0.7 contains the visual application and live-capable MCP client prototype with approval controls. Inspect and test its exact behavior before changing it.
- v0.9 is a separate DAG runtime. Its HTTP and MCP nodes are simulations, not live integrations.
- v1.1 is a repository foundation and import auditor, not yet the unified application.
- v0.8 source is missing. Do not recreate missing implementation details and label them as original source.
- No version currently provides complete n8n feature parity.

## Integration direction

1. Preserve recovered releases as immutable snapshots.
2. Recover and commit v0.7 source files.
3. Keep the v0.8 provenance gap explicit.
4. Define a versioned workflow schema and adapter between the v0.7 editor and v0.9 DAG runtime.
5. Add cross-version import/export, approval and execution contract tests.
6. Promote shared components only after compatibility tests pass.
