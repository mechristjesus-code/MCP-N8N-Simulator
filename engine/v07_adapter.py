"""Provisional adapter between the v0.6/v0.7 editor document and canonical v1.

The shape below is calibrated against the recovered v0.6 editor source, which is
the closest available ancestor of v0.7:

* a node is ``{"id": ..., "type": ..., "params": {...}, "x": 30, "y": 40}``;
* ``connections`` maps a source id to a list of destination ids;
* ``branch_labels`` maps a source id to ``{destination_id: "true" | "false"}``;
* the editor node vocabulary is ``manual_trigger``, ``transform``, ``condition``,
  ``mock_http``, ``merge``, ``timestamp`` and ``mcp_tool``.

The v0.7 archive itself is not committed yet, so the adapter also tolerates
``position``/``ui.nodes`` layout, ``parameters`` instead of ``params``, n8n-style
nested ``main`` connections, and canonical node names. Every deviation is reported
as a diagnostic instead of being silently accepted. See ``docs/ADAPTER_V07.md``.

This module is a pure conversion layer: no I/O, no network, no execution, and no
credential values are ever copied into its output.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

from .canonical import (
    MAX_ATTEMPTS,
    MAX_DELAY_SECONDS,
    MIN_ATTEMPTS,
    NODE_TYPES,
    SCHEMA_VERSION,
    validate_canonical,
)

ADAPTER_VERSION = "1.0"
DIALECT = "v0.6/v0.7 editor (provisional)"

ERROR = "error"
WARNING = "warning"
INFO = "info"

IF_OPERATORS = frozenset({"equals", "not_equals", "truthy", "exists", "greater_than"})

_EXTERNAL_TRIGGERS = frozenset(
    {"webhook", "scheduletrigger", "schedule", "cron", "interval", "poll"}
)
_CODE_NODES = frozenset(
    {"code", "function", "functionitem", "executecommand", "ssh", "shell", "script", "eval"}
)

_ALIASES = {
    "trigger": "trigger",
    "manualtrigger": "trigger",
    "manual": "trigger",
    "start": "trigger",
    "set": "set",
    "transform": "set",
    "editfields": "set",
    "setfields": "set",
    "if": "if",
    "condition": "if",
    "switch": "switch",
    "router": "switch",
    "merge": "merge",
    "join": "merge",
    "collect": "collect",
    "aggregate": "collect",
    "filter": "filter",
    "split": "split",
    "itemlists": "split",
    "splitinbatches": "split",
    "httpmock": "http_mock",
    "mockhttp": "http_mock",
    "http": "http_mock",
    "httprequest": "http_mock",
    "request": "http_mock",
    "mcptool": "mcp_tool",
    "mcp": "mcp_tool",
    "tool": "mcp_tool",
    "fail": "fail",
    "stopanderror": "fail",
    "noop": "noop",
    "none": "noop",
}

_SENSITIVE = re.compile(
    r"(pass(?:word|wd)?|secret|token|api[-_]?key|authorization|auth(?!or)|bearer|"
    r"cookie|credential|private[-_]?key|session|signature|headers)",
    re.IGNORECASE,
)
_URL_KEY = re.compile(r"(url|uri|endpoint|webhook)", re.IGNORECASE)

_DROP = object()


@dataclass(frozen=True)
class Diagnostic:
    """A single conversion finding."""

    code: str
    severity: str
    message: str
    node_id: str | None = None
    path: str | None = None

    def as_dict(self) -> dict:
        item = {"code": self.code, "severity": self.severity, "message": self.message}
        if self.node_id is not None:
            item["node_id"] = self.node_id
        if self.path is not None:
            item["path"] = self.path
        return item


@dataclass
class AdapterResult:
    """Result of adapting one editor document."""

    workflow: dict | None
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return self.workflow is not None and not any(
            item.severity == ERROR for item in self.diagnostics
        )

    @property
    def errors(self) -> list[Diagnostic]:
        return [item for item in self.diagnostics if item.severity == ERROR]

    @property
    def warnings(self) -> list[Diagnostic]:
        return [item for item in self.diagnostics if item.severity == WARNING]

    def codes(self) -> list[str]:
        return sorted({item.code for item in self.diagnostics})

    def report(self) -> dict:
        counts = {ERROR: 0, WARNING: 0, INFO: 0}
        for item in self.diagnostics:
            counts[item.severity] = counts.get(item.severity, 0) + 1
        return {
            "valid": self.valid,
            "workflow": self.workflow,
            "counts": counts,
            "diagnostics": [item.as_dict() for item in self.diagnostics],
        }


def _text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:64] or "workflow"


def _normalise_kind(value: str) -> str:
    text = value.strip().lower()
    if "." in text:
        text = text.rsplit(".", 1)[-1]
    return re.sub(r"[^a-z0-9]+", "", text)


def _resolve_type(
    raw_kind: str, extra_aliases: dict | None
) -> tuple[str | None, list[tuple[str, str, str]]]:
    """Map a source node type to a canonical type plus diagnostic tuples."""
    normalised = _normalise_kind(raw_kind)

    # Never let a user alias turn a code-capable node into a permitted node.
    if normalised in _CODE_NODES:
        return None, [
            (
                "CODE_NODE_UNSUPPORTED",
                ERROR,
                f"{raw_kind!r} can execute arbitrary code or commands and is not supported "
                "by the canonical runtime",
            )
        ]

    if normalised == "timestamp":
        return "set", [
            (
                "NODE_SEMANTICS_REDUCED",
                WARNING,
                "timestamp node is imported as a set node; the canonical runtime does not "
                "generate timestamps",
            )
        ]
    if normalised in _EXTERNAL_TRIGGERS:
        return "trigger", [
            (
                "EXTERNAL_TRIGGER_SIMULATED",
                WARNING,
                f"{raw_kind!r} is an external trigger; it is imported as a manual trigger "
                "and never listens on a port or schedule",
            )
        ]
    if normalised in _ALIASES:
        return _ALIASES[normalised], []

    if extra_aliases is not None:
        if not isinstance(extra_aliases, dict):
            return None, [
                (
                    "CUSTOM_ALIAS_INVALID",
                    ERROR,
                    "custom aliases must be a mapping from source node types to canonical types",
                )
            ]
        matches = [
            value
            for key, value in extra_aliases.items()
            if isinstance(key, str) and _normalise_kind(key) == normalised
        ]
        if len(matches) > 1:
            return None, [
                (
                    "CUSTOM_ALIAS_INVALID",
                    ERROR,
                    f"multiple custom aliases normalize to source node type {raw_kind!r}",
                )
            ]
        if matches:
            value = matches[0]
            if isinstance(value, str) and value in NODE_TYPES:
                return value, []
            return None, [
                (
                    "CUSTOM_ALIAS_INVALID",
                    ERROR,
                    f"custom alias for {raw_kind!r} must map to a supported canonical type",
                )
            ]

    return None, [
        (
            "UNSUPPORTED_NODE_TYPE",
            ERROR,
            f"unsupported node type {raw_kind!r}; it is not mapped to noop",
        )
    ]


def _scrub_url(value: str, node_id: str, path: str, add) -> str:
    """Remove embedded credentials and query strings from an imported URL."""
    text = value.strip()
    if not text:
        return value
    try:
        parts = urlsplit(text)
    except ValueError:
        return value
    if not parts.scheme or not parts.netloc:
        return value

    netloc = parts.netloc
    if "@" in netloc:
        netloc = "***@" + netloc.rsplit("@", 1)[1]
        add(
            "URL_CREDENTIALS_SCRUBBED",
            WARNING,
            f"{node_id}: removed embedded credentials from {path}",
            node_id,
            path,
        )
    if parts.query:
        add(
            "URL_QUERY_STRIPPED",
            INFO,
            f"{node_id}: removed the query string from {path}",
            node_id,
            path,
        )
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def _sanitize_params(raw: dict, node_id: str, add) -> dict:
    """Deep-copy parameters while removing secret-bearing keys and values."""
    budget = [2000]
    secret_hits = [0]

    def walk(value, path: str, depth: int):
        if budget[0] <= 0:
            add(
                "PARAMS_TRUNCATED",
                WARNING,
                f"{node_id}: parameter budget exhausted; remaining values were dropped",
                node_id,
                path or None,
            )
            return _DROP
        budget[0] -= 1
        if depth > 8:
            add(
                "PARAMS_TRUNCATED",
                WARNING,
                f"{node_id}: parameter nesting deeper than 8 levels was dropped",
                node_id,
                path or None,
            )
            return _DROP

        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    continue
                if _SENSITIVE.search(key):
                    secret_hits[0] += 1
                    if secret_hits[0] <= 10:
                        add(
                            "SECRET_PARAM_DROPPED",
                            WARNING,
                            f"{node_id}: dropped sensitive parameter {path + '.' if path else ''}{key}",
                            node_id,
                            path or None,
                        )
                    elif secret_hits[0] == 11:
                        add(
                            "SECRET_PARAMS_TRUNCATED",
                            WARNING,
                            f"{node_id}: additional sensitive parameters were dropped",
                            node_id,
                            path or None,
                        )
                    continue
                child = f"{path}.{key}" if path else key
                walked = walk(item, child, depth + 1)
                if walked is not _DROP:
                    out[key] = walked
            return out

        if isinstance(value, (list, tuple)):
            out = []
            items = list(value)
            for index, item in enumerate(items[:200]):
                walked = walk(item, f"{path}[{index}]", depth + 1)
                if walked is not _DROP:
                    out.append(walked)
            if len(items) > 200:
                add(
                    "PARAMS_TRUNCATED",
                    WARNING,
                    f"{node_id}: list parameter {path} was truncated to 200 items",
                    node_id,
                    path or None,
                )
            return out

        if isinstance(value, str):
            if _URL_KEY.search(path.rsplit(".", 1)[-1]):
                return _scrub_url(value, node_id, path, add)
            return value
        if value is None or isinstance(value, (bool, int, float)):
            return value
        return str(value)

    return walk(raw, "", 0)


def _shape_params(
    params: dict, canonical_type: str, source_kind: str, node_id: str, add
) -> dict:
    """Apply the per-type parameter mapping for the canonical runtime."""
    if canonical_type == "set" and source_kind == "transform":
        values = params.pop("values", None)
        setting = params.pop("set", None)
        merged = {}
        if isinstance(values, dict):
            merged.update(values)
        if isinstance(setting, dict):
            merged.update(setting)
        elif setting is not None:
            add(
                "PARAMS_INVALID",
                WARNING,
                f"{node_id}: transform 'set' value must be an object; it was ignored",
                node_id,
                "params.set",
            )
        if "append" in params:
            params.pop("append", None)
            add(
                "PARAM_DROPPED_UNSUPPORTED",
                WARNING,
                f"{node_id}: 'append' is not supported by the canonical set node and was dropped",
                node_id,
                "params.append",
            )
        params["values"] = merged

    if canonical_type == "if":
        operator = params.get("operator")
        if operator is not None and operator not in IF_OPERATORS:
            add(
                "IF_OPERATOR_UNSUPPORTED",
                WARNING,
                f"{node_id}: operator {operator!r} is not supported by the canonical if node; "
                "execution will fail until it is rewritten",
                node_id,
                "params.operator",
            )

    if canonical_type == "merge" and "extra" in params:
        params.pop("extra", None)
        add(
            "PARAM_DROPPED_UNSUPPORTED",
            WARNING,
            f"{node_id}: 'extra' is not supported by the canonical merge node and was dropped",
            node_id,
            "params.extra",
        )

    if canonical_type == "http_mock":
        add(
            "HTTP_SIMULATION_ONLY",
            INFO,
            f"{node_id}: canonical http_mock never performs network I/O",
            node_id,
        )
    if canonical_type == "mcp_tool":
        add(
            "MCP_SIMULATION_ONLY",
            INFO,
            f"{node_id}: canonical mcp_tool is simulated; live MCP requires separate approval",
            node_id,
        )
    return params


def _normalise_retry(raw: dict, node_id: str, add) -> dict | None:
    source = raw.get("retry")
    if not isinstance(source, dict):
        source = None
    if source is None and raw.get("retryOnFail") is True:
        wait = raw.get("waitBetweenTries")
        source = {
            "max_attempts": raw.get("maxTries", 3),
            "delay_seconds": (wait / 1000.0) if _number(wait) else 0,
        }
    if not source:
        return None

    result: dict = {}
    attempts = source.get("max_attempts")
    if attempts is not None:
        if not _integer(attempts):
            add(
                "RETRY_INVALID",
                WARNING,
                f"{node_id}: retry.max_attempts must be an integer; it was ignored",
                node_id,
                "retry.max_attempts",
            )
        else:
            clamped = max(MIN_ATTEMPTS, min(MAX_ATTEMPTS, attempts))
            if clamped != attempts:
                add(
                    "RETRY_CLAMPED",
                    WARNING,
                    f"{node_id}: retry.max_attempts {attempts} was clamped to {clamped}",
                    node_id,
                    "retry.max_attempts",
                )
            result["max_attempts"] = clamped

    delay = source.get("delay_seconds")
    if delay is not None:
        if not _number(delay):
            add(
                "RETRY_INVALID",
                WARNING,
                f"{node_id}: retry.delay_seconds must be a number; it was ignored",
                node_id,
                "retry.delay_seconds",
            )
        else:
            clamped = max(0.0, min(MAX_DELAY_SECONDS, float(delay)))
            if clamped != float(delay):
                add(
                    "RETRY_CLAMPED",
                    WARNING,
                    f"{node_id}: retry.delay_seconds {delay} was clamped to {clamped:g}",
                    node_id,
                    "retry.delay_seconds",
                )
            result["delay_seconds"] = clamped

    return result or None


def _node_position(raw: dict, node_id: str, layout: dict, add) -> dict | None:
    """Read layout from top-level x/y, position/pos, or a document ui block."""
    x, y = raw.get("x"), raw.get("y")
    if _number(x) and _number(y):
        return {"x": x, "y": y}
    if ("x" in raw or "y" in raw) and not (_number(x) and _number(y)):
        add(
            "POSITION_INVALID",
            WARNING,
            f"{node_id}: x and y must both be numbers; the position was ignored",
            node_id,
        )

    for key in ("position", "pos"):
        if key not in raw:
            continue
        value = raw.get(key)
        if (
            isinstance(value, (list, tuple))
            and len(value) >= 2
            and _number(value[0])
            and _number(value[1])
        ):
            return {"x": value[0], "y": value[1]}
        if (
            isinstance(value, dict)
            and _number(value.get("x"))
            and _number(value.get("y"))
        ):
            return {"x": value["x"], "y": value["y"]}
        add(
            "POSITION_INVALID",
            WARNING,
            f"{node_id}: {key} must be [x, y] or an object with numeric x and y; it was ignored",
            node_id,
        )

    if node_id in layout:
        return dict(layout[node_id])
    return None


def _infer_branch(
    source_type: str, source_params: dict, output_index: int
) -> str | None:
    """Infer a branch label for n8n-style numbered outputs."""
    if source_type == "if":
        if output_index == 0:
            return "true"
        if output_index == 1:
            return "false"
        return f"output_{output_index}"
    if source_type == "switch":
        cases = source_params.get("cases")
        if isinstance(cases, list) and output_index < len(cases):
            case = cases[output_index]
            if isinstance(case, dict):
                label = case.get("branch") or case.get("value")
                if isinstance(label, str) and label:
                    return label
        return f"case_{output_index}"
    return None if output_index == 0 else f"output_{output_index}"


def _iter_raw_edges(
    raw_outs,
    source_id: str,
    source_type: str,
    source_params: dict,
    add,
):
    """Yield ``(destination_key, branch, path)`` from several connection shapes."""
    if raw_outs is None:
        return
    if isinstance(raw_outs, list):
        for index, item in enumerate(raw_outs):
            path = f"connections[{source_id}][{index}]"
            if isinstance(item, str) and item.strip():
                yield item, None, path
            elif isinstance(item, dict):
                target = item.get("to") or item.get("node")
                branch = item.get("branch")
                if isinstance(target, str) and target.strip():
                    yield target, branch if isinstance(branch, str) and branch else None, path
                else:
                    add(
                        "CONNECTION_SHAPE_INVALID",
                        WARNING,
                        f"connection entry without a destination at {path}",
                        source_id,
                        path,
                    )
            else:
                add(
                    "CONNECTION_SHAPE_INVALID",
                    WARNING,
                    f"connection entry is not a string or object at {path}",
                    source_id,
                    path,
                )
        return

    if isinstance(raw_outs, dict):
        main = raw_outs.get("main")
        if isinstance(main, list):
            for output_index, group in enumerate(main):
                items = group if isinstance(group, list) else [group]
                branch = _infer_branch(source_type, source_params, output_index)
                path = f"connections[{source_id}].main[{output_index}]"
                if branch is not None:
                    add(
                        "BRANCH_INFERRED",
                        INFO,
                        f"{source_id}: output {output_index} mapped to branch {branch!r}",
                        source_id,
                        path,
                    )
                for item in items:
                    if isinstance(item, dict) and isinstance(item.get("node"), str):
                        yield item["node"], branch, path
                    elif isinstance(item, str) and item.strip():
                        yield item, branch, path
                    else:
                        add(
                            "CONNECTION_SHAPE_INVALID",
                            WARNING,
                            f"connection entry without a node name at {path}",
                            source_id,
                            path,
                        )
            return
        add(
            "CONNECTION_SHAPE_INVALID",
            WARNING,
            f"connection entry for {source_id!r} has no 'main' outputs",
            source_id,
            f"connections[{source_id}]",
        )
        return

    add(
        "CONNECTION_SHAPE_INVALID",
        WARNING,
        f"connection entry for {source_id!r} must be an array or an n8n 'main' object",
        source_id,
        f"connections[{source_id}]",
    )


def adapt_v07_workflow(
    document: object,
    *,
    workflow_id: str | None = None,
    name: str | None = None,
    extra_aliases: dict | None = None,
) -> AdapterResult:
    """Convert a v0.6/v0.7 editor document into a canonical v1 workflow."""
    diagnostics: list[Diagnostic] = []

    def add(code: str, severity: str, message: str, node_id=None, path=None) -> None:
        diagnostics.append(Diagnostic(code, severity, message, node_id, path))

    if not isinstance(document, dict):
        add("DOCUMENT_NOT_OBJECT", ERROR, "workflow document must be a JSON object")
        return AdapterResult(None, diagnostics)

    raw_nodes = document.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        add("NODES_INVALID", ERROR, "nodes must be a non-empty list")
        return AdapterResult(None, diagnostics)

    layout: dict = {}
    raw_ui = document.get("ui")
    if isinstance(raw_ui, dict) and isinstance(raw_ui.get("nodes"), dict):
        for key, position in raw_ui["nodes"].items():
            if (
                isinstance(position, dict)
                and _number(position.get("x"))
                and _number(position.get("y"))
            ):
                layout[str(key)] = {"x": position["x"], "y": position["y"]}

    nodes: list[dict] = []
    positions: dict = {}
    lookup: dict[str, str] = {}
    source_ids: dict[str, str] = {}
    nodes_by_id: dict[str, dict] = {}
    used_ids: set[str] = set()

    for index, raw in enumerate(raw_nodes):
        path = f"nodes[{index}]"
        if not isinstance(raw, dict):
            add("NODE_NOT_OBJECT", ERROR, f"{path} must be an object", None, path)
            continue

        raw_id = raw.get("id")
        raw_name = raw.get("name")
        label = raw_id if _text(raw_id) else raw_name if _text(raw_name) else f"node-{index + 1}"

        raw_kind = raw.get("type")
        if not _text(raw_kind):
            add("NODE_TYPE_MISSING", ERROR, f"{label}: node type is missing", label, path)
            continue

        canonical_type, notes = _resolve_type(raw_kind, extra_aliases)
        for code, severity, message in notes:
            add(code, severity, f"{label}: {message}", label, path)
        if canonical_type is None:
            continue

        if _text(raw_id):
            candidate = raw_id.strip()
        elif _text(raw_name):
            candidate = _slug(raw_name)
        else:
            candidate = f"node-{index + 1}"

        if candidate in used_ids:
            add(
                "DUPLICATE_NODE_ID",
                ERROR,
                f"{label}: duplicate node id {candidate!r}; the later node was dropped",
                candidate,
                path,
            )
            continue
        used_ids.add(candidate)
        node_id = candidate

        if raw.get("credentials"):
            add(
                "CREDENTIAL_REFERENCE_DROPPED",
                WARNING,
                f"{node_id}: credential references were not imported",
                node_id,
                path,
            )
        if raw.get("disabled") is True:
            add(
                "NODE_DISABLED_IGNORED",
                WARNING,
                f"{node_id}: the source node is disabled but the canonical document has no "
                "disabled state; it will be treated as active",
                node_id,
                path,
            )

        raw_params = raw.get("params") if "params" in raw else raw.get("parameters")
        if raw_params is None:
            params: dict = {}
        elif isinstance(raw_params, dict):
            params = _sanitize_params(raw_params, node_id, add)
        else:
            add(
                "PARAMS_INVALID",
                WARNING,
                f"{node_id}: params must be an object; an empty object was used",
                node_id,
                path,
            )
            params = {}

        source_kind = _normalise_kind(raw_kind)
        params = _shape_params(params, canonical_type, source_kind, node_id, add)

        node = {"id": node_id, "type": canonical_type, "params": params}
        if _text(raw_name):
            node["name"] = raw_name

        retry = _normalise_retry(raw, node_id, add)
        if retry:
            node["retry"] = retry

        nodes.append(node)
        nodes_by_id[node_id] = node

        position = _node_position(raw, node_id, layout, add)
        if position is not None:
            positions[node_id] = position

        for key in (raw_id, raw_name):
            if _text(key):
                lookup.setdefault(key.strip(), node_id)
        lookup.setdefault(node_id, node_id)

        if _text(raw_id) and raw_id.strip() != node_id:
            source_ids[node_id] = raw_id.strip()

    if not nodes:
        add("NO_SUPPORTED_NODES", ERROR, "no node in the document could be represented")
        return AdapterResult(None, diagnostics)

    raw_labels = document.get("branch_labels")
    branch_labels: dict = {}
    if raw_labels is not None:
        if not isinstance(raw_labels, dict):
            add("BRANCH_LABELS_INVALID", WARNING, "branch_labels must be an object; it was ignored")
        else:
            branch_labels = raw_labels

    raw_connections = document.get("connections", {})
    connections: dict[str, list[dict]] = {}
    seen_edges: set[tuple] = set()

    if not isinstance(raw_connections, dict):
        add("CONNECTIONS_INVALID", ERROR, "connections must be an object")
        raw_connections = {}

    for source_key, raw_outs in raw_connections.items():
        source_id = lookup.get(source_key)
        if source_id is None:
            add(
                "EDGE_SOURCE_UNKNOWN",
                WARNING,
                f"connection source {source_key!r} is not a node in this workflow",
                None,
                f"connections[{source_key}]",
            )
            continue

        source_node = nodes_by_id[source_id]
        source_params = source_node.get("params") or {}

        labels = branch_labels.get(source_key)
        if labels is None:
            labels = branch_labels.get(source_id)
        if labels is not None and not isinstance(labels, dict):
            add(
                "BRANCH_LABELS_INVALID",
                WARNING,
                f"{source_id}: branch_labels entry must be an object; it was ignored",
                source_id,
                f"branch_labels[{source_key}]",
            )
            labels = {}

        bucket = connections.setdefault(source_id, [])
        for destination_key, inferred, path in _iter_raw_edges(
            raw_outs, source_id, source_node["type"], source_params, add
        ):
            destination_id = lookup.get(destination_key)
            if destination_id is None:
                add(
                    "EDGE_DESTINATION_UNKNOWN",
                    ERROR,
                    f"{source_id}: connection target {destination_key!r} is not a node",
                    source_id,
                    path,
                )
                continue
            if destination_id == source_id:
                add(
                    "EDGE_SELF_LOOP",
                    WARNING,
                    f"{source_id}: the node connects to itself",
                    source_id,
                    path,
                )

            branch = None
            if isinstance(labels, dict):
                explicit = labels.get(destination_key)
                if isinstance(explicit, str) and explicit:
                    branch = explicit
            if branch is None:
                branch = inferred

            key = (source_id, destination_id, branch)
            if key in seen_edges:
                add(
                    "DUPLICATE_EDGE",
                    WARNING,
                    f"{source_id} -> {destination_id}: duplicate edge was dropped",
                    source_id,
                    path,
                )
                continue
            seen_edges.add(key)

            edge = {"to": destination_id}
            if branch is not None:
                edge["branch"] = branch
            bucket.append(edge)

        if not bucket:
            connections.pop(source_id, None)

    for label_source in branch_labels:
        if label_source not in lookup:
            add(
                "BRANCH_LABEL_UNKNOWN_NODE",
                WARNING,
                f"branch_labels references unknown node {label_source!r}",
                None,
                f"branch_labels[{label_source}]",
            )

    start = None
    raw_start = document.get("start")
    if _text(raw_start):
        start = lookup.get(raw_start.strip())
        if start is None:
            add(
                "START_UNKNOWN",
                WARNING,
                f"start references unknown node {raw_start!r}; a trigger was used instead",
                None,
                "start",
            )
    if start is None:
        triggers = [node["id"] for node in nodes if node["type"] == "trigger"]
        if triggers:
            start = triggers[0]
        else:
            start = nodes[0]["id"]
        add(
            "START_INFERRED",
            WARNING,
            f"start was inferred as {start!r}",
            start,
            "start",
        )

    workflow_name = name if _text(name) else document.get("name")
    if not _text(workflow_name):
        workflow_name = "Imported workflow"
    workflow_identifier = workflow_id if _text(workflow_id) else document.get("id")
    if not _text(workflow_identifier):
        workflow_identifier = _slug(workflow_name)

    metadata: dict = {
        "source": "v0.7",
        "dialect": DIALECT,
        "adapter_version": ADAPTER_VERSION,
    }
    if _text(document.get("name")) and document["name"] != workflow_name:
        metadata["source_workflow_name"] = document["name"]
    if source_ids:
        metadata["source_node_ids"] = source_ids

    reserved = {"name", "start", "nodes", "connections", "branch_labels", "ui", "id", "schema_version"}
    source_fields = {}
    for key, value in document.items():
        if key in reserved:
            continue
        sanitized = _sanitize_params({key: value}, "workflow", add)
        if sanitized:
            source_fields.update(sanitized)
    if source_fields:
        metadata["source_fields"] = source_fields

    workflow: dict = {
        "schema_version": SCHEMA_VERSION,
        "id": workflow_identifier.strip(),
        "name": workflow_name.strip(),
        "start": start,
        "nodes": nodes,
        "connections": connections,
    }
    if positions:
        workflow["ui"] = {"nodes": positions}
    workflow["metadata"] = metadata

    check = validate_canonical(workflow)
    if not check["valid"]:
        add(
            "ADAPTER_OUTPUT_INVALID",
            ERROR,
            "adapter produced an invalid canonical document: " + "; ".join(check["errors"]),
        )

    return AdapterResult(workflow, diagnostics)


def export_v07(workflow: dict, *, include_positions: bool = True) -> dict:
    """Export a canonical workflow back into the v0.6/v0.7 editor dialect.

    Raises ``ValueError`` when the document is not valid canonical v1 or when it
    uses a structure the editor dialect cannot represent (one destination reached
    twice from the same source with different branch labels).
    """
    check = validate_canonical(workflow)
    if not check["valid"]:
        raise ValueError("canonical workflow is invalid: " + "; ".join(check["errors"]))

    document: dict = {
        "name": workflow["name"],
        "start": workflow["start"],
        "nodes": [],
        "connections": {},
    }
    if _text(workflow.get("id")):
        document["id"] = workflow["id"]

    positions = ((workflow.get("ui") or {}).get("nodes") or {})

    for node in workflow["nodes"]:
        item = {
            "id": node["id"],
            "type": node["type"],
            "params": copy.deepcopy(node.get("params") or {}),
        }
        if _text(node.get("name")):
            item["name"] = node["name"]
        if include_positions and node["id"] in positions:
            position = positions[node["id"]]
            item["x"] = position["x"]
            item["y"] = position["y"]
        if node.get("retry"):
            item["retry"] = copy.deepcopy(node["retry"])
        document["nodes"].append(item)

    branch_labels: dict = {}
    for source, edges in workflow["connections"].items():
        destinations: list[str] = []
        labels: dict = {}
        for edge in edges:
            destination = edge["to"]
            branch = edge.get("branch")
            if destination in labels and branch is not None and labels[destination] != branch:
                raise ValueError(
                    f"cannot export {source!r}: destination {destination!r} appears with "
                    "multiple branch labels"
                )
            destinations.append(destination)
            if branch is not None:
                labels[destination] = branch
        document["connections"][source] = destinations
        if labels:
            branch_labels[source] = labels

    if branch_labels:
        document["branch_labels"] = branch_labels
    return document
