"""HTTP request handler for the merged control server.

Part of :mod:`src.server` (split from one module; the package re-exports every name).

One handler class serves both products. After the request gate, which every route passes, a
path under ``/ca/`` is CA's: the route table of ``src.agents.routes``, the role contract (OPEN,
ANY, OVERSEER), the access log and serde_json body errors. Any other path, ``/health``
included, is Rogue Play's: ``_dispatch_rp`` runs Rogue Play's chain of checks and its own
``routes`` functions, logs to its audit file and reports body errors in its own words."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

from src.agents import events
from src.agents.routes import OPEN, OVERSEER
from src.agents.serde_json import loads as serde_loads
from src.server import routes
from src.server.accounts import (
    access_log,
    accounts_initialized,
    audit,
    authenticate,
    list_accounts,
    require_role,
    save_account,
)
from src.shared.errors import JobError
from src.shared.request import Request, query_map

from .rp_handler import RPHandlerMixin
from .security import _ANNOTATIONS_LIMIT, _IMAGE_LIMIT, _JSON_LIMIT

try:  # Rogue Play's handlers; a failure here is reported as a 503 on its routes, not at import.
    from src.artlab.jobs import (
        attach_image,
        create_job,
        decide_job,
        edit_job,
        get_job,
        image_bytes,
        list_jobs,
        record_comfy,
        undo_job,
        workflow_names,
    )
    from src.artlab.presets import describe_presets
    from src.artlab.settings_routes import handle as settings_handle
    from src.supervise.catalog_routes import handle as catalog_handle
    from src.supervise.training_routes import handle as training_handle
except Exception as _exc:  # noqa: BLE001
    RP_HANDLER_ERROR: str | None = f"{type(_exc).__name__}: {_exc}"
else:
    RP_HANDLER_ERROR = None

SERVICE = "ca-control"
# The service names this server answers as: CA's, and Rogue Play's, which its dashboard's probe
# looks for in the raw reply.
FAMILIES = ("ca-control", "rogue-play-dashboard")
# Methods whose JSON body is read. DELETE is one: ``DELETE /ca/harness/sessions/embedded`` takes
# ``{id}`` in its body (Cross's brief, 2026-12-11). An empty body reads as ``{}``.
_BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# A successful OVERSEER GET is logged, attempt and outcome together, at most once per this many
# seconds per (account, route pattern) (Cross, 2026-12-11). Failures and every other method
# are logged every time.
GET_LOG_INTERVAL = 60.0
_THROTTLE_LOCK = threading.Lock()


# What a CORS preflight may ask for: Rogue Play's upload headers belong to its routes only.
_CORS_HEADERS = {
    "ca": "content-type, authorization",
    "rp": "content-type, x-image-name, x-file-name, x-caption, x-timestamp, authorization",
}


_NOT_ROGUE_PLAY = ("this route needs files of the host repository, which is not Rogue Play's "
                   "(it has no pipeline/)")


def _host_policy(path: str) -> str:
    """Which Host rule judges ``path``: CA's for ``/ca/``, either product's for ``/health``,
    Rogue Play's for the rest (see ``security._host_allowed``)."""
    return "health" if path == "/health" else _family_of(path)


def _family_of(path: str) -> str:
    """``"ca"`` for a path under ``/ca/``, ``"rp"`` (Rogue Play's, ``/health`` included) otherwise."""
    return "ca" if path.startswith("/ca/") else "rp"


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


def _in_host(filename) -> bool:
    """True when ``filename`` lies under the host repository (not under the data root)."""
    from common.paths import repo_root

    try:
        Path(filename).resolve().relative_to(repo_root().resolve())
    except (TypeError, ValueError):
        return False
    return True


