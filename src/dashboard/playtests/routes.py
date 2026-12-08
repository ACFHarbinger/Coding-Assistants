"""Playtests tab: the parts of ``/playtests/`` that are more than a store call.

``src/server/routes.py`` lists the routes; every one is overseer-only, reads included.
Raw-body uploads and the Range-served media GET are answered by the server through
``match_upload``/``upload``/``media_file`` because they stream.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.dashboard.playtests import store
from src.shared.errors import JobError
from src.shared.request import Request

JSON = "application/json; charset=utf-8"
_ID = r"([0-9a-f]{32})"
_IT = r"([0-9a-f]{12})"
_MEDIA_ADD = re.compile(rf"^/playtests/sessions/{_ID}/media$")
_MEDIA = re.compile(rf"^/playtests/sessions/{_ID}/media/{_IT}$")
_TELE_ADD = re.compile(rf"^/playtests/sessions/{_ID}/telemetry$")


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


def add_telemetry_auto(r: Request):
    """JSON ``{"auto": true}`` on the telemetry route; the server streams raw uploads itself."""
    if not r.body.get("auto"):
        raise JobError('send the .jsonl bytes as the raw body, or JSON {"auto": true}')
    return store.add_telemetry(r.args[0], None, None, auto=True)


def compare(r: Request):
    return store.compare(r.q("group") or "build", r.q("metric") or "avg")
