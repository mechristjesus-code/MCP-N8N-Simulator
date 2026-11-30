"""Private, local execution-state journal for the simulator control plane.

This module records lifecycle metadata only. It does not run, pause, resume, or
terminate a workflow worker. All execution remains offline simulation.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import stat
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

DEFAULT_STORE = Path(__file__).resolve().parents[1] / "storage" / "execution-control" / "records.json"
MAX_STORE_BYTES = 4 * 1024 * 1024
MAX_RECORDS = 500
MAX_EVENTS = 100
STATUSES = frozenset({
    "queued", "running", "paused", "cancel_requested", "cancelled",
    "completed", "failed", "interrupted",
})
_TRANSITIONS = {
    "queued": frozenset({"running", "cancelled"}),
    "running": frozenset({"paused", "completed", "failed", "cancel_requested", "interrupted"}),
    "paused": frozenset({"running", "cancelled"}),
    "cancel_requested": frozenset({"cancelled", "interrupted"}),
    "failed": frozenset({"queued", "cancelled"}),
    "interrupted": frozenset({"queued", "cancelled"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
}
_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I)
_WORKFLOW_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_REASON_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")


class ExecutionJournalError(ValueError):
    """Raised when an execution-state operation is unsafe or invalid."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _copy(value: object) -> object:
    return json.loads(json.dumps(value, ensure_ascii=False))


