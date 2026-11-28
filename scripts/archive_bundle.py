#!/usr/bin/env python3
"""Preflight and safely stage checksum-pinned ZIP bundles.

The tool verifies every source and destination before creating or copying any
archive. Existing files are never overwritten. A bundle manifest can also be
published without replacing a different existing manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from typing import List, Optional, Tuple
import zipfile


class BundleError(Exception):
    """Raised when a bundle cannot be safely verified or staged."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def zip_error(path: Path) -> Optional[str]:
    try:
        with zipfile.ZipFile(path) as archive:
            bad_member = archive.testzip()
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        return f"{path.name}: unreadable ZIP ({exc})"
    if bad_member:
        return f"{path.name}: ZIP CRC failure in {bad_member}"
    return None


def read_manifest(manifest_path: Path) -> List[Tuple[str, str]]:
    entries: List[Tuple[str, str]] = []
    seen = set()
    try:
        lines = manifest_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise BundleError(f"Cannot read manifest {manifest_path}: {exc}") from exc

    for line_number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        if len(fields) != 2:
            raise BundleError(f"Manifest line {line_number} must contain SHA-256 and filename")
        digest, name = fields
        if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            raise BundleError(f"Manifest line {line_number} has an invalid SHA-256")
        if name in seen:
            raise BundleError(f"Manifest contains duplicate filename: {name}")
        if name in {".", ".."} or Path(name).name != name or "/" in name or "\\" in name:
            raise BundleError(f"Manifest filename is not a safe basename: {name}")
        if not name.lower().endswith(".zip"):
            raise BundleError(f"Manifest entry is not a ZIP archive: {name}")
        seen.add(name)
        entries.append((digest.lower(), name))

    if not entries:
        raise BundleError("Manifest contains no archive entries")
    return entries


def _check_archive(path: Path, expected_hash: str, label: str, errors: List[str]) -> None:
    if path.is_symlink():
        errors.append(f"{label}: refusing symbolic link: {path}")
        return
    if not path.is_file():
        errors.append(f"{label}: missing archive: {path}")
        return
    try:
        actual = sha256_file(path)
    except OSError as exc:
        errors.append(f"{label}: cannot read {path}: {exc}")
        return
    if actual != expected_hash:
        errors.append(f"{label}: checksum mismatch for {path.name}; expected {expected_hash}, got {actual}")
        return
    problem = zip_error(path)
    if problem:
        errors.append(f"{label}: {problem}")


def preflight_bundle(
    source_dir: Path,
    destination_dir: Path,
    manifest_path: Path,
    destination_manifest: Optional[str] = None,
) -> Tuple[List[Tuple[str, str]], List[str]]:
    """Validate all inputs and existing destinations without writing anything."""
    entries = read_manifest(manifest_path)
    errors: List[str] = []

    if destination_manifest is not None and destination_manifest in {name for _, name in entries}:
        errors.append(f"Destination manifest name conflicts with archive entry: {destination_manifest}")

    if destination_dir.is_symlink():
        errors.append(f"Refusing symbolic-link destination directory: {destination_dir}")
    elif destination_dir.exists() and not destination_dir.is_dir():
        errors.append(f"Destination is not a directory: {destination_dir}")

    for expected_hash, name in entries:
        _check_archive(source_dir / name, expected_hash, "source", errors)
        target = destination_dir / name
        if target.exists() or target.is_symlink():
            _check_archive(target, expected_hash, "destination", errors)

    if destination_manifest is not None:
        if Path(destination_manifest).name != destination_manifest or destination_manifest in {".", ".."}:
            errors.append(f"Unsafe destination manifest name: {destination_manifest}")
        else:
            manifest_target = destination_dir / destination_manifest
            if manifest_target.is_symlink():
                errors.append(f"Refusing symbolic-link manifest: {manifest_target}")
            elif manifest_target.exists():
                if not manifest_target.is_file():
                    errors.append(f"Manifest destination is not a regular file: {manifest_target}")
                else:
                    try:
                        if manifest_target.read_bytes() != manifest_path.read_bytes():
                            errors.append(f"Refusing to overwrite different manifest: {manifest_target}")
                    except OSError as exc:
                        errors.append(f"Cannot compare destination manifest {manifest_target}: {exc}")

    return entries, errors


def install_bundle(
    source_dir: Path,
    destination_dir: Path,
    manifest_path: Path,
    destination_manifest: Optional[str] = None,
) -> List[str]:
    """Preflight everything, stage verified bytes, then publish without overwrite."""
    entries, errors = preflight_bundle(source_dir, destination_dir, manifest_path, destination_manifest)
    if errors:
        raise BundleError("\n".join(errors))

    destination_dir.mkdir(parents=True, exist_ok=True)
    results: List[str] = []
    with tempfile.TemporaryDirectory(prefix=".archive-bundle-", dir=str(destination_dir)) as temp_name:
        staging = Path(temp_name)
        to_stage = []
        for expected_hash, name in entries:
            target = destination_dir / name
            if target.exists():
                results.append(f"Already verified: {name}")
                continue
            staged = staging / name
            shutil.copyfile(source_dir / name, staged)
            if sha256_file(staged) != expected_hash or zip_error(staged):
                raise BundleError(f"Staged copy failed verification: {name}")
            to_stage.append((staged, target, name))

        staged_manifest = None
        manifest_target = None
        if destination_manifest is not None:
            manifest_target = destination_dir / destination_manifest
            if not manifest_target.exists():
                staged_manifest = staging / destination_manifest
                shutil.copyfile(manifest_path, staged_manifest)

        # Hard-link publication is atomic per file and fails instead of replacing
        # a path that appeared after preflight. All bytes were staged first.
        for staged, target, name in to_stage:
            try:
                os.link(staged, target)
            except FileExistsError:
                _check_archive(target, sha256_file(staged), "destination", errors)
                if errors:
                    raise BundleError("\n".join(errors))
                results.append(f"Already present with identical bytes: {name}")
            else:
                results.append(f"Added: {name}")

        if staged_manifest is not None and manifest_target is not None:
            try:
                os.link(staged_manifest, manifest_target)
            except FileExistsError:
                if manifest_target.is_symlink() or manifest_target.read_bytes() != manifest_path.read_bytes():
                    raise BundleError(f"Refusing to overwrite different manifest: {manifest_target}")
            else:
                results.append(f"Added manifest: {destination_manifest}")

    return results


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--destination-dir", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--destination-manifest", help="Optional manifest basename to add without overwriting")
    parser.add_argument("--copy", action="store_true", help="Stage and add verified archives; default is check-only")
    args = parser.parse_args(argv)

    try:
        entries, errors = preflight_bundle(
            args.source_dir, args.destination_dir, args.manifest, args.destination_manifest
        )
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"Preflight passed for {len(entries)} archive(s).")
        if args.copy:
            for result in install_bundle(
                args.source_dir, args.destination_dir, args.manifest, args.destination_manifest
            ):
                print(result)
        else:
            print("Check-only mode; no repository files were written.")
        return 0
    except (BundleError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
