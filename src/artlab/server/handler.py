"""HTTP request handler for the art lab and dashboard.

Part of :mod:`src.artlab.server` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import json
import re
import uuid
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse

from src.artlab.accounts import (
    accounts_initialized,
    audit,
    authenticate,
    list_accounts,
    require_role,
    save_account,
)
from src.artlab.jobs import (
    JobError,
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
from src.dashboard.api import claims as dashboard_claims
from src.dashboard.api import handle as dashboard_handle
from src.dashboard.api import query_map
from src.pipeline.catalog_routes import handle as catalog_handle
from src.pipeline.store import CONFIRM_KINDS, KIND_ALIASES, OVERSEER_KINDS
from src.pipeline.training_routes import handle as training_handle

from .security import _JSON_LIMIT


class ArtLabHandler(BaseHTTPRequestHandler):
    server_version = "RoguePlayArtLab/1.0"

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
        # Loopback dashboard: keep the terminal readable during a review session.
        return

    def _dispatch(self, method: str) -> None:
        self.account = None
        self.privileged_action = None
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
            static = _static(path) if method == "GET" else None
            if static is not None:
                self._send(200, static[0], static[1])
                return
            pipeline = _PIPELINE_PATH.fullmatch(path)
            if method == "POST" and pipeline and pipeline.group(2) == "/heartbeat":
                self._pipeline_heartbeat(pipeline.group(1))
                return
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
            self.account = ({"name": "preview-url", "role": "overseer"} if signed
                            else authenticate(authorization))
            if is_read and (preview_file or path.startswith(("/extract/", "/fs/"))):
                require_role(self.account)  # overseer-only reads (no audit: Range requests are chatty)
            privileged = self._overseer_route(method, path)
            if privileged:
                self.privileged_action = f"{method} {path}"
                require_role(self.account)
                # Record the attempt before any privileged side effect.
                audit(self.account["name"], self.privileged_action, "attempt")
            if self._admin(method, path):
                return
            if method == "GET" and path == "/health":
                self._send(200, {"ok": True, "service": "rogue-play-dashboard",
                                 "session": self._session()})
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
                self._send(201, extract_dashboard.export_job(self._read_json(), self.server.supervisor))
                return
            if dashboard_claims(method, path):
                query = query_map(parsed.query)
                image_name = self.headers.get("X-Image-Name")
                raw = b""
                body = None
                if method == "POST" and path.endswith("/image"):
                    raw = self._read_bytes()
                elif method in {"POST", "PUT", "PATCH"}:
                    limit = _ANNOTATIONS_LIMIT if (method == "PUT" and path.startswith("/research/bench/runs/") and path.endswith("/annotations")) else _JSON_LIMIT
                    body = self._read_json(limit)
                dashboard = dashboard_handle(method, path, query, body, raw, image_name)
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
        except (BrokenPipeError, ConnectionResetError):
            return  # client went away (page reload, aborted video Range request)
        except JobError as exc:
            self._send(exc.status, {"error": str(exc)})
        except Exception:  # noqa: BLE001 — never expose local paths or credentials
            try:
                self._send(500, {"error": "internal error"})
            except (BrokenPipeError, ConnectionResetError):
                return

    def _media_file(self, query: dict[str, list[str]], *, head_only: bool = False) -> None:
        """Serve one clip, still or model from a media root, with Range so players can seek."""
        from src.dashboard.review import media

        tree = (query.get("worktree") or [""])[0] or None
        path, ctype = media.file_info((query.get("root") or [""])[0], (query.get("path") or [""])[0], tree)
        self._send_ranged(path, ctype, head_only=head_only)

    def _playtests_stream(self, method: str, path: str, query: dict[str, list[str]]) -> bool:
        """Playtests routes that stream: raw-body uploads (temp file, never in memory) and ranged media GET."""
        from src.dashboard.playtests import routes as playtests
        from src.dashboard.playtests import store as playtests_store

        media = playtests.media_match(method, path)
        if media:
            file_path, ctype = playtests.media_file(media[0], media[1], query)
            self._send_ranged(file_path, ctype, cache="private, max-age=300", head_only=(method == "HEAD"))
            return True
        upload = playtests.match_upload(method, path)
        if not upload:
            return False
        kind, session_id = upload
        playtests_store.get_session(session_id)  # 404 before reading any body
        if kind == "telemetry" and self.headers.get("Content-Type", "").lower().startswith("application/json"):
            status, payload, ctype = playtests.handle(method, path, query, self._read_json())
            self._send(status, payload, ctype)
            return True
        limit = playtests.upload_limit(kind)
        try:
            length = int(self.headers.get("Content-Length", "") or -1)
        except ValueError:
            length = -1
        if length < 0:
            raise JobError("Content-Length is required", 411)
        if length > limit:
            raise JobError("body is too large", 413)
        tmp = playtests_store.tmp_dir() / f"up-{uuid.uuid4().hex}.part"
        try:
            remaining = length
            with tmp.open("wb") as out:
                while remaining > 0:
                    chunk = self.rfile.read(min(1 << 20, remaining))
                    if not chunk:
                        raise JobError("upload ended early")
                    out.write(chunk)
                    remaining -= len(chunk)
            status, payload, ctype = playtests.upload(kind, session_id, tmp, self.headers)
        finally:
            tmp.unlink(missing_ok=True)
        self._send(status, payload, ctype)
        return True

    def _send_ranged(self, path, ctype: str, cache: str = "no-store", *, head_only: bool = False) -> None:
        size = path.stat().st_size
        start, end, status = 0, size - 1, 200
        spec = self.headers.get("Range", "")
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", spec.strip()) if spec else None
        if match and size:
            lo, hi = match.groups()
            if lo == "" and hi == "":
                match = None
            elif lo == "":
                start, end = max(0, size - int(hi)), size - 1
            else:
                start = int(lo)
                end = min(int(hi), size - 1) if hi else size - 1
            if match:
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self._cors()
                    self.end_headers()
                    return
                status = 206
        length = end - start + 1 if size else 0
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self._cors()
        self.end_headers()
        if head_only:
            return
        with path.open("rb") as handle:
            handle.seek(start)
            remaining = length
            while remaining > 0:
                chunk = handle.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def _session(self) -> dict:
        return {"kind": getattr(self.server, "session_kind", "loopback"),
                "account": self.account,
                "accounts_initialized": accounts_initialized()}

    @staticmethod
    def _overseer_route(method: str, path: str) -> bool:
        if path in {"/stitch/workspace", "/stitch/adjustments", "/stitch/rerun"}:
            return True  # overseer-only: reads and writes pipeline output sidecars
        if path == "/playtests" or path.startswith("/playtests/"):
            return True  # overseer-only for every method: playtest media may be adult content
        if path == "/bus/claims":
            return True  # overseer-only: agent bus claims name agents and files
        if path.startswith("/research/bench/"):
            return True  # overseer-only: reads and writes benchmark/training runs & OG frames
        if path.startswith("/blind4/"):
            return True  # overseer-only: pick sheets, images, queue, progress and picks
        if path == "/research/runs/t1-batch" or path == "/research/runs/t1-batch/undo":
            return True  # overseer-only: preview or write a shot+seed T1 batch
        if path.startswith("/research/viz/"):
            return True  # overseer-only: aggregates bus agents/paths, playtest scores and bench runs
        if path == "/accounts" or path.startswith("/accounts/"):
            return True
        if method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return False
        return (path in {"/filters", "/settings", "/sources", "/training", "/comfy", "/worktree", "/tasks", "/tasks/read"}
                or path.startswith(("/filters/", "/settings/", "/sources/", "/training/", "/comfy/", "/tasks/", "/research/"))  # round 11l: journal appends, T1 checks, run launches
                or path in {"/extract/probe", "/extract/snapshot", "/extract/export", "/extract/preview",
                            "/extract/still", "/extract/export-job", "/extract/delete"}  # #202: overseer-only
                or path.endswith(("/promote", "/adult-confirm")))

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

    def _pipeline(self, method: str, path: str) -> bool:
        match = _PIPELINE_PATH.fullmatch(path)
        if match is None:
            return False
        job_id, action = match.groups()
        supervisor = self.server.supervisor
        if method == "GET" and action is None:
            if job_id:
                body = supervisor.store.get(job_id)
            else:
                body = {"jobs": supervisor.store.list(newest_first=True)}
            self._send(200, body)
            return True
        if method == "POST" and (job_id is None or action == "/cancel"):
            body = self._read_json()
            kind = supervisor.store.get(job_id)["kind"] if job_id else body.get("kind")
            canonical = KIND_ALIASES.get(kind, kind) if isinstance(kind, str) else None
            if isinstance(kind, str) and (kind in OVERSEER_KINDS or canonical in OVERSEER_KINDS):
                self.privileged_action = f"{method} {path}"
                require_role(self.account)
                audit(self.account["name"], self.privileged_action, "attempt")
                if (job_id is None and (kind in CONFIRM_KINDS or canonical in CONFIRM_KINDS)
                        and body.get("confirm") is not True):
                    raise JobError("confirm: true is required for this pipeline job")
            if job_id:
                self._send(200, supervisor.cancel(job_id))
            else:
                created = supervisor.enqueue(kind, body.get("payload"),
                                             priority=body.get("priority", 0),
                                             gpu_request=body.get("gpu_request"))
                self._send(201, created)
            return True
        raise JobError("not found", 404)

    def _pipeline_heartbeat(self, job_id: str) -> None:
        authorization = self.headers.get("Authorization", "")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token or not token.isascii():
            raise JobError("job token required", 401)
        if not self.server.supervisor.check_job_token(job_id, token):
            raise JobError("invalid job token", 401)
        if self.headers.get("Content-Length"):
            self._read_json()
        self._send(200, self.server.supervisor.heartbeat(job_id))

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

    def _read_json(self, limit: int = _JSON_LIMIT) -> dict:
        raw = self._read_limited(limit)
        if not raw:
            return {}
        try:
            value = json.loads(raw.decode("utf-8"))
        # ValueError also covers an integer past Python's digit limit.
        except (ValueError, RecursionError) as exc:
            raise JobError("body must be JSON") from exc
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
            self.send_header("Access-Control-Allow-Headers", "content-type, x-image-name, x-file-name, x-caption, x-timestamp, authorization")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
            self.send_header("Vary", "Origin")

    def _send(self, status: int, body: bytes | dict, content_type: str = "application/json; charset=utf-8") -> None:
        if getattr(self, "privileged_action", None) and self.account:
            action = self.privileged_action
            self.privileged_action = None
            audit(self.account["name"], action, str(status))
        data = body if isinstance(body, bytes) else json.dumps(_sanitize_json(body), allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._cors()
        self.end_headers()
        self.wfile.write(data)


# Sibling imports come last so the modules can import each other in any order.
from .security import (
    _ANNOTATIONS_LIMIT,
    _IMAGE_LIMIT,
    _JOB_PATH,
    _PIPELINE_PATH,
    _PREVIEW_FILE,
    _SAFE_METHODS,
    _host_allowed,
    _same_origin_write,
    _sanitize_json,
    _static,
)
