# Import audit review: custom node handling

Review of `engine/import_audit.py` as it existed in the v1.1 foundation, the hardening implemented alongside the provisional adapter, and the work that should come next.

## What the original audit did

- Mapped seven built-in types (`manualTrigger`, `start`, `set`, `if`, `switch`, `merge`, `noOp`).
- Flagged four built-ins for manual review (`httpRequest`, `webhook`, `scheduleTrigger`, `code`).
- Used node **names** as identity for duplicate and connection checks.
- Reported a boolean `has_credentials`.
- Treated every other type as a single `unsupported` bucket.

That was a reasonable conservative baseline, but it had no concept of a *custom* node, which is the category that actually needs the most scrutiny.

## Defects found

1. **Crash on untrusted input.** `SUPPORTED.get(kind)` raises `TypeError` when `type` is a list or object. A malformed workflow export could crash the audit instead of producing a report.
2. **Unknown and custom were conflated.** `n8n-nodes-acme.crmContact` and a typo like `n8n-nodes-base.setx` both became `unsupported`, with no package attribution. An operator could not tell a vendor package from a mistake.
3. **No parameter surface inspection.** A custom node declaring `jsCode` looked exactly as safe as one declaring only `name`. The audit read the type but never the shape of what the node can touch.
4. **Connections were half-checked.** Sources were validated, destinations were not, and n8n's nested `{main: [[{node: ...}]]}` form was ignored entirely.
5. **No resource bounds.** A 100,000-node document would be walked in full; deeply nested parameters were not inspected at all, but any future inspection needed a bound.
6. **No enforceable gate.** Unknown nodes produced warnings only, so CI could not fail on an unreviewed custom package.
7. **No package inventory.** There was no way to answer "which third-party packages does this workflow depend on?"

The original code was correct never to copy credential values. That behavior is preserved.

## Implemented hardening

| Change | Effect |
|---|---|
| `classify_node_type()` | Extracts npm package, short name, namespace (`base`, `core`, `community`, `unknown`) and a risk level with reasons. |
| New statuses | `custom_unverified` and `reviewed_custom` are distinct from `unsupported` and `manual_review_required`. |
| `custom_registry` | Exact custom types can be deliberately mapped to a canonical type; targets must belong to `NODE_TYPES`, and malformed containers or targets fail closed. |
| `allowlist` | Exact custom types can be marked reviewed without claiming a mapping. |
| `strict_custom` | Turns unreviewed custom nodes into errors for CI use. |
| Parameter profiling | Reports key names and `code_execution`, `network_access`, `filesystem_access`, `credential_reference` flags without values. |
| Risk escalation | Declared code parameters escalate any node to `high`. |
| Package summary | `packages` aggregates node counts and maximum risk per npm package. |
| Bounded traversal | 2,000 nodes, 2,000 parameter visits per node, 40 reported keys, depth 5, 20 list items per parameter; incomplete parameter scans escalate risk to `high`. |
| Connection targets | Both list and n8n `main` shapes are read; traversal is capped at 4,000 sources and 10,000 items, with truncation warnings. |
| Adversarial budget tests | Deterministic tests prove parameter and connection caps are enforced and incomplete scans are not labeled low-risk. |
| `audit_version` | Reports carry schema version `3` after adding an incomplete-scan marker and risk escalation. |

## Recommendations not yet implemented

### P0 — before any custom node can be executed

1. **Pin package provenance.** Record `package@version` and a reviewed content hash. A node type string alone is not an identity: a package update can change semantics under the same type name. Registry entries should be keyed by `(type, version, parameter-key-set)`.
2. **Declare capability scopes.** A reviewed mapping should state which effects are permitted (`network`, `filesystem`, `code`, `credential`). The audit should reject a node whose declared parameters exceed its granted scope, even if the type is on the registry.
3. **Quarantine in the editor.** Custom nodes should render as opaque, non-executable placeholders until a human maps them. A mapping should never be inferred from a similar-looking name.

### P1 — hardening

4. **Per-type parameter allowlist.** For each reviewed custom type, list the parameter keys the mapping consumes. Unknown keys become warnings; secret-like keys remain errors.
5. **Detect literal secrets by value pattern**, not only by key name: bearer tokens, private-key blocks, long base64 blobs in URL-like fields. Report the location, never the value.
6. **Hash credential references.** If a credential id must be surfaced for de-duplication, hash it with a local salt rather than printing the id.
7. **Fuzz the audit.** Randomized/property tests with deeply nested dicts, huge strings, non-string keys and cyclic-free pathological structures are still needed beyond the deterministic budget tests.
8. **CLI gate.** An audit CLI with a non-zero exit code makes the check usable in pre-commit and CI. Implemented in open PR #2 as `audit-n8n --strict-custom`; PR #2 is not yet merged.

### P2 — supply chain

9. **npm provenance and signature checks** for community packages, recorded in the audit report.
10. **SBOM-style output** listing packages and versions for a workflow bundle.
11. **Review ledger** mapping `(type, version, hash)` to reviewer, date and decision, stored outside workflow JSON.

## Why custom nodes are never auto-mapped

The recovered v0.6 `engine/n8n_import.py` maps every unrecognized node to an identity `transform` with a note. That is convenient for a demo and wrong for an integration boundary: the workflow keeps running while silently doing something different. The v1.1 audit and the v0.7 adapter both refuse that trade. An unmapped custom node is reported, excluded, and left for a human decision.

## Current boundary

The audit is still an inspection tool. It does not import, execute, resolve credentials or contact a registry. `custom_registry` is a declaration by the caller, not a verification by the tool. Treat a registry entry as a review record that must itself be governed.
