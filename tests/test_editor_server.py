from __future__ import annotations

import json
import threading
import tempfile
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from engine.editor_server import handler_factory, resolve_asset_path, validate_bind_host


class OfflineEditorServerTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler_factory())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join, 2)
        self.addCleanup(self.server.shutdown)
        self.origin = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.url = self.origin + "/"

    def test_allowlist_serves_only_known_assets(self):
        path, content_type = resolve_asset_path("/")
        self.assertEqual(path.name, "index.html")
        self.assertIn("text/html", content_type)
        with self.assertRaises(FileNotFoundError):
            resolve_asset_path("/../../README.md")
        with self.assertRaises(FileNotFoundError):
            resolve_asset_path("/unknown")

    def test_refuses_symlinked_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / "outside.js"
            outside.write_text("do not serve", encoding="utf-8")
            (root / "app.js").symlink_to(outside)
            with self.assertRaises(PermissionError):
                resolve_asset_path("/app.js", root)

    def test_bind_host_is_loopback_only(self):
        self.assertEqual(validate_bind_host("127.0.0.1"), "127.0.0.1")
        for host in ("0.0.0.0", "::", "localhost", "192.0.2.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_bind_host(host)

    def test_static_assets_have_security_headers(self):
        with urllib.request.urlopen(self.url, timeout=3) as response:
            body = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("Workflow Studio", body)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
            self.assertIn("connect-src 'self'", response.headers["Content-Security-Policy"])

    def test_local_api_validates_canonical_workflow(self):
        workflow = {
            "schema_version": "1.0",
            "id": "http-api-test",
            "name": "HTTP API test",
            "start": "start",
            "nodes": [{"id": "start", "name": "Start", "type": "trigger", "params": {}}],
            "connections": {},
        }
        request = urllib.request.Request(
            self.origin + "/api/validate",
            data=json.dumps({"workflow": workflow}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.origin},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            report = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertTrue(report["valid"])

    def test_api_rejects_invalid_host_header(self):
        request = urllib.request.Request(
            self.origin + "/api/validate",
            data=b'{"workflow":{}}',
            headers={"Content-Type": "application/json", "Host": "127.0.0.1:1"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 403)

    def test_api_rejects_foreign_origin_and_non_api_post(self):
        request = urllib.request.Request(
            self.origin + "/api/validate",
            data=b'{"workflow":{}}',
            headers={"Content-Type": "application/json", "Origin": "http://example.com"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 403)

        request = urllib.request.Request(self.url, data=b"{}", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 404)


    def test_read_only_history_route_is_same_origin_and_json(self):
        payload = b'{"runs":[{"run_id":"test-run","status":"completed","trace":[{"node":"start","state":"completed"}]}],"count":1,"limit":20}'
        with patch("engine.editor_server.process_api_history", return_value=(200, payload)) as history:
            request = urllib.request.Request(
                self.origin + "/api/history?limit=20",
                headers={"Origin": self.origin, "Accept": "application/json"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("application/json", response.headers["Content-Type"])
                self.assertEqual(json.loads(response.read().decode())["count"], 1)
            history.assert_called_once_with("limit=20")

    def test_history_route_rejects_foreign_origin(self):
        request = urllib.request.Request(
            self.origin + "/api/history",
            headers={"Origin": "http://example.com"},
            method="GET",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
