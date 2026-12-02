"""Playtests tab routes under ``/playtests/`` (dispatched from ``dashboard/api.py``).

Every route is overseer-only, reads included (``artlab/server.py``). Raw-body uploads and the
Range-served media GET are handled by the server through ``match_upload``/``upload``/``media_file``
because they stream; everything else is JSON through ``claims``/``handle``.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.artlab.jobs import JobError
from src.dashboard import playtests_store as store

JSON = "application/json; charset=utf-8"
_ID = r"([0-9a-f]{32})"
_IT = r"([0-9a-f]{12})"
_SESSION = re.compile(rf"^/playtests/sessions/{_ID}$")
_MEDIA_ADD = re.compile(rf"^/playtests/sessions/{_ID}/media$")
_MEDIA = re.compile(rf"^/playtests/sessions/{_ID}/media/{_IT}$")
_TELE_ADD = re.compile(rf"^/playtests/sessions/{_ID}/telemetry$")
_TELE_SUMMARY = re.compile(rf"^/playtests/sessions/{_ID}/telemetry/{_IT}/summary$")
_TELE = re.compile(rf"^/playtests/sessions/{_ID}/telemetry/{_IT}$")


def _q(query: dict[str, list[str]], key: str) -> str:
    return (query.get(key) or [""])[0]


def is_playtests(path: str) -> bool:
    return path == "/playtests" or path.startswith("/playtests/")


def match_upload(method: str, path: str) -> tuple[str, str] | None:
    """('media'|'telemetry', session_id) for a raw-body POST the server must stream."""
    if method != "POST":
        return None
    for kind, pattern in (("media", _MEDIA_ADD), ("telemetry", _TELE_ADD)):
        found = pattern.fullmatch(path)
        if found:
            return kind, found.group(1)
    return None


def upload_limit(kind: str) -> int:
    return store.VIDEO_MAX if kind == "media" else store.TELEMETRY_MAX


def media_match(method: str, path: str) -> tuple[str, str] | None:
    found = _MEDIA.fullmatch(path) if method in {"GET", "HEAD"} else None
    return (found.group(1), found.group(2)) if found else None


def media_file(session_id: str, media_id: str, query: dict[str, list[str]]):
    return store.media_file(session_id, media_id, _q(query, "thumb") in {"1", "true"})


def upload(kind: str, session_id: str, tmp_path: Path, headers) -> tuple[int, dict, str]:
    """Finish a streamed upload that ``tmp_path`` now holds. Always consumes/removes the temp file."""
    try:
        if kind == "media":
            item = store.add_media(session_id, tmp_path, headers.get("X-File-Name"),
                                   headers.get("X-Caption"), headers.get("X-Timestamp"))
        else:
            item = store.add_telemetry(session_id, tmp_path, headers.get("X-File-Name"))
        return 201, item, JSON
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def claims(method: str, path: str) -> bool:
    if path in {"/playtests/sessions"}:
        return method in {"GET", "POST"}
    if path in {"/playtests/telemetry/candidates", "/playtests/compare"}:
        return method == "GET"
    if path == "/playtests/reindex":
        return method == "POST"
    if _SESSION.fullmatch(path):
        return method in {"GET", "PATCH", "DELETE"}
    if _MEDIA.fullmatch(path):
        return method in {"PATCH", "DELETE"}  # GET is the ranged file, served by the server
    if _TELE_ADD.fullmatch(path):
        return method == "POST"  # JSON {"auto": true}; raw uploads are intercepted by the server
    if _TELE_SUMMARY.fullmatch(path):
        return method == "GET"
    if _TELE.fullmatch(path):
        return method == "DELETE"
    return False


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None):
    if path == "/playtests/sessions":
        if method == "GET":
            return 200, store.list_sessions(query), JSON
        if method == "POST":
            return 201, store.create_session(body or {}), JSON
    if path == "/playtests/telemetry/candidates" and method == "GET":
        return 200, store.telemetry_candidates(), JSON
    if path == "/playtests/compare" and method == "GET":
        return 200, store.compare(_q(query, "group") or "build", _q(query, "metric") or "avg"), JSON
    if path == "/playtests/reindex" and method == "POST":
        return 200, store.reindex(), JSON
    found = _SESSION.fullmatch(path)
    if found:
        sid = found.group(1)
        if method == "GET":
            return 200, store.get_session(sid), JSON
        if method == "PATCH":
            return 200, store.update_session(sid, body or {}), JSON
        if method == "DELETE":
            return 200, store.delete_session(sid), JSON
    found = _MEDIA.fullmatch(path)
    if found:
        sid, mid = found.groups()
        if method == "PATCH":
            return 200, store.patch_media(sid, mid, body or {}), JSON
        if method == "DELETE":
            return 200, store.delete_media(sid, mid), JSON
    found = _TELE_ADD.fullmatch(path)
    if found and method == "POST":
        if not (body or {}).get("auto"):
            raise JobError('send the .jsonl bytes as the raw body, or JSON {"auto": true}')
        return 201, store.add_telemetry(found.group(1), None, None, auto=True), JSON
    found = _TELE_SUMMARY.fullmatch(path)
    if found and method == "GET":
        return 200, store.telemetry_summary(*found.groups()), JSON
    found = _TELE.fullmatch(path)
    if found and method == "DELETE":
        return 200, store.delete_telemetry(*found.groups()), JSON
    return None
