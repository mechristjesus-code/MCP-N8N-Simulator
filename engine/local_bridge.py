"""Authenticated loopback Streamable HTTP bridge for the Android companion.

This is an app-specific bearer-token boundary, not an OAuth authorization server.
The regular MCP stdio server remains unchanged and is the default entry point.
"""
from __future__ import annotations

import argparse
import fcntl
import hmac
import ipaddress
import os
import secrets
import signal
import stat
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Awaitable, Callable

from mcp.server import MCPServer

from .mcp_server import (
    SERVER_NAME,
    _LOCAL_SIMULATION,
    _READ_ONLY,
    audit_n8n_workflow,
    convert_editor_workflow,
    get_execution_history,
    simulate_workflow,
    validate_workflow,
)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
TOKEN_FILENAME = "companion.token"
PID_FILENAME = "bridge.pid"
BRIDGE_DIR = "mcp-n8n-simulator"


def _config_dir(home: Path | None = None) -> Path:
    return (home or Path.home()) / ".config" / BRIDGE_DIR


def _ensure_private_dir(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise RuntimeError("bridge configuration path must be a real directory")
    if info.st_mode & 0o077:
        raise RuntimeError("bridge configuration directory permissions must be 700")


def _token_path(home: Path | None = None) -> Path:
    return _config_dir(home) / TOKEN_FILENAME


def _read_token(path: Path) -> str:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise RuntimeError("bridge token must be a regular, non-symlink file")
    if info.st_mode & 0o077:
        raise RuntimeError("bridge token file permissions must be 600")
    value = path.read_text(encoding="ascii").strip()
    if len(value) != 43 or not all(c.isalnum() or c in "-_" for c in value):
        raise RuntimeError("bridge token file is invalid; rotate it from Termux")
    return value


def create_pairing_token(home: Path | None = None, *, rotate: bool = False) -> str:
    directory = _config_dir(home)
    _ensure_private_dir(directory)
    path = directory / TOKEN_FILENAME
    token = secrets.token_urlsafe(32)
    if not rotate:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        flags |= getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(path, flags, 0o600)
        except FileExistsError as exc:
            raise RuntimeError("already paired; use --rotate-token to replace the token") from exc
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(token + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    else:
        fd, temporary_name = tempfile.mkstemp(prefix=".companion-token-", dir=directory)
        temporary = Path(temporary_name)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as stream:
                stream.write(token + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
    return token


def revoke_pairing_token(home: Path | None = None) -> bool:
    directory = _config_dir(home)
    _ensure_private_dir(directory)
    path = directory / TOKEN_FILENAME
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True


class LoopbackBearerMiddleware:
    """Require the paired token and constrain HTTP authority to this loopback port."""

    def __init__(
        self,
        app: Callable[..., Awaitable[None]],
        *,
        token_path: Path,
        port: int,
    ) -> None:
        self.app = app
        self.token_path = token_path
        self.port = port

    async def __call__(self, scope: dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        expected_host = f"{DEFAULT_HOST}:{self.port}".encode("ascii")
        host = headers.get(b"host", b"").lower()
        origin = headers.get(b"origin")
        expected_origin = f"http://{DEFAULT_HOST}:{self.port}".encode("ascii")
        peer = (scope.get("client") or (None, None))[0]
        try:
            peer_is_loopback = peer is not None and ipaddress.ip_address(peer).is_loopback
        except ValueError:
            peer_is_loopback = False

        auth = headers.get(b"authorization", b"")
        supplied = auth[7:] if auth[:7].lower() == b"bearer " else b""
        try:
            valid_token = hmac.compare_digest(supplied, _read_token(self.token_path).encode("ascii"))
        except (OSError, RuntimeError, UnicodeError):
            valid_token = False

        if (
            not peer_is_loopback
            or host != expected_host
            or (origin is not None and origin != expected_origin)
            or not valid_token
        ):
            body = b'{"error":"unauthorized"}'
            await send({
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"cache-control", b"no-store"),
                ],
            })
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)


def build_bridge_app(*, port: int = DEFAULT_PORT, home: Path | None = None):
    """Create the MCP app with exactly the offline tools exposed by the stdio server."""
    if not 1024 <= port <= 65535:
        raise ValueError("bridge port must be between 1024 and 65535")
    server = MCPServer(SERVER_NAME)
    server.add_tool(validate_workflow, annotations=_READ_ONLY, structured_output=True)
    server.add_tool(audit_n8n_workflow, annotations=_READ_ONLY, structured_output=True)
    server.add_tool(convert_editor_workflow, annotations=_READ_ONLY, structured_output=True)
    server.add_tool(simulate_workflow, annotations=_LOCAL_SIMULATION, structured_output=True)
    server.add_tool(get_execution_history, annotations=_READ_ONLY, structured_output=True)
    app = server.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        host=DEFAULT_HOST,
        max_request_body_size=5 * 1024 * 1024,
    )
    return LoopbackBearerMiddleware(app, token_path=_token_path(home), port=port)


