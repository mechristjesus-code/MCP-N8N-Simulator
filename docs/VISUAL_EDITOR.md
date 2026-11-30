# Offline Mobile Workflow Editor

The editor is a dependency-free, browser-based prototype for canonical workflow v1. It is served only on the local loopback interface.

## Start

From the repository root:

```bash
python -m engine.editor_server --help
python -m engine.editor_server --host 127.0.0.1 --port 8090
```

Open `http://127.0.0.1:8090/` on the same device. Stop the server with Ctrl+C. The server has a strict three-asset allowlist, rejects symlinked assets, binds only to `127.0.0.1`, and sets restrictive browser security headers. Its JSON API accepts same-origin loopback POST requests only.

## Editor features

- Add the 12 canonical node types.
- Drag nodes on a mobile-friendly canvas.
- Select two nodes and create a directed edge, optionally labeled `true` or `false`.
- Set the workflow start node.
- Edit node names and JSON parameter objects.
- Import/export canonical workflow JSON.
- Save a draft in browser localStorage.
- Perform client-side structural and cycle checks before export.
- Ask the local Python engine to perform authoritative canonical validation.
- Run the preserved v0.9 runtime through the simulation-only facade and view the returned result in the editor.

## Validate and simulate

The editor's **Validate with engine** button calls `POST /api/validate`; **Simulate offline** calls `POST /api/simulate`. Both send the current in-memory workflow to the local Python server on the same device. The API writes no workflow files. Simulation uses the existing facade and its local execution-history behavior. HTTP and MCP nodes remain mocks. The CLI remains available for manual validation:

```bash
python -m engine.cli validate exported-workflow.json
python -m engine.cli simulate exported-workflow.json
```

Simulation remains offline. HTTP and MCP nodes are still mock nodes.

## Boundaries and known gaps

- No remote assets, analytics, telemetry, or external service calls are used. The editor calls only its same-origin loopback API.
- The local server accepts only bounded JSON requests at the two documented API routes; it does not accept uploads or write workflow definition files.
- Browser localStorage is local but not encrypted. Do not put credentials, tokens, or private production data in workflow parameters.
- The editor is a prototype, not full n8n parity. Advanced branch routing, detailed per-node trace visualization, server-backed collaboration, and live integration execution are not implemented.
- The execution-control journal is separate metadata; this editor does not pause or cancel an active runtime worker.
