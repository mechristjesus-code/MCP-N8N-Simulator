"""Conservative, non-executing audit for n8n-style workflow JSON.

The audit maps only a small known subset, flags anything with external or code
execution potential for manual review, and classifies community/custom node
packages instead of pretending they are supported. It never copies parameter
values or credential values into the report: only key names, package names and
risk flags are returned.

This module performs no I/O and no network access.
"""
from __future__ import annotations

import re
from itertools import islice

from .canonical import NODE_TYPES

AUDIT_VERSION = "3"

SUPPORTED = {
    "n8n-nodes-base.manualTrigger": "trigger",
    "n8n-nodes-base.start": "trigger",
    "n8n-nodes-base.set": "set",
    "n8n-nodes-base.if": "if",
    "n8n-nodes-base.switch": "switch",
    "n8n-nodes-base.merge": "merge",
    "n8n-nodes-base.noOp": "noop",
}

REVIEW_REQUIRED = {
    "n8n-nodes-base.httpRequest",
    "n8n-nodes-base.webhook",
    "n8n-nodes-base.scheduleTrigger",
    "n8n-nodes-base.code",
}

BASE_PACKAGE = "n8n-nodes-base"
CORE_SCOPE = "@n8n/"

MAX_NODES = 2000
MAX_PARAM_KEYS = 40
MAX_DEPTH = 5
MAX_PARAM_VISITS = 2000
MAX_CONNECTION_SOURCES = MAX_NODES * 2
MAX_CONNECTION_ITEMS = 10000

_CODE_KEYS = frozenset(
    {"code", "jscode", "functioncode", "pythoncode", "command", "script", "shell", "source"}
)
_NETWORK_KEYS = frozenset(
    {
        "url",
        "uri",
        "endpoint",
        "host",
        "hostname",
        "baseurl",
        "webhookurl",
        "headers",
        "headerparameters",
        "queryparameters",
        "authentication",
        "proxy",
        "certificate",
    }
)
_FILE_KEYS = frozenset(
    {"path", "filepath", "filename", "directory", "folder", "destination", "outputpath"}
)
_CREDENTIAL_KEYS = frozenset({"credentials", "authentication", "auth", "credential"})

_CODE_TOKENS = frozenset(
    {
        "code",
        "function",
        "execute",
        "exec",
        "command",
        "shell",
        "script",
        "python",
        "javascript",
        "eval",
        "run",
    }
)
_NETWORK_TOKENS = frozenset(
    {
        "http",
        "request",
        "webhook",
        "graphql",
        "ftp",
        "ssh",
        "smtp",
        "email",
        "slack",
        "discord",
        "telegram",
        "twilio",
        "aws",
        "s3",
        "gcs",
        "azure",
        "google",
        "sheets",
        "drive",
        "notion",
        "airtable",
        "postgres",
        "mysql",
        "mongo",
        "redis",
        "kafka",
        "amqp",
        "mqtt",
        "browser",
        "scrape",
        "crawler",
    }
)
_TRIGGER_TOKENS = frozenset({"trigger", "schedule", "cron", "poll", "listen", "webhook"})
_WRITE_TOKENS = frozenset(
    {
        "delete",
        "remove",
        "drop",
        "truncate",
        "write",
        "upload",
        "send",
        "post",
        "publish",
        "deploy",
        "update",
        "create",
    }
)

_RISK_RANK = {"low": 0, "medium": 1, "unverified": 1, "high": 2}


