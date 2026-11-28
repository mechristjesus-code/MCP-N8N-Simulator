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

Worked for 24s

### MCP-N8N-Simulator — Complete Project Outline

I inspected the current GitHub repository tree and its main documentation, architecture files, runtime code, scripts, schemas, and tests.

Repository: [mechristjesus-code/MCP-N8N-Simulator](https://github.com/mechristjesus-code/MCP-N8N-Simulator?utm_source=chatgpt.com)

### MCP-N8N-Simulator

Current root release line: v1.1 foundation

### 10

Historical release milestones documented, v0.1–v1.1

### 12

Canonical workflow node types

### 2

Separate preserved runtime generations

### 1

Provisional integration adapter

These are project architecture facts, not a claim that every historical archive is present in GitHub.

### 1\. What this project is designed to become

The project is an offline-first workflow automation simulator inspired by n8n, with an MCP integration layer.

The long-term objective is to bring together:

* A visual workflow editor.

* A Python workflow execution engine.

* n8n workflow import and compatibility.

* MCP client/server communication.

* A canonical workflow format that allows different versions to communicate.

* Simulation and testing before live execution.

* Approval gates for network requests and external actions.

* Persistent workflow and execution history.

* A mobile-friendly Termux installation.

It is important to understand that the current repository is not yet one fully integrated product. It preserves separate generations of the software while building the foundation for integrating them safely.

### 2\. Complete GitHub directory structure

This is the current repository structure I inspected.

```text

MCP-N8N-Simulator/
│
├── .github/
│   └── workflows/
│       └── tests.yml
│
├── archives/
│   ├── MCP-N8N-Simulator-v0.2.zip
│   ├── MCP-N8N-Simulator-v0.4.zip
│   ├── MCP-N8N-Simulator-v0.5.zip
│   ├── MCP-N8N-Simulator-v0.6.zip
│   ├── README.md
│   ├── RECOVERED_RELEASES.md
│   └── SHA256SUMS-recovered.txt
│
├── docs/
│   ├── ADAPTER_V07.md
│   ├── ARCHIVE_VERIFICATION.md
│   ├── COMPATIBILITY.md
│   ├── IMPORT_AUDIT.md
│   ├── IMPORT_AUDIT_REVIEW.md
│   ├── RELEASE_HISTORY.md
│   ├── RELEASE_STATUS.md
│   ├── ROADMAP.md
│   └── WORKFLOW_CONTRACT.md
│
├── engine/
│   ├── __init__.py
│   ├── canonical.py
│   ├── import_audit.py
│   ├── v07_adapter.py
│   ├── v07_archive.py
│
├── releases/
│   ├── v0.7/
│   │   └── README.md
│   │
│   └── v0.9/
│       ├── README.md
│       └── project/
│           ├── VERSION
│           ├── cli.py
│           ├── pyproject.toml
│           │
│           ├── engine/
│           │   ├── __init__.py
│           │   └── runtime.py
│           │
│           ├── storage/
│           │   └── executions/
│           │       └── .gitkeep
│           │
│           ├── tests/
│           │   └── test_runtime.py
│           │
│           └── workflows/
│               └── examples/
│                   └── parallel_merge.json
│
├── schemas/
│   └── workflow-v1.schema.json
│
├── scripts/
│   ├── import_v07_archive.sh
│   ├── upload_archives_to_github.sh
│   └── verify_v07_archive.py
│
├── tests/
│   ├── fixtures/
│   │   └── v07/
│   │       ├── malformed.json
│   │       ├── n8n_export_subset.json
│   │       ├── v06_basic.json
│   │       ├── v06_branch.json
│   │       ├── v06_mcp_tool_demo.json
│   │       └── v07_secrets_custom.json
│   │
│   ├── test_canonical.py
│   ├── test_import_audit.py
│   ├── test_import_audit_custom.py
│   ├── test_release_contract.py
│   ├── test_v07_adapter.py
│   └── test_v07_archive.py
│
├── .gitignore
├── CONTRIBUTING.md
├── README.md
├── SECURITY.md
├── VERSION
├── install.sh
└── upload_all_releases.sh
```

### 3\. Explanation of every directory and file

### A. `.github/` — automatic testing and repository workflows

Automation infrastructure

`.github/workflows/tests.yml`

This file defines the GitHub Actions test workflow.

It runs when:

* Code is pushed.

* A pull request is opened or updated.

* Someone manually starts the workflow.

It currently performs:

* Sets up Python 3.11.

* Runs the root v1.1 tests.

* Runs the isolated v0.9 runtime tests.

* Compiles the v0.9 Python source.

Purpose: catch code failures before accepting changes.

A workflow being configured does not mean the latest run passed. The GitHub Actions page is where the actual result must be checked.

### B. `archives/` — historical ZIP preservation

Archive repository

This folder preserves older release packages.

| File                       | Purpose                               |
| -------------------------- | ------------------------------------- |
| MCP-N8N-Simulator-v0.2.zip | Historical v0.2 package               |
| MCP-N8N-Simulator-v0.4.zip | Historical v0.4 package               |
| MCP-N8N-Simulator-v0.5.zip | Historical v0.5 package               |
| MCP-N8N-Simulator-v0.6.zip | Historical v0.6 package               |
| README.md                  | Archive documentation                 |
| RECOVERED_RELEASES.md      | Recovery and transfer status          |
| SHA256SUMS-recovered.txt   | Checksums for recovered archive files |

The checksum file allows the original archive bytes to be compared with the expected SHA-256 fingerprints.

Important repository finding: the current GitHub tree contains only four ZIP binaries in this directory: v0.2, v0.4, v0.5, and v0.6. It does not yet contain all ten archives listed in the recovered transfer manifest.

### C. `docs/` — project knowledge and engineering specifications

This is the documentation center.

| File                    | What it explains                                                       |
| ----------------------- | ---------------------------------------------------------------------- |
| ADAPTER_V07.md          | How the v0.7 editor format converts into the canonical workflow format |
| ARCHIVE_VERIFICATION.md | How old ZIP archives are verified and safely extracted                 |
| COMPATIBILITY.md        | Which features are implemented, partial, simulated, or missing         |
| IMPORT_AUDIT.md         | How imported n8n workflows are inspected                               |
| IMPORT_AUDIT_REVIEW.md  | Security review and custom-node handling recommendations               |
| RELEASE_HISTORY.md      | Historical progression from v0.1 onward                                |
| RELEASE_STATUS.md       | Current source recovery and implementation status                      |
| ROADMAP.md              | Future engineering milestones                                          |
| WORKFLOW_CONTRACT.md    | Rules for communication between editor and runtime                     |

These files are particularly important because they distinguish what actually exists from what is planned.

### D. `engine/` — main software foundation

Core architecture

This is the root v1.1 engine.

`engine/__init__.py`

Initializes the Python engine package.

`engine/canonical.py`

This is the canonical workflow validator and converter.

It checks:

* Workflow structure.

* Node IDs.

* Supported node types.

* Connections.

* Branch destinations.

* Retry limits.

* UI layout information.

* Metadata.

It also converts a canonical workflow into the smaller format expected by the v0.9 runtime.

`engine/import_audit.py`

This is the n8n workflow security auditor.

It examines imported workflow files and identifies:

* Supported node types.

* Unsupported node types.

* Custom community packages.

* Network-related parameters.

* Code execution risks.

* Filesystem-related parameters.

* Credential references.

It deliberately avoids copying credential values into audit reports.

`engine/v07_adapter.py`

This is the translation bridge between the recovered editor format and the canonical format.

Its responsibilities include:

* Mapping node types.

* Preserving node identifiers.

* Preserving branch routing.

* Preserving editor layout.

* Removing secret-like values.

* Producing runtime-compatible workflows.

It is still provisional: it has been tested against the v0.6 editor dialect and synthetic fixtures, not verified against the actual recovered v0.7 source.

`engine/v07_archive.py`

Contains archive-related helper logic for the v0.7 preservation process.

### E. `releases/v0.7/` — visual editor and MCP generation

This directory currently contains a README inventory and release description, not the complete extracted 35-file v0.7 source.

The recovered v0.7 snapshot is documented as containing:

* Browser visual editor.

* Python web server.

* Workflow execution engine.

* n8n import support.

* MCP client.

* MCP server.

* Command-line interface.

* Examples.

* Seven test modules.

The recovered source archive had a reported result of 27 passing tests.

The actual source archive and individual source files still need to be committed into this GitHub repository.

### F. `releases/v0.9/` — separate DAG execution engine

Runtime source present

This is an actual preserved runtime snapshot.

Its structure:

```text
releases/v0.9/
├── README.md
└── project/
    ├── VERSION
    ├── cli.py
    ├── pyproject.toml
    ├── engine/
    │   ├── __init__.py
    │   └── runtime.py
    ├── storage/
    │   └── executions/
    │       └── .gitkeep
    ├── tests/
    │   └── test_runtime.py
    └── workflows/
        └── examples/
            └── parallel_merge.json
```

Its major features:

* Deterministic workflow validation.

* Directed acyclic graph execution.

* Multi-input joins.

* IF and Switch branching.

* Bounded retries.

* Execution traces.

* JSONL execution history.

* Simulated HTTP requests.

* Simulated MCP calls.

The HTTP and MCP nodes are simulation-only in this generation. They do not make live network requests.

### G. `schemas/` — machine-readable workflow rules

`schemas/workflow-v1.schema.json`

Defines the canonical workflow document structure.

The supported node types are:

| Node type | Purpose                                    |
| --------- | ------------------------------------------ |
| trigger   | Starts a workflow                          |
| set       | Adds or updates values                     |
| if        | Conditional decision                       |
| switch    | Multi-branch routing                       |
| merge     | Combines multiple inputs                   |
| collect   | Collects incoming values                   |
| filter    | Filters a collection                       |
| split     | Handles an array of items                  |
| http_mock | Simulates HTTP behavior                    |
| mcp_tool  | Simulates MCP tool behavior                |
| fail      | Deliberately produces a failure            |
| noop      | Passes data through without transformation |

The schema is the common language intended to let the editor and execution engine exchange workflows consistently.

### H. `scripts/` — maintenance and recovery tools

| File                         | Purpose                                                                  |
| ---------------------------- | ------------------------------------------------------------------------ |
| import_v07_archive.sh        | Termux wrapper for importing the recovered v0.7 archive                  |
| upload_archives_to_github.sh | Earlier archive-upload helper for the four documented release packages   |
| verify_v07_archive.py        | Checks archive integrity, SHA-256, manifest, path safety, and extraction |

The root-level `upload_all_releases.sh` is a separate newer upload helper. It is designed to transfer the recovered ZIP set and combined bundle from a local Termux clone.

### I. `tests/` — root foundation test suite

The tests are divided into two areas.

Fixtures

```text
tests/fixtures/v07/
```

Contains sample workflow documents used to test import, conversion, and security behavior.

| Fixture                 | Purpose                                  |
| ----------------------- | ---------------------------------------- |
| malformed.json          | Invalid workflow input                   |
| n8n_export_subset.json  | Sample n8n export                        |
| v06_basic.json          | Basic older editor workflow              |
| v06_branch.json         | Branching workflow                       |
| v06_mcp_tool_demo.json  | MCP example                              |
| v07_secrets_custom.json | Custom node and sensitive-data test case |

Test modules

| Test                        | Purpose                                       |
| --------------------------- | --------------------------------------------- |
| test_canonical.py           | Canonical workflow validation                 |
| test_import_audit.py        | Basic n8n auditing                            |
| test_import_audit_custom.py | Custom node classification and risk           |
| test_release_contract.py    | Release structure and compatibility contracts |
| test_v07_adapter.py         | Editor conversion and round-trip behavior     |
| test_v07_archive.py         | Archive verification behavior                 |

### 4\. Release-by-release project history

The release history is important because these are separate development stages, not interchangeable ZIP files.

| Version | Main development milestone                                                        | Current source status                                                   |
| ------- | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| v0.1    | Initial Python workflow foundation, JSON, nodes, CLI, storage, MCP starting point | Historical description; original standalone source not verified in repo |
| v0.2    | Browser editor, node connections, MCP client groundwork, n8n import mapping       | ZIP present in archives/                                                |
| v0.3    | Connected visual editor and Python backend                                        | Historical description; ZIP not present in current archive folder       |
| v0.4    | Local persistence, save/open, validation                                          | ZIP present                                                             |
| v0.5    | MCP protocol operations, server configuration, timeouts, approval                 | ZIP present                                                             |
| v0.6    | MCP workflow nodes, per-call approval, preflight checks                           | ZIP present                                                             |
| v0.7    | Consolidated visual editor, workflow engine, MCP client/server prototype          | Archive recovered locally; source not yet committed                     |
| v0.8    | Reliability, retries, error handling, failure records                             | Original archive unavailable                                            |
| v0.9    | Separate deterministic DAG runtime                                                | Source present under releases/v0.9/project/                             |
| v1.0    | Combined preservation of v0.7 and v0.9                                            | Combined archive recovered locally; not a unified runtime               |
| v1.1    | Import auditor, canonical schema, adapter, verifier, documentation                | Current root foundation                                                 |

The key architectural distinction: v0.7 is the visual/MCP generation, v0.9 is the DAG runtime generation, and v1.1 is the integration foundation. The project has not yet merged all three into one finished application.

### 5\. How the components are supposed to work together

### Target architecture

Workflow inputs

Native workflows · n8n JSON · imported templates

Import auditor

Checks node types, package risks, parameters and credentials

v0.7 editor adapter

Converts editor format into canonical workflow format

Canonical workflow v1

Common data structure and validation contract

v0.9 DAG runtime

Execution · branching · joins · retries · traces

Simulation and approval gate

Review planned effects before any live action

Approved MCP / external integrations

Future integrated live execution boundary

This is the intended integration architecture, not a claim that all the arrows are implemented today.

### 6\. Installation and operating commands

The project is designed to run on Termux.

Clone:

```bash
pkg update -y
pkg install python git -y

git clone https://github.com/mechristjesus-code/MCP-N8N-Simulator.git

cd MCP-N8N-Simulator
```

Install:

```bash
bash install.sh
```

Activate the environment:

```bash
source .venv/bin/activate
```

Run root tests:

```bash
python -m unittest discover -s tests -v
```

Run v0.9 tests:

```bash
cd releases/v0.9/project

python -m unittest discover -s tests -v
```

View the v0.9 CLI:

```bash
python cli.py --help
```

Return to the root:

```bash
cd ../../..
```

The installer creates a local Python virtual environment. It does not configure remote services or automatically enable live MCP execution.

### 7\. What is complete and what remains

| Component                           | Current status                            |
| ----------------------------------- | ----------------------------------------- |
| Root Python foundation              | Present                                   |
| Canonical workflow validator        | Present                                   |
| Canonical JSON Schema               | Present                                   |
| n8n import auditor                  | Present                                   |
| Custom node risk classification     | Present                                   |
| Provisional v0.7 adapter            | Present; not verified against v0.7 source |
| v0.7 archive verifier               | Present                                   |
| v0.9 DAG runtime                    | Present                                   |
| v0.9 tests and example              | Present                                   |
| GitHub Actions configuration        | Present                                   |
| Visual editor integration           | Not complete                              |
| v0.7 complete source in GitHub      | Not complete                              |
| Live v0.7 MCP integration into root | Not complete                              |
| v0.9 integration with v0.7 editor   | Not complete                              |
| Durable pause/resume/cancel         | Not implemented                           |
| Credential vault                    | Not implemented                           |
| Full n8n compatibility              | Not implemented                           |
| Original v0.8 source                | Missing                                   |

### 8\. Important archive correction

I want to make this especially clear because we have been working on uploading the historical files.

The GitHub tree currently shows these four actual ZIPs:

* v0.2

* v0.4

* v0.5

* v0.6

The following are not currently visible as ZIP binaries in the repository tree:

* v0.1

* v0.3

* v0.7 source

* v0.9 archive

* v1.0 combined archive

* Recovered releases transfer bundle

The v0.9 source directory is present, but that is not the same thing as having the original v0.9 ZIP in `archives/`.

The checksum manifest and recovery documentation are not substitutes for the binary archives.

### 9\. Recommended next development sequence

I recommend keeping the historical source snapshots intact and building the integration in stages.

* Complete historical archive preservation

    Get all recovered ZIPs and the combined bundle into `archives/`. Keep v0.8 explicitly marked missing.

* Import the complete v0.7 source

    Extract and verify the actual 35 files. Commit them under `releases/v0.7/project/` without changing their original behavior.

* Test the real editor adapter

    Compare the actual v0.7 editor's saved workflow format against the 
