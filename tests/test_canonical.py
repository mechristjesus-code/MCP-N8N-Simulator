import json
import pathlib
import unittest

from engine.canonical import NODE_TYPES, SCHEMA_VERSION, to_runtime, validate_canonical

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas" / "workflow-v1.schema.json").read_text(encoding="utf-8"))

try:
    import jsonschema
except ImportError:  # pragma: no cover - optional dependency
    jsonschema = None


def example_workflow():
    return {
        "schema_version": "1.0",
        "id": "example-workflow",
        "name": "Example",
        "start": "start",
        "nodes": [
            {"id": "start", "name": "Start", "type": "trigger", "params": {"payload": {"hello": "world"}}},
            {"id": "set-1", "name": "Set value", "type": "set", "params": {"values": {"ready": True}}},
        ],
        "connections": {"start": [{"to": "set-1"}]},
        "ui": {"nodes": {"start": {"x": 80, "y": 100}, "set-1": {"x": 320, "y": 100}}},
        "metadata": {"source": "native"},
    }


class CanonicalValidationTests(unittest.TestCase):
    def assert_invalid(self, document, fragment):
        result = validate_canonical(document)
        self.assertFalse(result["valid"], result)
        self.assertTrue(
            any(fragment in error for error in result["errors"]),
            f"expected {fragment!r} in {result['errors']}",
        )

    def test_contract_example_is_valid(self):
        result = validate_canonical(example_workflow())
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["warnings"], [])

    def test_missing_schema_version(self):
        document = example_workflow()
        del document["schema_version"]
        self.assert_invalid(document, "schema_version")

    def test_wrong_schema_version(self):
        document = example_workflow()
        document["schema_version"] = "2.0"
        self.assert_invalid(document, "schema_version")

    def test_missing_required_fields(self):
        for key in ("id", "name", "start"):
            document = example_workflow()
            document[key] = ""
            self.assert_invalid(document, key)

    def test_unknown_top_level_field(self):
        document = example_workflow()
        document["extra"] = True
        self.assert_invalid(document, "unknown top-level field: extra")

    def test_unknown_node_field(self):
        document = example_workflow()
        document["nodes"][0]["x"] = 10
        self.assert_invalid(document, "unknown field: x")

    def test_duplicate_node_ids(self):
        document = example_workflow()
        document["nodes"].append({"id": "start", "type": "noop", "params": {}})
        self.assert_invalid(document, "duplicate node id")

    def test_missing_start_target(self):
        document = example_workflow()
        document["start"] = "nope"
        self.assert_invalid(document, "start must reference an existing node")

    def test_unknown_node_type(self):
        document = example_workflow()
        document["nodes"][0]["type"] = "shell"
        self.assert_invalid(document, "not a supported canonical type")

    def test_params_must_be_object(self):
        document = example_workflow()
        document["nodes"][0]["params"] = []
        self.assert_invalid(document, "params must be an object")

    def test_retry_bounds(self):
        cases = [
            ({"max_attempts": 0}, "max_attempts"),
            ({"max_attempts": 6}, "max_attempts"),
            ({"max_attempts": 2.5}, "max_attempts"),
            ({"max_attempts": True}, "max_attempts"),
            ({"delay_seconds": -1}, "delay_seconds"),
            ({"delay_seconds": 3}, "delay_seconds"),
            ({"delay_seconds": "1"}, "delay_seconds"),
        ]
        for retry, fragment in cases:
            document = example_workflow()
            document["nodes"][0]["retry"] = retry
            self.assert_invalid(document, fragment)

    def test_retry_unknown_field(self):
        document = example_workflow()
        document["nodes"][0]["retry"] = {"max_attempts": 2, "backoff": "linear"}
        self.assert_invalid(document, "unknown field: backoff")

    def test_dangling_connection_destination(self):
        document = example_workflow()
        document["connections"]["start"] = [{"to": "ghost"}]
        self.assert_invalid(document, "references unknown node")

    def test_unknown_connection_source(self):
        document = example_workflow()
        document["connections"]["ghost"] = [{"to": "set-1"}]
        self.assert_invalid(document, "unknown source node")

    def test_malformed_edge_array(self):
        document = example_workflow()
        document["connections"]["start"] = {"to": "set-1"}
        self.assert_invalid(document, "must be an array")

    def test_ui_position_must_be_numeric(self):
        document = example_workflow()
        document["ui"]["nodes"]["start"] = {"x": "left", "y": 10}
        self.assert_invalid(document, "must be a number")

    def test_metadata_must_be_object(self):
        document = example_workflow()
        document["metadata"] = "source"
        self.assert_invalid(document, "metadata must be an object")

    def test_unreachable_node_is_a_warning(self):
        document = example_workflow()
        document["nodes"].append({"id": "island", "type": "noop", "params": {}})
        result = validate_canonical(document)
        self.assertTrue(result["valid"])
        self.assertTrue(any("unreachable" in warning for warning in result["warnings"]))

    def test_duplicate_edge_is_a_warning(self):
        document = example_workflow()
        document["connections"]["start"].append({"to": "set-1"})
        result = validate_canonical(document)
        self.assertTrue(result["valid"])
        self.assertTrue(any("duplicate edge" in warning for warning in result["warnings"]))

    def test_node_types_match_schema_enum(self):
        schema_types = set(
            SCHEMA["properties"]["nodes"]["items"]["properties"]["type"]["enum"]
        )
        self.assertEqual(schema_types, set(NODE_TYPES))
        self.assertEqual(SCHEMA["properties"]["schema_version"]["const"], SCHEMA_VERSION)
        self.assertEqual(
            set(SCHEMA["required"]),
            {"schema_version", "id", "name", "start", "nodes", "connections"},
        )
        self.assertFalse(SCHEMA["additionalProperties"])


class RuntimeProjectionTests(unittest.TestCase):
    def test_projection_drops_editor_and_provenance_fields(self):
        document = example_workflow()
        document["nodes"][0]["retry"] = {"max_attempts": 2, "delay_seconds": 0.5}
        projected = to_runtime(document)
        self.assertEqual(set(projected), {"start", "nodes", "connections"})
        for node in projected["nodes"]:
            self.assertNotIn("name", node)
            self.assertLessEqual(set(node), {"id", "type", "params", "retry"})
        self.assertNotIn("ui", projected)
        self.assertNotIn("metadata", projected)
        self.assertEqual(projected["nodes"][0]["retry"], {"max_attempts": 2, "delay_seconds": 0.5})

    def test_projection_is_a_deep_copy(self):
        document = example_workflow()
        projected = to_runtime(document)
        projected["nodes"][0]["params"]["payload"]["hello"] = "mutated"
        self.assertEqual(document["nodes"][0]["params"]["payload"]["hello"], "world")

    def test_projection_rejects_non_document(self):
        with self.assertRaises(TypeError):
            to_runtime([])


@unittest.skipIf(jsonschema is None, "jsonschema is not installed")
class JsonSchemaConformanceTests(unittest.TestCase):
    def test_example_matches_schema(self):
        jsonschema.validate(example_workflow(), SCHEMA)

    def test_invalid_retry_rejected_by_schema(self):
        document = example_workflow()
        document["nodes"][0]["retry"] = {"max_attempts": 9}
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(document, SCHEMA)


if __name__ == "__main__":
    unittest.main()
