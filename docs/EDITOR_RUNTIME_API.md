# Local editor runtime API

The browser editor and Python engine communicate through a small same-origin API served by `engine.editor_server`. It is intended for one device and binds only to `127.0.0.1`.

## Routes

### `POST /api/validate`

Request:

```json
{
  "workflow": {
    "schema_version": "1.0",
    "id": "example",
    "name": "Example",
    "start": "start",
    "nodes": [
      {"id": "start", "name": "Start", "type": "trigger", "params": {}}
    ],
    "connections": {}
  }
}
```

The response is the canonical validator report: `valid`, `errors`, and `warnings`. A valid workflow returns HTTP 200; a structurally invalid workflow returns HTTP 422.

### `GET /api/history?limit=20`

Returns the newest local simulation records first. The optional `limit` must be an integer from 1 through 50. The response includes run ID, status, mode, step count, and a bounded per-node state trace. It deliberately excludes workflow outputs, input payloads, and exception text. Each trace is capped at 100 events; `trace_truncated` indicates when more events existed.

### `POST /api/simulate`

Request fields:

- `workflow` — required canonical workflow document.
- `input_data` — optional JSON value supplied to the start trigger.
- `max_steps` — optional integer from 1 through 5,000; defaults to 500.

The route delegates to `engine.simulator.simulate_workflow()`. It is simulation-only. HTTP and MCP nodes remain mocks; it does not call external tools, contact remote services, or launch processes. Simulation records use the existing local execution-history behavior. Likely secret-bearing fields are refused before simulation because history can persist results.

## Request and security limits

- Bind address is fixed to `127.0.0.1`; non-loopback bind requests are rejected.
- API requests must use the loopback Host and, when supplied, a matching same-origin HTTP Origin.
- Only `application/json` POST bodies are accepted; transfer encoding is rejected.
- Request bodies are limited to 1 MiB and serialized responses to 2 MiB.
- Only the two POST routes and the read-only history GET route are accepted; unknown paths and methods are not exposed.
- Static assets use a strict allowlist and reject symlinks.
- No CORS headers, authentication system, remote listener, upload route, or workflow-file write endpoint is provided.
- The API is not a live execution approval mechanism. It cannot enable real MCP/network actions.

Start the editor:

```bash
python -m engine.editor_server --host 127.0.0.1 --port 8090
```

Then open `http://127.0.0.1:8090/` on the same device. The editor's **Validate with engine** and **Simulate offline** controls call these routes.

## Testing

```bash
python -m unittest discover -s tests -p 'test_editor_api.py' -v
python -m unittest discover -s tests -p 'test_editor_server.py' -v
```

These tests exercise request validation, size limits, API dispatch, simulation-facade delegation, loopback Host/Origin checks, and the HTTP server boundary. Full project tests should also run before the pull request is considered ready.
