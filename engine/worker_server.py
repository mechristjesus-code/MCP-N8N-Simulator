"""Loopback-only local worker API and dashboard."""
from __future__ import annotations

import argparse
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .worker_runtime import LocalWorkerManager, WorkerError

ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "dashboard"
MAX_BODY = 5 * 1024 * 1024


def handler_factory(manager: LocalWorkerManager, token: str):
    class Handler(BaseHTTPRequestHandler):
        def _json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; style-src 'self'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _asset(self, name: str) -> None:
            path = DASHBOARD / name
            try:
                info = path.lstat()
                if not path.is_file() or path.is_symlink():
                    raise OSError("not a regular asset")
                body = path.read_bytes()
            except OSError:
                self._json(404, {"error": "Not found"})
                return
            content_type = "text/html; charset=utf-8" if name == "index.html" else "text/css; charset=utf-8" if name.endswith(".css") else "text/javascript; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; style-src 'self'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _body(self) -> dict:
            if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                raise WorkerError("Content-Type must be application/json")
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise WorkerError("invalid Content-Length") from exc
            if length < 1 or length > MAX_BODY:
                raise WorkerError("request body must be between 1 byte and 5 MiB")
            try:
                value = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise WorkerError("request body must be valid UTF-8 JSON") from exc
            if not isinstance(value, dict):
                raise WorkerError("request body must be a JSON object")
            return value

        def _authorized(self) -> bool:
            host = self.headers.get("Host", "")
            if not (host == "127.0.0.1" or host.startswith("127.0.0.1:")):
                self._json(403, {"error": "Host must be 127.0.0.1"})
                return False
            origin = self.headers.get("Origin")
            if origin and not (origin == "http://127.0.0.1" or origin.startswith("http://127.0.0.1:")):
                self._json(403, {"error": "cross-origin requests are not allowed"})
                return False
            if not secrets.compare_digest(self.headers.get("X-Local-Control-Token", ""), token):
                self._json(403, {"error": "local control token is missing or invalid"})
                return False
            return True

        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            if path == "/":
                self._asset("index.html")
            elif path == "/dashboard.css":
                self._asset("dashboard.css")
            elif path == "/dashboard.js":
                self._asset("dashboard.js")
            elif path.startswith("/api/") and not self._authorized():
                return
            elif path == "/api/executions":
                self._json(200, {"records": manager.list_executions()})
            elif path.startswith("/api/executions/"):
                execution_id = unquote(path.removeprefix("/api/executions/"))
                try:
                    result = manager.get_execution(execution_id)
                except WorkerError as exc:
                    self._json(400, {"error": str(exc)})
                    return
                if result is None:
                    self._json(404, {"error": "execution not found"})
                else:
                    # Return lifecycle/checkpoint summaries, not workflow input or node outputs.
                    checkpoint = result["checkpoint"]
                    self._json(200, {
                        "execution": result["execution"],
                        "checkpoint": {
                            "status": checkpoint["status"],
                            "steps": checkpoint["steps"],
                            "trace": checkpoint["trace"],
                            "pending_count": len(checkpoint["queue"]),
                        },
                    })
            else:
                self._json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            if not self._authorized():
                return
            path = urlsplit(self.path).path
            try:
                body = self._body()
                if path == "/api/run":
                    record = manager.start(body.get("workflow"), input_data=body.get("input_data"), max_steps=body.get("max_steps", 500))
                    self._json(202, {"execution": record})
                    return
                if path == "/api/recover":
                    recovered = manager.recover_interrupted()
                    self._json(200, {"recovered": recovered, "resume_requires_explicit_request": True})
                    return
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[0] == "api" and parts[1] == "executions":
                    execution_id = unquote(parts[2])
                    action = parts[3]
                    if action == "pause":
                        result = manager.pause(execution_id)
                    elif action == "resume":
                        result = manager.resume(execution_id)
                    elif action == "cancel":
                        result = manager.cancel(execution_id)
                    else:
                        self._json(404, {"error": "unknown action"})
                        return
                    self._json(200, {"execution": result})
                    return
                self._json(404, {"error": "Not found"})
            except (WorkerError, ValueError) as exc:
                self._json(400, {"error": str(exc)})
            except Exception:
                self._json(500, {"error": "internal worker control error"})

        def do_HEAD(self) -> None:
            self.send_response(405)
            self.end_headers()

        def do_PUT(self) -> None:
            self.send_response(405)
            self.end_headers()

        def do_DELETE(self) -> None:
            self.send_response(405)
            self.end_headers()

        def log_message(self, format: str, *args) -> None:
            return

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8766) -> None:
    if host != "127.0.0.1":
        raise ValueError("worker dashboard must bind to 127.0.0.1 only")
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise ValueError("port must be an integer from 1024 through 65535")
    manager = LocalWorkerManager()
    token = secrets.token_urlsafe(32)
    server = ThreadingHTTPServer((host, port), handler_factory(manager, token))
    server.daemon_threads = True
    print(f"Execution dashboard: http://{host}:{port}/")
    print(f"Local control token (keep private): {token}")
    print("Simulation only. No live HTTP, MCP, shell, or external workflow actions.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start the loopback-only local execution dashboard.")
    parser.add_argument("--host", choices=["127.0.0.1"], default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args(argv)
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
