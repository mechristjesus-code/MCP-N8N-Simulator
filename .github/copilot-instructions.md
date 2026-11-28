# Repository instructions for coding agents

## Project boundaries

- This repository is an independent, local-first workflow simulator inspired by n8n. Do not claim full n8n parity; update `docs/COMPATIBILITY.md` only for capabilities that are implemented and tested.
- Keep simulation offline. Do not add live HTTP, MCP calls, process execution, or other external effects without an explicit, separately reviewed design and approval boundary.
- Treat imported workflow documents and node parameters as untrusted. Never add real credentials, private workflow exports, or execution history to fixtures, logs, commits, or pull requests.
- Preserve historical releases under `releases/` unchanged. Make compatibility changes in root modules or explicit migrations/adapters, not by rewriting snapshots.
- The v0.7 source archive is not present in the repository. The editor adapter is provisional; do not claim validation against actual v0.7 source.

## Where to work

- `engine/canonical.py`: canonical workflow validation and runtime projection.
- `engine/import_audit.py`: conservative n8n import audit and custom-node classification.
- `engine/v07_adapter.py`: provisional editor workflow conversion.
- `engine/v07_archive.py` and `scripts/`: checksum verification and safe archive handling.
- `releases/v0.9/project/engine/runtime.py`: preserved historical runtime; inspect and test it, but do not edit it.
- `schemas/` and `docs/`: workflow contract and compatibility documentation.

## Validation

Install development-only test requirements with `python -m pip install -r requirements-dev.txt`. Then run from the repository root:

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s releases/v0.9/project/tests -v
python -m compileall -q engine tests releases/v0.9/project/engine
```

The GitHub Actions workflow runs the test suites on Python 3.11 and 3.12. Add focused tests for every importer mapping, workflow semantic change, or security boundary. Keep tests deterministic and offline. Update the relevant docs and compatibility matrix with code changes.
