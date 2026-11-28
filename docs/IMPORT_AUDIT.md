# n8n import audit

`engine.import_audit.audit_n8n_workflow()` performs a read-only inspection of n8n-style JSON. It maps a small known subset, flags risky built-in nodes for manual review, and classifies community/custom node packages instead of pretending they are supported. It is an inspection report, not an importer and not an execution engine.

The audit never copies parameter values or credential values. Only key names, package names and risk flags are returned.

## Statuses

| Status | Meaning |
|---|---|
| `supported_subset` | A known built-in type, or an exact custom type deliberately mapped through `custom_registry`. |
| `manual_review_required` | A known built-in type with external effects or code execution (HTTP, webhook, schedule, code). |
| `custom_unverified` | A community or third-party package node that has not been reviewed. |
| `reviewed_custom` | A custom type listed in `allowlist`: reviewed, but still not mapped to a canonical type. |
| `unsupported` | An unknown type with no identifiable package, or a malformed type. |

## Custom and community nodes

A node type is treated as custom when it comes from a third-party package, for example:

- `n8n-nodes-acme.crmContact` → package `n8n-nodes-acme`;
- `@acme/n8n-nodes-crm.contact` → package `@acme/n8n-nodes-crm`;
- `vendor.mystery` → package `vendor`, namespace `unknown`.

Built-in `n8n-nodes-base.*` and `@n8n/*` types are not custom. Every custom node gets a package name, a namespace, a risk level and the reasons behind it.

Because a community node's semantics cannot be verified from its name, the audit also inspects the *shape* of its parameters, without values:

| Flag | Triggered by parameter keys such as |
|---|---|
| `code_execution` | `code`, `jsCode`, `functionCode`, `pythonCode`, `command`, `script` |
| `network_access` | `url`, `endpoint`, `host`, `headers`, `authentication`, `queryParameters` |
| `filesystem_access` | `path`, `filePath`, `fileName`, `directory`, `destination` |
| `credential_reference` | a `credentials` block or auth-like keys |

Risk levels are `low`, `medium`, `high` and `unverified`. A type name suggesting code execution is `high`; a network or trigger type is `medium`; an unrecognized package with no recognizable tokens stays `unverified`. Declared code parameters escalate any node to `high`.

## Review controls

```python
from engine.import_audit import audit_n8n_workflow

report = audit_n8n_workflow(
    document,
    custom_registry={"n8n-nodes-acme.crmContact": "set"},  # reviewed and mapped
    allowlist={"n8n-nodes-acme.slackNotify"},               # reviewed, not mapped
    strict_custom=True,                                     # unreviewed custom nodes are errors
)
```

- `custom_registry` maps an exact node type to a canonical type from the simulator's `NODE_TYPES` set. The node becomes `supported_subset` with `mapped_by: "registry"`; unknown targets are rejected and leave the node unmapped.
- `allowlist` must be a set (or frozenset) of exact type strings. It marks an exact custom type as `reviewed_custom` without claiming it can run.
- Malformed registry or allowlist containers are reported as audit errors rather than being trusted or causing an exception.
- `strict_custom=True` turns any unreviewed custom node into an error, which makes the audit usable as a CI gate.

## Report shape

```json
{
  "audit_version": "3",
  "valid": true,
  "errors": [],
  "warnings": ["CRM: custom node type 'n8n-nodes-acme.crmContact' from n8n-nodes-acme is unverified (risk: high)"],
  "nodes": [
    {
      "name": "CRM",
      "source_type": "n8n-nodes-acme.crmContact",
      "mapped_type": null,
      "status": "custom_unverified",
      "package": "n8n-nodes-acme",
      "namespace": "community",
      "is_custom": true,
      "risk": "high",
      "risk_flags": ["code_execution", "network_access"],
      "parameter_keys": ["url", "apiKey", "jsCode"],
      "has_credentials": true
    }
  ],
  "packages": {"n8n-nodes-acme": {"count": 1, "custom": true, "risk": "high"}},
  "summary": {
    "total": 2,
    "supported": 1,
    "review_required": 0,
    "custom_unverified": 1,
    "reviewed_custom": 0,
    "unsupported": 0,
    "high_risk": 1
  }
}
```

`parameter_keys` contains names only. `has_credentials` is a boolean; credential ids, names and values are never read into the report.
When a parameter scan hits a depth, list, or total-visit limit, the node reports `parameter_inspection_incomplete: true` and its risk is escalated to `high`; omitted fields are not assumed safe. `parameter_keys_truncated` only indicates that the displayed key-name list was capped.
Audit report version 3 adds the incomplete-inspection marker and conservative risk escalation.

## Connections

Both the simulator's string lists and n8n's nested `{main: [[{node: ...}]]}` form are understood. Unknown sources and destinations produce warnings rather than silent acceptance. Source and connection-item budgets stop oversized connection maps from producing unbounded traversal or report output; a warning records when checks were skipped.

## Limits

- 2,000 nodes per document; larger documents are rejected.
- 40 parameter key names per node.
- 2,000 parameter keys/list entries visited per node.
- 5 levels of parameter nesting.
- 20 list items inspected per parameter.
- 4,000 connection sources and 10,000 connection items per workflow.

## Legacy importer warning

The recovered v0.6 `engine/n8n_import.py` maps every unrecognized n8n node to an identity `transform` node with an import note. That behavior is convenient for a demo and unsafe as an integration boundary: an unsupported node silently changes meaning instead of stopping the import. This audit deliberately does the opposite and reports `unsupported` or `custom_unverified` with no mapping.

Run: `python -m unittest discover -s tests -v`.
