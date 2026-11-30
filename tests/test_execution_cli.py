from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from engine.execution_cli import main


class ExecutionControlCliTests(unittest.TestCase):
    def invoke(self, argv: list[str]) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_create_list_transition_and_restart_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            store = str(Path(directory) / "records.json")
            code, output, error = self.invoke(["--store", store, "create", "--workflow-id", "cli-demo"])
            self.assertEqual(code, 0, error)
            record = json.loads(output)
            self.assertEqual(record["state"], "queued")
            execution_id = record["id"]

            code, output, error = self.invoke([
                "--store", store, "transition", execution_id, "--to", "running",
                "--expected-version", "1",
            ])
            self.assertEqual(code, 0, error)
            self.assertEqual(json.loads(output)["state"], "running")

            code, output, error = self.invoke(["--store", store, "recover-interrupted"])
            self.assertEqual(code, 0, error)
            self.assertEqual(json.loads(output)["recovered"][0]["state"], "interrupted")

            code, output, error = self.invoke(["--store", store, "list", "--limit", "10"])
            self.assertEqual(code, 0, error)
            self.assertEqual(json.loads(output)["records"][0]["state"], "interrupted")

    def test_stale_cli_transition_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as directory:
            store = str(Path(directory) / "records.json")
            _, output, _ = self.invoke(["--store", store, "create", "--workflow-id", "stale-demo"])
            execution_id = json.loads(output)["id"]
            self.invoke(["--store", store, "transition", execution_id, "--to", "running"])
            code, _, error = self.invoke([
                "--store", store, "transition", execution_id, "--to", "paused",
                "--expected-version", "1",
            ])
            self.assertEqual(code, 2)
            self.assertIn("version conflict", error)


if __name__ == "__main__":
    unittest.main()
