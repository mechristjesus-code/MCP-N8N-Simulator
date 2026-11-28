import unittest
from engine.import_audit import audit_n8n_workflow

class ImportAuditTests(unittest.TestCase):
    def test_supported_subset_and_credential_redaction(self):
        result = audit_n8n_workflow({"nodes": [{"name":"Start","type":"n8n-nodes-base.manualTrigger"}, {"name":"Set","type":"n8n-nodes-base.set","credentials":{"apiKey":{"id":"secret-id","name":"secret"}}}], "connections":{"Start":{}}})
        self.assertTrue(result["valid"])
        self.assertEqual(result["summary"]["supported"], 2)
        self.assertTrue(result["nodes"][1]["has_credentials"])
        self.assertNotIn("secret-id", str(result))
    def test_external_nodes_are_flagged_not_run(self):
        result = audit_n8n_workflow({"nodes":[{"name":"HTTP","type":"n8n-nodes-base.httpRequest"}],"connections":{}})
        self.assertEqual(result["summary"]["review_required"], 1)
        self.assertTrue(result["warnings"])
    def test_duplicate_names_rejected(self):
        result = audit_n8n_workflow({"nodes":[{"name":"A","type":"x"},{"name":"A","type":"x"}],"connections":{}})
        self.assertFalse(result["valid"])
    def test_bad_document_rejected(self):
        self.assertFalse(audit_n8n_workflow([])["valid"])
if __name__ == '__main__': unittest.main()
