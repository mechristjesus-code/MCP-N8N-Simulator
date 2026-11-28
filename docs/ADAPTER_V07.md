# v0.7 editor adapter (provisional)

Status: **provisional, synthetic-fixture tested, not yet verified against the recovered v0.7 archive.** The adapter is calibrated against the recovered v0.6 editor source, which is the closest available ancestor of v0.7. It does not claim that v0.7 integration is complete.

`engine.v07_adapter` converts an editor document into [canonical workflow v1](WORKFLOW_CONTRACT.md) and exports it back. It is a pure conversion layer: no I/O, no network access, no execution, and no credential values.

## Why "provisional"

The v0.7 source archive is still not committed. Its inventory records a browser editor, a Python web server, a sequential engine and an n8n importer, but not the exact JSON the editor saves. The recovered v0.6 editor does define that shape, and v0.7 is described as an extension of the same editor. Until the v0.7 archive lands, every shape assumption below is explicit and testable rather than hidden.

## Input shape (calibrated on v0.6)

```json
{
  "name": "Branch demonstration",
  "start": "start",
  "branch_labels": {"gate": {"yes": "true", "no": "false"}},
  "nodes": [
    {"id": "start", "type": "manual_trigger", "params": {"payload": {"score": 8}}, "x": 30, "y": 40},
    {"id": "gate", "type": "condition", "params": {"key": "score", "operator": "equals", "value": 8}, "x": 250, "y": 40}
  ],
  "connections": {"start": ["gate"], "gate": ["yes", "no"]}
}
```

The adapter also tolerates these variations, reporting each one:

- `parameters` instead of `params`;
- `position: [x, y]`, `position: {x, y}`, `pos`, or a document-level `ui.nodes` map;
- canonical node names (`trigger`, `set`, `if`, …) as well as editor names;
- n8n-style nested `connections: {source: {main: [[{node: "..."}]]}}`;
- n8n retry fields (`retryOnFail`, `maxTries`, `waitBetweenTries`).

Anything else is a diagnostic, not a silent guess.

## Node mapping

| v0.6 / v0.7 type | Canonical type | Notes |
|---|---|---|
| `manual_trigger` | `trigger` | Payload is preserved. |
| `transform` | `set` | `params.set` becomes `params.values`. `append` is dropped with a warning. |
| `condition` | `if` | `equals`, `not_equals`, `truthy`, `exists`, `greater_than` are supported by the runtime; `contains` raises a warning. |
| `mock_http` | `http_mock` | Simulation only. URL credentials and query strings are removed; header and auth objects are dropped. |
| `merge` | `merge` | `params.extra` is dropped with a warning. |
| `timestamp` | `set` | Semantic reduction: the canonical runtime does not generate timestamps. |
| `mcp_tool` | `mcp_tool` | Simulation only; live MCP requires the separate approval flow. |
| `switch`, `filter`, `split`, `collect`, `fail`, `noop` | same name | Accepted for forward compatibility. |
| `webhook`, `scheduleTrigger`, `schedule`, `cron` | `trigger` | External triggers become manual triggers; a warning records the reduction. |
| `code`, `function`, `executeCommand`, `ssh`, `shell` | none | Rejected with `CODE_NODE_UNSUPPORTED`; never mapped to `noop`. |
| anything else | none | Rejected with `UNSUPPORTED_NODE_TYPE`; never mapped to `noop`. |

`adapt_v07_workflow(..., extra_aliases={"vendor.node": "set"})` maps an otherwise-unsupported vendor type explicitly. Custom aliases do not override built-in mappings, and code-capable source types remain blocked even when an alias is supplied for them. Alias values must be supported canonical types; malformed or ambiguous matches produce `CUSTOM_ALIAS_INVALID` instead of raising an exception.

## Branch routing

v0.6 routes condition output with `branch_labels`: a map from source node id to `{destination id: "true" | "false"}`. The adapter converts that map into canonical edge `branch` values, preserving connection order. Explicit labels win over inferred ones.

For n8n-style nested connections there are no labels, so the adapter infers them from the output index: `if` output 0 is `true` and output 1 is `false`; `switch` outputs use the case `branch`/`value` where available; later outputs become `output_<n>` or `case_<n>`. Each inference emits `BRANCH_INFERRED`.

## Layout

Editor coordinates are moved into `ui.nodes` and never reach the runtime. Accepted sources, in order: top-level `x`/`y`, `position`/`pos`, then `ui.nodes`. Invalid coordinates produce `POSITION_INVALID` and are omitted rather than clamped.

## Safety rules

- Credential blocks are never read into the output; their presence produces `CREDENTIAL_REFERENCE_DROPPED`.
- Parameter keys matching password, secret, token, API key, authorization, cookie, session, signature or header patterns are removed with `SECRET_PARAM_DROPPED`. Values are never echoed in diagnostics.
- URLs in URL-like parameters lose embedded userinfo and query strings (`URL_CREDENTIALS_SCRUBBED`, `URL_QUERY_STRIPPED`).
- `http_mock` and `mcp_tool` remain simulation-only and say so in their diagnostics.
- Unknown or code-capable node types are errors. They are not converted to `noop` or to an identity transform.

## Diagnostics

Every finding carries `code`, `severity` (`error`, `warning`, `info`), `message` and, where relevant, `node_id` and `path`. Errors make `result.valid` false. Warnings preserve the document but mark a semantic reduction.

