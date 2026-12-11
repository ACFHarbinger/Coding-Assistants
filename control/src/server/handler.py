"""HTTP request handler for CA control.

Part of :mod:`src.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse

from src.agents import events
from src.agents.routes import OPEN, OVERSEER
from src.agents.serde_json import loads as serde_loads
from src.server import routes
from src.server.accounts import (
    access_log,
    accounts_initialized,
    authenticate,
    require_role,
)
from src.shared.errors import JobError
from src.shared.request import Request, query_map

from .security import _JSON_LIMIT

SERVICE = "ca-control"
# Methods whose JSON body is read. DELETE is one: ``DELETE /ca/harness/sessions/embedded`` takes
# ``{id}`` in its body (Cross's brief, 2026-12-11). An empty body reads as ``{}``.
_BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# A successful OVERSEER GET is logged, attempt and outcome together, at most once per this many
# seconds per (account, route pattern) (Cross, 2026-12-11). Failures and every other method
# are logged every time.
GET_LOG_INTERVAL = 60.0
_THROTTLE_LOCK = threading.Lock()


def _log_attempt_now(server: object, key: tuple[str, str]) -> bool:
    """Whether an OVERSEER GET writes its attempt line now. False while a success for ``key``
    was logged less than ``GET_LOG_INTERVAL`` ago on the server's ``access_clock`` (monotonic by
    default; tests set their own); the attempt is then held, and written with its outcome only
    if that is a failure. The state lives on the server, so servers do not share it."""
    clock = getattr(server, "access_clock", time.monotonic)
    with _THROTTLE_LOCK:
        previous = server.__dict__.setdefault("_access_get_logged", {}).get(key)
        return previous is None or clock() - previous >= GET_LOG_INTERVAL


def _logged_success(server: object, key: tuple[str, str]) -> None:
    """A success line for ``key`` was written: its minute starts now."""
    clock = getattr(server, "access_clock", time.monotonic)
    with _THROTTLE_LOCK:
        server.__dict__.setdefault("_access_get_logged", {})[key] = clock()


def _delete_request(query: dict[str, list[str]], body: dict) -> tuple[dict[str, list[str]], dict]:
    """A DELETE's arguments may come in the query (the dashboard sends no body) or in a JSON body.
    Each side gets the other's string values it lacks, so a route reads them from either. A key
    on both sides keeps its own value on each (the routes read the query first, so it wins)."""
    merged_query = dict(query)
    merged_body = dict(body)
    for key, values in query.items():
        merged_body.setdefault(key, values[0])
    for key, value in body.items():
        if isinstance(value, str):
            merged_query.setdefault(key, [value])
    return merged_query, merged_body


def _json_reason(exc: BaseException) -> str:
    """The serde_json error category for a refused body (the wording P7's routes already used)."""
    text = str(exc)
    if isinstance(exc, UnicodeDecodeError):
        return "invalid UTF-8"
    if "number out of range" in text or text.endswith(" is not JSON"):  # NaN / Infinity literals
        return "number out of range"
    if "surrogate" in text:
        return "lone surrogate in a string"
    if "recursion limit" in text or isinstance(exc, RecursionError):
        return "recursion limit exceeded"
    return "syntax error"


class ControlHandler(BaseHTTPRequestHandler):
    server_version = "CAControl/1.0"

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_HEAD(self) -> None:
        self._dispatch("HEAD")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def do_OPTIONS(self) -> None:
        host = self.headers.get("Host", "").strip().lower()
        if host and not _host_allowed(self.server, host):
            self._send(403, {"error": "host not allowed"})
            return
        self.send_response(204)
        self._cors()
        self.end_headers()

    def log_message(self, fmt: str, *args: object) -> None:
        # Keep the terminal (and the dashboard's log tail) readable.
        return

    def _dispatch(self, method: str) -> None:
        self.account = None
        self.privileged_action = None
        self._throttle_key = None
        self._attempt_held = False
        self._allow = None
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            if ".." in path or "\\" in path:
                raise JobError("not found", 404)
            # The request gate, before any route: see _host_allowed and _same_origin_write.
            # An HTTP/1.0 client sends no Host; a browser always does.
            host = self.headers.get("Host", "").strip().lower()
            if host and not _host_allowed(self.server, host):
                raise JobError("host not allowed", 403)
            if method not in _SAFE_METHODS and not _same_origin_write(self.server, self.headers, host):
                raise JobError("cross-site request refused", 403)
            found = self.server.table.find(method, path)
            authorization = self.headers.get("Authorization", "")
            if found is not None and found[0].role == OPEN:
                try:
                    self.account = authenticate(authorization)
                except JobError:
                    self.account = None  # an OPEN row answers anyone
            else:
                # Unknown paths need an account too, so a stranger cannot map the table.
                self.account = authenticate(authorization)
            if found is None:
                allowed = self.server.table.methods(path)
                if allowed:
                    self._allow = ", ".join(allowed)
                    raise JobError("method not allowed", 405)
                raise JobError("not found", 404)
            row, args = found
            if row.role == OVERSEER:
                self.privileged_action = f"{method} {path}"
                require_role(self.account)
                if method == "GET":
                    self._throttle_key = (self.account["name"], row.path)
                    self._attempt_held = not _log_attempt_now(self.server, self._throttle_key)
                # Record the attempt before any privileged side effect (a GET in its quiet
                # minute holds it, and writes it with its outcome only if that fails).
                if not self._attempt_held:
                    access_log(self.account["name"], self.privileged_action, "attempt")
            if isinstance(row.call, str):
                getattr(self, row.call)()
                return
            if row.call is None:
                raise JobError("not found", 404)
            body = self._read_json(self.server.table.body_limit(row)) if method in _BODY_METHODS else None
            query = query_map(parsed.query)
            if method == "DELETE":
                query, body = _delete_request(query, body or {})
            request = Request(args, query, body)
            status, payload, ctype = routes.call(row, request)
            self._send(status, payload, ctype)
        except (BrokenPipeError, ConnectionResetError):
            return  # the client went away (a held poll the client gave up on)
        except JobError as exc:
            self._send(exc.status, {"error": str(exc)})
        except Exception:  # noqa: BLE001 — never expose local paths or credentials
            traceback.print_exc(file=sys.stderr)
            try:
                self._send(500, {"error": "internal error"})
            except (BrokenPipeError, ConnectionResetError):
                return

    def _health(self) -> None:
        """RP's /health body (``ok``, ``service``, ``session``) plus pid, uptime and the event boot id.

        Open to anyone on a loopback bind. On a network bind, once accounts exist, it needs a
        valid token like any ANY row, so a stranger on the LAN learns nothing (Cross, 2026-12-11).
        """
        if self.server.session_kind != "loopback" and self.account is None and accounts_initialized():
            raise JobError("authentication required", 401)
        self._send(200, {"ok": True, "service": SERVICE, "session": self._session(),
                         "pid": os.getpid(),
                         "uptime_seconds": int(time.monotonic() - self.server.started),
                         "boot": events.boot()})

    def _session(self) -> dict:
        return {"kind": getattr(self.server, "session_kind", "loopback"),
                "account": self.account,
                "accounts_initialized": accounts_initialized()}

    def _read_json(self, limit: int = _JSON_LIMIT) -> dict:
        raw = self._read_limited(limit)
        if not raw:
            return {}
        try:
            # Read as serde_json reads a Tauri invoke payload: no NaN/Infinity, finite numbers,
            # no lone surrogates, at most 127 levels of nesting.
            value = serde_loads(raw.decode("utf-8"))
        # ValueError also covers an integer past Python's digit limit and invalid UTF-8.
        except (ValueError, RecursionError) as exc:
            raise JobError(f"request body is not valid JSON: {_json_reason(exc)}") from exc
        if not isinstance(value, dict):
            raise JobError("body must be a JSON object")
        return value

    def _read_limited(self, limit: int) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError as exc:
            raise JobError("bad content length") from exc
        if length < 0 or length > limit:
            raise JobError("body is too large", 413)
        return self.rfile.read(length) if length else b""

    def _cors(self) -> None:
        origin = self.headers.get("Origin", "")
        # Only origins the overseer listed (allowed_origins) may read responses; never a wildcard.
        if origin.strip().lower() in getattr(self.server, "allowed_origins", ()):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "content-type, authorization")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
            self.send_header("Vary", "Origin")

    def _send(self, status: int, body: bytes | dict, content_type: str = "application/json; charset=utf-8") -> None:
        if getattr(self, "privileged_action", None) and self.account:
            action = self.privileged_action
            self.privileged_action = None
            key = getattr(self, "_throttle_key", None)
            success = 200 <= status <= 299
            if getattr(self, "_attempt_held", False):
                if not success:  # the pair is written after all
                    access_log(self.account["name"], action, "attempt")
                    access_log(self.account["name"], action, str(status))
            else:
                access_log(self.account["name"], action, str(status))
                if key is not None and success:
                    _logged_success(self.server, key)
        data = body if isinstance(body, bytes) else json.dumps(_sanitize_json(body), allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 405 and getattr(self, "_allow", None):
            self.send_header("Allow", self._allow)
        self._cors()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)


# Sibling imports come last so the modules can import each other in any order.
from .security import (
    _SAFE_METHODS,
    _host_allowed,
    _same_origin_write,
    _sanitize_json,
)
