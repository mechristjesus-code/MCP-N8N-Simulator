"""Loopback-only static editor server with a bounded same-origin local API."""
from __future__ import annotations

import argparse
import stat
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .editor_api import MAX_REQUEST_BYTES, process_api_history, process_api_request

EDITOR_DIR = Path(__file__).resolve().parents[1] / "editor"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


def validate_bind_host(host: str) -> str:
    if host != "127.0.0.1":
        raise ValueError("editor server must bind to 127.0.0.1 only")
    return host


def resolve_asset_path(request_path: str, editor_dir: str | Path = EDITOR_DIR) -> tuple[Path, str]:
    route = urlsplit(request_path).path
    asset = ASSETS.get(route)
    if asset is None:
        raise FileNotFoundError("editor asset not found")
    target = Path(editor_dir) / asset[0]
    try:
        info = target.lstat()
    except OSError as exc:
        raise FileNotFoundError("editor asset is unavailable") from exc
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise PermissionError("editor assets must be regular, non-symlink files")
    return target, asset[1]


def handler_factory(editor_dir: str | Path = EDITOR_DIR):
    class EditorHandler(BaseHTTPRequestHandler):
        def _send_security_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self'; "
                "img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            )

        def _valid_local_host(self) -> bool:
            try:
                host = self.headers.get("Host", "")
                parsed = urlsplit("//" + host)
                return (
                    parsed.username is None
                    and parsed.password is None
                    and parsed.path == ""
                    and not parsed.query
                    and not parsed.fragment
                    and parsed.hostname == "127.0.0.1"
                    and parsed.port == self.server.server_port
                )
            except ValueError:
                return False

        def _valid_origin(self) -> bool:
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            try:
                parsed = urlsplit(origin)
                return (
                    parsed.scheme == "http"
                    and parsed.hostname == "127.0.0.1"
                    and parsed.port == self.server.server_port
                    and parsed.path == ""
                    and not parsed.query
                    and not parsed.fragment
                )
            except ValueError:
                return False

        def _serve(self, include_body: bool) -> None:
            if not self._valid_local_host():
                self.send_error(403, "Loopback Host required")
                return
            try:
                target, content_type = resolve_asset_path(self.path, editor_dir)
                body = target.read_bytes()
            except FileNotFoundError:
                self.send_error(404, "Not found")
                return
            except PermissionError:
                self.send_error(403, "Forbidden")
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
            self.end_headers()
            if include_body:
                self.wfile.write(body)

        def _send_json(self, status: int, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlsplit(self.path)
            if parsed.path == "/api/history":
                if not self._valid_local_host() or not self._valid_origin():
                    self.send_error(403, "Same-origin loopback request required")
                    return
                status, response = process_api_history(parsed.query)
                self._send_json(status, response)
                return
            self._serve(True)

        def do_HEAD(self) -> None:
            self._serve(False)

        def do_POST(self) -> None:
            if not self._valid_local_host() or not self._valid_origin():
                self.send_error(403, "Same-origin loopback request required")
                return
            if urlsplit(self.path).path not in {"/api/validate", "/api/simulate"}:
                self.send_error(404, "Not found")
                return
            if self.headers.get("Transfer-Encoding"):
                self.send_error(400, "Transfer-Encoding is not supported")
                return
            if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                self.send_error(415, "Content-Type must be application/json")
                return
            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                self.send_error(411, "Content-Length required")
                return
            try:
                length = int(raw_length)
            except ValueError:
                self.send_error(400, "Invalid Content-Length")
                return
            if length < 0:
                self.send_error(400, "Invalid Content-Length")
                return
            if length > MAX_REQUEST_BYTES:
                self.send_error(413, "Request body too large")
                return
            body = self.rfile.read(length)
            if len(body) != length:
                self.send_error(400, "Incomplete request body")
                return
            status, response = process_api_request(urlsplit(self.path).path, body)
            self._send_json(status, response)

        def log_message(self, format: str, *args) -> None:
            # Never log request bodies, query strings, workflow values, or tokens.
            return

    return EditorHandler


def serve(host: str = "127.0.0.1", port: int = 8090) -> None:
    validate_bind_host(host)
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise ValueError("editor port must be an integer from 1024 through 65535")
    server = ThreadingHTTPServer((host, port), handler_factory())
    server.daemon_threads = True
    print(f"Offline workflow editor and local API: http://{host}:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve the offline editor and simulation API on loopback only.")
    parser.add_argument("--host", choices=["127.0.0.1"], default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args(argv)
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
