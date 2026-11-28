# Canonical workflow contract v1

Status: **partially implemented integration contract**. The root CLI validates canonical workflows and simulates them through a facade to the preserved v0.9 DAG runtime. The v0.7 editor is unavailable in this checkout, and its adapter remains provisional; this is not a complete cross-release integration.

## Goals

- Keep the visual editor independent from execution details.
- Preserve stable node IDs, connection order, branch labels, and editor layout.
- Normalize workflows once, then validate and execute the normalized representation.
- Keep imported workflows in simulation until a separate, explicit approval flow exists.
- Preserve unknown source fields as inert metadata where practical; never interpret unknown fields as executable instructions.

## Canonical document

The machine-readable structural schema is [workflow-v1.schema.json](../schemas/workflow-v1.schema.json).

A minimal workflow:

```json
{
  "schema_version": "1.0",
  "id": "example-workflow",
  "name": "Example",
  "start": "start",
  "nodes": [
    {"id": "start", "name": "Start", "type": "trigger", "params": {"payload": {"hello": "world"}}},
    {"id": "set-1", "name": "Set value", "type": "set", "params": {"values": {"ready": true}}}
  ],
  "connections": {
    "start": [{"to": "set-1"}]
  },
  "ui": {
    "nodes": {
      "start": {"x": 80, "y": 100},
      "set-1": {"x": 320, "y": 100}
    }
  },
  "metadata": {"source": "native"}
}
```

## Required semantics

1. `schema_version` identifies the canonical document contract, not the product release.
2. Every node has a stable, unique string `id`, a supported `type`, and object-valued `params`.
3. `start` names exactly one existing node.
4. `connections` is an object keyed by source node ID. Each edge is an object with a `to` destination and optional `branch` label. Preserve edge order.
5. A branch label is routing metadata. The runtime must not silently route an unknown branch to a different branch.
6. `retry.max_attempts` is an integer from 1 through 5. Retry delay is bounded by the runtime.
7. `ui` is editor-only layout metadata. The runtime ignores it.
8. `metadata` is descriptive provenance only. It must never carry executable code or credentials.
9. Credentials, access tokens, cookies, and secret values are forbidden in workflow documents and execution history.

## Runtime node vocabulary

The currently preserved v0.9 runtime recognizes: `trigger`, `set`, `if`, `switch`, `merge`, `collect`, `filter`, `split`, `http_mock`, `mcp_tool`, `fail`, and `noop`. The root local CLI reaches this runtime through a simulation-only facade; it does not alter the historical snapshot.

This list is a version-specific supported subset, not a promise of full n8n compatibility. Unknown node types must produce an explicit unsupported-node diagnostic; they must not be silently converted to `noop`.

## Adapter responsibilities

The adapter is a pure conversion/validation layer. It must not perform network requests, start processes, access credentials, or execute nodes.

- **v0.7 editor to canonical:** retain editor node IDs and connection identities; map known editor node kinds; move canvas positions into `ui.nodes`; return diagnostics for fields or node types that cannot be represented.
- **Canonical to v0.9 runtime:** emit only fields understood by the pinned v0.9 runtime: `start`, `nodes`, and `connections`, retaining `id`, `type`, `params`, and supported `retry` settings. Do not pass editor-only fields into node execution.
- **n8n import:** use the existing conservative audit first. Import is not execution. Preserve source node names/IDs and connection branch information where the source format makes them available. Credentials are references only and are never migrated as values.
- **Round trip:** export/import must preserve node IDs, node types, params, connection destinations, branch labels, and UI positions for supported nodes. Unsupported data must be reported, not silently discarded.

## Safety and execution modes

- Default mode is `simulation`.
- The current v0.9 `http_mock` and `mcp_tool` nodes are simulation-only. They must report that no network was used.
- A live MCP bridge is outside this contract. It requires a separate trusted-server configuration, per-call preview, explicit owner approval, timeout, and auditable result.
- Importing, saving, validating, or previewing a workflow never authorizes execution or external effects.

## Acceptance tests before integration is declared complete

1. Validate the example against the JSON Schema.
2. Reject missing/duplicate node IDs, missing start nodes, invalid destinations, malformed edge arrays, unknown node types, and invalid retry limits.
3. Verify conversion preserves IDs, params, ordered edges, branch labels, and UI positions.
4. Verify unknown node types yield diagnostics and are never mapped to `noop`.
5. Verify canonical-to-v0.9 projection contains no UI metadata or secret values.
6. Run existing v0.7 and v0.9 test suites independently, then add cross-version adapter tests.
7. Assert simulation nodes never perform network I/O.
8. Do not mark v1.2 integration complete until these tests pass against the actual recovered v0.7 source.

## Compatibility rule

The canonical contract may evolve only by a documented schema version change or a backward-compatible optional field. Runtime-specific projections must be explicit and tested. Never mutate a preserved release snapshot merely to make it appear compatible.
