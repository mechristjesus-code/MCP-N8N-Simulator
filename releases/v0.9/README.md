# MCP-N8N-Simulator v0.9 — recovered runtime snapshot

This directory preserves the recovered v0.9 DAG runtime as a separate historical release snapshot. It is not merged with the v0.7 visual editor/MCP bridge or the current v1.1 root foundation.

## Included in this repository snapshot

- Deterministic workflow validation for a defined node subset.
- DAG execution with explicit multi-input joins.
- IF and Switch branch routing.
- Bounded retry attempts (1–5).
- JSONL execution history.
- Offline HTTP mock and MCP tool simulation; this runtime does not perform live network or MCP calls.
- Unit tests and a parallel-merge example.

## Run tests

From this directory:

```bash
python -m unittest discover -s tests -v
```

Run the CLI:

```bash
python cli.py --help
```

Python 3.11+ is required. This historical snapshot is retained for traceability; it is not the current integrated application.