class ControlHandler(RPHandlerMixin, BaseHTTPRequestHandler):
    server_version = "CAControl/1.0"
    # Set per request: "ca" for a path under /ca/, "rp" for any other.
    _family = "rp"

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
        self._family = _family_of(urlparse(self.path).path)
        if host and not _host_allowed(self.server, host, _host_policy(urlparse(self.path).path)):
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
        self._family = "rp"
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            if ".." in path or "\\" in path:
                raise JobError("not found", 404)
            self._family = _family_of(path)
            # The request gate, before any route: see _host_allowed and _same_origin_write.
            # An HTTP/1.0 client sends no Host; a browser always does.
            host = self.headers.get("Host", "").strip().lower()
            if host and not _host_allowed(self.server, host, _host_policy(path)):
                raise JobError("host not allowed", 403)
            if method not in _SAFE_METHODS and not _same_origin_write(self.server, self.headers, host):
                raise JobError("cross-site request refused", 403)
            if self._family == "ca":
                self._dispatch_ca(method, path, parsed)
            else:
                self._dispatch_rp(method, path, parsed)
        except (BrokenPipeError, ConnectionResetError):
            return  # the client went away (a held poll, a page reload, an aborted Range request)
        except JobError as exc:
            message = str(exc)
            if exc.status == 503 and message.startswith("catalog bridge communication failed") \
                    and self._family == "rp" and not routes.host_is_rogue_play():
                message = _NOT_ROGUE_PLAY  # the bridge starts in the host's pipeline/, which is not there
            self._send(exc.status, {"error": message})
        except FileNotFoundError as exc:
            if self._family == "rp" and not routes.host_is_rogue_play() and _in_host(exc.filename):
                # Rogue Play's handlers read game/, pipeline/ and .agent/ of the host repository.
                print(f"rogue play route {self.path.split('?')[0]}: missing {exc.filename}", file=sys.stderr)
                self._send(503, {"error": _NOT_ROGUE_PLAY})
            else:
                self._internal_error()
        except Exception:  # noqa: BLE001 — never expose local paths or credentials
            self._internal_error()

    def _internal_error(self) -> None:
        traceback.print_exc(file=sys.stderr)
        try:
            self._send(500, {"error": "internal error"})
        except (BrokenPipeError, ConnectionResetError):
            return

    def _dispatch_ca(self, method: str, path: str, parsed) -> None:
        """A ``/ca/`` request: CA's route table and role contract."""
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

    def _dispatch_rp(self, method: str, path: str, parsed) -> None:
        """Any other request: Rogue Play's chain of checks, as its ``ArtLabHandler`` ran them."""
        static = _static(path) if method == "GET" else None
        if static is not None:
            self._send(200, static[0], static[1])
            return
        pipeline = _PIPELINE_PATH.fullmatch(path)
        if method == "POST" and pipeline and pipeline.group(2) == "/heartbeat":
            self._pipeline_heartbeat(pipeline.group(1))
            return
        broken = routes.RP_UNAVAILABLE or RP_HANDLER_ERROR
        if broken and path != "/health":
            raise JobError(f"Rogue Play routes are not available on this server: {broken}", 503)
        authorization = self.headers.get("Authorization", "")
        is_read = method in {"GET", "HEAD"}
        preview_file = _PREVIEW_FILE.fullmatch(path) if is_read else None
        signed = False
        frame_req = is_read and path == "/extract/frame"
        if frame_req and not authorization:
            from src.dashboard.review import extract as extract_dashboard
            query = query_map(parsed.query)
            # <img> cannot send a bearer: accept the short-lived HMAC minted with the row's url.
            signed = extract_dashboard.verify_frame((query.get("path") or [""])[0],
                                               (query.get("sig") or [""])[0], (query.get("exp") or [""])[0])
        if preview_file and not authorization:
            from src.dashboard.review import extract as extract_dashboard
            query = query_map(parsed.query)
            # Short-lived signed URL bound to this preview id (no bearer in the URL).
            signed = extract_dashboard.verify_preview(
                preview_file.group(1), (query.get("sig") or [""])[0], (query.get("exp") or [""])[0])
            if not signed:
                # #207 legacy: a <video> tag cannot send headers; accept ?token= for the proxy file only.
                token = (query.get("token") or [""])[0]
                authorization = f"Bearer {token}" if token else ""
        if path == "/health":
            try:
                self.account = authenticate(authorization)
            except JobError:
                self.account = None  # /health answers anyone it can, as CA's OPEN row does (see _health)
        else:
            self.account = ({"name": "preview-url", "role": "overseer"} if signed
                            else authenticate(authorization))
        # Who may call what is server/routes.py. Reads are not audited: Range requests are chatty.
        if routes.overseer_read(method, path):
            require_role(self.account)
        if routes.overseer_route(method, path):
            self.privileged_action = f"{method} {path}"
            require_role(self.account)
            # Record the attempt before any privileged side effect.
            audit(self.account["name"], self.privileged_action, "attempt")
        if self._admin(method, path):
            return
        if path == "/health":
            if method != "GET":
                self._allow = ", ".join(self.server.table.methods(path))
                raise JobError("method not allowed", 405)
            self._health()
            return
        if preview_file:
            from src.dashboard.review import extract as extract_dashboard
            pid, ext = preview_file.group(1), preview_file.group(2)
            final = extract_dashboard.preview_path(pid, ext)
            if not final.is_file() and ext == "ogv":
                # Back-compat for legacy callers requesting .ogv when default preview is .mp4.
                alt = extract_dashboard.preview_path(pid)
                if alt.is_file():
                    final = alt
            if not final.is_file():
                raise JobError("preview not found", 404)
            ctype = "video/mp4" if final.suffix == ".mp4" else "video/ogg"
            self._send_ranged(final, ctype, cache="private, max-age=3600", head_only=(method == "HEAD"))
            return
        if is_read and path == "/media/file":
            self._media_file(query_map(parsed.query), head_only=(method == "HEAD"))
            return
        if path.startswith("/playtests/") and self._playtests_stream(method, path, query_map(parsed.query)):
            return
        if catalog_handle(self, method, path, query_map(parsed.query)):
            return
        if settings_handle(self, method, path):
            return
        if training_handle(self, method, path):
            return
        if self._pipeline(method, path):
            return
        if frame_req:
            from src.dashboard.review import extract as extract_dashboard
            served, ctype = extract_dashboard.frame_file(query_map(parsed.query))
            self._send_ranged(served, ctype, cache="private, max-age=3600", head_only=(method == "HEAD"))
            return
        if method == "POST" and path == "/extract/export-job":
            from src.dashboard.review import extract as extract_dashboard
            body = self._read_json()
            extract_dashboard.export_job_payload(body)  # a bad body must not start the pipeline supervisor
            self._send(201, extract_dashboard.export_job(body, self.server.supervisor))
            return
        if routes.claims(method, path):
            query = query_map(parsed.query)
            image_name = self.headers.get("X-Image-Name")
            raw = b""
            body = None
            if method == "POST" and path.endswith("/image"):
                raw = self._read_bytes()
            elif method in {"POST", "PUT", "PATCH"}:
                limit = _ANNOTATIONS_LIMIT if (method == "PUT" and path.startswith("/research/bench/runs/") and path.endswith("/annotations")) else _JSON_LIMIT
                body = self._read_json(limit)
            dashboard = routes.handle(method, path, query, body, raw, image_name)
            if dashboard is None:
                raise JobError("not found", 404)
            if path == "/overview" and isinstance(dashboard[1], dict):
                dashboard[1]["session"] = self._session()
            self._send(dashboard[0], dashboard[1], dashboard[2])
            return
        if method == "GET" and path == "/workflows":
            self._send(200, {"workflows": workflow_names()})
            return
        if method == "GET" and path == "/presets":
            self._send(200, {"presets": describe_presets()})
            return
        if method == "GET" and path == "/jobs":
            self._send(200, {"jobs": list_jobs()})
            return
        if method == "POST" and path == "/jobs":
            body = self._read_json()
            created = create_job(
                workflow=body.get("workflow"),
                prompt=body.get("prompt"),
                seed=body.get("seed"),
                asset_id=body.get("asset_id") or None,
            )
            self._send(201, created)
            return
        match = _JOB_PATH.fullmatch(path)
        if match is None:
            raise JobError("not found", 404)
        job_id, action = match.group(1), match.group(2)
        self._job(method, job_id, action)

    def _admin(self, method: str, path: str) -> bool:
        if path == "/accounts":
            if method == "GET":
                self._send(200, {"accounts": list_accounts()})
                return True
            if method in {"POST", "PUT"}:
                body = self._read_json()
                result = save_account(body.get("name"), body.get("role"),
                                      body.get("enabled", True), grants=body.get("grants"))
                self._send(200, result)
                return True
        # Pipeline list validators and source workers own these mutations.
        # Until wired, overseers get an explicit hook; partners fail before dispatch.
        # Reads fall through to the normal 404 so partner-visible GETs can land later.
        # /settings/cloud is wired via settings_routes, so exclude it.
        if method != "GET" and (path.startswith(("/filters/", "/sources/")) or
                (path.startswith("/settings/") and not path.startswith("/settings/cloud"))):
            raise JobError("pipeline settings integration is not implemented", 501)
        return False

    def _health(self) -> None:
        """RP's /health body (``ok``, ``service``, ``session``) plus pid, uptime, the event boot id
        and the ``families`` served.

        Open to anyone on a loopback bind. On a network bind, once accounts exist, it needs a
        valid token like any ANY row, so a stranger on the LAN learns nothing (Cross, 2026-12-11).
        """
        if self.server.session_kind != "loopback" and self.account is None and accounts_initialized():
            raise JobError("authentication required", 401)
        self._send(200, {"ok": True, "service": SERVICE, "families": list(FAMILIES),
                         "session": self._session(),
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
        if self._family == "rp":
            try:
                value = json.loads(raw.decode("utf-8"))
            # ValueError also covers an integer past Python's digit limit.
            except (ValueError, RecursionError) as exc:
                raise JobError("body must be JSON") from exc
            if not isinstance(value, dict):
                raise JobError("body must be a JSON object")
            return value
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

    def _read_bytes(self) -> bytes:
        return self._read_limited(_IMAGE_LIMIT)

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
            self.send_header("Access-Control-Allow-Headers", _CORS_HEADERS[self._family])
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
            self.send_header("Vary", "Origin")

    def _access_log_outcome(self, action: str, status: int) -> None:
        """CA's log lines for a privileged call's outcome (see ``GET_LOG_INTERVAL``)."""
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

    def _send(self, status: int, body: bytes | dict, content_type: str = "application/json; charset=utf-8") -> None:
        if getattr(self, "privileged_action", None) and self.account:
            action = self.privileged_action
            self.privileged_action = None
            if self._family == "rp":
                audit(self.account["name"], action, str(status))
            else:
                self._access_log_outcome(action, status)
        if status == 500 and self._family == "rp" and self.path.split("?")[0] != "/health" \
                and not routes.host_is_rogue_play():
            # A Rogue Play module that failed on a host without Rogue Play's files: say so (a 500
            # reads as a bug in this server). The original text goes to stderr.
            print(f"rogue play route {self.path.split('?')[0]}: {body!r}", file=sys.stderr)
            status, body = 503, {"error": _NOT_ROGUE_PLAY}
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

    def _job(self, method: str, job_id: str, action: str | None) -> None:
        if method == "GET" and action is None:
            self._send(200, get_job(job_id))
            return
        if method == "GET" and action == "image":
            self._send(200, image_bytes(job_id), "image/png")
            return
        if method == "POST" and action == "image":
            self._send(200, attach_image(job_id, self._read_bytes()))
            return
        if method == "POST" and action == "edit":
            body = self._read_json()
            self._send(
                200,
                edit_job(
                    job_id,
                    x=body.get("x"),
                    y=body.get("y"),
                    w=body.get("w"),
                    h=body.get("h"),
                    rotate_degrees=body.get("rotate"),
                ),
            )
            return
        if method == "POST" and action == "undo":
            self._send(200, undo_job(job_id))
            return
        if method == "POST" and action == "decision":
            payload = self._read_json()
            self._send(
                200,
                decide_job(job_id, decision=str(payload.get("decision") or ""), note=str(payload.get("note") or "")),
            )
            return
        if method == "POST" and action == "comfy":
            payload = self._read_json()
            url = payload.get("url")
            self._send(200, record_comfy(job_id, url if isinstance(url, str) and url else None))
            return
        raise JobError("not found", 404)


# Sibling imports come last so the modules can import each other in any order.
from .security import (
    _JOB_PATH,
    _PIPELINE_PATH,
    _PREVIEW_FILE,
    _SAFE_METHODS,
    _host_allowed,
    _same_origin_write,
    _sanitize_json,
    _static,
)

# Rogue Play's name for the handler class (its tests and ``DashboardHTTPServer`` use it).
ArtLabHandler = ControlHandler
