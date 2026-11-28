# Release source status

Last updated: 2026-11-28

## Verified repository contents

| Release | Source state | Notes |
|---|---|---|
| v0.7 | Not yet copied into this GitHub repository | The recovered local bundle contains the mobile visual editor, Python web server, sequential workflow engine, n8n import subset, and MCP client/server prototype. |
| v0.8 | Unavailable | The original source archive was not found; only a provenance note exists in the local consolidation bundle. |
| v0.9 | Source snapshot copied | DAG runtime, unit tests, CLI, package metadata, parallel-merge example, and history directory are present under `releases/v0.9/project/`. |
| v1.1 | Current root foundation | Conservative import auditor, Termux installer scaffold, documentation, and root tests. |

## v0.9 snapshot boundaries

The v0.9 runtime supports a defined node subset, explicit multi-input joins, IF/Switch routing, bounded retries, execution traces, and JSONL history. HTTP and MCP nodes are simulation-only in this runtime. It does not make live HTTP or MCP calls.

The v0.9 code remains an isolated historical release snapshot. It is not yet wired into the root v1.1 application, and it is not integrated with the v0.7 visual editor or MCP bridge.

## Test commands

Run root foundation tests from the repository root:

```bash
python -m unittest discover -s tests -v
```

Run the v0.9 runtime tests from its project directory:

```bash
cd releases/v0.9/project
python -m unittest discover -s tests -v
python -m compileall -q .
```

GitHub Actions is configured to run both test suites and compile the v0.9 snapshot. A configured workflow is not proof of a passing run; check the Actions tab for the result of the latest push.

## Next engineering sequence

1. Copy the complete recovered v0.7 source tree into `releases/v0.7/`, retaining its original release boundaries.
2. Verify v0.7 tests and inspect the editor's live MCP approval path before changing it.
3. Define a versioned workflow schema and explicit adapter between v0.7 editor workflows and the v0.9 DAG runtime.
4. Add cross-version import/export and execution contract tests.
5. Only then promote shared runtime components into the root application.
