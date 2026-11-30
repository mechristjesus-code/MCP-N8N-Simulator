"""CLI for the metadata-only execution lifecycle journal."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .execution_control import ExecutionJournal, ExecutionJournalError, STATUSES


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcn-executions",
        description="Inspect and update local simulation lifecycle metadata; this does not control a live worker.",
    )
    parser.add_argument("--store", type=Path, help="optional private journal file path for tests or isolated use")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="record a new queued simulation")
    create.add_argument("--workflow-id", required=True)

    listing = commands.add_parser("list", help="list recent execution records")
    listing.add_argument("--limit", type=int, default=50)

    transition = commands.add_parser("transition", help="request a valid lifecycle state transition")
    transition.add_argument("execution_id")
    transition.add_argument("--to", required=True, choices=sorted(STATUSES))
    transition.add_argument("--expected-version", type=int)
    transition.add_argument("--reason-code")

    commands.add_parser("recover-interrupted", help="mark previously running records interrupted; never resumes them")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    journal = ExecutionJournal(args.store)
    try:
        if args.command == "create":
            result = journal.create(args.workflow_id)
        elif args.command == "list":
            result = {"records": journal.list(args.limit)}
        elif args.command == "transition":
            result = journal.transition(
                args.execution_id,
                args.to,
                expected_version=args.expected_version,
                reason_code=args.reason_code,
            )
        else:
            result = {"recovered": journal.recover_interrupted()}
        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 0
    except (ExecutionJournalError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
