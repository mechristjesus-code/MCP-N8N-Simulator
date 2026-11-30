from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from engine.execution_control import ExecutionJournal
from engine.worker_runtime import LocalWorkerManager, WorkerError


def workflow():
    return {
        "schema_version": "1.0",
        "id": "worker-demo",
        "name": "Worker demo",
        "start": "start",
        "nodes": [
            {"id": "start", "type": "trigger", "params": {}},
            {"id": "set", "type": "set", "params": {"values": {"done": True}}},
        ],
        "connections": {"start": [{"to": "set"}]},
    }


class LocalWorkerManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.journal = ExecutionJournal(root / "journal" / "records.json")
        self.manager = LocalWorkerManager(self.journal, root / "checkpoints")

    def wait_state(self, execution_id, states, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            record = self.journal.get(execution_id)
            if record and record["state"] in states:
                return record
            time.sleep(0.02)
        self.fail(f"execution did not reach one of {states}: {self.journal.get(execution_id)}")

    def test_worker_executes_and_persists_node_checkpoints(self):
        record = self.manager.start(workflow(), input_data={"seed": 1})
        finished = self.wait_state(record["id"], {"completed"})
        details = self.manager.get_execution(record["id"])
        self.assertEqual(finished["state"], "completed")
        self.assertEqual(details["checkpoint"]["outputs"]["set"]["done"], True)
        self.assertEqual(details["checkpoint"]["status"], "completed")
        self.assertEqual(details["checkpoint"]["trace"][-1]["node"], "set")

    def test_pause_resume_and_cancel_signal_real_worker_thread(self):
        entered = threading.Event()
        release = threading.Event()

        def slow_execute(node, inputs, mode):
            entered.set()
            release.wait(2)
            return {"released": True}

        manager = LocalWorkerManager(self.journal, self.manager.checkpoint_dir, execute_node=slow_execute)
        record = manager.start(workflow())
        self.assertTrue(entered.wait(2))
        manager.pause(record["id"])
        release.set()
        paused = self.wait_state(record["id"], {"paused", "completed"})
        self.assertEqual(paused["state"], "paused")
        manager.resume(record["id"])
        self.wait_state(record["id"], {"completed"})

        entered.clear()
        release.clear()
        second = manager.start(workflow())
        self.assertTrue(entered.wait(2))
        manager.cancel(second["id"])
        release.set()
        cancelled = self.wait_state(second["id"], {"cancelled"})
        self.assertEqual(cancelled["state"], "cancelled")

    def test_restart_recovery_requires_explicit_resume(self):
        record = self.journal.create("worker-demo")
        checkpoint = {
            "schema_version": 1,
            "execution_id": record["id"],
            "workflow": workflow(),
            "input_data": None,
            "max_steps": 500,
            "queue": [["start", {}]],
            "outputs": {},
            "trace": [],
            "scheduled": [],
            "steps": 0,
            "status": "running",
        }
        self.manager._save_checkpoint(record["id"], checkpoint)
        self.journal.transition(record["id"], "running")
        recovered = self.manager.recover_interrupted()
        self.assertEqual(recovered[0]["state"], "interrupted")
        self.assertEqual(self.journal.get(record["id"])["state"], "interrupted")
        self.manager.resume(record["id"])
        self.wait_state(record["id"], {"completed"})

    def test_recovery_marks_stale_queued_records_interrupted(self):
        record = self.journal.create("queued-after-restart")
        checkpoint = {
            "schema_version": 1,
            "execution_id": record["id"],
            "workflow": workflow(),
            "input_data": None,
            "max_steps": 500,
            "queue": [["start", {}]],
            "outputs": {},
            "trace": [],
            "scheduled": [],
            "steps": 0,
            "status": "queued",
        }
        self.manager._save_checkpoint(record["id"], checkpoint)
        recovered = self.manager.recover_interrupted()
        self.assertEqual(recovered[0]["state"], "interrupted")
        self.assertEqual(recovered[0]["events"][-1]["reason_code"], "PROCESS_RESTARTED")

    def test_active_worker_limit_is_bounded(self):
        entered = threading.Event()
        release = threading.Event()

        def blocking_execute(node, inputs, mode):
            entered.set()
            release.wait(10)
            return {"ok": True}

        manager = LocalWorkerManager(self.journal, self.manager.checkpoint_dir, execute_node=blocking_execute)
        first = manager.start(workflow())
        second = manager.start(workflow())
        self.assertTrue(entered.wait(2))
        with self.assertRaisesRegex(WorkerError, "worker limit reached"):
            manager.start(workflow())
        release.set()
        self.wait_state(first["id"], {"completed"})
        self.wait_state(second["id"], {"completed"})

    def test_secret_bearing_workflows_are_rejected_before_checkpointing(self):
        unsafe = workflow()
        unsafe["nodes"][0]["params"]["api_token"] = "not-for-storage"
        with self.assertRaisesRegex(WorkerError, "secret-bearing"):
            self.manager.start(unsafe)
        self.assertEqual(self.journal.list(), [])

    def test_checkpoint_files_are_private(self):
        record = self.manager.start(workflow())
        self.wait_state(record["id"], {"completed"})
        mode = self.manager._checkpoint_path(record["id"]).stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
