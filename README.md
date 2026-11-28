# MCP-N8N-Simulator

**Termux-first · offline-first · approval-gated workflow automation**

This repository is being populated in staged releases. The current **v1.1 foundation** adds a conservative n8n workflow import auditor with custom-node classification, a provisional v0.7 editor adapter, a checksum-pinned archive verifier, Termux installer scaffold, compatibility documentation, and automated tests. The recovered v0.9 DAG runtime, its tests, CLI, example workflow, and package metadata are committed under `releases/v0.9/project/`.

The recovered v0.7 visual editor/MCP source ZIP has been integrity-checked locally and its exact inventory and SHA-256 are recorded under `releases/v0.7/README.md`. **The v0.7 source archive and individual source files are not yet committed to this repository.** This distinction is intentional and will remain until GitHub confirms the files are present.

This is an independent simulator, not n8n itself and not full n8n feature parity.

## Current release line

- **v0.1-v0.6:** historical milestones documented in [Release history](docs/RELEASE_HISTORY.md); original standalone snapshots are not currently recovered.
- **v0.7:** recovered 35-file visual editor/MCP source archive; 27 tests passed; archive currently local only.
- **v0.8:** original source archive unavailable; historical feature/provenance notes only.
- **v0.9:** recovered runtime snapshot under `releases/v0.9/`; deterministic multi-input DAG runtime, bounded retries, simulation nodes, JSONL history, CLI, tests and example. It remains isolated from the v0.7 editor/MCP prototype.
- **v1.0:** combined local archive preserved the above releases without claiming they were integrated.
- **v1.1 GitHub foundation:** conservative import audit, provisional v0.7-to-v1 adapter, archive verifier, documentation, safe installer scaffold and tests. Runtime/UI integration remains future work.

## Quick start (Termux)

```bash
pkg update -y
pkg install -y python git
git clone https://github.com/mechristjesus-code/MCP-N8N-Simulator.git
cd MCP-N8N-Simulator
bash install.sh
. .venv/bin/activate
python -m unittest discover -s tests -v
```

The installer creates a local virtual environment and does not configure or contact remote services. If Termux cannot create a venv, install the Termux Python virtualenv support package and retry.

## Verify the v0.7 archive

```bash
python3 scripts/verify_v07_archive.py MCP-N8N-Simulator-v0.7-source.zip --dry-run
python3 scripts/verify_v07_archive.py MCP-N8N-Simulator-v0.7-source.zip --run-tests
```

The verifier checks the recorded SHA-256, byte size, 35-file manifest, ZIP integrity, path safety, symlinks and size limits before writing anything. Extraction is staged in a temporary directory and an existing target is never overwritten silently. It never pushes to a remote. Use `--describe` to inventory any other archive without enforcing the v0.7 pins.

## Import audit example

```python
from engine.import_audit import audit_n8n_workflow
report = audit_n8n_workflow({
    "nodes": [{"name": "Start", "type": "n8n-nodes-base.manualTrigger"}],
    "connections": {}
})
print(report)
```

The audit maps only a small known subset, flags potentially external/code-execution nodes for manual review, classifies community node packages and their declared parameter surface, and never copies parameter or credential values. Custom types can be reviewed through `custom_registry`, `allowlist` or `strict_custom`; see [Import audit](docs/IMPORT_AUDIT.md).

## Safety defaults

- Audit/import is not execution.
- Simulation must not make network requests.
- Treat workflow JSON and node parameters as untrusted.
- Never commit credentials, private workflow exports or execution logs.
- Require explicit owner approval for live MCP calls and all external side effects.

## Documentation

- [Release history](docs/RELEASE_HISTORY.md)
- [Release source status](docs/RELEASE_STATUS.md)
- [Compatibility matrix](docs/COMPATIBILITY.md)
- [Canonical workflow contract](docs/WORKFLOW_CONTRACT.md)
- [Canonical workflow JSON Schema](schemas/workflow-v1.schema.json)
- [Roadmap](docs/ROADMAP.md)
- [Import audit](docs/IMPORT_AUDIT.md)
- [Import audit review and custom-node recommendations](docs/IMPORT_AUDIT_REVIEW.md)
- [v0.7 adapter (provisional)](docs/ADAPTER_V07.md)
- [Archive verification](docs/ARCHIVE_VERIFICATION.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

`scripts/import_v07_archive.sh` is now a thin Termux wrapper around `scripts/verify_v07_archive.py`. The verifier checks the recorded checksum and 35-file manifest, extracts into `releases/v0.7/project/` only after every check passes, can run the recovered tests, and asks before creating a local commit. It never pushes automatically. The archive itself and extracted source files are still not committed here. The v0.9 snapshot is not yet wired into the root v1.1 application.

The canonical workflow contract defines the editor/runtime data boundary. A provisional adapter now implements the v0.6/v0.7 editor conversion, branch-label routing, layout preservation, secret stripping and a v0.9 runtime projection, with conversion tests running on recovered v0.6 fixtures and synthetic cases. It has **not** been verified against the real v0.7 source, and live editor-to-runtime integration is still not implemented.
