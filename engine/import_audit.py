"""Conservative audit for n8n-style workflow JSON before import.

This module does not execute imported workflows or migrate credentials.
"""
from __future__ import annotations

SUPPORTED = {
    "n8n-nodes-base.manualTrigger": "trigger",
    "n8n-nodes-base.start": "trigger",
    "n8n-nodes-base.set": "set",
    "n8n-nodes-base.if": "if",
    "n8n-nodes-base.switch": "switch",
    "n8n-nodes-base.merge": "merge",
    "n8n-nodes-base.noOp": "noop",
}
REVIEW_REQUIRED = {"n8n-nodes-base.httpRequest", "n8n-nodes-base.webhook", "n8n-nodes-base.scheduleTrigger", "n8n-nodes-base.code"}


def audit_n8n_workflow(document: object) -> dict:
    """Return a non-executing import audit; never returns credential values."""
    errors, warnings, nodes = [], [], []
    if not isinstance(document, dict):
        return {"valid": False, "errors": ["workflow must be a JSON object"], "nodes": [], "warnings": []}
    raw_nodes = document.get("nodes")
    if not isinstance(raw_nodes, list):
        return {"valid": False, "errors": ["nodes must be a list"], "nodes": [], "warnings": []}
    seen = set()
    for index, item in enumerate(raw_nodes):
        if not isinstance(item, dict):
            errors.append(f"nodes[{index}] must be an object")
            continue
        name = item.get("name")
        kind = item.get("type")
        if not isinstance(name, str) or not name:
            errors.append(f"nodes[{index}] has no name")
            name = f"node_{index}"
        if name in seen:
            errors.append(f"duplicate node name: {name}")
        seen.add(name)
        mapped = SUPPORTED.get(kind)
        if mapped:
            status = "supported_subset"
        elif kind in REVIEW_REQUIRED:
            status = "manual_review_required"
            warnings.append(f"{name}: {kind} may cause external effects or execute arbitrary code")
        else:
            status = "unsupported"
            warnings.append(f"{name}: unsupported node type {kind!r}")
        creds = item.get("credentials")
        if creds:
            warnings.append(f"{name}: credential references detected; values will not be imported")
        nodes.append({"name": name, "source_type": kind, "mapped_type": mapped, "status": status,
                      "has_credentials": bool(creds)})
    connections = document.get("connections", {})
    if not isinstance(connections, dict):
        errors.append("connections must be an object")
    else:
        for source in connections:
            if source not in seen:
                errors.append(f"connection source not found: {source}")
    return {"valid": not errors, "errors": errors, "warnings": warnings, "nodes": nodes,
            "summary": {"total": len(nodes), "supported": sum(n['status']=='supported_subset' for n in nodes),
                        "review_required": sum(n['status']=='manual_review_required' for n in nodes),
                        "unsupported": sum(n['status']=='unsupported' for n in nodes)}}
