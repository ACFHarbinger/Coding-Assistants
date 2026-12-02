"""Playtest sessions: session.json storage, SQLite index, upload validation, compare.

Everything lives under ``ROGUE_PLAY_PLAYTESTS_DIR`` (default
``~/RoguePlay-Data/private/playtests``), never inside the repository. Playtest media may be
adult content: nothing here logs file contents, and the server exposes the files only on
overseer-only routes. ``session.json`` is the truth; ``playtests.db`` is a rebuildable index.
"""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote

from src.artlab.jobs import JobError, repo_root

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


# ---------------------------------------------------------------- media

_IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
_VIDEO_TYPES = {"mp4": "video/mp4", "webm": "video/webm"}
_EXT_ALIAS = {"jpeg": "jpg"}


def _sniff(head: bytes) -> str | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[4:8] == b"ftyp":
        return "mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    return None


def _clean_name(name: str | None, fallback: str) -> str:
    name = unquote(name or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable())[:120].strip()
    return name or fallback


def _caption(value) -> str:
    text = unquote(value or "")
    if len(text) > 1000:
        raise JobError("caption must be at most 1000 characters")
    return "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")


def _timestamp(value):
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise JobError("timestamp must be a number of seconds") from None
    return _num(number, "timestamp_s", 0, 1_000_000)


def _tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise JobError(f"{name} is not available on this machine", 503)
    return found


