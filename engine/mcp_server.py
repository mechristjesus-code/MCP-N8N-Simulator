"""Local stdio MCP server for the offline MCP-N8N-Simulator.

This server exposes workflow validation, import audit, conversion, offline
simulation, and local execution-history tools. It never enables live network,
process, credential, or MCP-tool execution.
"""
from __future__ import annotations

import json
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from .canonical import validate_canonical
from .import_audit import MAX_NODES, audit_n8n_workflow as audit_n8n_document
from .simulator import (
    WorkflowSafetyError,
    execution_history as read_local_history,
    simulate_workflow as run_offline_simulation,
)
from .v07_adapter import adapt_v07_workflow

SERVER_NAME = "MCP-N8N-Simulator"
MAX_INPUT_BYTES = 5 * 1024 * 1024
MAX_HISTORY_ENTRIES = 100

mcp = MCPServer(SERVER_NAME)

_READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
_LOCAL_SIMULATION = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=False,
)


def _encoded_size(value: object, label: str) -> int:
    try:
        raw = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise ToolError(f"{label} must contain only finite JSON values") from exc
    if len(raw) > MAX_INPUT_BYTES:
        raise ToolError(f"{label} exceeds the {MAX_INPUT_BYTES}-byte MCP input limit")
    return len(raw)


def _checked_workflow(workflow: object) -> dict:
    if not isinstance(workflow, dict):
        raise ToolError("workflow must be a JSON object")
    _encoded_size(workflow, "workflow")
    nodes = workflow.get("nodes")
    if isinstance(nodes, list) and len(nodes) > MAX_NODES:
        raise ToolError(f"workflow exceeds the {MAX_NODES}-node MCP limit")
    return workflow


def _json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


@mcp.tool(annotations=_READ_ONLY, structured_output=True)
def validate_workflow(
    workflow: Annotated[
        dict[str, Any],
        Field(description="Canonical workflow JSON object to validate; it is not executed."),
    ],
) -> dict[str, Any]:
    """Validate a canonical MCP-N8N-Simulator workflow without executing it."""
    return validate_canonical(_checked_workflow(workflow))


@mcp.tool(annotations=_READ_ONLY, structured_output=True)
def audit_n8n_workflow(
    workflow: Annotated[
        dict[str, Any],
        Field(description="n8n workflow export JSON to inspect without executing it."),
    ],
    strict_custom: Annotated[
        bool,
        Field(description="Treat unreviewed custom node types as audit errors."),
    ] = False,
) -> dict[str, Any]:
    """Audit n8n workflow JSON; report unsupported/custom nodes without executing them."""
    return audit_n8n_document(
        _checked_workflow(workflow),
        strict_custom=strict_custom,
    )


@mcp.tool(annotations=_READ_ONLY, structured_output=True)
def convert_editor_workflow(
    workflow: Annotated[
        dict[str, Any],
        Field(description="v0.6/v0.7-style editor workflow JSON to convert."),
    ],
    name: Annotated[
        str | None,
        Field(description="Optional name override for the canonical workflow."),
    ] = None,
) -> dict[str, Any]:
    """Convert a supported v0.6/v0.7-style editor workflow to canonical format."""
    result = adapt_v07_workflow(_checked_workflow(workflow), name=name)
    report = result.report()
    if not result.valid:
        raise ToolError(
            "Editor workflow was not converted: "
            + _json_text({"valid": False, "diagnostics": report["diagnostics"]})
        )
    return report


@mcp.tool(annotations=_LOCAL_SIMULATION, structured_output=True)
def simulate_workflow(
    workflow: Annotated[
        dict[str, Any],
        Field(description="Canonical workflow JSON object to simulate offline."),
    ],
    input_data: Annotated[
        dict[str, Any] | None,
        Field(description="Optional synthetic input payload; likely secrets are refused."),
    ] = None,
    max_steps: Annotated[
        int,
        Field(ge=1, le=5000, description="Maximum simulation steps; no live calls are made."),
    ] = 500,
) -> dict[str, Any]:
    """Run a canonical workflow in offline simulation mode and record local history.

    The preserved runtime simulates HTTP and MCP nodes; it does not make network
    requests or invoke live tools. Likely secret-bearing inputs are refused before
    they can be written to local execution history.
    """
    document = _checked_workflow(workflow)
    total_bytes = _encoded_size(document, "workflow")
    if input_data is not None:
        total_bytes += _encoded_size(input_data, "input_data")
    if total_bytes > MAX_INPUT_BYTES:
        raise ToolError(f"workflow and input_data exceed the {MAX_INPUT_BYTES}-byte MCP input limit")
    try:
        return run_offline_simulation(
            document,
            input_data=input_data,
            max_steps=max_steps,
        )
    except (WorkflowSafetyError, ValueError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations=_READ_ONLY, structured_output=True)
def get_execution_history(
    limit: Annotated[
        int,
        Field(
            ge=1,
            le=MAX_HISTORY_ENTRIES,
            description="Maximum number of local execution records to return.",
        ),
    ] = 20,
) -> dict[str, Any]:
    """Read recent local simulation records; outputs may contain private workflow data."""
    try:
        records = read_local_history(limit=limit)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return {"records": records, "count": len(records), "limit": limit}


if __name__ == "__main__":
    # MCP stdio reserves stdout for JSON-RPC messages; do not print from this process.
    mcp.run(transport="stdio")
