"""Verification and safe extraction for the recovered v0.7 source archive.

The archive is treated as untrusted input. Every check is read-only until a
report is clean; extraction then writes to a temporary directory, verifies the
resulting manifest, and only then moves it into place. No network access.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

EXPECTED_SHA256 = "311756e64fa13c3626ee5176eb928e710125b401e3d85c273778467169926881"
EXPECTED_SIZE = 32177
EXPECTED_FILE_COUNT = 35

EXPECTED_FILES = frozenset(
    {
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        ".github/ISSUE_TEMPLATE/feature_request.yml",
        ".github/workflows/tests.yml",
        ".gitignore",
        "CONTRIBUTING.md",
        "LICENSE",
        "README.md",
        "SECURITY.md",
        "VERSION",
        "cli.py",
        "engine/__init__.py",
        "engine/n8n_import.py",
        "engine/nodes.py",
        "engine/store.py",
        "engine/workflow.py",
        "install.sh",
        "mcp/__init__.py",
        "mcp/client.py",
        "mcp/server.py",
        "pyproject.toml",
        "storage/registry/mcp_servers.example.json",
        "tests/test_v02.py",
        "tests/test_v04_persistence.py",
        "tests/test_v05_mcp_client.py",
        "tests/test_v06_web_approval.py",
        "tests/test_v06_workflow_mcp.py",
        "tests/test_v07_nodes_import.py",
        "tests/test_workflow.py",
        "web/README.md",
        "web/index.html",
        "webapp/__init__.py",
        "webapp/server.py",
        "workflows/examples/basic.json",
        "workflows/examples/branch.json",
        "workflows/examples/mcp_tool_demo.json",
    }
)

MAX_UNCOMPRESSED_BYTES = 5 * 1024 * 1024
MAX_COMPRESSION_RATIO = 200
MAX_MEMBERS = 500

_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str = ""

    def as_dict(self) -> dict:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass
class ArchiveReport:
    path: str
    checks: list[Check] = field(default_factory=list)
    sha256: str | None = None
    size: int | None = None
    files: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)
    prefix: str | None = None
    extracted_to: str | None = None

    @property
    def ok(self) -> bool:
        return bool(self.checks) and all(check.ok for check in self.checks)

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append(Check(name, ok, detail))

    def failures(self) -> list[Check]:
        return [check for check in self.checks if not check.ok]

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "ok": self.ok,
            "sha256": self.sha256,
            "size": self.size,
            "file_count": len(self.files),
            "prefix": self.prefix,
            "missing": self.missing,
            "extra": self.extra,
            "extracted_to": self.extracted_to,
            "checks": [check.as_dict() for check in self.checks],
        }


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_member(name: str) -> bool:
    if not name or "\x00" in name or "\\" in name:
        return False
    if name.startswith("/") or _DRIVE_PREFIX.match(name):
        return False
    path = PurePosixPath(name)
    if path.is_absolute():
        return False
    for part in path.parts:
        if part in ("..", "."):
            return False
    return True


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = info.external_attr >> 16
    return stat.S_ISLNK(mode)


def _common_prefix(names: list[str]) -> str | None:
    if not names:
        return None
    parts = [PurePosixPath(name).parts for name in names]
    if any(len(part) < 2 for part in parts):
        return None
    first = parts[0][0]
    if all(part[0] == first for part in parts):
        return first + "/"
    return None


def inspect_archive(
    path: str | Path,
    *,
    expected_sha256: str | None = EXPECTED_SHA256,
    expected_size: int | None = EXPECTED_SIZE,
    expected_files: frozenset[str] | set[str] | None = EXPECTED_FILES,
    max_uncompressed: int = MAX_UNCOMPRESSED_BYTES,
    max_ratio: int = MAX_COMPRESSION_RATIO,
) -> ArchiveReport:
    """Run every read-only check against an archive and return a report."""
    archive = Path(path)
    report = ArchiveReport(path=str(archive))

    if not archive.is_file():
        report.add("exists", False, f"archive not found: {archive}")
        return report
    report.add("exists", True, str(archive))

    digest = sha256_file(archive)
    report.sha256 = digest
    if expected_sha256 is None:
        report.add("sha256", True, digest)
    else:
        report.add("sha256", digest == expected_sha256, digest)

    size = archive.stat().st_size
    report.size = size
    if expected_size is None:
        report.add("size", True, f"{size} bytes (no expected size)")
    else:
        report.add("size", size == expected_size, f"{size} bytes (expected {expected_size})")

    try:
        zf = zipfile.ZipFile(archive)
    except (zipfile.BadZipFile, OSError) as exc:
        report.add("zip_open", False, str(exc))
        return report

    with zf:
        try:
            bad = zf.testzip()
        except Exception as exc:  # unsupported compression, truncated member, ...
            report.add("zip_integrity", False, f"integrity check failed: {exc}")
            return report
        report.add(
            "zip_integrity",
            bad is None,
            "all members readable" if bad is None else f"corrupt member: {bad}",
        )

        infos = [info for info in zf.infolist() if not info.is_dir()]
        names = [info.filename for info in infos]

        unsafe = [name for name in names if not _safe_member(name)]
        report.add(
            "paths_safe",
            not unsafe,
            "all paths are relative" if not unsafe else f"unsafe paths: {unsafe[:5]}",
        )

        symlinks = [info.filename for info in infos if _is_symlink(info)]
        report.add(
            "no_symlinks",
            not symlinks,
            "no symlinks" if not symlinks else f"symlinks: {symlinks[:5]}",
        )

        caches = [
            name
            for name in names
            if "__pycache__" in PurePosixPath(name).parts or name.endswith(".pyc")
        ]
        report.add(
            "no_cache_artifacts",
            not caches,
            "no cache artifacts" if not caches else f"cache artifacts: {caches[:5]}",
        )

        report.add(
            "unique_names",
            len(names) == len(set(names)),
            f"{len(names)} members, {len(set(names))} unique names",
        )
        report.add(
            "member_limit",
            len(names) <= MAX_MEMBERS,
            f"{len(names)} members (limit {MAX_MEMBERS})",
        )

        total = sum(info.file_size for info in infos)
        compressed = max(1, sum(max(info.compress_size, 1) for info in infos))
        ratio = total / compressed
        report.add(
            "size_limits",
            total <= max_uncompressed and ratio <= max_ratio,
            f"uncompressed {total} bytes, ratio {ratio:.1f} (limits {max_uncompressed}, {max_ratio})",
        )

        prefix = _common_prefix(names)
        if prefix and expected_files and any(name.startswith(prefix) for name in expected_files):
            prefix = None
        report.prefix = prefix

        normalised = []
        for name in names:
            if prefix and name.startswith(prefix):
                normalised.append(name[len(prefix) :])
            else:
                normalised.append(name)
        report.files = sorted(normalised)

        if expected_files is not None:
            expected = set(expected_files)
            actual = set(normalised)
            report.missing = sorted(expected - actual)
            report.extra = sorted(actual - expected)
            report.add(
                "file_count",
                len(normalised) == len(expected),
                f"{len(normalised)} files (expected {len(expected)})",
            )
            report.add(
                "manifest",
                not report.missing and not report.extra,
                "manifest matches"
                if not report.missing and not report.extra
                else f"missing={report.missing[:5]} extra={report.extra[:5]}",
            )
        else:
            report.add("file_count", True, f"{len(normalised)} files (no expected manifest)")

    return report


def extract_archive(
    path: str | Path,
    target: str | Path,
    *,
    expected_sha256: str | None = EXPECTED_SHA256,
    expected_size: int | None = EXPECTED_SIZE,
    expected_files: frozenset[str] | set[str] | None = EXPECTED_FILES,
    force: bool = False,
    dry_run: bool = False,
) -> ArchiveReport:
    """Verify an archive and extract it into ``target`` only when every check passes."""
    report = inspect_archive(
        path,
        expected_sha256=expected_sha256,
        expected_size=expected_size,
        expected_files=expected_files,
    )
    if not report.ok:
        return report

    destination = Path(target)
    if destination.exists() and destination.is_dir() and any(destination.iterdir()):
        if not force:
            report.add(
                "target_available",
                False,
                f"target already contains files: {destination} (use --force to back it up)",
            )
            return report
    report.add("target_available", True, str(destination))

    if dry_run:
        report.add("dry_run", True, "verification only; nothing was written")
        return report

    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=".v07-extract-", dir=str(destination.parent)))
    try:
        with zipfile.ZipFile(path) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                relative = info.filename
                if report.prefix and relative.startswith(report.prefix):
                    relative = relative[len(report.prefix) :]
                member = PurePosixPath(relative)
                if not _safe_member(relative) or member.is_absolute():
                    report.add("extract_paths", False, f"refused unsafe member: {relative}")
                    return report
                output = temp_dir.joinpath(*member.parts)
                output.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as source, open(output, "wb") as handle:
                    shutil.copyfileobj(source, handle, 64 * 1024)
                mode = (info.external_attr >> 16) & 0o777
                os.chmod(output, 0o755 if mode & 0o111 else 0o644)

        written = sorted(
            str(item.relative_to(temp_dir)) for item in temp_dir.rglob("*") if item.is_file()
        )
        expected = sorted(report.files)
        report.add(
            "extracted_manifest",
            written == expected,
            f"{len(written)} files written",
        )
        if written != expected:
            return report

        if destination.exists():
            if destination.is_dir():
                if any(destination.iterdir()):
                    stamp = time.strftime("%Y%m%d-%H%M%S")
                    backup = destination.with_name(f"{destination.name}.bak-{stamp}")
                    destination.rename(backup)
                    report.add("backup_created", True, str(backup))
                else:
                    destination.rmdir()
            else:
                stamp = time.strftime("%Y%m%d-%H%M%S")
                backup = destination.with_name(f"{destination.name}.bak-{stamp}")
                destination.rename(backup)
                report.add("backup_created", True, str(backup))

        shutil.move(str(temp_dir), str(destination))
        report.extracted_to = str(destination)
        report.add("extracted", True, str(destination))
    finally:
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)

    return report
