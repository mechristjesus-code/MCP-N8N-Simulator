# Local-first MVP

This MVP is the first usable application entry point for the repository. It is a local Python CLI, not a browser editor. It joins the canonical workflow validator, provisional editor adapter, n8n import auditor, and preserved v0.9 runtime without modifying the historical v0.9 source file.

Run commands from the repository root after installing Python. The Termux setup in `README.md` creates a local virtual environment; no service, account, API key, or remote endpoint is required.

## Commands

```bash
# See all commands
python -m engine.cli --help

# Validate a canonical workflow
python -m engine.cli validate workflows/examples/greeting.json

# Convert a supported v0.6/v0.7-style editor JSON file to canonical v1
python -m engine.cli convert tests/fixtures/v07/v06_basic.json \
  --output "$TMPDIR/canonical-workflow.json"

# Audit an n8n export without importing or executing it
python -m engine.cli audit-n8n tests/fixtures/v07/n8n_export_subset.json

# Simulate a canonical workflow offline
python -m engine.cli simulate workflows/examples/greeting.json

# Pass optional input JSON from a file
python -m engine.cli simulate workflows/examples/greeting.json \
  --input-file workflows/examples/input.json

# Review recent local simulation records
python -m engine.cli history --limit 10
```

`convert` refuses to overwrite an existing destination unless `--force` is supplied. Conversion diagnostics go to standard error; the converted canonical JSON is written to the requested file. Use `validate` before simulation. The `simulate` command accepts canonical v1 JSON only; convert an editor workflow first.

## Execution and storage

`engine.simulator.simulate_workflow()` validates canonical input, projects it to the v0.9 runtime shape, then invokes the preserved runtime in `simulation` mode. HTTP mock and MCP tool nodes are simulations: they do not make network calls, invoke tools, or launch processes. There is no live mode in this MVP.

Simulation traces and outputs are written locally to `storage/executions/history.jsonl`, which is ignored by Git. Because history persists workflow results, the simulator refuses common secret-like field names, recognizable credential patterns in strings, URL user/password information, and sensitive URL query parameters before execution. Benign query parameters such as `page=2` are allowed. This remains a conservative heuristic, not a general-purpose secret detector; it does not redact values during simulation. **Never include credentials, tokens, private data, or production payloads in workflow files or test inputs.**

## Current limits

- No visual drag-and-drop editor or workflow web server is included in this MVP.
- The editor adapter is provisional and calibrated against v0.6 fixtures plus synthetic cases. It has not been checked against the actual v0.7 source archive.
- The n8n command is an audit, not a complete n8n importer. A small supported subset is documented; unsupported/custom nodes are reported instead of guessed.
- The simulator supports only the canonical node vocabulary backed by the preserved v0.9 runtime. HTTP and MCP operations remain mocked.
- There is no credential vault, live MCP connection, webhook/schedule listener, queue, multi-user access control, or full n8n node catalog.

The broader target is a local-first, MCP-centered automation platform with n8n-like workflow authoring and integration breadth. That is a staged product goal, not a current parity claim. See `ROADMAP.md` for the next milestones.
