# Local MCP server

The root project has two local MCP transports that expose the same five offline/local tools: the original **stdio server** for MCP hosts that launch local processes, and a separate **authenticated loopback Streamable HTTP bridge** for the Android companion. Neither transport turns the simulator into n8n, runs live MCP calls, or makes external network requests. Workflow `mcp_tool` and `http_mock` nodes remain simulated.

## Install and use stdio

Use Python 3.11 or newer in a virtual environment. The root simulator does not need the MCP SDK for its CLI. On Termux or another shell, prepare the offline environment and explicitly install optional MCP dependencies with:

```bash
bash install.sh
bash install.sh --mcp
./scripts/run_mcp_server.sh
```

The `--mcp` option downloads packages from the configured Python package index and requires network access. The default installer does not install packages, upgrade pip, or contact remote services. The stdio server is intended for an MCP host to launch. Do not run it in a normal interactive shell and expect human-readable output: stdout carries the MCP JSON-RPC protocol. Do not redirect protocol stdout or add print statements to the server process.

A desktop host that supports MCP stdio can use a configuration like this, replacing paths with the absolute location of the checkout and its Python interpreter:

```json
{
  "mcpServers": {
    "mcp-n8n-simulator": {
      "command": "/absolute/path/to/repository/.venv/bin/python",
      "args": ["-m", "engine.mcp_server"],
      "cwd": "/absolute/path/to/repository"
    }
  }
}
```

See [Android integration](ANDROID_INTEGRATION.md) for the companion APK path. Termux's `RUN_COMMAND` service launches bounded commands and returns results; it is not treated as a persistent bidirectional stdio session.

## Optional authenticated Android bridge

Only the companion APK uses this HTTP transport. Start it from the repository directory after running `bash install.sh --mcp`:

```bash
# Create a pairing token once; the printed value is returned to the companion.
bash scripts/run_mcp_bridge.sh --pair

# Run the authenticated MCP bridge in the foreground of the Termux process.
bash scripts/run_mcp_bridge.sh --serve

# When finished, stop the bridge and/or invalidate the paired secret.
bash scripts/run_mcp_bridge.sh --stop
bash scripts/run_mcp_bridge.sh --revoke-token
```

The bridge binds only to `127.0.0.1:8765`, accepts only that Host, rejects non-loopback peers and unexpected browser Origins, and requires `Authorization: Bearer <token>` for every request. The token is generated from cryptographic randomness and stored under Termux's private config directory with restrictive permissions. The companion encrypts its copy using Android Keystore. `--rotate-token` immediately invalidates the previous value; `--revoke-token` deletes the Termux token, causing bridge requests to fail. The configured port may be changed for Termux users with `--port`; the APK intentionally connects only to the fixed default port.

This is an app-specific local bearer-token boundary, not an OAuth authorization server. Do not expose the listener on a LAN address, tunnel it, forward its port, put the secret in a URL, or treat its local pairing token as a general remote MCP credential. The bridge loads the token for each request and does not advertise OAuth metadata.

The APK installation, Termux `RUN_COMMAND` permissions and `allow-external-apps` setup are detailed in [Android integration](ANDROID_INTEGRATION.md). Physical device validation remains necessary for Termux process lifecycle and Android compatibility.

## Available tools

`validate_workflow` checks canonical workflow JSON without execution. `audit_n8n_workflow` performs a non-executing n8n import audit; custom node types remain unverified unless explicitly mapped in the underlying API, and `strict_custom` can reject them. `convert_editor_workflow` performs provisional v0.6/v0.7-style editor conversion, but the adapter has not yet been verified against the missing original v0.7 archive.

`simulate_workflow` runs the canonical workflow through the offline simulator; the step count is bounded and likely secret-bearing inputs are rejected before history is written. `get_execution_history` reads a bounded number of recent records from local simulator history.

Tool arguments have declared JSON schemas, and successful calls return structured JSON objects. Inputs are bounded to 5 MiB of JSON per workflow and simulation input, and workflows are capped at 2,000 nodes. The MCP server does not accept custom node maps from model-supplied input; repository callers must review mappings explicitly in code.

## Test the MCP protocols

Install optional dependencies and run the test suite:

```bash
python -m pip install -r requirements-mcp.txt
python -m unittest discover -s tests -v
```

The suite tests the in-memory and stdio MCP behavior plus the local HTTP bridge's authenticated initialize, tool discovery, and local validation call. It verifies unauthenticated rejection, exact host and Origin validation, loopback-peer enforcement, and token lifecycle. Tests use synthetic input; no public listener or external MCP server is needed.

## Privacy and safety

Execution history is stored locally at `storage/executions/history.jsonl` (ignored by Git). History may include workflow data and outputs, so inspect it before sharing, back it up only when appropriate, and remove it using the local filesystem if no longer needed. Secret checks detect common credential fields and patterns but cannot guarantee arbitrary sensitive data will be found. Do not send production credentials or private payloads to the simulator.