def _pid_path(home: Path | None = None) -> Path:
    return _config_dir(home) / PID_FILENAME


@contextmanager
def _pid_lock(home: Path | None = None):
    directory = _config_dir(home)
    _ensure_private_dir(directory)
    lock_path = directory / "bridge.lock"
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    try:
        os.fchmod(fd, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def stop_bridge(home: Path | None = None) -> bool:
    path = _pid_path(home)
    with _pid_lock(home):
        try:
            pid = int(path.read_text(encoding="ascii").strip())
        except (FileNotFoundError, ValueError, OSError):
            return False
        if pid <= 1 or pid == os.getpid():
            raise RuntimeError("refusing to signal an invalid bridge PID")
        if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
            raise RuntimeError("safe process signaling is unavailable; stop the bridge from its Termux session")
        try:
            pidfd = os.pidfd_open(pid, 0)
        except ProcessLookupError:
            path.unlink(missing_ok=True)
            return False
        try:
            command = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ")
            if b"engine.local_bridge" not in command:
                raise RuntimeError("PID file does not identify the MCP bridge; refusing to signal it")
            signal.pidfd_send_signal(pidfd, signal.SIGTERM, None, 0)
            return True
        finally:
            os.close(pidfd)


def _run_server(port: int, home: Path | None = None) -> None:
    if not 1024 <= port <= 65535:
        raise SystemExit("port must be between 1024 and 65535")
    token_path = _token_path(home)
    _read_token(token_path)
    directory = _config_dir(home)
    _ensure_private_dir(directory)
    pid_path = _pid_path(home)
    with _pid_lock(home):
        if pid_path.exists():
            try:
                existing_pid = int(pid_path.read_text(encoding="ascii").strip())
                command = Path(f"/proc/{existing_pid}/cmdline").read_bytes().replace(b"\0", b" ")
            except (OSError, ValueError):
                pid_path.unlink(missing_ok=True)
            else:
                if b"engine.local_bridge" in command:
                    raise SystemExit("bridge already appears to be running; use --stop before restarting")
                pid_path.unlink(missing_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        try:
            pid_fd = os.open(pid_path, flags, 0o600)
        except FileExistsError as exc:
            raise SystemExit("another bridge start is already in progress") from exc
        with os.fdopen(pid_fd, "w", encoding="ascii") as stream:
            stream.write(f"{os.getpid()}\n")
            stream.flush()
            os.fsync(stream.fileno())
    try:
        import uvicorn
    except ImportError as exc:
        pid_path.unlink(missing_ok=True)
        raise SystemExit("uvicorn is missing; run: bash install.sh --mcp") from exc
    try:
        uvicorn.run(
            build_bridge_app(port=port, home=home),
            host=DEFAULT_HOST,
            port=port,
            access_log=False,
            log_level="warning",
        )
    finally:
        try:
            with _pid_lock(home):
                if pid_path.read_text(encoding="ascii").strip() == str(os.getpid()):
                    pid_path.unlink(missing_ok=True)
        except OSError:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage the Termux companion MCP bridge")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--pair", action="store_true", help="create and print a one-time pairing token")
    actions.add_argument("--rotate-token", action="store_true", help="replace the token and invalidate the old one")
    actions.add_argument("--revoke-token", action="store_true", help="delete the token and deny all bridge requests")
    actions.add_argument("--stop", action="store_true", help="stop the recorded bridge process")
    actions.add_argument("--serve", action="store_true", help="run the bridge in the foreground")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    try:
        if args.pair:
            print(create_pairing_token())
        elif args.rotate_token:
            print(create_pairing_token(rotate=True))
        elif args.revoke_token:
            print("token revoked" if revoke_pairing_token() else "no active token")
        elif args.stop:
            print("bridge stop requested" if stop_bridge() else "bridge is not running")
        elif args.serve:
            _run_server(args.port)
        else:
            parser.error("choose one of --pair, --rotate-token, --revoke-token, --stop, or --serve")
    except (OSError, RuntimeError) as exc:
        print(f"bridge error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
