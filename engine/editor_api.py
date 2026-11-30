"""Same-origin local API for authoritative workflow validation and offline simulation.

The API is intentionally small: it accepts JSON in memory, writes no workflow
files, exposes no live integrations, and delegates simulation to the existing
simulation-only facade.
"""
from __future__ import annotations

import json
from typing import Any

from .canonical import validate_canonical
from .simulator import WorkflowSafetyError, execution_history, simulate_workflow
from urllib.parse import parse_qs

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


def process_api_history(query: str) -> tuple[int, bytes]:
    """Return a bounded, payload-free summary of recent local simulation runs."""
    try:
        params = parse_qs(query, keep_blank_values=True, strict_parsing=False)
    except ValueError:
        return _json_response(400, {"error": "invalid history query"})
    if set(params) - {"limit"} or len(params.get("limit", [])) > 1:
        return _json_response(400, {"error": "history accepts only one optional limit"})
    raw_limit = params.get("limit", ["20"])[0]
    if not raw_limit.isascii() or not raw_limit.isdigit():
        return _json_response(400, {"error": "limit must be an integer from 1 through 50"})
    limit = int(raw_limit)
    if not 1 <= limit <= 50:
        return _json_response(400, {"error": "limit must be an integer from 1 through 50"})
    try:
        rows = execution_history(limit)
    except (OSError, ValueError, RuntimeError):
        return _json_response(500, {"error": "local execution history is unavailable"})
    summaries = []
    for row in reversed(rows):
        if not isinstance(row, dict):
            continue
        raw_trace = row.get("trace", [])
        trace = []
        if isinstance(raw_trace, list):
            for item in raw_trace[:100]:
                if not isinstance(item, dict):
                    continue
                entry = {}
                for key in ("node", "state", "attempts"):
                    value = item.get(key)
                    if isinstance(value, (str, int)) and not isinstance(value, bool):
                        entry[key] = value
                trace.append(entry)
        summaries.append({
            "run_id": row.get("run_id") if isinstance(row.get("run_id"), str) else "",
            "status": row.get("status") if isinstance(row.get("status"), str) else "unknown",
            "mode": row.get("mode") if isinstance(row.get("mode"), str) else "unknown",
            "steps": row.get("steps") if isinstance(row.get("steps"), int) and not isinstance(row.get("steps"), bool) else 0,
            "trace": trace,
            "trace_truncated": isinstance(raw_trace, list) and len(raw_trace) > 100,
        })
    return _json_response(200, {"runs": summaries, "count": len(summaries), "limit": limit})
