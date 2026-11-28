"""Command-line interface for the local-first MCP-N8N-Simulator MVP."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from .canonical import validate_canonical
from .import_audit import audit_n8n_workflow
from .simulator import WorkflowSafetyError, execution_history, simulate_workflow
from .v07_adapter import adapt_v07_workflow

MAX_JSON_BYTES = 5 * 1024 * 1024


def _load_json(path: str | Path) -> object:
    source = Path(path)
    try:
        size = source.stat().st_size
        if size > MAX_JSON_BYTES:
            raise ValueError(f"file exceeds the {MAX_JSON_BYTES} byte JSON input limit")
        raw = source.read_bytes()
    except OSError as exc:
        raise ValueError(f"cannot read {source}: {exc}") from exc
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid UTF-8 JSON in {source}: {exc}") from exc


def _write_json(path: str | Path, document: object, *, force: bool = False) -> None:
    destination = Path(path)
    if destination.exists() and not force:
        raise ValueError(f"refusing to overwrite existing file: {destination} (use --force)")
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump(document, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            os.replace(temporary_name, destination)
        finally:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
    except OSError as exc:
        raise ValueError(f"cannot write {destination}: {exc}") from exc


def _print_json(document: object, stream=None) -> None:
    json.dump(document, stream or sys.stdout, ensure_ascii=False, indent=2)
    (stream or sys.stdout).write("\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcn-sim",
        description=(
            "Local-first workflow validation, import audit, conversion, and simulation. "
            "All execution is offline simulation; no live MCP or network mode is provided."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help="validate a canonical workflow JSON file")
    validate.add_argument("workflow", help="path to canonical workflow JSON")

    convert = commands.add_parser("convert", help="convert a v0.6/v0.7-style editor JSON file")
    convert.add_argument("workflow", help="path to editor workflow JSON")
    convert.add_argument("-o", "--output", required=True, help="canonical output JSON path")
    convert.add_argument("--name", help="override the imported workflow name")
    convert.add_argument("--force", action="store_true", help="replace an existing output file")

    audit = commands.add_parser("audit-n8n", help="audit an n8n-style workflow without importing it")
    audit.add_argument("workflow", help="path to n8n workflow JSON")
    audit.add_argument(
        "--strict-custom",
        action="store_true",
        help="treat unreviewed community/custom nodes as audit errors",
    )

    simulate = commands.add_parser("simulate", help="run a canonical workflow offline")
    simulate.add_argument("workflow", help="path to canonical workflow JSON")
    simulate.add_argument(
        "--input-file", help="optional JSON data passed to the workflow start node"
    )
    simulate.add_argument(
        "--max-steps", type=int, default=500, help="execution step cap (default: 500, max: 5000)"
    )

    history = commands.add_parser("history", help="show recent local simulation records")
    history.add_argument("--limit", type=int, default=50, help="number of records (1-1000)")
    return parser


def _run_validate(args: argparse.Namespace) -> int:
    report = validate_canonical(_load_json(args.workflow))
    _print_json(report)
    return 0 if report["valid"] else 2


def _run_convert(args: argparse.Namespace) -> int:
    result = adapt_v07_workflow(_load_json(args.workflow), name=args.name)
    report = result.report()
    if not result.valid:
        _print_json({"converted": False, **report}, sys.stderr)
        return 2
    try:
        _write_json(args.output, result.workflow, force=args.force)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote canonical workflow to {args.output}", file=sys.stderr)
    if result.diagnostics:
        _print_json({"diagnostics": [item.as_dict() for item in result.diagnostics]}, sys.stderr)
    return 0


def _run_audit(args: argparse.Namespace) -> int:
    report = audit_n8n_workflow(_load_json(args.workflow), strict_custom=args.strict_custom)
    _print_json(report)
    return 0 if report["valid"] else 2


def _run_simulate(args: argparse.Namespace) -> int:
    workflow = _load_json(args.workflow)
    input_data = _load_json(args.input_file) if args.input_file else None
    result = simulate_workflow(workflow, input_data=input_data, max_steps=args.max_steps)
    _print_json(result)
    if result.get("status") == "invalid":
        return 2
    return 0 if result.get("status") == "completed" else 1


def _run_history(args: argparse.Namespace) -> int:
    _print_json(execution_history(args.limit))
    return 0


_HANDLERS = {
    "validate": _run_validate,
    "convert": _run_convert,
    "audit-n8n": _run_audit,
    "simulate": _run_simulate,
    "history": _run_history,
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _HANDLERS[args.command](args)
    except (ValueError, WorkflowSafetyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
