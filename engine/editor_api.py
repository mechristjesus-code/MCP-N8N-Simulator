"""Same-origin local API for authoritative workflow validation and offline simulation.

The API is intentionally small: it accepts JSON in memory, writes no workflow
files, exposes no live integrations, and delegates simulation to the existing
simulation-only facade.
"""
from __future__ import annotations

import json
from typing import Any

from .canonical import validate_canonical
from .simulator import WorkflowSafetyError, simulate_workflow

MAX_REQUEST_BYTES = 1 * 1024 * 1024
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def _json_response(status: int, payload: dict[str, Any]) -> tuple[int, bytes]:
    try:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError):
        return 500, b'{"error":"response serialization failed"}'
    if len(body) > MAX_RESPONSE_BYTES:
        return 413, b'{"error":"response exceeds the local API size limit"}'
    return status, body


def process_api_request(path: str, body: bytes) -> tuple[int, bytes]:
    """Process one bounded JSON request and return (HTTP status, JSON bytes)."""
    if path not in {"/api/validate", "/api/simulate"}:
        return _json_response(404, {"error": "API route not found"})
    if not isinstance(body, bytes):
        return _json_response(400, {"error": "request body must be bytes"})
    if len(body) > MAX_REQUEST_BYTES:
        return _json_response(413, {"error": "request body exceeds the 1 MiB limit"})
    try:
        request = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _json_response(400, {"error": "request body must be valid UTF-8 JSON"})
    if not isinstance(request, dict):
        return _json_response(400, {"error": "request body must be a JSON object"})
    if "workflow" not in request:
        return _json_response(400, {"error": "workflow is required"})

    if path == "/api/validate":
        if set(request) != {"workflow"}:
            return _json_response(400, {"error": "validate accepts only the workflow field"})
        report = validate_canonical(request["workflow"])
        return _json_response(200 if report["valid"] else 422, report)

    allowed = {"workflow", "input_data", "max_steps"}
    unknown = sorted(set(request) - allowed)
    if unknown:
        return _json_response(400, {"error": "unsupported request fields", "fields": unknown})
    try:
        result = simulate_workflow(
            request["workflow"],
            input_data=request.get("input_data"),
            max_steps=request.get("max_steps", 500),
        )
    except (WorkflowSafetyError, ValueError) as exc:
        return _json_response(422, {"status": "refused", "error": str(exc)})
    status = 200 if result.get("status") == "completed" else 422
    return _json_response(status, result)
