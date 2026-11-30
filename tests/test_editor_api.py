from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from engine.editor_api import MAX_REQUEST_BYTES, process_api_request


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


if __name__ == "__main__":
    unittest.main()
