import importlib.util
import json
import pathlib
import unittest

from engine.canonical import to_runtime, validate_canonical
from engine.v07_adapter import adapt_v07_workflow, export_v07

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "v07"

_spec = importlib.util.spec_from_file_location(
    "v09_runtime", ROOT / "releases" / "v0.9" / "project" / "engine" / "runtime.py"
)
v09_runtime = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v09_runtime)


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def adapt(name):
    return adapt_v07_workflow(fixture(name))


def node_by_id(workflow, node_id):
    return next(node for node in workflow["nodes"] if node["id"] == node_id)


class V06DialectTests(unittest.TestCase):
    def test_real_v06_basic_workflow_converts(self):
        result = adapt("v06_basic.json")
        self.assertTrue(result.valid, result.report())
        workflow = result.workflow
        self.assertEqual(workflow["start"], "start")
        self.assertEqual(
            [node["type"] for node in workflow["nodes"]],
            ["trigger", "set", "http_mock", "set"],
        )
        self.assertEqual(
            node_by_id(workflow, "decorate")["params"],
            {"values": {"project": "MCP-N8N-Simulator", "mode": "offline"}},
        )
        self.assertIn("NODE_SEMANTICS_REDUCED", result.codes())
        self.assertTrue(validate_canonical(workflow)["valid"])

    def test_real_v06_branch_labels_become_ordered_edges(self):
        result = adapt("v06_branch.json")
        self.assertTrue(result.valid, result.report())
        edges = result.workflow["connections"]["gate"]
        self.assertEqual(
            edges,
            [{"to": "yes", "branch": "true"}, {"to": "no", "branch": "false"}],
        )
        self.assertEqual(result.workflow["nodes"][1]["type"], "if")

    def test_real_v06_mcp_tool_is_preserved_as_simulation(self):
        result = adapt("v06_mcp_tool_demo.json")
        self.assertTrue(result.valid, result.report())
        node = node_by_id(result.workflow, "mcp_echo")
        self.assertEqual(node["type"], "mcp_tool")
        self.assertEqual(node["params"]["server"], "local-demo")
        self.assertEqual(node["params"]["tool"], "echo")
        self.assertEqual(node["params"]["arguments"], {"tag": "v0.6 demo"})
        self.assertIn("MCP_SIMULATION_ONLY", result.codes())

    def test_layout_is_moved_into_ui(self):
        document = fixture("v06_basic.json")
        document["nodes"][0]["x"] = 12
        document["nodes"][0]["y"] = 34
        result = adapt_v07_workflow(document)
        self.assertEqual(result.workflow["ui"]["nodes"]["start"], {"x": 12, "y": 34})

    def test_missing_id_is_derived_from_name(self):
        document = {
            "name": "Derived",
            "start": "My Node",
            "nodes": [{"name": "My Node", "type": "manual_trigger", "params": {}}],
            "connections": {},
        }
        result = adapt_v07_workflow(document)
        self.assertTrue(result.valid, result.report())
        self.assertEqual(result.workflow["nodes"][0]["id"], "my-node")
        self.assertEqual(result.workflow["start"], "my-node")


