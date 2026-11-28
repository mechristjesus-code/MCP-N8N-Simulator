# n8n import audit

The v1.1 `engine.import_audit.audit_n8n_workflow()` helper performs a read-only inspection of n8n-style JSON. It maps only a small known subset (manual trigger, start, set, IF, switch, merge, no-op). HTTP, webhook, schedule, and code nodes are flagged for manual review; unknown nodes are reported unsupported.

Credential references are detected but never copied into the audit result. This is an inspection report, not a complete n8n importer and not an execution engine. Review the complete workflow and every node parameter before importing it into the v0.7 editor.

Run: `python -m unittest discover -s tests -v`.
