# MCP-N8N-Simulator

**Termux-first · offline-first · approval-gated workflow automation**

MCP-N8N-Simulator is a local workflow automation lab that combines a mobile visual workflow editor, an MCP client/server prototype, a subset n8n-style workflow import, and a deterministic DAG runtime. It is designed to run on Android in Termux without Android Studio.

> This project is an independent simulator, not n8n itself and not full n8n feature parity. The compatibility matrix distinguishes implemented, partial, simulated, and not-yet-implemented capabilities.

## Current release line

- **v0.7 baseline:** mobile web editor, workflow model, n8n JSON import subset, local MCP client/server prototype, approval controls.
- **v0.8:** source archive was unavailable during consolidation. See `releases/v0.8/README.md`; no source code is claimed for this release.
- **v0.9 runtime:** deterministic DAG runner with explicit multi-input joins, bounded retries, validation, simulation nodes, and JSONL execution history.
- **v1.0 combined bundle:** preserved historical releases and integration documentation. It does not claim the v0.7 editor is already running on the v0.9 engine.

## Quick start (Termux)

```bash
pkg update -y
pkg install -y python git unzip
git clone git@github.com:mechristjesus-code/MCP-N8N-Simulator.git
cd MCP-N8N-Simulator
bash install.sh
```

The installer creates an isolated Python environment where supported, installs no external service, and defaults to loopback-only local use. If you are running from the combined release archive, follow its release-specific README.

## Run checks

```bash
python -m unittest discover -s tests -v
```

## Safety defaults

- Simulation is the default; no network request is made by mock HTTP nodes.
- Live MCP calls must be explicitly approved and preflighted against configured servers/tools.
- Treat imported workflow JSON as untrusted input; inspect node types and parameters before execution.
- Do not commit credentials, private MCP server configs, personal exports, or execution logs.
- No publish, email, payment, account mutation, or external side effect should happen without an explicit owner approval step.

## Project map

- `releases/v0.7/` — preserved visual editor and MCP baseline.
- `releases/v0.8/` — provenance note only; source archive unavailable.
- `releases/v0.9/project/` — preserved DAG runtime prototype.
- `MCP-N8N-Simulator-v1.0-Combined.zip` — consolidated historical bundle (when downloaded from Releases/assets or repository).
- `docs/COMPATIBILITY.md` — feature status and known gaps.
- `docs/ROADMAP.md` — integration sequence.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Tests are offline and deterministic. Please open an issue before proposing network-facing integrations or credential handling changes.