class SafetyTests(unittest.TestCase):
    def test_secrets_are_removed_and_reported(self):
        result = adapt("v07_secrets_custom.json")
        self.assertFalse(result.valid)
        workflow = result.workflow
        lookup = node_by_id(workflow, "lookup")
        self.assertEqual(lookup["params"]["url"], "https://***@example.invalid/hook")
        self.assertNotIn("headers", lookup["params"])
        self.assertNotIn("authentication", lookup["params"])
        self.assertEqual(lookup["params"]["status"], 201)
        self.assertEqual(lookup["retry"], {"max_attempts": 5, "delay_seconds": 2.0})

        shape = node_by_id(workflow, "shape")
        self.assertEqual(shape["params"], {"values": {"route": "accepted"}})

        dumped = json.dumps(result.report())
        for secret in ("super-secret", "hunter2", "sk-live", "abc123"):
            self.assertNotIn(secret, dumped)

        for code in (
            "SECRET_PARAM_DROPPED",
            "URL_CREDENTIALS_SCRUBBED",
            "URL_QUERY_STRIPPED",
            "RETRY_CLAMPED",
            "PARAM_DROPPED_UNSUPPORTED",
            "UNSUPPORTED_NODE_TYPE",
            "EDGE_DESTINATION_UNKNOWN",
        ):
            self.assertIn(code, result.codes())

    def test_unknown_node_is_never_mapped_to_noop(self):
        document = {
            "name": "Unknown",
            "start": "start",
            "nodes": [
                {"id": "start", "type": "manual_trigger", "params": {}},
                {"id": "mystery", "type": "vendor.mystery", "params": {}},
            ],
            "connections": {"start": ["mystery"]},
        }
        result = adapt_v07_workflow(document)
        self.assertFalse(result.valid)
        self.assertEqual([node["id"] for node in result.workflow["nodes"]], ["start"])
        self.assertNotIn("noop", [node["type"] for node in result.workflow["nodes"]])
        self.assertIn("UNSUPPORTED_NODE_TYPE", result.codes())

    def test_code_node_is_rejected_with_a_specific_code(self):
        result = adapt("malformed.json")
        self.assertIn("CODE_NODE_UNSUPPORTED", result.codes())

    def test_extra_aliases_map_explicitly(self):
        document = {
            "name": "Alias",
            "start": "start",
            "nodes": [
                {"id": "start", "type": "manual_trigger", "params": {}},
                {"id": "custom", "type": "vendor.echo", "params": {}},
            ],
            "connections": {"start": ["custom"]},
        }
        result = adapt_v07_workflow(document, extra_aliases={"vendor.echo": "noop"})
        self.assertTrue(result.valid, result.report())
        self.assertEqual(result.workflow["nodes"][1]["type"], "noop")

    def test_custom_alias_cannot_bypass_code_node_refusal(self):
        document = {
            "name": "Blocked custom code",
            "start": "start",
            "nodes": [
                {"id": "start", "type": "manual_trigger", "params": {}},
                {"id": "unsafe", "type": "vendor.executeCommand", "params": {}},
            ],
            "connections": {"start": ["unsafe"]},
        }
        result = adapt_v07_workflow(
            document, extra_aliases={"vendor.executeCommand": "noop"}
        )
        self.assertFalse(result.valid)
        self.assertIn("CODE_NODE_UNSUPPORTED", result.codes())
        self.assertNotIn("unsafe", [node["id"] for node in result.workflow["nodes"]])

    def test_custom_alias_does_not_override_a_builtin_node_mapping(self):
        document = {
            "name": "Built-in mapping",
            "start": "start",
            "nodes": [{"id": "start", "type": "manual_trigger", "params": {}}],
            "connections": {},
        }
        result = adapt_v07_workflow(document, extra_aliases={"manual_trigger": "noop"})
        self.assertTrue(result.valid, result.report())
        self.assertEqual(result.workflow["nodes"][0]["type"], "trigger")

    def test_malformed_custom_alias_inputs_report_errors_without_crashing(self):
        document = {
            "name": "Invalid alias",
            "start": "start",
            "nodes": [
                {"id": "start", "type": "manual_trigger", "params": {}},
                {"id": "custom", "type": "vendor.echo", "params": {}},
            ],
            "connections": {"start": ["custom"]},
        }
        for aliases in ([], {"vendor.echo": []}):
            with self.subTest(aliases=aliases):
                result = adapt_v07_workflow(document, extra_aliases=aliases)
                self.assertFalse(result.valid)
                self.assertIn("CUSTOM_ALIAS_INVALID", result.codes())

    def test_ambiguous_normalized_custom_aliases_are_rejected(self):
        document = {
            "name": "Ambiguous alias",
            "start": "start",
            "nodes": [
                {"id": "start", "type": "manual_trigger", "params": {}},
                {"id": "custom", "type": "vendor-echo", "params": {}},
            ],
            "connections": {"start": ["custom"]},
        }
        result = adapt_v07_workflow(
            document,
            extra_aliases={"vendor-echo": "set", "vendor:echo": "noop"},
        )
        self.assertFalse(result.valid)
        self.assertIn("CUSTOM_ALIAS_INVALID", result.codes())

    def test_malformed_n8n_retry_values_do_not_crash(self):
        document = {
            "name": "Retry",
            "start": "s",
            "nodes": [
                {
                    "id": "s",
                    "type": "manual_trigger",
                    "params": {},
                    "retryOnFail": True,
                    "maxTries": 3,
                    "waitBetweenTries": "soon",
                }
            ],
            "connections": {},
        }
        result = adapt_v07_workflow(document)
        self.assertTrue(result.valid, result.report())
        self.assertEqual(
            result.workflow["nodes"][0]["retry"],
            {"max_attempts": 3, "delay_seconds": 0.0},
        )


