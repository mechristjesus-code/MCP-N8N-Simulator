# v0.7 — recovered visual/MCP source snapshot

## Provenance

- Archive: `MCP-N8N-Simulator-v0.7-source.zip`
- Archive SHA-256: `311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881`
- Archive size: 32,177 bytes
- ZIP integrity: verified (no corrupt member reported)
- Files: 35
- Test result from recovered source: 27 passed

The archive is a recovered release snapshot. Keep it separate from the root v1.1 code and the v0.9 DAG runtime.

## Contents

```text
.github/ISSUE_TEMPLATE/bug_report.yml
.github/ISSUE_TEMPLATE/feature_request.yml
.github/workflows/tests.yml
.gitignore
CONTRIBUTING.md
LICENSE
README.md
SECURITY.md
VERSION
cli.py
engine/__init__.py
engine/n8n_import.py
engine/nodes.py
engine/store.py
engine/workflow.py
install.sh
mcp/__init__.py
mcp/client.py
mcp/server.py
pyproject.toml
storage/registry/mcp_servers.example.json
tests/test_v02.py
tests/test_v04_persistence.py
tests/test_v05_mcp_client.py
tests/test_v06_web_approval.py
tests/test_v06_workflow_mcp.py
tests/test_v07_nodes_import.py
tests/test_workflow.py
web/README.md
web/index.html
webapp/__init__.py
webapp/server.py
workflows/examples/basic.json
workflows/examples/branch.json
workflows/examples/mcp_tool_demo.json
```

## Component responsibilities

- `engine/workflow.py`: workflow validation and execution.
- `engine/nodes.py`: node behavior and workflow operations.
- `engine/store.py`: local workflow/execution persistence.
- `engine/n8n_import.py`: supported-subset n8n import mapping.
- `mcp/client.py`: MCP client transport and tool calls.
- `mcp/server.py`: MCP server implementation.
- `web/index.html`: browser-based visual editor.
- `webapp/server.py`: local web application server.
- `cli.py`: command-line interface.
- `tests/`: seven test modules covering the recovered feature set and earlier milestone behaviors.
- `workflows/examples/`: basic, branching and MCP-tool demo workflows.

## Excluded runtime artifacts

The published source selection intentionally excludes Python `__pycache__` directories, `.pyc` files and generated execution history such as `storage/executions/history.jsonl`. Only the example MCP registry configuration is included; do not commit real server credentials or private configuration.

## Capability boundaries

This is not full n8n parity. The import mapper supports a subset and cannot guarantee semantic equivalence for arbitrary n8n workflows. The MCP client is capable of live communication; external actions must remain explicitly approval-gated. Do not confuse the v0.9 simulation-only MCP node with this v0.7 client.