| Code | Severity | Meaning |
|---|---|---|
| `DOCUMENT_NOT_OBJECT` | error | The input is not a JSON object. |
| `NODES_INVALID` | error | `nodes` is missing, empty or not a list. |
| `NODE_NOT_OBJECT` | error | A node entry is not an object. |
| `NODE_TYPE_MISSING` | error | A node has no usable type. |
| `DUPLICATE_NODE_ID` | error | A later node repeats an id and was dropped. |
| `UNSUPPORTED_NODE_TYPE` | error | No mapping exists; never mapped to `noop`. |
| `CODE_NODE_UNSUPPORTED` | error | Code/command node rejected. |
| `CUSTOM_ALIAS_INVALID` | error | A custom alias mapping is malformed, ambiguous, or targets an unsupported canonical type. |
| `NO_SUPPORTED_NODES` | error | Nothing in the document could be represented. |
| `ADAPTER_OUTPUT_INVALID` | error | Internal self-check failed; the output violates canonical v1. |
| `NODE_SEMANTICS_REDUCED` | warning | A node is representable only with different semantics (for example `timestamp`). |
| `EXTERNAL_TRIGGER_SIMULATED` | warning | Webhook/schedule trigger became a manual trigger. |
| `IF_OPERATOR_UNSUPPORTED` | warning | Operator is not implemented by the canonical runtime. |
| `PARAM_DROPPED_UNSUPPORTED` | warning | A parameter has no canonical equivalent. |
| `PARAMS_INVALID` | warning | `params` was not an object; `{}` was used. |
| `PARAMS_TRUNCATED` | warning | Depth, item or budget limit reached. |
| `SECRET_PARAM_DROPPED` | warning | A sensitive parameter key was removed. |
| `SECRET_PARAMS_TRUNCATED` | warning | Further sensitive keys were removed without individual reports. |
| `URL_CREDENTIALS_SCRUBBED` | warning | Embedded URL userinfo was replaced with `***`. |
| `URL_QUERY_STRIPPED` | info | URL query string removed. |
| `CREDENTIAL_REFERENCE_DROPPED` | warning | The node declared credentials; none were imported. |
| `NODE_DISABLED_IGNORED` | warning | Disabled state has no canonical representation. |
| `RETRY_INVALID` | warning | Retry field had the wrong type and was ignored. |
| `RETRY_CLAMPED` | warning | Retry value was clamped to the contract range. |
| `POSITION_INVALID` | warning | Coordinates were unusable and omitted. |
| `CONNECTIONS_INVALID` | error | `connections` is not an object. |
| `CONNECTION_SHAPE_INVALID` | warning | A connection entry has an unknown shape. |
| `EDGE_SOURCE_UNKNOWN` | warning | Connection source is not a node; the entry was skipped. |
| `EDGE_DESTINATION_UNKNOWN` | error | Connection target is not a node; the edge was dropped. |
| `EDGE_SELF_LOOP` | warning | A node connects to itself. |
| `DUPLICATE_EDGE` | warning | An identical edge was dropped. |
| `BRANCH_LABELS_INVALID` | warning | Branch labels were malformed and ignored. |
| `BRANCH_LABEL_UNKNOWN_NODE` | warning | Branch labels reference an unknown node. |
| `BRANCH_INFERRED` | info | A branch label was derived from an output index. |
| `START_UNKNOWN` | warning | `start` referenced an unknown node; a trigger was used. |
| `START_INFERRED` | warning | `start` was inferred. |
| `HTTP_SIMULATION_ONLY` | info | `http_mock` performs no network I/O. |
| `MCP_SIMULATION_ONLY` | info | `mcp_tool` is simulated. |

## Runtime projection

`engine.canonical.to_runtime(workflow)` emits only `start`, `nodes` and `connections` for the pinned v0.9 runtime, retaining `id`, `type`, `params` and supported `retry` values. It deep-copies parameters and drops `ui`, `metadata` and display names. The adapter test suite loads the actual v0.9 `validate()` function and asserts that projected documents pass it.

## Round trip

`export_v07(workflow)` writes the editor dialect back out: top-level `x`/`y`, `params`, string destination lists, and `branch_labels`. Round-trip tests assert that `start`, `nodes`, `connections` and `ui` survive unchanged.

One structure is not representable: the same destination reached twice from one source with two different branch labels. `export_v07` raises `ValueError` rather than collapsing the branches.

## Limits

- Parameter depth: 8 levels.
- Parameter values visited per node: 2,000.
- List items per parameter: 200.
- Sensitive-key diagnostics per node: 10, then one summary.
- Node id slug: 64 characters.

These are defensive limits for untrusted documents, not product constraints.

## Recalibration when the v0.7 archive arrives

1. Verify the archive with `python3 scripts/verify_v07_archive.py <zip> --dry-run`.
2. Extract it and read the default `wf` object and the save payload in `web/index.html`.
3. Compare node fields, connection shape and branch routing with this document.
4. Update the alias table and fixtures; keep one redacted real workflow as a regression fixture.
5. Run `python -m unittest discover -s tests -v` and confirm the v0.7 suite still passes independently.
6. Only then check the v0.7 adapter item on the roadmap. Do not edit the preserved v0.7 snapshot to fit the adapter.

## Usage

```python
import json
from engine.v07_adapter import adapt_v07_workflow, export_v07
from engine.canonical import to_runtime

source = json.loads(open("workflow.json", encoding="utf-8").read())
result = adapt_v07_workflow(source)
if not result.valid:
    for diagnostic in result.errors:
        print(diagnostic.code, diagnostic.message)

runtime_workflow = to_runtime(result.workflow)
editor_document = export_v07(result.workflow)
```
