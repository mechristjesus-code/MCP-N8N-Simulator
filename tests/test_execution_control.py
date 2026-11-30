from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from engine.execution_control import ExecutionJournal, ExecutionJournalError


class ExecutionJournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "private"
        self.path = self.directory / "records.json"
        self.journal = ExecutionJournal(self.path)

    def test_lifecycle_transitions_and_optimistic_versioning(self):
        created = self.journal.create("demo-workflow")
        self.assertEqual(created["state"], "queued")
        started = self.journal.transition(created["id"], "running", expected_version=1)
        self.assertEqual(started["version"], 2)
        paused = self.journal.transition(created["id"], "paused", expected_version=2)
        resumed = self.journal.transition(created["id"], "running", expected_version=3)
        cancel_requested = self.journal.request_cancel(created["id"], expected_version=4)
        self.assertEqual(cancel_requested["state"], "cancel_requested")
        cancelled = self.journal.transition(created["id"], "cancelled", expected_version=5)
        self.assertEqual(cancelled["state"], "cancelled")
        self.assertEqual(len(cancelled["events"]), 6)
        with self.assertRaisesRegex(ExecutionJournalError, "version conflict"):
            self.journal.transition(created["id"], "queued", expected_version=1)

    def test_invalid_transitions_and_terminal_states_are_rejected(self):
        record = self.journal.create("terminal-check")
        with self.assertRaisesRegex(ExecutionJournalError, "not allowed"):
            self.journal.transition(record["id"], "completed")
        running = self.journal.transition(record["id"], "running")
        completed = self.journal.transition(record["id"], "completed", expected_version=running["version"])
        with self.assertRaisesRegex(ExecutionJournalError, "not allowed"):
            self.journal.transition(record["id"], "queued", expected_version=completed["version"])

    def test_recovery_marks_running_records_interrupted_without_auto_resume(self):
        record = self.journal.create("restart-check")
        self.journal.transition(record["id"], "running")
        restarted = ExecutionJournal(self.path)
        recovered = restarted.recover_interrupted()
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["state"], "interrupted")
        self.assertEqual(recovered[0]["events"][-1]["reason_code"], "PROCESS_RESTARTED")
        self.assertEqual(restarted.get(record["id"])["state"], "interrupted")

    def test_records_persist_and_never_store_workflow_payloads(self):
        record = self.journal.create("workflow-42")
        self.assertEqual(ExecutionJournal(self.path).get(record["id"])["workflow_id"], "workflow-42")
        raw = self.path.read_text(encoding="utf-8")
        self.assertNotIn("payload", raw)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode), 0o700)

    def test_malformed_or_symlink_journal_is_refused(self):
        self.journal.create("safe")
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ExecutionJournalError, "malformed"):
            self.journal.list()

        target = self.directory / "target.json"
        target.write_text(json.dumps({"schema_version": 1, "records": []}), encoding="utf-8")
        self.path.unlink()
        self.path.symlink_to(target)
        with self.assertRaisesRegex(ExecutionJournalError, "non-symlink"):
            self.journal.list()

    def test_permissive_directory_is_refused_not_silently_chmodded(self):
        self.directory.mkdir(mode=0o755)
        os.chmod(self.directory, 0o755)
        with self.assertRaisesRegex(ExecutionJournalError, "permissions must be 700"):
            self.journal.create("permission-check")
        self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode), 0o755)

    def test_invalid_ids_limits_and_reason_codes_are_rejected(self):
        with self.assertRaises(ExecutionJournalError):
            self.journal.create("../workflow")
        with self.assertRaises(ExecutionJournalError):
            self.journal.list(0)
        record = self.journal.create("failure-check")
        running = self.journal.transition(record["id"], "running")
        with self.assertRaises(ExecutionJournalError):
            self.journal.transition(record["id"], "failed", expected_version=running["version"], reason_code="bad code")


if __name__ == "__main__":
    unittest.main()
