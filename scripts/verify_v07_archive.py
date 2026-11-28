#!/usr/bin/env python3
"""Verify, inspect and safely extract the recovered v0.7 source archive.

The default expectation is the exact archive recorded in releases/v0.7/README.md:
35 files, 32,177 bytes and SHA-256
311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881.

Use --describe to inventory an arbitrary archive without enforcing those values.
This script never pushes to a remote.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.v07_archive import (  # noqa: E402
    EXPECTED_FILES,
    EXPECTED_SHA256,
    EXPECTED_SIZE,
    extract_archive,
    inspect_archive,
)

EXIT_BY_CHECK = {
    "exists": 1,
    "zip_open": 1,
    "zip_integrity": 1,
    "sha256": 2,
    "size": 3,
    "file_count": 4,
    "manifest": 4,
    "paths_safe": 5,
    "no_symlinks": 5,
    "no_cache_artifacts": 5,
    "unique_names": 5,
    "member_limit": 5,
    "size_limits": 5,
    "target_available": 6,
}


def print_report(report) -> None:
    print(f"archive: {report.path}")
    print(f"sha256:  {report.sha256 or '(not read)'}")
    print(f"size:    {report.size if report.size is not None else '(not read)'} bytes")
    print()
    for check in report.checks:
        status = "PASS" if check.ok else "FAIL"
        detail = f"  {check.detail}" if check.detail else ""
        print(f"[{status}] {check.name}{detail}")
    if report.missing:
        print(f"\nmissing files: {', '.join(report.missing)}")
    if report.extra:
        print(f"extra files:   {', '.join(report.extra)}")
    if report.extracted_to:
        print(f"\nextracted to: {report.extracted_to}")
    print(f"\nRESULT: {'OK' if report.ok else 'FAILED'}")


def exit_code_for(report) -> int:
    for check in report.failures():
        return EXIT_BY_CHECK.get(check.name, 1)
    return 0


def run_tests(target: Path) -> int:
    print("\nRunning recovered v0.7 tests...")
    completed = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(target),
    )
    return completed.returncode


def create_commit(target: Path, assume_yes: bool) -> int:
    try:
        relative = target.relative_to(ROOT)
    except ValueError:
        print("ERROR: target is outside the repository; no commit was created.")
        return 1
    status = subprocess.run(
        ["git", "status", "--porcelain", str(relative)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if status.returncode != 0:
        print("ERROR: not a git checkout; no commit was created.")
        return 1
    if not status.stdout.strip():
        print("\nNo changes under the target path; nothing to commit.")
        return 0

    if not assume_yes:
        try:
            answer = input("\nCreate a local Git commit for the v0.7 source? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in {"y", "yes"}:
            print("No commit was created.")
            return 0

    add = subprocess.run(["git", "add", str(relative)], cwd=str(ROOT))
    if add.returncode != 0:
        print("ERROR: git add failed.")
        return 1
    commit = subprocess.run(
        ["git", "commit", "-m", "Add recovered v0.7 visual editor and MCP source"],
        cwd=str(ROOT),
    )
    if commit.returncode != 0:
        print("ERROR: git commit failed.")
        return 1
    print("Local commit created. No push was performed.")
    print("Push explicitly when ready: git push origin <branch>")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify and extract the recovered v0.7 source archive (never pushes)."
    )
    parser.add_argument("archive", help="path to MCP-N8N-Simulator-v0.7-source.zip")
    parser.add_argument(
        "--target",
        default=str(ROOT / "releases" / "v0.7" / "project"),
        help="extraction directory (default: releases/v0.7/project)",
    )
    parser.add_argument("--dry-run", action="store_true", help="verify only; write nothing")
    parser.add_argument(
        "--force",
        action="store_true",
        help="back up an existing non-empty target instead of refusing",
    )
    parser.add_argument(
        "--describe",
        action="store_true",
        help="inventory an arbitrary archive without enforcing the v0.7 pins",
    )
    parser.add_argument("--run-tests", action="store_true", help="run recovered tests after extraction")
    parser.add_argument("--commit", action="store_true", help="create a local commit (never pushes)")
    parser.add_argument("--yes", action="store_true", help="skip the commit confirmation prompt")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--report", help="write the JSON report to this path")
    args = parser.parse_args(argv)

    archive = Path(args.archive).expanduser()
    target = Path(args.target).expanduser()

    if args.describe:
        report = inspect_archive(
            archive,
            expected_sha256=None,
            expected_size=None,
            expected_files=None,
        )
    else:
        report = extract_archive(
            archive,
            target,
            force=args.force,
            dry_run=args.dry_run,
        )

    if args.report:
        Path(args.report).write_text(
            json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8"
        )

    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        print_report(report)
        if args.describe and report.ok:
            print("\nInventory:")
            for name in report.files:
                print(f"  {name}")

    if not report.ok:
        return exit_code_for(report)

    if args.describe:
        return 0

    if args.run_tests:
        code = run_tests(target)
        if code != 0:
            print("\nRESULT: extraction succeeded but the recovered tests failed.")
            return 7

    if args.commit and not args.dry_run:
        code = create_commit(target, args.yes)
        if code != 0:
            return code

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