class ExecutionJournal:
    """Atomic, versioned metadata journal protected by a private file lock."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_STORE
        self.directory = self.path.parent
        self.lock_path = self.path.with_name(self.path.name + ".lock")

    def _ensure_directory(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        info = self.directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise ExecutionJournalError("execution journal directory must be a real directory")
        if info.st_mode & 0o077:
            raise ExecutionJournalError("execution journal directory permissions must be 700")

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self._ensure_directory()
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(self.lock_path, flags, 0o600)
        except OSError as exc:
            raise ExecutionJournalError("cannot safely open execution journal lock") from exc
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
                raise ExecutionJournalError("execution journal lock must be a private regular file")
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
            finally:
                os.close(descriptor)

    @staticmethod
    def _validate_document(document: object) -> dict:
        if not isinstance(document, dict) or document.get("schema_version") != 1:
            raise ExecutionJournalError("execution journal schema is invalid")
        records = document.get("records")
        if not isinstance(records, list) or len(records) > MAX_RECORDS:
            raise ExecutionJournalError("execution journal record list is invalid or exceeds its limit")
        seen: set[str] = set()
        for record in records:
            if not isinstance(record, dict):
                raise ExecutionJournalError("execution journal contains an invalid record")
            execution_id = record.get("id")
            workflow_id = record.get("workflow_id")
            state = record.get("state")
            version = record.get("version")
            events = record.get("events")
            if not isinstance(execution_id, str) or not _ID.fullmatch(execution_id):
                raise ExecutionJournalError("execution journal contains an invalid execution ID")
            if execution_id in seen:
                raise ExecutionJournalError("execution journal contains duplicate execution IDs")
            seen.add(execution_id)
            if not isinstance(workflow_id, str) or not _WORKFLOW_ID.fullmatch(workflow_id):
                raise ExecutionJournalError("execution journal contains an invalid workflow ID")
            if not isinstance(state, str) or state not in STATUSES or isinstance(version, bool) or not isinstance(version, int) or version < 1:
                raise ExecutionJournalError("execution journal contains invalid state metadata")
            if not isinstance(events, list) or len(events) > MAX_EVENTS:
                raise ExecutionJournalError("execution journal contains an invalid event list")
            for event in events:
                if not isinstance(event, dict) or not isinstance(event.get("state"), str) or event["state"] not in STATUSES or not isinstance(event.get("at"), str):
                    raise ExecutionJournalError("execution journal contains an invalid event")
        return document

    def _load_unlocked(self) -> dict:
        try:
            info = self.path.lstat()
        except FileNotFoundError:
            return {"schema_version": 1, "records": []}
        except OSError as exc:
            raise ExecutionJournalError("cannot inspect execution journal") from exc
        if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise ExecutionJournalError("execution journal must be a regular, non-symlink file")
        if info.st_mode & 0o077:
            raise ExecutionJournalError("execution journal file permissions must be 600")
        if info.st_size > MAX_STORE_BYTES:
            raise ExecutionJournalError("execution journal exceeds the 4 MiB size limit")
        try:
            document = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ExecutionJournalError("execution journal is unreadable or malformed") from exc
        return self._validate_document(document)

    def _save_unlocked(self, document: dict) -> None:
        raw = (json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        if len(raw) > MAX_STORE_BYTES:
            raise ExecutionJournalError("execution journal would exceed the 4 MiB size limit")
        descriptor, temporary_name = tempfile.mkstemp(prefix=".records-", suffix=".tmp", dir=self.directory)
        temporary = Path(temporary_name)
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            directory_fd = os.open(self.directory, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _event(record: dict, state: str, reason_code: str | None = None) -> None:
        event = {"state": state, "at": _now()}
        if reason_code is not None:
            event["reason_code"] = reason_code
        record["events"] = (record["events"] + [event])[-MAX_EVENTS:]
        record["state"] = state
        record["updated_at"] = event["at"]
        record["version"] += 1

    def create(self, workflow_id: str) -> dict:
        if not isinstance(workflow_id, str) or not _WORKFLOW_ID.fullmatch(workflow_id.strip()):
            raise ExecutionJournalError("workflow_id must be 1-128 printable characters")
        with self._locked():
            document = self._load_unlocked()
            if len(document["records"]) >= MAX_RECORDS:
                raise ExecutionJournalError("execution journal is full; archive or review records before adding more")
            timestamp = _now()
            record = {
                "id": str(uuid.uuid4()),
                "workflow_id": workflow_id.strip(),
                "mode": "simulation",
                "state": "queued",
                "version": 1,
                "created_at": timestamp,
                "updated_at": timestamp,
                "events": [{"state": "queued", "at": timestamp}],
            }
            document["records"].append(record)
            self._save_unlocked(document)
            return _copy(record)

    def list(self, limit: int = 50) -> list[dict]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_RECORDS:
            raise ExecutionJournalError(f"limit must be an integer from 1 through {MAX_RECORDS}")
        with self._locked():
            records = self._load_unlocked()["records"]
            return _copy(sorted(records, key=lambda item: item["updated_at"], reverse=True)[:limit])

    def get(self, execution_id: str) -> dict | None:
        with self._locked():
            for record in self._load_unlocked()["records"]:
                if record["id"] == execution_id:
                    return _copy(record)
        return None

    def transition(
        self,
        execution_id: str,
        target: str,
        *,
        expected_version: int | None = None,
        reason_code: str | None = None,
    ) -> dict:
        if not isinstance(target, str) or target not in STATUSES:
            raise ExecutionJournalError("unknown execution state")
        if reason_code is not None and (
            target not in {"failed", "interrupted", "cancel_requested"}
            or not isinstance(reason_code, str)
            or not _REASON_CODE.fullmatch(reason_code)
        ):
            raise ExecutionJournalError("reason_code is only allowed as a short uppercase code for failure or recovery states")
        with self._locked():
            document = self._load_unlocked()
            record = next((item for item in document["records"] if item["id"] == execution_id), None)
            if record is None:
                raise ExecutionJournalError("execution record was not found")
            if expected_version is not None and (
                isinstance(expected_version, bool)
                or not isinstance(expected_version, int)
                or record["version"] != expected_version
            ):
                raise ExecutionJournalError("execution record version conflict; refresh before retrying")
            if target not in _TRANSITIONS[record["state"]]:
                raise ExecutionJournalError(f"transition from {record['state']} to {target} is not allowed")
            if target in {"failed", "interrupted"} and reason_code is None:
                reason_code = "EXECUTION_FAILED" if target == "failed" else "PROCESS_RESTARTED"
            self._event(record, target, reason_code)
            self._save_unlocked(document)
            return _copy(record)

    def request_cancel(self, execution_id: str, *, expected_version: int | None = None) -> dict:
        current = self.get(execution_id)
        if current is None:
            raise ExecutionJournalError("execution record was not found")
        target = "cancel_requested" if current["state"] == "running" else "cancelled"
        version = current["version"] if expected_version is None else expected_version
        return self.transition(execution_id, target, expected_version=version)

    def recover_interrupted(self) -> list[dict]:
        """Explicitly mark stale running records interrupted; never auto-resume them."""
        changed = []
        with self._locked():
            document = self._load_unlocked()
            for record in document["records"]:
                if record["state"] in {"running", "cancel_requested"}:
                    self._event(record, "interrupted", "PROCESS_RESTARTED")
                    changed.append(_copy(record))
            if changed:
                self._save_unlocked(document)
        return changed
