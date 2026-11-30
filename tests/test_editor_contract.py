from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OfflineEditorContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "editor" / "index.html").read_text(encoding="utf-8")
        cls.js = (ROOT / "editor" / "app.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "editor" / "styles.css").read_text(encoding="utf-8")

    def test_editor_uses_only_same_origin_static_assets(self):
        self.assertIn('href="/styles.css"', self.html)
        self.assertIn('src="/app.js"', self.html)
        self.assertNotRegex(self.html, r"https?://")
        self.assertNotIn("<iframe", self.html.lower())

    def test_all_canonical_node_types_and_json_workflow_actions_are_present(self):
        for node_type in (
            "trigger", "set", "if", "switch", "merge", "collect",
            "filter", "split", "http_mock", "mcp_tool", "fail", "noop",
        ):
            self.assertIn("'" + node_type + "'", self.js)
        for feature in ("normalizeDocument", "validate()", "connectSelected", "exportJson", "importJson", "localStorage"):
            self.assertIn(feature, self.js)

    def test_editor_does_not_expose_network_or_dynamic_code_execution(self):
        for forbidden in ("XMLHttpRequest", "WebSocket", "EventSource", "eval(", "new Function", "window.open"):
            self.assertNotIn(forbidden, self.js)
        self.assertIn("fetch(path", self.js)
        self.assertIn("callEngine('/api/validate'", self.js)
        self.assertIn("callEngine('/api/simulate'", self.js)
        self.assertIn("fetch('/api/history?limit=20'", self.js)
        self.assertIn("workflow outputs and payloads are not shown", self.html)
        self.assertIn("credentials: 'same-origin'", self.js)
        self.assertNotRegex(self.js, r'''fetch\(\s*['"]https?://''')
        self.assertIn("Do not enter passwords, tokens, or production credentials.", self.html)

    def test_mobile_layout_and_reduced_motion_support_exist(self):
        self.assertIn("@media(max-width:900px)", self.css)
        self.assertIn("prefers-reduced-motion", self.css)
        self.assertIn("touch-action", self.css)


if __name__ == "__main__":
    unittest.main()