def _probe_duration(path: Path) -> float:
    try:
        result = subprocess.run(
            [_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=30, check=False)
        duration = float(result.stdout.strip())
    except (subprocess.SubprocessError, ValueError, OSError):
        raise JobError("file is not a readable video", 415) from None
    if math.isnan(duration) or duration <= 0:
        raise JobError("file is not a readable video", 415)
    return duration


def _thumbnail(video: Path, out: Path, duration: float) -> bool:
    try:
        result = subprocess.run(
            [_tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{min(1.0, duration / 2):.2f}", "-i", str(video),
             "-frames:v", "1", "-vf", "scale=320:-2", str(out)],
            capture_output=True, timeout=60, check=False)
    except (subprocess.SubprocessError, OSError):
        return False
    return result.returncode == 0 and out.is_file() and out.stat().st_size > 0


def add_media(session_id: str, tmp_path: Path, filename: str | None, caption: str | None, timestamp) -> dict:
    """Validate the streamed upload at ``tmp_path`` and store it as <media_id>.<ext>."""
    with open(tmp_path, "rb") as handle:
        head = handle.read(16)
    size = Path(tmp_path).stat().st_size
    if size == 0:
        raise JobError("empty upload", 400)
    kind_ext = _sniff(head)
    name = _clean_name(filename, "upload")
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    ext = _EXT_ALIAS.get(ext, ext)
    if kind_ext is None or ext != kind_ext:
        raise JobError("unsupported or mismatched file type (png, jpg, webp, mp4, webm)", 415)
    is_video = kind_ext in _VIDEO_TYPES
    if size > (VIDEO_MAX if is_video else IMAGE_MAX):
        raise JobError("file is too large", 413)
    cap, ts = _caption(caption), _timestamp(timestamp)
    get_session(session_id)  # 404 before any slow work; re-checked under the lock below
    # The slow ffprobe/ffmpeg work runs on the temp file BEFORE the store lock is taken, so a
    # second request (list/get/create) is never blocked behind a probe.
    duration, thumb_tmp = None, None
    if is_video:
        duration = _probe_duration(Path(tmp_path))
        if duration > VIDEO_SECONDS_MAX:
            raise JobError(f"video is longer than {VIDEO_SECONDS_MAX:g} seconds", 413)
        candidate = Path(tmp_path).parent / (Path(tmp_path).name + ".thumb.jpg")
        thumb_tmp = candidate if _thumbnail(Path(tmp_path), candidate, duration) else None
        if thumb_tmp is None:
            candidate.unlink(missing_ok=True)
    final: Path | None = None
    try:
        with _LOCK:
            session = get_session(session_id)
            folder = _session_dir(session_id) / "media"
            folder.mkdir(exist_ok=True, mode=0o700)
            media_id = secrets.token_hex(6)
            final = folder / f"{media_id}.{kind_ext}"
            thumb_rel = None
            os.replace(tmp_path, final)
            if thumb_tmp is not None:
                thumb = folder / f"{media_id}.thumb.jpg"
                os.replace(thumb_tmp, thumb)
                thumb_rel = f"media/{thumb.name}"
            item = {"id": media_id, "kind": "video" if is_video else "image", "filename": name,
                    "content_type": (_VIDEO_TYPES if is_video else _IMAGE_TYPES)[kind_ext], "bytes": size,
                    "caption": cap, "timestamp_s": ts, "thumb": thumb_rel}
            if is_video:
                item["duration_s"] = round(duration, 2)
            session["media"].append(item)
            try:
                _save(session)
            except BaseException:
                final.unlink(missing_ok=True)
                (folder / f"{media_id}.thumb.jpg").unlink(missing_ok=True)
                raise
            return item
    finally:
        if thumb_tmp is not None:
            thumb_tmp.unlink(missing_ok=True)


def _find(items: list, item_id: str, what: str) -> dict:
    _check_item(item_id)
    for item in items:
        if item.get("id") == item_id:
            return item
    raise JobError(f"unknown {what}", 404)


def patch_media(session_id: str, media_id: str, body: dict) -> dict:
    if not isinstance(body, dict):
        raise JobError("body must be a JSON object")
    with _LOCK:
        session = get_session(session_id)
        item = _find(session["media"], media_id, "media")
        if "caption" in body:
            if body["caption"] is not None and not isinstance(body["caption"], str):
                raise JobError("caption must be text")
            item["caption"] = _caption(body["caption"])
        if "timestamp_s" in body:
            item["timestamp_s"] = _num(body["timestamp_s"], "timestamp_s", 0, 1_000_000)
        _save(session)
        return item


def delete_media(session_id: str, media_id: str) -> dict:
    with _LOCK:
        session = get_session(session_id)
        _find(session["media"], media_id, "media")
        folder = _session_dir(session_id) / "media"
        for path in folder.glob(f"{media_id}.*"):
            path.unlink(missing_ok=True)
        session["media"] = [m for m in session["media"] if m.get("id") != media_id]
        _save(session)
    return {"deleted": True}


def media_file(session_id: str, media_id: str, thumb: bool = False) -> tuple[Path, str]:
    """Return (path, content type) for a stored media file, or its thumbnail when it has one."""
    session = get_session(session_id)
    item = _find(session["media"], media_id, "media")
    folder = (_session_dir(session_id) / "media").resolve()
    if thumb and item.get("thumb"):
        path, ctype = folder / f"{media_id}.thumb.jpg", "image/jpeg"
    else:
        ext = next((e for e, c in {**_IMAGE_TYPES, **_VIDEO_TYPES}.items() if c == item["content_type"]), None)
        if ext is None:
            raise JobError("unknown media", 404)
        path, ctype = folder / f"{media_id}.{ext}", item["content_type"]
    path = path.resolve()
    if path.parent != folder or not path.is_file():
        raise JobError("media file is missing", 404)
    return path, ctype


# ---------------------------------------------------------------- telemetry


def _telemetry_module():
    try:
        from src.dashboard import playtests_telemetry
    except ImportError:
        raise JobError("telemetry import is not available yet", 501) from None
    return playtests_telemetry


def telemetry_candidates() -> dict:
    return _telemetry_module().list_candidates()


def add_telemetry(session_id: str, source: Path | None, filename: str | None, *, auto: bool = False) -> dict:
    """Parse a .jsonl run log (streamed temp file, or the newest candidate when ``auto``) and attach it."""
    module = _telemetry_module()
    owns_source = not auto
    if auto:
        source = module.newest_candidate()
        if not source:
            raise JobError("no telemetry run found", 404)
        source = Path(source)
        filename = filename or source.name
        if not source.is_file() or source.stat().st_size > TELEMETRY_MAX:
            raise JobError("telemetry run is missing or too large", 413 if source.is_file() else 404)
    size = Path(source).stat().st_size
    if size == 0:
        raise JobError("empty upload", 400)
    if size > TELEMETRY_MAX:
        raise JobError("file is too large", 413)
    name = _clean_name(filename, "run.jsonl")
    if not name.lower().endswith(".jsonl"):
        raise JobError("telemetry must be a .jsonl file", 415)
    with open(source, "rb") as handle:
        sample = handle.read(4096)
    if b"\x00" in sample:
        raise JobError("telemetry must be text JSON lines", 415)
    try:
        events, bad_lines = module.parse_jsonl(Path(source))
        summary = module.summarise(events, bad_lines)
    except JobError:
        raise
    except Exception:  # noqa: BLE001 — a bad log is a 400, not a traceback
        raise JobError("telemetry file could not be parsed") from None
    with _LOCK:
        session = get_session(session_id)
        folder = _session_dir(session_id) / "telemetry"
        folder.mkdir(exist_ok=True, mode=0o700)
        tid = secrets.token_hex(6)
        dest = folder / f"{tid}.jsonl"
        if owns_source:
            os.replace(source, dest)
        else:
            shutil.copyfile(source, dest)
        item = {"id": tid, "filename": name, "run_id": (summary or {}).get("run_id"), "imported_at": _now(),
                "bytes": size, "summary": summary}
        session["telemetry"].append(item)
        _save(session)
        return item


def telemetry_summary(session_id: str, telemetry_id: str) -> dict:
    return _find(get_session(session_id)["telemetry"], telemetry_id, "telemetry")["summary"]


def delete_telemetry(session_id: str, telemetry_id: str) -> dict:
    with _LOCK:
        session = get_session(session_id)
        _find(session["telemetry"], telemetry_id, "telemetry")
        (_session_dir(session_id) / "telemetry" / f"{telemetry_id}.jsonl").unlink(missing_ok=True)
        session["telemetry"] = [t for t in session["telemetry"] if t.get("id") != telemetry_id]
        _save(session)
    return {"deleted": True}


# ---------------------------------------------------------------- compare


def compare(group: str, metric: str) -> dict:
    """Aggregate scores per build (commit, else version) or prototype.

    ``mean``/``min``/``max`` are objects keyed by every metric (fun..would_replay, avg); ``metric``
    names the one the caller asked about, and ``n`` counts sessions that have a value for it.
    """
    if group not in {"build", "prototype"}:
        raise JobError("group must be build or prototype")
    if metric not in METRICS:
        raise JobError("metric must be one of " + ", ".join(METRICS))
    columns = {m: ("score_avg" if m == "avg" else f"s_{m}") for m in METRICS}
    conn = _connect()
    try:
        rows = conn.execute("SELECT * FROM sessions ORDER BY created_at").fetchall()
    finally:
        conn.close()
    groups: dict[str, dict] = {}
    for row in rows:
        key = (row["build_commit"] or row["build_version"]) if group == "build" else row["prototype"]
        entry = groups.setdefault(key or "(none)", {"key": key or "(none)", "sessions": 0, "vals": {m: [] for m in METRICS},
                                                    "first_at": row["created_at"], "last_at": row["created_at"]})
        entry["sessions"] += 1
        entry["last_at"] = max(entry["last_at"], row["created_at"])
        for m, col in columns.items():
            if row[col] is not None:
                entry["vals"][m].append(row[col])
    out = []
    for entry in groups.values():
        vals = entry.pop("vals")
        entry["n"] = len(vals[metric])
        entry["metric"] = metric
        entry["mean"] = {m: (round(sum(v) / len(v), 3) if v else None) for m, v in vals.items()}
        entry["min"] = {m: (min(v) if v else None) for m, v in vals.items()}
        entry["max"] = {m: (max(v) if v else None) for m, v in vals.items()}
        out.append(entry)
    out.sort(key=lambda e: e["first_at"])
    return {"group": group, "metric": metric, "groups": out}
