"""Read-only loopback server for the offline workflow editor."""
from __future__ import annotations

import argparse
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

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
    root = Path(editor_dir)
    target = root / asset[0]
    try:
        info = target.lstat()
    except OSError as exc:
        raise FileNotFoundError("editor asset is unavailable") from exc
    import stat
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise PermissionError("editor assets must be regular, non-symlink files")
    return target, asset[1]


def handler_factory(editor_dir: str | Path = EDITOR_DIR):
    class EditorHandler(BaseHTTPRequestHandler):
        def _serve(self, include_body: bool) -> None:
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
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'self'; "
                "img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            if include_body:
                self.wfile.write(body)

        def do_GET(self) -> None:
            self._serve(True)

        def do_HEAD(self) -> None:
            self._serve(False)

        def do_POST(self) -> None:
            self.send_error(405, "Method not allowed")

        def log_message(self, format: str, *args) -> None:
            # Keep request logs minimal; do not log query strings or user content.
            return

    return EditorHandler


def serve(host: str = "127.0.0.1", port: int = 8090) -> None:
    validate_bind_host(host)
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise ValueError("editor port must be an integer from 1024 through 65535")
    server = ThreadingHTTPServer((host, port), handler_factory())
    server.daemon_threads = True
    print(f"Offline workflow editor: http://{host}:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve the offline workflow editor on loopback only.")
    parser.add_argument("--host", choices=["127.0.0.1"], default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args(argv)
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
