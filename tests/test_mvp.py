from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import cli, simulator

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "workflows" / "examples" / "greeting.json"


def canonical_workflow() -> dict:
    return {
        "schema_version": "1.0",
        "id": "test-workflow",
        "name": "Test workflow",
        "start": "start",
        "nodes": [
            {"id": "start", "type": "trigger", "params": {"payload": {"from": "workflow"}}},
            {"id": "finish", "type": "set", "params": {"values": {"done": True}}},
        ],
        "connections": {"start": [{"to": "finish"}]},
    }


class SimulatorFacadeTests(unittest.TestCase):
    def run_with_temp_history(self, workflow: dict, **kwargs) -> dict:
        runtime = simulator._load_v09_runtime()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runtime, "HISTORY", Path(directory) / "history.jsonl"):
                result = simulator.simulate_workflow(workflow, **kwargs)
                self.assertEqual(len(simulator.execution_history()), 1)
                return result

    def test_canonical_workflow_runs_in_simulation(self):
        result = self.run_with_temp_history(canonical_workflow())
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["mode"], "simulation")
        self.assertTrue(result["outputs"]["finish"]["done"])

    def test_explicit_input_overrides_trigger_payload(self):
        result = self.run_with_temp_history(
            canonical_workflow(), input_data={"from": "cli"}
        )
        self.assertEqual(result["outputs"]["start"], {"from": "cli"})

    def test_invalid_workflow_is_not_executed_or_saved(self):
        workflow = canonical_workflow()
        workflow["start"] = "missing"
        result = simulator.simulate_workflow(workflow)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("start" in error for error in result["errors"]))

    def test_secret_key_is_refused_without_echoing_value(self):
        workflow = canonical_workflow()
        workflow["nodes"][0]["params"]["apiKey"] = "do-not-print-this"
        with self.assertRaises(simulator.WorkflowSafetyError) as caught:
            simulator.simulate_workflow(workflow)
        self.assertIn("apiKey", str(caught.exception))
        self.assertNotIn("do-not-print-this", str(caught.exception))

    def test_credential_url_is_refused(self):
        workflow = canonical_workflow()
        workflow["nodes"][0]["params"]["endpoint"] = "https://user:pass@example.test/path"
        with self.assertRaises(simulator.WorkflowSafetyError):
            simulator.simulate_workflow(workflow)

    def test_credential_pattern_in_free_text_is_refused_without_echoing_value(self):
        workflow = canonical_workflow()
        workflow["nodes"][0]["params"]["description"] = (
            "Authorization: Bearer verySensitiveValue123"
        )
        with self.assertRaises(simulator.WorkflowSafetyError) as caught:
            simulator.simulate_workflow(workflow)
        self.assertIn("description", str(caught.exception))
        self.assertNotIn("verySensitiveValue123", str(caught.exception))

    def test_sensitive_query_parameter_in_embedded_url_is_refused(self):
        workflow = canonical_workflow()
        workflow["nodes"][0]["params"]["description"] = (
            "send to https://example.test/hook?page=1&access_token=private-value"
        )
        with self.assertRaises(simulator.WorkflowSafetyError) as caught:
            simulator.simulate_workflow(workflow)
        self.assertIn("description", str(caught.exception))
        self.assertNotIn("private-value", str(caught.exception))

    def test_benign_url_query_parameter_is_allowed(self):
        workflow = canonical_workflow()
        workflow["nodes"][0]["params"]["endpoint"] = "https://example.test/items?page=2"
        result = self.run_with_temp_history(workflow)
        self.assertEqual(result["status"], "completed")

    def test_simulated_http_and_mcp_nodes_report_no_network(self):
        workflow = {
            "schema_version": "1.0",
            "id": "offline-nodes",
            "name": "Offline nodes",
            "start": "start",
            "nodes": [
                {"id": "start", "type": "trigger", "params": {}},
                {"id": "http", "type": "http_mock", "params": {"status": 200}},
                {"id": "mcp", "type": "mcp_tool", "params": {"server": "demo", "tool": "ping"}},
            ],
            "connections": {"start": [{"to": "http"}], "http": [{"to": "mcp"}]},
        }
        result = self.run_with_temp_history(workflow)
        self.assertEqual(result["status"], "completed")
        self.assertFalse(result["outputs"]["http"]["network_used"])
        self.assertFalse(result["outputs"]["mcp"]["network_used"])

    def test_step_limit_is_bounded(self):
        with self.assertRaises(ValueError):
            simulator.simulate_workflow(canonical_workflow(), max_steps=5001)


class CliTests(unittest.TestCase):
    def invoke(self, argv: list[str]) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_validate_command_reports_valid_document(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "workflow.json"
            source.write_text(json.dumps(canonical_workflow()), encoding="utf-8")
            code, output, _ = self.invoke(["validate", str(source)])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(output)["valid"])

    def test_convert_command_writes_canonical_workflow(self):
        editor_document = {
            "name": "Editor example",
            "nodes": [
                {"id": "start", "type": "manual_trigger", "params": {"payload": {}}},
                {"id": "set", "type": "transform", "params": {"values": {"ready": True}}},
            ],
            "connections": {"start": ["set"]},
        }
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "editor.json"
            output = Path(directory) / "canonical.json"
            source.write_text(json.dumps(editor_document), encoding="utf-8")
            code, _, _ = self.invoke(["convert", str(source), "--output", str(output)])
            converted = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(converted["schema_version"], "1.0")
        self.assertEqual(converted["nodes"][1]["params"]["values"]["ready"], True)

    def test_convert_refuses_to_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "editor.json"
            output = Path(directory) / "canonical.json"
            source.write_text(
                json.dumps(
                    {
                        "name": "Valid editor workflow",
                        "nodes": [{"id": "start", "type": "manual_trigger", "params": {}}],
                        "connections": {},
                    }
                ),
                encoding="utf-8",
            )
            output.write_text("preserve", encoding="utf-8")
            code, _, error = self.invoke(["convert", str(source), "-o", str(output)])
            self.assertEqual(output.read_text(encoding="utf-8"), "preserve")
        self.assertEqual(code, 2)
        self.assertIn("refusing to overwrite", error)

    def test_simulate_command_runs_sample_offline(self):
        runtime = simulator._load_v09_runtime()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runtime, "HISTORY", Path(directory) / "history.jsonl"):
                code, output, _ = self.invoke(["simulate", str(EXAMPLE)])
        result = json.loads(output)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["mode"], "simulation")

    def test_simulate_invalid_workflow_returns_validation_exit_code(self):
        workflow = canonical_workflow()
        workflow["start"] = "missing"
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "invalid.json"
            source.write_text(json.dumps(workflow), encoding="utf-8")
            code, output, _ = self.invoke(["simulate", str(source)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output)["status"], "invalid")

    def test_audit_command_supports_strict_custom_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "n8n.json"
            source.write_text(
                json.dumps({"nodes": [{"name": "vendor", "type": "n8n-nodes-acme.crm"}]}),
                encoding="utf-8",
            )
            code, output, _ = self.invoke(["audit-n8n", str(source), "--strict-custom"])
        report = json.loads(output)
        self.assertEqual(code, 2)
        self.assertFalse(report["valid"])
        self.assertEqual(report["summary"]["custom_unverified"], 1)


if __name__ == "__main__":
    unittest.main()
