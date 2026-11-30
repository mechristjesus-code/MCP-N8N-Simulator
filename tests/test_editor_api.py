from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from engine.editor_api import MAX_REQUEST_BYTES, process_api_history, process_api_request


WORKFLOW = {
    "schema_version": "1.0",
    "id": "api-test",
    "name": "API test",
    "start": "start",
    "nodes": [{"id": "start", "name": "Start", "type": "trigger", "params": {}}],
    "connections": {},
}


def decode(response: bytes) -> dict:
    return json.loads(response.decode("utf-8"))


class EditorApiTests(unittest.TestCase):
    def test_validate_accepts_valid_canonical_workflow(self):
        status, body = process_api_request("/api/validate", json.dumps({"workflow": WORKFLOW}).encode())
        self.assertEqual(status, 200)
        self.assertTrue(decode(body)["valid"])

    def test_validate_returns_diagnostics_for_invalid_workflow(self):
        status, body = process_api_request("/api/validate", b'{"workflow":{}}')
        self.assertEqual(status, 422)
        self.assertFalse(decode(body)["valid"])

    def test_validate_rejects_unknown_request_fields(self):
        request = json.dumps({"workflow": WORKFLOW, "write_file": True}).encode()
        status, body = process_api_request("/api/validate", request)
        self.assertEqual(status, 400)
        self.assertIn("only the workflow field", decode(body)["error"])

    def test_invalid_json_and_non_object_are_rejected(self):
        for raw in (b"{", b"[]", b"\xff"):
            with self.subTest(raw=raw):
                status, _ = process_api_request("/api/validate", raw)
                self.assertEqual(status, 400)

    def test_unknown_route_and_oversized_body_are_rejected(self):
        status, _ = process_api_request("/api/unknown", b"{}")
        self.assertEqual(status, 404)
        status, _ = process_api_request("/api/validate", b"x" * (MAX_REQUEST_BYTES + 1))
        self.assertEqual(status, 413)

    def test_simulate_delegates_only_to_simulation_facade(self):
        expected = {"status": "completed", "trace": []}
        request = json.dumps({"workflow": WORKFLOW, "input_data": {"hello": "world"}, "max_steps": 17}).encode()
        with patch("engine.editor_api.simulate_workflow", return_value=expected) as simulate:
            status, body = process_api_request("/api/simulate", request)
        self.assertEqual(status, 200)
        self.assertEqual(decode(body), expected)
        simulate.assert_called_once_with(WORKFLOW, input_data={"hello": "world"}, max_steps=17)

    def test_simulate_refusal_is_returned_without_exposing_values(self):
        with patch("engine.editor_api.simulate_workflow", side_effect=ValueError("unsafe input refused")):
            status, body = process_api_request("/api/simulate", json.dumps({"workflow": WORKFLOW}).encode())
        self.assertEqual(status, 422)
        self.assertEqual(decode(body)["status"], "refused")
        self.assertNotIn("token-value", body.decode())


    def test_history_returns_newest_first_without_payloads_or_outputs(self):
        rows = [
            {
                "run_id": "older-run",
                "status": "completed",
                "mode": "simulation",
                "steps": 1,
                "outputs": {"secret": "must-not-leak"},
                "trace": [{"node": "start", "state": "completed", "attempts": 1, "error": "private detail"}],
            },
            {
                "run_id": "newer-run",
                "status": "failed",
                "mode": "simulation",
                "steps": 2,
                "outputs": {"payload": "must-not-leak"},
                "trace": [{"node": "step-2", "state": "failed", "attempts": 1, "error": "private detail"}],
            },
        ]
        with patch("engine.editor_api.execution_history", return_value=rows) as history:
            status, body = process_api_history("limit=2")
        self.assertEqual(status, 200)
        result = decode(body)
        self.assertEqual([run["run_id"] for run in result["runs"]], ["newer-run", "older-run"])
        self.assertEqual(result["runs"][0]["trace"][0], {"node": "step-2", "state": "failed", "attempts": 1})
        self.assertNotIn("outputs", body.decode())
        self.assertNotIn("private detail", body.decode())
        self.assertNotIn("must-not-leak", body.decode())
        history.assert_called_once_with(2)

    def test_history_rejects_invalid_or_ambiguous_limits(self):
        for query in ("limit=0", "limit=51", "limit=nope", "limit=1&limit=2", "other=1"):
            with self.subTest(query=query):
                status, body = process_api_history(query)
                self.assertEqual(status, 400)
                self.assertIn("error", decode(body))

    def test_history_caps_each_node_trace(self):
        rows = [{
            "run_id": "large-trace",
            "status": "completed",
            "mode": "simulation",
            "steps": 101,
            "trace": [{"node": f"node-{i}", "state": "completed"} for i in range(101)],
        }]
        with patch("engine.editor_api.execution_history", return_value=rows):
            status, body = process_api_history("limit=1")
        self.assertEqual(status, 200)
        run = decode(body)["runs"][0]
        self.assertEqual(len(run["trace"]), 100)
        self.assertTrue(run["trace_truncated"])


if __name__ == "__main__":
    unittest.main()
