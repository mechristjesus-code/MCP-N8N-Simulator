from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import simulator

ROOT = Path(__file__).resolve().parents[1]

try:
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters
    from engine.mcp_server import MAX_INPUT_BYTES, mcp
except ImportError:  # The regular core test suite keeps MCP an optional dependency.
    Client = None
    StdioServerParameters = None
    MAX_INPUT_BYTES = 0
    mcp = None


def canonical_workflow() -> dict:
    return {
        "schema_version": "1.0",
        "id": "mcp-test",
        "name": "MCP test workflow",
        "start": "start",
        "nodes": [
            {"id": "start", "type": "trigger", "params": {"payload": {"from": "mcp"}}},
            {"id": "finish", "type": "set", "params": {"values": {"done": True}}},
        ],
        "connections": {"start": [{"to": "finish"}]},
    }


@unittest.skipIf(Client is None, "install requirements-mcp.txt to run MCP protocol tests")
class MCPServerTests(unittest.IsolatedAsyncioTestCase):
    async def call_tool(self, name: str, arguments: dict):
        async with Client(mcp) as client:
            return await client.call_tool(name, arguments)

    @staticmethod
    def text(result) -> str:
        return "\n".join(item.text for item in result.content if hasattr(item, "text"))

    @staticmethod
    def structured(result) -> dict:
        return result.structured_content

    async def test_tools_are_discoverable_with_json_schemas_and_safety_hints(self):
        async with Client(mcp) as client:
            result = await client.list_tools()
        tools = {tool.name: tool for tool in result.tools}
        self.assertEqual(
            set(tools),
            {
                "validate_workflow",
                "audit_n8n_workflow",
                "convert_editor_workflow",
                "simulate_workflow",
                "get_execution_history",
            },
        )
        validate = tools["validate_workflow"]
        self.assertIn("workflow", validate.input_schema["properties"])
        self.assertEqual(validate.output_schema["type"], "object")
        self.assertTrue(validate.annotations.read_only_hint)
        self.assertFalse(validate.annotations.open_world_hint)

    async def test_validate_tool_returns_structured_validation_json(self):
        result = await self.call_tool("validate_workflow", {"workflow": canonical_workflow()})
        self.assertFalse(result.is_error)
        self.assertTrue(self.structured(result)["valid"])

    async def test_n8n_audit_keeps_unverified_custom_node_explicit(self):
        workflow = {
            "nodes": [{"name": "Vendor CRM", "type": "n8n-nodes-acme.crm"}],
            "connections": {},
        }
        result = await self.call_tool(
            "audit_n8n_workflow",
            {"workflow": workflow, "strict_custom": True},
        )
        report = self.structured(result)
        self.assertFalse(result.is_error)
        self.assertFalse(report["valid"])
        self.assertEqual(report["nodes"][0]["status"], "custom_unverified")

    async def test_editor_conversion_returns_canonical_workflow(self):
        editor_document = {
            "name": "Editor example",
            "nodes": [
                {"id": "start", "type": "manual_trigger", "params": {}},
                {"id": "set", "type": "transform", "params": {"values": {"ready": True}}},
            ],
            "connections": {"start": ["set"]},
        }
        result = await self.call_tool(
            "convert_editor_workflow",
            {"workflow": editor_document},
        )
        report = self.structured(result)
        self.assertFalse(result.is_error)
        self.assertTrue(report["valid"])
        self.assertEqual(report["workflow"]["schema_version"], "1.0")

    async def test_simulation_is_offline_and_history_is_bounded_local_data(self):
        runtime = simulator._load_v09_runtime()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runtime, "HISTORY", Path(directory) / "history.jsonl"):
                result = await self.call_tool(
                    "simulate_workflow",
                    {"workflow": canonical_workflow(), "input_data": {"source": "test"}},
                )
                simulation = self.structured(result)
                history = await self.call_tool("get_execution_history", {"limit": 1})
        self.assertFalse(result.is_error)
        self.assertEqual(simulation["status"], "completed")
        self.assertEqual(simulation["mode"], "simulation")
        self.assertEqual(len(self.structured(history)["records"]), 1)

    async def test_secret_bearing_input_is_rejected_without_echoing_value(self):
        workflow = canonical_workflow()
        workflow["nodes"][0]["params"]["apiKey"] = "do-not-echo-this-secret"
        result = await self.call_tool("simulate_workflow", {"workflow": workflow})
        self.assertTrue(result.is_error)
        self.assertIn("apiKey", self.text(result))
        self.assertNotIn("do-not-echo-this-secret", self.text(result))

    async def test_oversized_payload_is_rejected_before_validation(self):
        workflow = canonical_workflow()
        workflow["nodes"][0]["params"]["large"] = "x" * (MAX_INPUT_BYTES + 1)
        result = await self.call_tool("validate_workflow", {"workflow": workflow})
        self.assertTrue(result.is_error)
        self.assertIn("input limit", self.text(result))

    async def test_stdio_subprocess_responds_to_mcp_protocol_request(self):
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "engine.mcp_server"],
            env={
                "PATH": os.environ.get("PATH", ""),
                "PYTHONPATH": str(ROOT),
                "PYTHONUNBUFFERED": "1",
            },
            cwd=ROOT,
        )
        async with Client(parameters) as client:
            result = await client.call_tool(
                "validate_workflow",
                {"workflow": canonical_workflow()},
            )
        self.assertFalse(result.is_error)
        self.assertTrue(self.structured(result)["valid"])


if __name__ == "__main__":
    unittest.main()
