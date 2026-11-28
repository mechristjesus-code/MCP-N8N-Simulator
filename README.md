# MCP-N8N-Simulator

**Termux-first · offline-first · approval-gated workflow automation**

This repository is being populated in staged releases. The current **v1.1 foundation** adds a conservative n8n workflow import auditor, Termux installer scaffold, compatibility documentation, and automated tests. The recovered v0.9 DAG runtime, its tests, CLI, example workflow, and package metadata are committed under `releases/v0.9/project/`.

The recovered v0.7 visual editor/MCP source ZIP has been integrity-checked locally and its exact inventory and SHA-256 are recorded under `releases/v0.7/README.md`. **The v0.7 source archive and individual source files are not yet committed to this repository.** This distinction is intentional and will remain until GitHub confirms the files are present.

This is an independent simulator, not n8n itself and not full n8n feature parity.

## Current release line

- **v0.1-v0.6:** historical milestones documented in [Release history](docs/RELEASE_HISTORY.md); original standalone snapshots are not currently recovered.
- **v0.7:** recovered 35-file visual editor/MCP source archive; 27 tests passed; archive currently local only.
- **v0.8:** original source archive unavailable; historical feature/provenance notes only.
- **v0.9:** recovered runtime snapshot under `releases/v0.9/`; deterministic multi-input DAG runtime, bounded retries, simulation nodes, JSONL history, CLI, tests and example. It remains isolated from the v0.7 editor/MCP prototype.
- **v1.0:** combined local archive preserved the above releases without claiming they were integrated.
- **v1.1 GitHub foundation:** conservative import audit, documentation, safe installer scaffold and tests. Runtime/UI integration remains future work.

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

## Import audit example

```python
from engine.import_audit import audit_n8n_workflow
report = audit_n8n_workflow({
    "nodes": [{"name": "Start", "type": "n8n-nodes-base.manualTrigger"}],
    "connections": {}
})
print(report)
```

The audit maps only a small known subset, flags potentially external/code-execution nodes for manual review, reports unsupported nodes, and never copies credential values.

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
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

The repository includes `scripts/import_v07_archive.sh`, a checksum-verified Termux helper that extracts the recovered 35-file v0.7 ZIP into `releases/v0.7/project/`, runs its tests, and asks before creating a local commit. It never pushes automatically. The archive itself and extracted source files are still not committed here. The v0.9 snapshot is not yet wired into the root v1.1 application.

The proposed canonical workflow contract now defines the editor/runtime data boundary. It is a specification only: the v0.7 adapter, cross-version conversion tests, and live editor-to-runtime integration are not yet implemented.
