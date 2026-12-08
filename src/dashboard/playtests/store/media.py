"""Playtest media and telemetry uploads, thumbnails and comparison.

Part of :mod:`src.dashboard.playtests.store` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import math
import os
import secrets
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

from src.shared.errors import JobError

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
        from src.dashboard.playtests import telemetry as playtests_telemetry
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


# Sibling imports come last so the modules can import each other in any order.
from .sessions import (
    _LOCK,
    IMAGE_MAX,
    METRICS,
    TELEMETRY_MAX,
    VIDEO_MAX,
    VIDEO_SECONDS_MAX,
    _check_item,
    _connect,
    _now,
    _num,
    _save,
    _session_dir,
    get_session,
)
