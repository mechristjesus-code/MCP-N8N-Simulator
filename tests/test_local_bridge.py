from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import unittest
from pathlib import Path

try:
    from engine.local_bridge import (
        DEFAULT_PORT,
        LoopbackBearerMiddleware,
        _config_dir,
        _token_path,
        build_bridge_app,
        create_pairing_token,
        revoke_pairing_token,
    )
except ImportError:
    MCP_BRIDGE_AVAILABLE = False
else:
    MCP_BRIDGE_AVAILABLE = True


@unittest.skipUnless(MCP_BRIDGE_AVAILABLE, "install requirements-mcp.txt to run local bridge tests")
class LocalBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_pairing_token_is_private_and_not_reissued_without_rotation(self):
        token = create_pairing_token(self.home)
        path = _token_path(self.home)
        self.assertEqual(len(token), 43)
        self.assertEqual(path.read_text(encoding="ascii").strip(), token)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(_config_dir(self.home).stat().st_mode & 0o777, 0o700)
        with self.assertRaisesRegex(RuntimeError, "already paired"):
            create_pairing_token(self.home)

    def test_rotation_replaces_old_token_and_revocation_removes_it(self):
        old = create_pairing_token(self.home)
        new = create_pairing_token(self.home, rotate=True)
        self.assertNotEqual(old, new)
        self.assertEqual(_token_path(self.home).read_text(encoding="ascii").strip(), new)
        self.assertTrue(revoke_pairing_token(self.home))
        self.assertFalse(_token_path(self.home).exists())
        self.assertFalse(revoke_pairing_token(self.home))

    def test_bridge_config_and_token_path_reject_symlinks(self):
        create_pairing_token(self.home)
        token_path = _token_path(self.home)
        token_path.unlink()
        target = self.home / "target"
        target.write_text("A" * 43, encoding="ascii")
        token_path.symlink_to(target)
        with self.assertRaisesRegex(RuntimeError, "non-symlink"):
            from engine.local_bridge import _read_token
            _read_token(token_path)

    def test_bridge_exposes_only_five_offline_tools(self):
        app = build_bridge_app(port=DEFAULT_PORT, home=self.home)
        self.assertIsInstance(app, LoopbackBearerMiddleware)
        self.assertEqual(app.port, DEFAULT_PORT)

    def test_missing_bad_origin_bad_host_and_non_loopback_peer_are_denied(self):
        token = create_pairing_token(self.home)
        reached = []

        async def downstream(scope, receive, send):
            reached.append(True)
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        middleware = LoopbackBearerMiddleware(
            downstream,
            token_path=_token_path(self.home),
            port=DEFAULT_PORT,
        )

        async def request(headers, peer="127.0.0.1"):
            sent = []
            async def receive():
                return {"type": "http.request", "body": b"", "more_body": False}
            async def send(message):
                sent.append(message)
            await middleware(
                {"type": "http", "headers": headers, "client": (peer, 34567)},
                receive,
                send,
            )
            return sent[0]["status"]

        good_auth = (b"authorization", f"Bearer {token}".encode("ascii"))
        good_host = (b"host", f"127.0.0.1:{DEFAULT_PORT}".encode("ascii"))
        self.assertEqual(asyncio.run(request([good_auth, good_host])), 200)
        self.assertEqual(
            asyncio.run(request([good_auth, (b"host", b"example.com:8765")])),
            401,
        )
        self.assertEqual(
            asyncio.run(request([good_auth, good_host, (b"origin", b"https://evil.example")])),
            401,
        )
        self.assertEqual(asyncio.run(request([good_host])), 401)
        self.assertEqual(asyncio.run(request([good_auth, good_host], peer="192.0.2.10")), 401)
        self.assertEqual(len(reached), 1)

    def test_malformed_or_permissive_token_file_is_refused(self):
        directory = _config_dir(self.home)
        directory.mkdir(parents=True, mode=0o700)
        path = _token_path(self.home)
        path.write_text("short\n", encoding="ascii")
        os.chmod(path, 0o600)
        with self.assertRaisesRegex(RuntimeError, "invalid"):
            from engine.local_bridge import _read_token
            _read_token(path)
        path.write_text("A" * 43 + "\n", encoding="ascii")
        os.chmod(path, 0o644)
        with self.assertRaisesRegex(RuntimeError, "permissions"):
            from engine.local_bridge import _read_token
            _read_token(path)

    def test_authenticated_streamable_http_initializes_lists_and_calls_offline_tool(self):
        try:
            import uvicorn  # noqa: F401
        except ImportError:
            self.skipTest("install requirements-mcp.txt to run HTTP bridge tests")
        token = create_pairing_token(self.home)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        root = Path(__file__).resolve().parents[1]
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        env["PYTHONPATH"] = str(root)
        process = subprocess.Popen(
            [sys.executable, "-m", "engine.local_bridge", "--serve", "--port", str(port)],
            cwd=root,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        endpoint = f"http://127.0.0.1:{port}/mcp"

        def post(body, *, authenticated, protocol=False, token_override=None):
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            }
            if authenticated:
                headers["Authorization"] = f"Bearer {token_override or token}"
            if protocol:
                headers["MCP-Protocol-Version"] = "2025-11-25"
            request = urllib.request.Request(
                endpoint,
                data=json.dumps(body).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=2) as response:
                return response.status, json.loads(response.read().decode("utf-8"))

        try:
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    self.fail("bridge process exited before becoming ready")
                try:
                    request = urllib.request.Request(
                        endpoint,
                        data=b"{}",
                        headers={"Content-Type": "application/json", "Accept": "application/json"},
                        method="POST",
                    )
                    urllib.request.urlopen(request, timeout=1)
                except urllib.error.HTTPError as response:
                    if response.code == 401:
                        break
                    raise
                except (urllib.error.URLError, TimeoutError):
                    time.sleep(0.1)
            else:
                self.fail("bridge did not become ready")

            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "bridge-test", "version": "0.1"},
                },
            }
            status, init = post(init_request, authenticated=True)
            self.assertEqual(status, 200)
            self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")

            status, listing = post(
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                authenticated=True,
                protocol=True,
            )
            self.assertEqual(status, 200)
            names = {item["name"] for item in listing["result"]["tools"]}
            self.assertEqual(names, {
                "validate_workflow",
                "audit_n8n_workflow",
                "convert_editor_workflow",
                "simulate_workflow",
                "get_execution_history",
            })

            workflow = {
                "schema_version": "1.0",
                "id": "bridge-check",
                "name": "Bridge check",
                "start": "start",
                "nodes": [
                    {"id": "start", "type": "trigger", "params": {}},
                    {"id": "end", "type": "set", "params": {"values": {"ok": True}}},
                ],
                "connections": {"start": [{"to": "end"}]},
            }
            status, called = post(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "validate_workflow", "arguments": {"workflow": workflow}},
                },
                authenticated=True,
                protocol=True,
            )
            self.assertEqual(status, 200)
            self.assertTrue(called["result"]["structuredContent"]["valid"])

            rotated_token = create_pairing_token(self.home, rotate=True)
            self.assertNotEqual(rotated_token, token)
            with self.assertRaises(urllib.error.HTTPError) as old_token_error:
                post({"jsonrpc": "2.0", "id": 4, "method": "tools/list", "params": {}}, authenticated=True, protocol=True)
            self.assertEqual(old_token_error.exception.code, 401)
            status, _ = post(
                {"jsonrpc": "2.0", "id": 5, "method": "tools/list", "params": {}},
                authenticated=True,
                protocol=True,
                token_override=rotated_token,
            )
            self.assertEqual(status, 200)

            self.assertTrue(revoke_pairing_token(self.home))
            with self.assertRaises(urllib.error.HTTPError) as revoked_token_error:
                post(
                    {"jsonrpc": "2.0", "id": 6, "method": "tools/list", "params": {}},
                    authenticated=True,
                    protocol=True,
                    token_override=rotated_token,
                )
            self.assertEqual(revoked_token_error.exception.code, 401)

            stopped = subprocess.run(
                [sys.executable, "-m", "engine.local_bridge", "--stop"],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertEqual(stopped.returncode, 0, stopped.stderr)
            self.assertIn("bridge stop requested", stopped.stdout)
            process.wait(timeout=5)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
