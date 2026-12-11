"""Rogue Play's streaming and pipeline-job handler methods, copied from its ``ArtLabHandler``.

Part of :mod:`src.server`. ``ControlHandler`` inherits these; they use the handler's own
``_send``, ``_read_json``, ``account`` and ``privileged_action``, and the server's ``supervisor``.
Imports are made inside the methods, as Rogue Play's were, so this module loads anywhere."""

from __future__ import annotations

import re
import uuid

from src.server.accounts import audit, require_role
from src.shared.errors import JobError
from src.shared.request import query_map  # noqa: F401
from src.server import routes


class RPHandlerMixin:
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
            status, payload, ctype = routes.handle(
                method, path, query, self._read_json(), b"", None)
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

    def _pipeline(self, method: str, path: str) -> bool:
        from .security import _PIPELINE_PATH

        match = _PIPELINE_PATH.fullmatch(path)
        if match is None:
            return False
        job_id, action = match.groups()
        from src.supervise.store import CONFIRM_KINDS, KIND_ALIASES, OVERSEER_KINDS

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
