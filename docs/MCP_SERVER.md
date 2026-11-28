# Local MCP server

The root project can run as a local Model Context Protocol (MCP) server over **stdio**. The server exposes existing local functions; it does not turn the simulator into n8n, execute live MCP calls, or make network requests. Workflows containing `mcp_tool` or `http_mock` nodes continue to use the v0.9 simulation behavior.

## Install and launch

Use Python 3.11 or newer in a virtual environment. The root simulator does not need the MCP SDK for its CLI. On Termux or another shell, prepare the offline environment and explicitly install the optional MCP package with:

```bash
bash install.sh
bash install.sh --mcp
./scripts/run_mcp_server.sh
```

The `--mcp` option downloads the SDK from the configured Python package index and therefore requires network access. The default installer does not install Python packages, upgrade pip, or contact remote services. The server command runs an MCP stdio process for an MCP host to launch. Do not run it in a normal interactive shell and expect human-readable output: stdout carries the MCP JSON-RPC protocol. Do not redirect protocol stdout to a file or add print statements to the server process. The server does not bind a TCP port or expose an unauthenticated HTTP endpoint.

A desktop host that supports MCP stdio can use a configuration like this, replacing the paths with the absolute location of the checkout and its Python interpreter:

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

The repository provides `scripts/run_mcp_server.sh`, which resolves the checkout root and starts the venv Python process. For a host running outside Termux, launch the script directly if the host can execute it. For an Android host that can start Termux processes, set the host command to the absolute Bash executable returned by `command -v bash`, pass the absolute path to `scripts/run_mcp_server.sh` as its argument, and set the working directory to the repository root. The host must maintain a live stdin/stdout connection to the process. Whether an Android MCP client can start and keep a Termux process connected is application-specific. Termux's `RUN_COMMAND` intent is a command-launch/result interface and is not documented as a persistent bidirectional MCP stdio bridge; do not assume it is sufficient for a host that needs to keep an MCP session open. This server is not a network service or a background daemon. See [Android integration boundaries](ANDROID_INTEGRATION.md).

## Available tools

`validate_workflow` checks canonical workflow JSON without execution. `audit_n8n_workflow` performs a non-executing n8n import audit; custom node types remain unverified unless explicitly mapped in the underlying API, and `strict_custom` can reject them. `convert_editor_workflow` performs provisional v0.6/v0.7-style editor conversion, but the adapter has not yet been verified against the missing original v0.7 archive.

`simulate_workflow` runs the canonical workflow through the offline simulator; the step count is bounded and likely secret-bearing inputs are rejected before history is written. `get_execution_history` reads a bounded number of recent records from local simulator history.

Tool arguments have declared JSON schemas, and successful calls return structured JSON objects. Inputs are bounded to 5 MiB of JSON per workflow and simulation input, and workflows are capped at 2,000 nodes. The simulator currently accepts between 1 and 5,000 maximum steps. The MCP server does not accept custom node maps from model-supplied input; repository callers must review mappings explicitly in code.

## Test the MCP protocol

Install the optional dependencies, then run the complete root test suite:

```bash
python -m pip install -r requirements-mcp.txt
python -m unittest discover -s tests -v
```

The MCP tests connect to the server in memory and launch an actual local stdio process through the SDK, so no network listener or credentials are needed. Keep workflow data synthetic while testing and do not expose the server to a public network.

## Privacy and safety

Execution history is stored locally at `storage/executions/history.jsonl` (ignored by Git). History may include workflow data and outputs, so inspect it before sharing, back it up only when appropriate, and remove it using the local filesystem if no longer needed. The secret checks detect common credential fields and patterns but cannot guarantee that arbitrary sensitive data is found. Do not send production credentials or private payloads to the simulator.

This server is stdio-only and makes no live HTTP or MCP calls. `mcp_tool` workflow nodes are simulation placeholders. There is no credential vault, live approval bridge, HTTP transport, multi-user service, or remote authentication layer in this increment. Any live integration requires separate design and explicit review.
