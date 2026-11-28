# MCP-N8N-Simulator

**Termux-first · offline-first · approval-gated workflow automation**

This repository is being populated in staged releases. The current **v1.1 foundation** adds a conservative n8n workflow import auditor, Termux installer scaffold, compatibility documentation, and automated tests. The historical v0.7 editor/MCP source and v0.9 DAG runtime are preserved in the previously assembled local combined ZIP; they have **not yet been copied into this GitHub repository**. Do not assume the root project already includes those historical modules.

This is an independent simulator, not n8n itself and not full n8n feature parity.

## Current release line

- **v0.7:** historical local bundle contains mobile editor, MCP client/server prototype, and n8n import subset.
- **v0.8:** source archive was unavailable during consolidation; only a provenance note exists.
- **v0.9:** historical local bundle contains a deterministic multi-input DAG runtime, bounded retries, simulation nodes, and JSONL history.
- **v1.0:** combined local archive preserved the above releases without claiming they were integrated.
- **v1.1 GitHub foundation:** conservative import audit, documentation, safe installer scaffold, and tests. Runtime/UI integration remains future work.

## Quick start (Termux)

```bash
pkg update -y
pkg install -y python git
git clone git@github.com:mechristjesus-code/MCP-N8N-Simulator.git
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
- Never commit credentials, private workflow exports, or execution logs.
- Require explicit owner approval for live MCP calls and all external side effects.

## Documentation

- [Compatibility matrix](docs/COMPATIBILITY.md)
- [Roadmap](docs/ROADMAP.md)
- [Import audit](docs/IMPORT_AUDIT.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

The next integration milestone is to bring the preserved v0.7 editor/MCP and v0.9 runtime source into this repository and connect them through a tested shared workflow adapter.
