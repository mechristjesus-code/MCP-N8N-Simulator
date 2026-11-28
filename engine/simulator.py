"""Local-first, simulation-only facade over the preserved v0.9 DAG runtime.

The historical runtime file is loaded as-is; its history destination is redirected
in memory to the root project's ignored ``storage/executions`` directory. This
module rejects common secret-bearing field names before invoking the runtime so
execution history is less likely to persist credentials accidentally.
"""
from __future__ import annotations

import copy
import importlib.util
import re
from pathlib import Path
from types import ModuleType
from urllib.parse import parse_qsl, urlsplit

from .canonical import to_runtime, validate_canonical

ROOT = Path(__file__).resolve().parents[1]
V09_RUNTIME_PATH = ROOT / "releases" / "v0.9" / "project" / "engine" / "runtime.py"
HISTORY_PATH = ROOT / "storage" / "executions" / "history.jsonl"

_SECRET_KEY_PARTS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "apikey",
        "token",
        "authorization",
        "credential",
        "cookie",
        "privatekey",
        "session",
        "signature",
        "bearer",
    }
)
_SENSITIVE_QUERY_KEYS = frozenset(
    {
        "token",
        "accesstoken",
        "refreshtoken",
        "apikey",
        "key",
        "secret",
        "clientsecret",
        "password",
        "passwd",
        "auth",
        "authorization",
        "signature",
        "privatekey",
        "credential",
        "bearer",
    }
)
_CREDENTIAL_VALUE_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.I),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}", re.I),
    re.compile(
        r"\b(?:token|secret|password|passwd|api[_-]?key|authorization)\s*[:=]\s*\S+",
        re.I,
    ),
)
_URL_IN_TEXT = re.compile(r"https?://[^\s\"'<>]+", re.I)
_RUNTIME: ModuleType | None = None


class WorkflowSafetyError(ValueError):
    """Raised when likely credential-bearing fields would be persisted in history."""


def _key_token(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def _url_contains_secret(url: str) -> bool:
    try:
        parts = urlsplit(url)
        if parts.username or parts.password:
            return True
        return any(
            _key_token(key) in _SENSITIVE_QUERY_KEYS
            for key, _ in parse_qsl(parts.query, keep_blank_values=True)
        )
    except ValueError:
        return False


def _value_looks_sensitive(value: str) -> bool:
    if any(pattern.search(value) for pattern in _CREDENTIAL_VALUE_PATTERNS):
        return True
    for match in _URL_IN_TEXT.finditer(value):
        url = match.group(0).rstrip(".,;:!?)]}")
        if _url_contains_secret(url):
            return True
    return False


def _sensitive_paths(value: object, path: str = "$", *, limit: int = 20) -> list[str]:
    """Return paths with recognizable secret keys or credential-bearing URLs.

    This is a conservative key/value-pattern check, not a general secret detector.
    It never returns the matching values.
    """
    hits: list[str] = []

    def visit(item: object, current: str) -> None:
        if len(hits) >= limit:
            return
        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str):
                    continue
                child_path = f"{current}.{key}"
                token = _key_token(key)
                if any(part in token for part in _SECRET_KEY_PARTS):
                    hits.append(child_path)
                    continue
                if isinstance(child, str) and _value_looks_sensitive(child):
                    hits.append(child_path)
                    continue
                visit(child, child_path)
        elif isinstance(item, list):
            for index, child in enumerate(item):
                visit(child, f"{current}[{index}]")
                if len(hits) >= limit:
                    return
        elif isinstance(item, str) and _value_looks_sensitive(item):
            hits.append(current)

    visit(value, path)
    return hits


def _load_v09_runtime() -> ModuleType:
    """Load the pinned v0.9 runtime without importing it as a root package."""
    global _RUNTIME
    if _RUNTIME is not None:
        return _RUNTIME
    if not V09_RUNTIME_PATH.is_file():
        raise RuntimeError(f"preserved v0.9 runtime is missing: {V09_RUNTIME_PATH}")
    spec = importlib.util.spec_from_file_location("mcn_preserved_v09_runtime", V09_RUNTIME_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load preserved v0.9 runtime: {V09_RUNTIME_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The source snapshot remains unchanged; only this in-memory module uses the
    # root app's ignored, local execution-history path.
    module.HISTORY = HISTORY_PATH
    _RUNTIME = module
    return module


def simulate_workflow(
    workflow: object,
    *,
    input_data: object = None,
    max_steps: int = 500,
) -> dict:
    """Validate and execute a canonical workflow in simulation mode only.

    ``http_mock`` and ``mcp_tool`` behavior stays simulation-only. Live network,
    process, and MCP execution are not exposed by this facade.
    """
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or not 1 <= max_steps <= 5000:
        raise ValueError("max_steps must be an integer from 1 through 5000")

    validation = validate_canonical(workflow)
    if not validation["valid"]:
        return {
            "status": "invalid",
            "errors": validation["errors"],
            "warnings": validation["warnings"],
        }

    sensitive = _sensitive_paths({"workflow": workflow, "input": input_data})
    if sensitive:
        raise WorkflowSafetyError(
            "simulation refused because likely secret-bearing fields would be stored in "
            "local execution history: " + ", ".join(sensitive)
        )

    projected = to_runtime(workflow)
    if input_data is not None:
        # The preserved runtime's trigger reads its configured payload. Honor the
        # explicit CLI/API input without changing the historical runtime source.
        for node in projected["nodes"]:
            if node["id"] == projected["start"] and node["type"] == "trigger":
                node.setdefault("params", {})["payload"] = copy.deepcopy(input_data)
                break

    result = _load_v09_runtime().run(
        projected,
        mode="simulation",
        input_data=input_data,
        max_steps=max_steps,
    )
    if validation["warnings"]:
        result["validation_warnings"] = validation["warnings"]
    return result


def execution_history(limit: int = 50) -> list[dict]:
    """Return recent local simulation records (at most 1,000)."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError("limit must be an integer from 1 through 1000")
    return _load_v09_runtime().history(limit)
