"""Canonical workflow v1 validation and v0.9 runtime projection.

Pure, offline helpers. Nothing here executes a workflow, performs I/O, or reads
credentials. The structural rules mirror ``schemas/workflow-v1.schema.json`` and
add a few semantic warnings that are not schema violations.
"""
from __future__ import annotations

import copy
from collections import Counter

SCHEMA_VERSION = "1.0"

NODE_TYPES = frozenset(
    {
        "trigger",
        "set",
        "if",
        "switch",
        "merge",
        "collect",
        "filter",
        "split",
        "http_mock",
        "mcp_tool",
        "fail",
        "noop",
    }
)

TOP_LEVEL_KEYS = frozenset(
    {"schema_version", "id", "name", "start", "nodes", "connections", "ui", "metadata"}
)
NODE_KEYS = frozenset({"id", "name", "type", "params", "retry"})
EDGE_KEYS = frozenset({"to", "branch"})
RETRY_KEYS = frozenset({"max_attempts", "delay_seconds"})
UI_KEYS = frozenset({"nodes"})
POSITION_KEYS = frozenset({"x", "y"})

MIN_ATTEMPTS = 1
MAX_ATTEMPTS = 5
MAX_DELAY_SECONDS = 2.0


def _is_text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_canonical(document: object) -> dict:
    """Validate a canonical workflow document.

    Returns ``{"valid": bool, "errors": [...], "warnings": [...]}``. Errors are
    schema violations; warnings flag suspicious but structurally legal content.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(document, dict):
        return {"valid": False, "errors": ["workflow must be a JSON object"], "warnings": []}

    for key in sorted(set(document) - TOP_LEVEL_KEYS):
        errors.append(f"unknown top-level field: {key}")

    if document.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")

    for key in ("id", "name", "start"):
        if not _is_text(document.get(key)):
            errors.append(f"{key} must be a non-empty string")

    raw_nodes = document.get("nodes")
    node_ids: list[str] = []
    if not isinstance(raw_nodes, list) or not raw_nodes:
        errors.append("nodes must be a non-empty list")
        raw_nodes = []

    for index, node in enumerate(raw_nodes):
        if not isinstance(node, dict):
            errors.append(f"nodes[{index}] must be an object")
            continue
        prefix = f"nodes[{index}]"
        for key in sorted(set(node) - NODE_KEYS):
            errors.append(f"{prefix} has unknown field: {key}")

        node_id = node.get("id")
        if not _is_text(node_id):
            errors.append(f"{prefix}.id must be a non-empty string")
        else:
            node_ids.append(node_id)
            prefix = f"node {node_id!r}"

        if "name" in node and not isinstance(node.get("name"), str):
            errors.append(f"{prefix}.name must be a string")
        if node.get("type") not in NODE_TYPES:
            errors.append(f"{prefix}.type is not a supported canonical type: {node.get('type')!r}")
        if not isinstance(node.get("params"), dict):
            errors.append(f"{prefix}.params must be an object")

        retry = node.get("retry")
        if retry is None:
            continue
        if not isinstance(retry, dict):
            errors.append(f"{prefix}.retry must be an object")
            continue
        for key in sorted(set(retry) - RETRY_KEYS):
            errors.append(f"{prefix}.retry has unknown field: {key}")
        if "max_attempts" in retry:
            value = retry["max_attempts"]
            if not _is_integer(value) or not MIN_ATTEMPTS <= value <= MAX_ATTEMPTS:
                errors.append(
                    f"{prefix}.retry.max_attempts must be an integer from "
                    f"{MIN_ATTEMPTS} through {MAX_ATTEMPTS}"
                )
        if "delay_seconds" in retry:
            value = retry["delay_seconds"]
            if not _is_number(value) or not 0 <= value <= MAX_DELAY_SECONDS:
                errors.append(
                    f"{prefix}.retry.delay_seconds must be a number from 0 through "
                    f"{MAX_DELAY_SECONDS:g}"
                )

    for node_id, count in sorted(Counter(node_ids).items()):
        if count > 1:
            errors.append(f"duplicate node id: {node_id!r}")

    known = set(node_ids)
    raw_connections = document.get("connections")
    connections: dict = {}
    if not isinstance(raw_connections, dict):
        errors.append("connections must be an object")
    else:
        connections = raw_connections

    seen_edges: set[tuple] = set()
    for source, edges in connections.items():
        if source not in known:
            errors.append(f"connections has unknown source node: {source!r}")
        if not isinstance(edges, list):
            errors.append(f"connections[{source!r}] must be an array")
            continue
        for index, edge in enumerate(edges):
            prefix = f"connections[{source!r}][{index}]"
            if not isinstance(edge, dict):
                errors.append(f"{prefix} must be an object")
                continue
            for key in sorted(set(edge) - EDGE_KEYS):
                errors.append(f"{prefix} has unknown field: {key}")
            target = edge.get("to")
            if not _is_text(target):
                errors.append(f"{prefix}.to must be a non-empty string")
            elif target not in known:
                errors.append(f"{prefix}.to references unknown node: {target!r}")
            if "branch" in edge and not isinstance(edge.get("branch"), str):
                errors.append(f"{prefix}.branch must be a string")
            key = (source, target, edge.get("branch"))
            if key in seen_edges:
                warnings.append(
                    f"duplicate edge: {source!r} -> {target!r} branch {edge.get('branch')!r}"
                )
            seen_edges.add(key)

    start = document.get("start")
    if _is_text(start) and start not in known:
        errors.append("start must reference an existing node")

    ui = document.get("ui")
    if ui is not None:
        if not isinstance(ui, dict):
            errors.append("ui must be an object")
        else:
            for key in sorted(set(ui) - UI_KEYS):
                errors.append(f"ui has unknown field: {key}")
            layout = ui.get("nodes")
            if layout is not None:
                if not isinstance(layout, dict):
                    errors.append("ui.nodes must be an object")
                else:
                    for node_id, position in layout.items():
                        if node_id not in known:
                            warnings.append(f"ui.nodes references unknown node: {node_id!r}")
                        if not isinstance(position, dict):
                            errors.append(f"ui.nodes[{node_id!r}] must be an object")
                            continue
                        for key in sorted(set(position) - POSITION_KEYS):
                            errors.append(f"ui.nodes[{node_id!r}] has unknown field: {key}")
                        for axis in ("x", "y"):
                            if axis in position and not _is_number(position[axis]):
                                errors.append(
                                    f"ui.nodes[{node_id!r}].{axis} must be a number"
                                )

    metadata = document.get("metadata")
    if metadata is not None and not isinstance(metadata, dict):
        errors.append("metadata must be an object")

    if _is_text(start) and start in known and isinstance(connections, dict):
        reachable: set[str] = set()
        stack = [start]
        while stack:
            current = stack.pop()
            if current in reachable:
                continue
            reachable.add(current)
            for edge in connections.get(current, []):
                if isinstance(edge, dict) and _is_text(edge.get("to")):
                    stack.append(edge["to"])
        for node_id in sorted(known - reachable):
            warnings.append(f"node is unreachable from start: {node_id!r}")

    return {"valid": not errors, "errors": errors, "warnings": warnings}


def to_runtime(workflow: dict, *, include_names: bool = False) -> dict:
    """Project a canonical document onto the pinned v0.9 runtime shape.

    Only ``start``, ``nodes`` and ``connections`` are emitted. Editor layout,
    provenance metadata and node display names are deliberately dropped. Values
    are deep-copied so the caller cannot mutate the canonical document through
    the projection.
    """
    if not isinstance(workflow, dict):
        raise TypeError("workflow must be a dictionary")

    nodes = []
    for node in workflow.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        projected = {
            "id": node.get("id"),
            "type": node.get("type"),
            "params": copy.deepcopy(node.get("params") or {}),
        }
        if include_names and _is_text(node.get("name")):
            projected["name"] = node["name"]
        retry = node.get("retry")
        if isinstance(retry, dict) and retry:
            trimmed = {}
            if _is_integer(retry.get("max_attempts")):
                trimmed["max_attempts"] = retry["max_attempts"]
            if _is_number(retry.get("delay_seconds")):
                trimmed["delay_seconds"] = float(retry["delay_seconds"])
            if trimmed:
                projected["retry"] = trimmed
        nodes.append(projected)

    connections = {}
    for source, edges in (workflow.get("connections") or {}).items():
        projected_edges = []
        for edge in edges or []:
            if not isinstance(edge, dict):
                continue
            item = {"to": edge.get("to")}
            if edge.get("branch") is not None:
                item["branch"] = edge["branch"]
            projected_edges.append(item)
        connections[source] = projected_edges

    return {"start": workflow.get("start"), "nodes": nodes, "connections": connections}
