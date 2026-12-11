"""Playtest session storage, index database, scoring and listing.

Part of :mod:`src.dashboard.playtests.store` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import shutil
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

from common.paths import repo_root

from src.shared.errors import JobError

SESSION_RE = re.compile(r"^[0-9a-f]{32}$")
ITEM_RE = re.compile(r"^[0-9a-f]{12}$")
_TESTER = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")
_PROTO = re.compile(r"^[A-Za-z0-9_-]{1,16}$")
_BUILD_STR = re.compile(r"^[A-Za-z0-9_.+:/ -]{0,64}$")

SCORE_KEYS = ("fun", "clarity", "difficulty", "pacing", "appeal", "would_replay")
METRICS = SCORE_KEYS + ("avg",)
NOTES_MAX = 100_000
IMAGE_MAX = 25 * 1024 * 1024
VIDEO_MAX = 200 * 1024 * 1024
TELEMETRY_MAX = 20 * 1024 * 1024
VIDEO_SECONDS_MAX = 60.0
MAX_CUSTOM = 20

_LOCK = threading.RLock()
_DB_READY: set[str] = set()


# ---------------------------------------------------------------- paths


def root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_PLAYTESTS_DIR", "").strip()
    path = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data" / "private" / "playtests"
    path = path.resolve()
    repo = repo_root().resolve()
    if path == repo or repo in path.parents:
        raise JobError("playtests directory must be outside the repository", 500)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def tmp_dir() -> Path:
    """Scratch folder on the same filesystem as the store, for streamed uploads."""
    path = root() / ".tmp"
    path.mkdir(exist_ok=True, mode=0o700)
    return path


def _session_dir(session_id: str) -> Path:
    if not isinstance(session_id, str) or not SESSION_RE.fullmatch(session_id):
        raise JobError("unknown session", 404)
    base = root()
    path = (base / session_id).resolve()
    if path.parent != base:
        raise JobError("unknown session", 404)
    return path


def _check_item(item_id: str) -> str:
    if not isinstance(item_id, str) or not ITEM_RE.fullmatch(item_id):
        raise JobError("unknown item", 404)
    return item_id


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _write_json(path: Path, value: dict) -> None:
    tmp = path.with_name(path.name + f".{secrets.token_hex(4)}.tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


# ---------------------------------------------------------------- validation


def _num(value, name: str, lo: float, hi: float):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value) or not lo <= value <= hi:
        raise JobError(f"{name} must be a number between {lo:g} and {hi:g}")
    return value


def _score(value, name: str):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 10:
        raise JobError(f"{name} must be an integer 1-10 or null")
    return value


def _text(value, name: str, pattern: re.Pattern | None, maxlen: int):
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value) > maxlen or (pattern and not pattern.fullmatch(value)):
        raise JobError(f"invalid {name}")
    return value


def _apply(session: dict, body: dict) -> None:
    """Validate ``body`` and merge the supplied fields into ``session`` (in place)."""
    if not isinstance(body, dict):
        raise JobError("body must be a JSON object")
    if "status" in body:
        if body["status"] not in {"draft", "final"}:
            raise JobError("status must be draft or final")
        session["status"] = body["status"]
    if "build" in body:
        build = body["build"]
        if build is None:
            build = {}
        if not isinstance(build, dict):
            raise JobError("build must be an object")
        merged = dict(session.get("build") or {})
        for key in ("commit", "version"):
            if key in build:
                merged[key] = _text(build[key], f"build.{key}", _BUILD_STR, 64)
        session["build"] = {"commit": merged.get("commit"), "version": merged.get("version")}
    if "platform" in body:
        session["platform"] = _text(body["platform"], "platform", _BUILD_STR, 64)
    if "tester" in body:
        session["tester"] = _text(body["tester"], "tester", _TESTER, 32)
    if "prototype" in body:
        session["prototype"] = _text(body["prototype"], "prototype", _PROTO, 16)
    if "duration_s" in body:
        session["duration_s"] = _num(body["duration_s"], "duration_s", 0, 1_000_000)
    if "notes" in body:
        notes = body["notes"]
        if notes is None:
            notes = ""
        if not isinstance(notes, str) or len(notes) > NOTES_MAX:
            raise JobError(f"notes must be text of at most {NOTES_MAX} characters")
        session["notes"] = notes
    if "scores" in body:
        scores = body["scores"]
        if not isinstance(scores, dict):
            raise JobError("scores must be an object")
        merged = dict(session.get("scores") or {})
        for key, value in scores.items():
            if key not in SCORE_KEYS:
                raise JobError(f"unknown score {str(key)[:40]!r}")
            merged[key] = _score(value, key)
        session["scores"] = {key: merged.get(key) for key in SCORE_KEYS}
    if "custom_scores" in body:
        rows = body["custom_scores"]
        if rows is None:
            rows = []
        if not isinstance(rows, list) or len(rows) > MAX_CUSTOM:
            raise JobError(f"custom_scores must be a list of at most {MAX_CUSTOM}")
        clean = []
        for row in rows:
            if not isinstance(row, dict):
                raise JobError("custom score must be an object")
            name = row.get("name")
            if not isinstance(name, str) or not name.strip() or len(name) > 40:
                raise JobError("custom score name must be 1-40 characters")
            item = {"name": name.strip(), "value": _score(row.get("value"), "custom score value")}
            if item["value"] is None:
                raise JobError("custom score value is required")
            comment = row.get("comment")
            if comment not in (None, ""):
                if not isinstance(comment, str) or len(comment) > 500:
                    raise JobError("custom score comment must be at most 500 characters")
                item["comment"] = comment
            clean.append(item)
        session["custom_scores"] = clean


def _score_avg(session: dict) -> float | None:
    values = [v for v in (session.get("scores") or {}).values() if isinstance(v, int)]
    return round(sum(values) / len(values), 3) if values else None


# ---------------------------------------------------------------- SQLite index


def _connect() -> sqlite3.Connection:
    base = root()
    db_path = base / "playtests.db"
    fresh = not db_path.exists()
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, created_at TEXT, updated_at TEXT,"
        " build_commit TEXT, build_version TEXT, platform TEXT, tester TEXT, prototype TEXT,"
        " duration_s REAL, status TEXT, score_avg REAL, media_count INTEGER, telemetry_count INTEGER,"
        " search TEXT, s_fun INTEGER, s_clarity INTEGER, s_difficulty INTEGER, s_pacing INTEGER,"
        " s_appeal INTEGER, s_would_replay INTEGER)"
    )
    conn.execute("CREATE INDEX IF NOT EXISTS sessions_created ON sessions(created_at)")
    key = str(db_path)
    if fresh and key not in _DB_READY:
        _DB_READY.add(key)
        _reindex(conn)
    _DB_READY.add(key)
    return conn


def _index(conn: sqlite3.Connection, session: dict) -> None:
    build = session.get("build") or {}
    scores = session.get("scores") or {}
    search = " ".join(str(x) for x in (session.get("tester"), session.get("prototype"), build.get("commit"),
                                       build.get("version"), session.get("platform"), session.get("notes")) if x).lower()
    conn.execute(
        "INSERT OR REPLACE INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (session["id"], session["created_at"], session["updated_at"], build.get("commit"), build.get("version"),
         session.get("platform"), session.get("tester"), session.get("prototype"), session.get("duration_s"),
         session.get("status"), _score_avg(session), len(session.get("media") or []),
         len(session.get("telemetry") or []), search,
         *(scores.get(key) for key in SCORE_KEYS)),
    )


def _reindex(conn: sqlite3.Connection) -> int:
    conn.execute("DELETE FROM sessions")
    count = 0
    for folder in sorted(root().iterdir()):
        if not folder.is_dir() or not SESSION_RE.fullmatch(folder.name):
            continue
        try:
            session = json.loads((folder / "session.json").read_text(encoding="utf-8"))
            if session.get("id") != folder.name:
                continue
            _index(conn, session)
            count += 1
        except (OSError, ValueError, KeyError, TypeError):
            continue
    conn.commit()
    return count


def reindex() -> dict:
    with _LOCK:
        conn = _connect()
        try:
            return {"sessions": _reindex(conn)}
        finally:
            conn.close()


def _save(session: dict) -> dict:
    session["updated_at"] = _now()
    folder = _session_dir(session["id"])
    _write_json(folder / "session.json", session)
    conn = _connect()
    try:
        _index(conn, session)
        conn.commit()
    finally:
        conn.close()
    return session


# ---------------------------------------------------------------- sessions


def create_session(body: dict) -> dict:
    session = {
        "id": secrets.token_hex(16), "created_at": _now(), "updated_at": _now(), "status": "draft",
        "build": {"commit": None, "version": None}, "platform": None, "tester": None, "prototype": None,
        "duration_s": None, "notes": "", "scores": {key: None for key in SCORE_KEYS},
        "custom_scores": [], "media": [], "telemetry": [],
    }
    _apply(session, body or {})
    with _LOCK:
        folder = _session_dir(session["id"])
        (folder / "media").mkdir(parents=True, mode=0o700)
        (folder / "telemetry").mkdir(mode=0o700)
        return _save(session)


def get_session(session_id: str) -> dict:
    path = _session_dir(session_id) / "session.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise JobError("unknown session", 404) from None
    except (OSError, ValueError):
        raise JobError("session file is unreadable", 500) from None


def update_session(session_id: str, body: dict) -> dict:
    with _LOCK:
        session = get_session(session_id)
        _apply(session, body or {})
        return _save(session)


def delete_session(session_id: str) -> dict:
    with _LOCK:
        folder = _session_dir(session_id)
        if not (folder / "session.json").is_file():
            raise JobError("unknown session", 404)
        shutil.rmtree(folder)
        conn = _connect()
        try:
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
        finally:
            conn.close()
    return {"deleted": True}


def _q(query: dict, key: str) -> str:
    return ((query.get(key) or [""])[0] or "").strip()


def _int(query: dict, key: str, default: int, lo: int, hi: int) -> int:
    raw = _q(query, key)
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        raise JobError(f"{key} must be an integer") from None


def list_sessions(query: dict) -> dict:
    where, args = [], []
    build = _q(query, "build")
    if build:
        where.append("(build_commit = ? OR build_version = ?)")
        args += [build, build]
    for key in ("prototype", "tester", "status"):
        value = _q(query, key)
        if value:
            where.append(f"{key} = ?")
            args.append(value)
    needle = _q(query, "q").lower()
    if needle:
        escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("search LIKE ? ESCAPE '\\'")
        args.append(f"%{escaped}%")
    sort = _q(query, "sort") or "date"
    if sort not in {"date", "score"}:
        raise JobError("sort must be date or score")
    order = (_q(query, "order") or "desc").lower()
    if order not in {"asc", "desc"}:
        raise JobError("order must be asc or desc")
    column = "created_at" if sort == "date" else "score_avg"
    clause = f"WHERE {' AND '.join(where)}" if where else ""
    limit, offset = _int(query, "limit", 50, 1, 200), _int(query, "offset", 0, 0, 10_000_000)
    conn = _connect()
    try:
        total = conn.execute(f"SELECT COUNT(*) FROM sessions {clause}", args).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM sessions {clause} ORDER BY ({column} IS NULL), {column} {order.upper()}, id LIMIT ? OFFSET ?",
            [*args, limit, offset]).fetchall()
    finally:
        conn.close()
    sessions = [{
        "id": r["id"], "created_at": r["created_at"], "build": {"commit": r["build_commit"], "version": r["build_version"]},
        "platform": r["platform"], "tester": r["tester"], "prototype": r["prototype"], "duration_s": r["duration_s"],
        "status": r["status"], "score_avg": r["score_avg"], "media_count": r["media_count"],
        "telemetry_count": r["telemetry_count"],
    } for r in rows]
    return {"sessions": sessions, "total": total}