class MalformedDocumentTests(unittest.TestCase):
    def test_duplicate_ids_and_dangling_edges_are_errors(self):
        result = adapt("malformed.json")
        self.assertFalse(result.valid)
        self.assertEqual([node["id"] for node in result.workflow["nodes"]], ["dup", "orphan"])
        self.assertEqual(result.workflow["start"], "dup")
        for code in (
            "DUPLICATE_NODE_ID",
            "START_UNKNOWN",
            "EDGE_DESTINATION_UNKNOWN",
            "RETRY_CLAMPED",
        ):
            self.assertIn(code, result.codes())

    def test_retry_is_clamped_into_range(self):
        result = adapt("malformed.json")
        self.assertEqual(
            node_by_id(result.workflow, "orphan")["retry"],
            {"max_attempts": 1, "delay_seconds": 0.0},
        )

    def test_non_object_document_rejected(self):
        result = adapt_v07_workflow([])
        self.assertFalse(result.valid)
        self.assertIsNone(result.workflow)
        self.assertEqual(result.codes(), ["DOCUMENT_NOT_OBJECT"])

    def test_empty_nodes_rejected(self):
        result = adapt_v07_workflow({"nodes": []})
        self.assertFalse(result.valid)
        self.assertEqual(result.codes(), ["NODES_INVALID"])


class N8nToleranceTests(unittest.TestCase):
    def test_nested_connections_and_branch_inference(self):
        result = adapt("n8n_export_subset.json")
        self.assertFalse(result.valid)  # the community node is unsupported
        workflow = result.workflow
        self.assertEqual(
            [node["type"] for node in workflow["nodes"]],
            ["trigger", "set", "if", "http_mock"],
        )
        self.assertEqual(
            workflow["connections"]["a3"],
            [{"to": "a4", "branch": "true"}],
        )
        self.assertEqual(workflow["ui"]["nodes"]["a4"], {"x": 660, "y": 0})
        self.assertIn("BRANCH_INFERRED", result.codes())
        self.assertEqual(
            node_by_id(workflow, "a4")["params"]["url"],
            "https://***@example.invalid/hook",
        )


class RoundTripTests(unittest.TestCase):
    def test_export_and_reimport_preserves_core_fields(self):
        first = adapt("v06_branch.json").workflow
        exported = export_v07(first)
        second = adapt_v07_workflow(exported).workflow
        for key in ("start", "nodes", "connections", "ui"):
            self.assertEqual(first.get(key), second.get(key))

    def test_export_writes_top_level_x_and_y(self):
        workflow = adapt("v06_basic.json").workflow
        workflow["ui"] = {"nodes": {"start": {"x": 5, "y": 6}}}
        exported = export_v07(workflow)
        start = next(node for node in exported["nodes"] if node["id"] == "start")
        self.assertEqual((start["x"], start["y"]), (5, 6))

    def test_export_refuses_unrepresentable_branching(self):
        workflow = {
            "schema_version": "1.0",
            "id": "x",
            "name": "X",
            "start": "s",
            "nodes": [
                {"id": "s", "type": "trigger", "params": {}},
                {"id": "t", "type": "noop", "params": {}},
            ],
            "connections": {
                "s": [
                    {"to": "t", "branch": "one"},
                    {"to": "t", "branch": "two"},
                ]
            },
        }
        with self.assertRaises(ValueError):
            export_v07(workflow)

    def test_export_rejects_invalid_canonical_document(self):
        with self.assertRaises(ValueError):
            export_v07({"schema_version": "1.0"})


class ProjectionTests(unittest.TestCase):
    def test_projection_is_accepted_by_the_v09_runtime(self):
        workflow = adapt("v06_basic.json").workflow
        projected = to_runtime(workflow)
        self.assertEqual(set(projected), {"start", "nodes", "connections"})
        self.assertTrue(v09_runtime.validate(projected)["valid"], projected)

    def test_projection_keeps_branch_labels(self):
        workflow = adapt("v06_branch.json").workflow
        projected = to_runtime(workflow)
        self.assertEqual(
            projected["connections"]["gate"],
            [{"to": "yes", "branch": "true"}, {"to": "no", "branch": "false"}],
        )

    def test_adaptation_is_deterministic(self):
        first = adapt("v06_basic.json").workflow
        second = adapt("v06_basic.json").workflow
        self.assertEqual(
            json.dumps(first, sort_keys=True),
            json.dumps(second, sort_keys=True),
        )


if __name__ == "__main__":
    unittest.main()
