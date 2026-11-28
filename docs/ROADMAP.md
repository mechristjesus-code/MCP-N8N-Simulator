# Roadmap

## v1.1 — integration boundary
- [x] Preserve v0.7 UI/MCP and v0.9 DAG source snapshots as separate release lines.
- [x] Define a versioned canonical workflow contract and JSON Schema.
- [ ] Implement the v0.7 editor adapter after the recovered source is imported and inspected.
- [ ] Add conversion tests for validation, node identity, branch routing, editor layout, and simulation/live boundaries.
- [ ] Add import warnings and unsupported-feature reports.
- [x] Keep network behavior disabled unless explicitly approved.

## v1.2 — editor/runtime integration
- [ ] Connect the visual editor to the DAG runtime through a documented local API.
- [ ] Preserve node IDs and branch labels during import/export.
- [ ] Add run trace inspection, per-node input/output panels, and failure routing.

## v1.3 — reliability
- [ ] Add durable execution states, cancellation, resumable checkpoints, and retention controls.
- [ ] Add a protected local credential provider where feasible.
- [ ] Add workflow versioning and migration tests.

Later: expand node coverage, authenticated local MCP transport, and queue workers only after correctness and resource limits are established.

Do not mark a milestone complete until tests and compatibility notes demonstrate it. A documented contract is not the same as a working adapter or integrated product.
