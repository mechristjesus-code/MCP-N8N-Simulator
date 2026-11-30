# Roadmap

## Product direction

The long-term goal is a local-first, MCP-centered workflow automation platform with n8n-like authoring, node/integration breadth, and operational features. This is a staged engineering target, not a claim of current n8n parity. Each capability must be backed by compatibility tests, explicit safety boundaries, and documentation before it is described as supported.

## v1.1 — integration foundation
- [x] Preserve v0.7 UI/MCP and v0.9 DAG source snapshots as separate release lines.
- [x] Define a versioned canonical workflow contract and JSON Schema.
- [x] Build a provisional v0.7 adapter against the recovered v0.6 editor dialect and synthetic fixtures.
- [x] Add conversion tests for node identity, branch labels, layout, secret stripping and runtime projection.
- [x] Add explicit import diagnostics for unsupported and custom node types.
- [x] Add a checksum-pinned verifier and staged extractor for the v0.7 archive.
- [x] Keep network behavior disabled unless explicitly approved.
- [ ] Import the actual v0.7 archive and recalibrate the adapter against its source and real saved workflows.

## v1.2 — local-first CLI MVP
- [x] Add a local CLI for canonical validation, provisional editor conversion, n8n import auditing, offline simulation and recent execution history.
- [x] Connect canonical workflows to the preserved v0.9 runtime through an in-memory facade without changing the historical source snapshot.
- [x] Keep HTTP/MCP nodes simulated and write execution history only to ignored local storage.
- [x] Add an example workflow and tests for the end-to-end local command path.
- [ ] Verify the CLI adapter against actual v0.7 files after the archive is available.
- [ ] Run the new end-to-end checks in GitHub Actions and document any runtime gaps found.

## v1.3 — workflow authoring and editor/runtime integration
- [ ] Provide a local workflow editor and documented local API around the canonical contract.
- [ ] Preserve IDs, branch labels, parameters and layout across editing, import and export.
- [x] Add a local execution dashboard with lifecycle state, checkpoint summary, and node trace inspection.\n- [ ] Add per-node input/output/error views with redaction and retention controls.
- [ ] Add a prioritized capability/compatibility matrix for common n8n workflow patterns.

## v1.4 — reliability and security
- [x] Add a private metadata-only execution lifecycle journal with atomic writes, file locking, optimistic version checks, and explicit interrupted-run marking.
- [x] Connect journal state to cooperative local worker pause/resume/cancel signals and node-boundary checkpoint APIs.
- [x] Add durable local checkpoints, explicit interrupted-run marking, and opt-in resume from a selected checkpoint.\n- [ ] Add checkpoint retention controls and multi-process worker leases.
- [ ] Add a protected local credential provider; keep secrets out of workflow exports, logs and Git.
- [ ] Add workflow versioning, migrations and repeatable regression fixtures.
- [ ] Add package provenance, capability scopes, review records and isolated handling for custom nodes.

## Long-term n8n-like MCP platform
- [ ] Expand the built-in node catalogue and integration packs by documented, tested capability—not by silently mapping unknown nodes.
- [ ] Add opt-in manual, schedule and webhook triggers with local security controls.
- [ ] Add a governed MCP client/server layer with per-call previews, scoped credentials, explicit approval, timeouts and audit records.
- [ ] Add queues, concurrency limits, worker management, observability and backup/restore where justified.
- [ ] Evaluate multi-user collaboration, role-based access and deployment options without weakening local-first defaults.
- [ ] Publish a feature-by-feature compatibility matrix; never imply full n8n parity until the specific capability is implemented and tested.

Do not mark a milestone complete until tests and compatibility notes demonstrate it. A documented contract is not the same as a working adapter or integrated product.
