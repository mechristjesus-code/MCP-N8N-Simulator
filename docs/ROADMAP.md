# Roadmap

## v1.1 — integration boundary
- Preserve v0.7 UI/MCP and v0.9 DAG source.
- Define a versioned adapter contract and tests for validation, conversion boundaries, and simulation/live mode.
- Add import warnings and unsupported-feature reports.
- Keep network behavior disabled unless explicitly approved.

## v1.2 — editor/runtime integration
- Connect visual editor to DAG runtime through a documented local API.
- Preserve node IDs and branch labels during import/export.
- Add run trace inspection, per-node input/output panels, and failure routing.

## v1.3 — reliability
- Add durable execution states, cancellation, resumable checkpoints, and retention controls.
- Add protected local credential provider where feasible.
- Add workflow versioning and migration tests.

Later: expand node coverage, authenticated local MCP transport, and queue workers only after correctness and resource limits are established.

Do not mark a milestone complete until tests and compatibility notes demonstrate it.
