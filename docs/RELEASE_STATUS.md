# Release source status

Last updated: 2026-11-28

## Verified repository contents

| Release | Source state | Notes |
|---|---|---|
| v0.1-v0.6 | Historical milestones documented | Original standalone snapshots are not currently recovered. Their accumulated feature tests appear in the recovered v0.7 package. |
| v0.7 | Recovered archive verified locally; individual files not yet committed here | 35-file ZIP, 32,177 bytes, SHA-256 `311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881`; 27 tests passed. See `releases/v0.7/README.md`. |
| v0.8 | Unavailable | Original source archive was not found; only historical feature/provenance notes exist. |
| v0.9 | Source snapshot copied | DAG runtime, tests, CLI, package metadata, parallel-merge example and history directory are present under `releases/v0.9/project/`. |
| v1.0 | Combined local archive recovered | Assembly record and separate release boundaries; not a unified runtime. |
| v1.1 | Current root foundation plus local CLI MVP | Conservative import auditor, provisional v0.6/v0.7 adapter, checksum-pinned archive verifier, and local CLI for canonical validation, conversion, n8n audit, offline simulation, and local history. |

## v0.7 archive contents and boundary

The recovered v0.7 archive contains 35 files: browser editor, Python web server, sequential workflow engine, n8n import subset, MCP client/server prototype, CLI, examples, packaging metadata, GitHub templates and seven test modules. Its recovered test suite passed 27 tests.

The archive has been verified locally. This status entry and the v0.7 inventory document do not themselves mean the archive or its 35 source files have been uploaded to this GitHub repository. Do not mark v0.7 source as committed until the actual source files or archive are visible in the repository tree.

The provisional adapter is calibrated against the separately recovered v0.6 editor source, not against v0.7. Its fixtures and tests demonstrate the conversion contract but are not evidence that the real v0.7 document shape has been verified.

## v0.9 snapshot boundaries

The v0.9 runtime supports a defined node subset, explicit multi-input joins, IF/Switch routing, bounded retries, execution traces and JSONL history. HTTP and MCP nodes are simulation-only in this runtime. It does not make live HTTP or MCP calls.

The v0.9 code remains an unchanged historical release snapshot, loaded by the root CLI through a simulation-only facade. The facade validates canonical input and redirects history to the root's ignored local storage path. It does not integrate the unavailable v0.7 visual editor or provide live MCP/network execution.

## Test commands

Root foundation tests:

```bash
python -m unittest discover -s tests -v
```

v0.9 runtime tests:

```bash
cd releases/v0.9/project
python -m unittest discover -s tests -v
python -m compileall -q .
```

v0.7 tests can be run after extracting the recovered archive into a temporary directory:

```bash
python -m unittest discover -s tests -v
```

GitHub Actions is configured to run root tests and the v0.9 snapshot tests. A configured workflow is not proof of a passing run; check the Actions tab for the result of the latest push.

## Next engineering sequence

1. Commit the recovered v0.7 source archive and/or its individual 35 files under `releases/v0.7/`.
2. Verify the committed contents against the recorded SHA-256 and rerun v0.7 tests from the repository.
3. Keep the v0.8 source gap explicit.
4. Recalibrate the provisional adapter against the committed v0.7 editor source.
5. Add cross-version import/export and execution contract tests.
6. Expand the facade and cross-version tests only after the real v0.7 source is available; preserve the historical snapshots unchanged and keep parity claims limited to tested behavior.
