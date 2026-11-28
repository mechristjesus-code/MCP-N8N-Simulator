import json
import unittest

from engine.import_audit import MAX_NODES, audit_n8n_workflow, classify_node_type


class ClassificationTests(unittest.TestCase):
    def test_base_node_is_not_custom(self):
        info = classify_node_type("n8n-nodes-base.httpRequest")
        self.assertEqual(info["package"], "n8n-nodes-base")
        self.assertEqual(info["namespace"], "base")
        self.assertFalse(info["is_custom"])
        self.assertEqual(info["risk"], "medium")

    def test_community_package_is_custom(self):
        info = classify_node_type("n8n-nodes-acme.crmContact")
        self.assertEqual(info["package"], "n8n-nodes-acme")
        self.assertEqual(info["short_name"], "crmContact")
        self.assertEqual(info["namespace"], "community")
        self.assertTrue(info["is_custom"])

    def test_scoped_package_is_custom(self):
        info = classify_node_type("@acme/n8n-nodes-crm.contact")
        self.assertEqual(info["package"], "@acme/n8n-nodes-crm")
        self.assertEqual(info["short_name"], "contact")
        self.assertTrue(info["is_custom"])

    def test_core_scoped_node_is_not_custom(self):
        info = classify_node_type("@n8n/n8n-nodes-langchain.agent")
        self.assertEqual(info["namespace"], "core")
        self.assertFalse(info["is_custom"])

    def test_code_like_type_is_high_risk(self):
        info = classify_node_type("n8n-nodes-evil.executeCommand")
        self.assertEqual(info["risk"], "high")
        self.assertTrue(info["reasons"])

    def test_missing_type_is_invalid(self):
        info = classify_node_type(None)
        self.assertEqual(info["namespace"], "invalid")
        self.assertFalse(info["is_custom"])


class CustomAuditTests(unittest.TestCase):
    def document(self):
        return {
            "nodes": [
                {"name": "Start", "type": "n8n-nodes-base.manualTrigger"},
                {
                    "name": "CRM",
                    "type": "n8n-nodes-acme.crmContact",
                    "parameters": {
                        "url": "https://api.example.invalid/contacts",
                        "apiKey": "sk-live-never-print",
                        "jsCode": "return secretValue;",
                        "filePath": "/tmp/out.json",
                    },
                    "credentials": {"acmeApi": {"id": "cred-9", "name": "Acme"}},
                },
            ],
            "connections": {"Start": {"main": [[{"node": "CRM", "type": "main", "index": 0}]]}},
        }

    def test_custom_node_is_unverified_not_supported(self):
        result = audit_n8n_workflow(self.document())
        self.assertTrue(result["valid"])
        node = result["nodes"][1]
        self.assertEqual(node["status"], "custom_unverified")
        self.assertTrue(node["is_custom"])
        self.assertEqual(node["package"], "n8n-nodes-acme")
        self.assertEqual(node["risk"], "high")
        self.assertIn("code_execution", node["risk_flags"])
        self.assertIn("network_access", node["risk_flags"])
        self.assertIn("filesystem_access", node["risk_flags"])
        self.assertEqual(result["summary"]["custom_unverified"], 1)
        self.assertEqual(result["summary"]["high_risk"], 1)

    def test_values_are_never_copied(self):
        dumped = json.dumps(audit_n8n_workflow(self.document()))
        for value in ("sk-live-never-print", "secretValue", "/tmp/out.json", "cred-9"):
            self.assertNotIn(value, dumped)
        self.assertIn("apiKey", dumped)  # key names are reported, values are not

    def test_packages_summary(self):
        result = audit_n8n_workflow(self.document())
        self.assertEqual(result["packages"]["n8n-nodes-acme"]["count"], 1)
        self.assertTrue(result["packages"]["n8n-nodes-acme"]["custom"])
        self.assertEqual(result["packages"]["n8n-nodes-base"]["count"], 1)

    def test_registry_maps_reviewed_custom_node(self):
        result = audit_n8n_workflow(
            self.document(), custom_registry={"n8n-nodes-acme.crmContact": "set"}
        )
        node = result["nodes"][1]
        self.assertEqual(node["status"], "supported_subset")
        self.assertEqual(node["mapped_type"], "set")
        self.assertEqual(node["mapped_by"], "registry")
        self.assertEqual(result["summary"]["supported"], 2)

    def test_allowlist_marks_reviewed_without_mapping(self):
        result = audit_n8n_workflow(
            self.document(), allowlist={"n8n-nodes-acme.crmContact"}
        )
        node = result["nodes"][1]
        self.assertEqual(node["status"], "reviewed_custom")
        self.assertIsNone(node["mapped_type"])
        self.assertEqual(result["summary"]["reviewed_custom"], 1)

    def test_strict_custom_turns_unreviewed_nodes_into_errors(self):
        result = audit_n8n_workflow(self.document(), strict_custom=True)
        self.assertFalse(result["valid"])
        self.assertTrue(any("unreviewed custom node" in error for error in result["errors"]))

    def test_nested_connections_are_understood(self):
        result = audit_n8n_workflow(self.document())
        self.assertFalse(
            any("connection destination not found" in warning for warning in result["warnings"])
        )

    def test_node_limit_is_enforced(self):
        document = {
            "nodes": [
                {"name": f"n{i}", "type": "n8n-nodes-base.noOp"}
                for i in range(MAX_NODES + 1)
            ],
            "connections": {},
        }
        result = audit_n8n_workflow(document)
        self.assertFalse(result["valid"])
        self.assertIn("audit limit", result["errors"][0])

    def test_unqualified_unknown_type_stays_unsupported(self):
        result = audit_n8n_workflow(
            {"nodes": [{"name": "Odd", "type": "mysteryNode"}], "connections": {}}
        )
        self.assertEqual(result["nodes"][0]["status"], "unsupported")
        self.assertEqual(result["nodes"][0]["risk"], "unverified")


if __name__ == "__main__":
    unittest.main()
