from __future__ import annotations

import threading
import unittest
import urllib.error
import urllib.request
import tempfile
from http.server import ThreadingHTTPServer
from pathlib import Path

from engine.editor_server import handler_factory, resolve_asset_path, validate_bind_host


class OfflineEditorServerTests(unittest.TestCase):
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

    def test_http_server_serves_static_assets_with_security_headers(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_factory())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        with urllib.request.urlopen(url, timeout=3) as response:
            body = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("Workflow Studio", body)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        request = urllib.request.Request(url, data=b"not accepted", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 405)


if __name__ == "__main__":
    unittest.main()