def _tokens(text: str) -> list[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return [token for token in re.split(r"[^a-z0-9]+", spaced.lower()) if token]


def classify_node_type(kind: object) -> dict:
    """Describe a node type string without trusting it.

    Returns the npm package, the short node name, whether it comes from a
    community package, and a coarse risk level derived from the type name.
    """
    info = {
        "source_type": kind,
        "package": None,
        "short_name": None,
        "namespace": "invalid",
        "is_custom": False,
        "risk": "unverified",
        "reasons": [],
    }
    if not isinstance(kind, str) or not kind.strip():
        info["reasons"].append("node type is missing or not a string")
        return info

    text = kind.strip()
    package = None
    short_name = text

    if text.startswith(BASE_PACKAGE + "."):
        package = BASE_PACKAGE
        short_name = text[len(BASE_PACKAGE) + 1 :]
        info["namespace"] = "base"
    elif text.startswith(CORE_SCOPE):
        package, _, short_name = text.partition(".")
        info["namespace"] = "core"
    elif text.startswith("@"):
        package, _, short_name = text.partition(".")
        info["namespace"] = "community"
        info["is_custom"] = True
    elif text.startswith("n8n-nodes-"):
        package, _, short_name = text.partition(".")
        info["namespace"] = "community"
        info["is_custom"] = True
    elif "." in text:
        package, _, short_name = text.partition(".")
        info["namespace"] = "unknown"
        info["is_custom"] = True
    else:
        info["namespace"] = "unknown"

    info["package"] = package or None
    info["short_name"] = short_name or text

    tokens = set(_tokens(package or "")) | set(_tokens(short_name))
    if tokens & _CODE_TOKENS:
        info["risk"] = "high"
        info["reasons"].append("node type suggests code or command execution")
    elif tokens & _WRITE_TOKENS:
        info["risk"] = "high"
        info["reasons"].append("node type suggests a write or destructive action")
    elif tokens & _NETWORK_TOKENS:
        info["risk"] = "medium"
        info["reasons"].append("node type suggests an external service or network call")
    elif tokens & _TRIGGER_TOKENS:
        info["risk"] = "medium"
        info["reasons"].append("node type suggests an unattended trigger")
    elif info["namespace"] in {"base", "core"}:
        info["risk"] = "low"
    else:
        info["reasons"].append("unrecognized package; semantics cannot be verified")

    return info


def _profile_parameters(item: dict) -> dict:
    """Collect parameter key names and risk flags without copying values."""
    keys: list[str] = []
    flags: set[str] = set()
    keys_truncated = False
    inspection_incomplete = False
    visits = 0

    def walk(value, prefix: str, depth: int) -> None:
        nonlocal keys_truncated, inspection_incomplete, visits
        if depth > MAX_DEPTH:
            inspection_incomplete = True
            return
        if isinstance(value, dict):
            for key, child in value.items():
                if visits >= MAX_PARAM_VISITS:
                    inspection_incomplete = True
                    return
                visits += 1
                if not isinstance(key, str):
                    continue
                if len(keys) < MAX_PARAM_KEYS:
                    keys.append(f"{prefix}{key}")
                else:
                    keys_truncated = True
                lowered = key.lower()
                if lowered in _CODE_KEYS:
                    flags.add("code_execution")
                if lowered in _NETWORK_KEYS:
                    flags.add("network_access")
                if lowered in _FILE_KEYS:
                    flags.add("filesystem_access")
                if lowered in _CREDENTIAL_KEYS:
                    flags.add("credential_reference")
                walk(child, f"{prefix}{key}.", depth + 1)
        elif isinstance(value, (list, tuple)):
            for child in value[:20]:
                if visits >= MAX_PARAM_VISITS:
                    inspection_incomplete = True
                    return
                visits += 1
                walk(child, prefix, depth + 1)
            if len(value) > 20:
                inspection_incomplete = True

    parameters = item.get("parameters")
    if isinstance(parameters, dict):
        walk(parameters, "", 0)
    if item.get("credentials"):
        flags.add("credential_reference")
    return {
        "keys": keys,
        "flags": sorted(flags),
        "keys_truncated": keys_truncated,
        "inspection_incomplete": inspection_incomplete,
    }


def _connection_targets(raw_outs, budget: int) -> tuple[list[str], int, bool]:
    """Read a bounded set of destinations and report inspected-item counts."""
    targets: list[str] = []
    inspected = 0
    truncated = False

    def target_from(item) -> bool:
        nonlocal inspected, truncated
        if inspected >= budget:
            truncated = True
            return False
        inspected += 1
        if isinstance(item, str) and item.strip():
            targets.append(item)
        elif isinstance(item, dict) and isinstance(item.get("node"), str):
            targets.append(item["node"])
        elif isinstance(item, dict) and isinstance(item.get("to"), str):
            targets.append(item["to"])
        return True

    if isinstance(raw_outs, list):
        for item in raw_outs:
            if not target_from(item):
                break
        return targets, inspected, truncated
    if isinstance(raw_outs, dict):
        main = raw_outs.get("main")
        if isinstance(main, list):
            for group in main:
                if inspected >= budget:
                    truncated = True
                    break
                inspected += 1
                items = group if isinstance(group, list) else [group]
                for item in items:
                    if not target_from(item):
                        break
                if truncated:
                    break
    return targets, inspected, truncated


def audit_n8n_workflow(
    document: object,
    *,
    custom_registry: dict | None = None,
    allowlist: set | None = None,
    strict_custom: bool = False,
) -> dict:
    """Return a non-executing import audit; never returns parameter or credential values.

    ``custom_registry`` maps an exact node type to a canonical type when a
    community package has been reviewed and deliberately mapped. ``allowlist``
    marks exact custom types as reviewed without mapping them. ``strict_custom``
    turns any unreviewed custom node into a validation error, which is useful as
    a CI gate.
    """
    errors: list[str] = []
    warnings: list[str] = []
    nodes: list[dict] = []

    if not isinstance(document, dict):
        return {
            "audit_version": AUDIT_VERSION,
            "valid": False,
            "errors": ["workflow must be a JSON object"],
            "nodes": [],
            "warnings": [],
            "packages": {},
            "summary": {},
        }

    raw_nodes = document.get("nodes")
    if not isinstance(raw_nodes, list):
        return {
            "audit_version": AUDIT_VERSION,
            "valid": False,
            "errors": ["nodes must be a list"],
            "nodes": [],
            "warnings": [],
            "packages": {},
            "summary": {},
        }

    if len(raw_nodes) > MAX_NODES:
        return {
            "audit_version": AUDIT_VERSION,
            "valid": False,
            "errors": [f"workflow has {len(raw_nodes)} nodes; the audit limit is {MAX_NODES}"],
            "nodes": [],
            "warnings": [],
            "packages": {},
            "summary": {},
        }

    if custom_registry is None:
        registry = {}
    elif isinstance(custom_registry, dict):
        registry = custom_registry
    else:
        registry = {}
        errors.append("custom_registry must be an object mapping node types to canonical types")

    if allowlist is None:
        reviewed = set()
    elif isinstance(allowlist, (set, frozenset)):
        reviewed = allowlist
    else:
        reviewed = set()
        errors.append("allowlist must be a set of exact custom node type strings")

    packages: dict[str, dict] = {}
    seen: set[str] = set()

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

        source_id = item.get("id") if isinstance(item.get("id"), str) else None
        credentials = item.get("credentials")
        classification = classify_node_type(kind)
        profile = _profile_parameters(item)

        risk = classification["risk"]
        reasons = list(classification["reasons"])
        flags = set(profile["flags"])
        if "code_execution" in flags:
            risk = "high"
            reasons.append("parameters declare code or command fields")
        elif risk == "low" and flags & {"network_access", "filesystem_access"}:
            risk = "medium"
            reasons.append("parameters declare network or filesystem fields")
        if profile["inspection_incomplete"]:
            risk = "high"
            reasons.append(
                "parameter inspection was incomplete; additional risk-bearing fields may be present"
            )

        mapped = None
        mapped_by = None
        if isinstance(kind, str) and kind in SUPPORTED:
            status = "supported_subset"
            mapped = SUPPORTED[kind]
        elif isinstance(kind, str) and kind in registry:
            target = registry[kind]
            if isinstance(target, str) and target in NODE_TYPES:
                status = "supported_subset"
                mapped = target
                mapped_by = "registry"
            else:
                status = "custom_unverified" if classification["is_custom"] else "unsupported"
                errors.append(
                    f"{name}: custom registry target for {kind!r} is not a supported canonical type"
                )
                warnings.append(f"{name}: invalid custom registry mapping; node remains unmapped")
        elif isinstance(kind, str) and kind in REVIEW_REQUIRED:
            status = "manual_review_required"
            warnings.append(f"{name}: {kind} may cause external effects or execute arbitrary code")
        elif classification["is_custom"]:
            if isinstance(kind, str) and kind in reviewed:
                status = "reviewed_custom"
            else:
                status = "custom_unverified"
                package = classification["package"] or "an unidentified package"
                warnings.append(
                    f"{name}: custom node type {kind!r} from {package} is unverified "
                    f"(risk: {risk})"
                )
                if strict_custom:
                    errors.append(f"{name}: unreviewed custom node type {kind!r}")
        else:
            status = "unsupported"
            warnings.append(f"{name}: unsupported node type {kind!r}")

        if credentials:
            warnings.append(f"{name}: credential references detected; values will not be imported")

        entry = {
            "name": name,
            "source_type": kind,
            "source_id": source_id,
            "mapped_type": mapped,
            "mapped_by": mapped_by,
            "status": status,
            "has_credentials": bool(credentials),
            "package": classification["package"],
            "namespace": classification["namespace"],
            "is_custom": classification["is_custom"],
            "risk": risk,
            "risk_reasons": reasons,
            "risk_flags": sorted(flags),
            "parameter_keys": profile["keys"],
        }
        if profile["keys_truncated"]:
            entry["parameter_keys_truncated"] = True
        if profile["inspection_incomplete"]:
            entry["parameter_inspection_incomplete"] = True
        nodes.append(entry)

        package_key = classification["package"] or "(unqualified)"
        package_entry = packages.setdefault(
            package_key,
            {"count": 0, "custom": classification["is_custom"], "risk": "low"},
        )
        package_entry["count"] += 1
        if _RISK_RANK[risk] > _RISK_RANK[package_entry["risk"]]:
            package_entry["risk"] = risk

    connections = document.get("connections", {})
    if connections is not None and not isinstance(connections, dict):
        warnings.append("connections must be an object; connection checks were skipped")
        connections = {}
    if isinstance(connections, dict):
        if len(connections) > MAX_CONNECTION_SOURCES:
            warnings.append(
                f"connection source limit of {MAX_CONNECTION_SOURCES} reached; "
                "additional sources were skipped"
            )
        inspected_connections = 0
        source_items = islice(connections.items(), MAX_CONNECTION_SOURCES)
        for source, raw_outs in source_items:
            if source not in seen:
                warnings.append(f"connection source not found: {source}")
            remaining = MAX_CONNECTION_ITEMS - inspected_connections
            targets, inspected, truncated = _connection_targets(raw_outs, remaining)
            inspected_connections += inspected
            for target in targets:
                if target not in seen:
                    warnings.append(f"connection destination not found: {target}")
            if truncated:
                warnings.append(
                    f"connection item limit of {MAX_CONNECTION_ITEMS} reached; "
                    "additional connection checks were skipped"
                )
                break

    def count(status: str) -> int:
        return sum(1 for node in nodes if node["status"] == status)

    summary = {
        "total": len(nodes),
        "supported": count("supported_subset"),
        "review_required": count("manual_review_required"),
        "custom_unverified": count("custom_unverified"),
        "reviewed_custom": count("reviewed_custom"),
        "unsupported": count("unsupported"),
        "high_risk": sum(1 for node in nodes if node["risk"] == "high"),
    }

    return {
        "audit_version": AUDIT_VERSION,
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "nodes": nodes,
        "packages": packages,
        "summary": summary,
    }
