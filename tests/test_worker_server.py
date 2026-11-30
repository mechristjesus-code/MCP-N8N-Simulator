from __future__ import annotations

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from engine.execution_control import ExecutionJournal
from engine.worker_runtime import LocalWorkerManager
from engine.worker_server import handler_factory


class WorkerServerTests(unittest.TestCase):
    def test_dashboard_and_token_protected_api(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = LocalWorkerManager(ExecutionJournal(root / "journal" / "records.json"), root / "checkpoints")
            token = "test-local-token"
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_factory(manager, token))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.addCleanup(server.server_close)
            self.addCleanup(thread.join, 2)
            self.addCleanup(server.shutdown)
            base = f"http://127.0.0.1:{server.server_address[1]}"
            with urlopen(base + "/", timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b"Execution dashboard", response.read())
                self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            request = Request(base + "/api/recover", data=b"{}", method="POST", headers={"Content-Type": "application/json"})
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=3)
            self.assertEqual(caught.exception.code, 403)
            request = Request(base + "/api/executions", headers={"X-Local-Control-Token": token})
            with urlopen(request, timeout=3) as response:
                self.assertEqual(json.loads(response.read())["records"], [])


if __name__ == "__main__":
    unittest.main()
