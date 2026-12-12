"""Confined roots, signed frame URLs, stills, export jobs, deletion and output listing.

Part of :mod:`src.dashboard.review.extract` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from src.shared.errors import JobError

# -- parity routes (frame bytes, scrub stills, export jobs, delete, outputs) -----------------------------------

THUMB_W = 240
_FRAME_URL_TTL = 12 * 3600
_IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".webp": "image/webp", ".gif": "image/gif"}
_VIDEO_TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".ogv": "video/ogg"}
_SIZES = {"native", "player", "480p", "720p", "1080p", "1440p", "4k"}
_RESERVED = {"_trash", "_thumbs", "_stills", "_preview"}
_MAX_DELETE = 500
_MAX_OUTPUTS = 5000
_thumb_slots = threading.BoundedSemaphore(4)


def _extract_root() -> Path:
    root = Path(os.environ.get("ROGUE_PLAY_DATA") or "~/RoguePlay-Data").expanduser()
    return (root / "extract").resolve()


def _roots_file() -> Path:
    return _extract_root() / "_roots.json"


def _registered_roots() -> list[Path]:
    try:
        data = json.loads(_roots_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [Path(p) for p in data if isinstance(p, str)] if isinstance(data, list) else []


def register_root(path: Path) -> None:
    """Remember an overseer-picked output folder an overseer route wrote to (so its files can be viewed)."""
    path = path.resolve()
    if len(path.parts) < 4 or path == Path.home().resolve() or _under(path, _extract_root()):
        return  # never register /, /home/<user> or anything shallow; extract root is always allowed
    known = [str(p) for p in _registered_roots()]
    if str(path) in known:
        return
    known = (known + [str(path)])[-200:]
    try:
        _roots_file().parent.mkdir(parents=True, exist_ok=True)
        tmp = _roots_file().with_suffix(".tmp")
        tmp.write_text(json.dumps(known), encoding="utf-8")
        os.replace(tmp, _roots_file())
    except OSError:
        pass


def _under(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _allowed_roots() -> list[Path]:
    roots = [_extract_root()]
    for p in _registered_roots():
        try:
            roots.append(p.resolve())
        except OSError:
            continue
    try:
        for job in _job_store().list(limit=500, newest_first=True):
            if job.get("kind") not in {"extract", "frames"}:
                continue
            out = (job.get("payload") or {}).get("out_dir")
            if isinstance(out, str) and out.strip():
                try:
                    roots.append(_check_out_arg(out))
                except JobError:
                    continue
    except Exception:  # noqa: BLE001 - a store hiccup must never widen access
        pass
    return roots


def confine(raw: object) -> Path:
    """Resolve ``raw`` (symlinks and ``..`` followed) and require it inside an extract output root."""
    text = str(raw or "").strip()
    if not text or "\0" in text:
        raise JobError("path is required")
    try:
        resolved = Path(text).expanduser().resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise JobError("path is not valid") from exc
    for root in _allowed_roots():
        if _under(resolved, root):
            try:
                _check_out_arg(str(resolved))  # forbidden roots win over any registration
            except JobError as exc:
                raise JobError("path is not inside an extract output folder", 403) from exc
            return resolved
    raise JobError("path is not inside an extract output folder", 403)


def _sig(path: str, exp: int) -> str:
    return hmac.new(_preview_secret, f"frame:{path}:{exp}".encode(), hashlib.sha256).hexdigest()[:40]


def verify_frame(path: object, sig: object, exp: object) -> bool:
    """True for an unexpired signature minted by :func:`frame_url` for exactly this path."""
    try:
        exp_i = int(str(exp))
    except ValueError:
        return False
    if exp_i < time.time() or not isinstance(sig, str) or not isinstance(path, str) or not sig.isascii():
        return False
    return hmac.compare_digest(sig, _sig(path, exp_i))


def frame_url(path: str | Path, w: int = 0) -> str:
    from urllib.parse import quote
    text = str(path)
    exp = int(time.time()) + _FRAME_URL_TTL
    url = f"/extract/frame?path={quote(text, safe='/')}"
    if w:
        url += f"&w={int(w)}"
    return f"{url}&sig={_sig(text, exp)}&exp={exp}"


def _kind(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext == ".gif":
        return "gif"
    if ext in _IMAGE_TYPES:
        return "image"
    if ext in _VIDEO_TYPES:
        return "video"
    return "other"


def _thumb_file(path: Path, w: int) -> Path:
    st = path.stat()
    key = f"{path}\0{st.st_mtime_ns}\0{st.st_size}\0{w}"
    name = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".jpg"
    return _extract_root() / "_thumbs" / name


def frame_file(query: dict) -> tuple[Path, str]:
    """``GET /extract/frame``: the confined file (or its cached thumbnail) and its content type."""
    def one(key: str) -> str:
        return (query.get(key) or [""])[0]
    path = confine(one("path"))
    ctype = _IMAGE_TYPES.get(path.suffix.lower()) or _VIDEO_TYPES.get(path.suffix.lower())
    if ctype is None or not path.is_file():
        raise JobError("not found", 404)
    raw_w = one("w") or "0"
    if not raw_w.isdigit() or int(raw_w) > 4096:
        raise JobError("w must be an integer in 0..4096")
    w = int(raw_w)
    if w == 0:
        return path, ctype
    if w < 16:
        raise JobError("w must be 0 or 16..4096")
    thumb = _thumb_file(path, w)
    if not thumb.is_file():
        thumb.parent.mkdir(parents=True, exist_ok=True)
        with _thumb_slots:
            if not thumb.is_file():
                part = thumb.with_name(thumb.name + f".{secrets.token_hex(4)}.part.jpg")
                try:
                    frames._cli(["thumb", str(path), "--width", str(w), "--out", str(part)], timeout=60)
                    os.replace(part, thumb)
                finally:
                    try:
                        part.unlink()
                    except OSError:
                        pass
    return thumb, "image/jpeg"


def _jpeg_size(path: Path) -> tuple[int, int] | None:
    try:
        data = path.read_bytes()[:1_000_000]
    except OSError:
        return None
    i = 2
    while i + 9 < len(data) and data[0:2] == b"\xff\xd8":
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = int.from_bytes(data[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + length
    return None


def still(body: dict) -> dict:
    """``POST /extract/still``: single-frame JPEG scrub preview, cached under ``extract/_stills``."""
    t_ms = body.get("t_ms")
    if isinstance(t_ms, bool) or not isinstance(t_ms, int) or t_ms < 0:
        raise JobError("t_ms must be a non-negative integer")
    width = body.get("width", 640)
    if isinstance(width, bool) or not isinstance(width, int) or not 16 <= width <= 3840:
        raise JobError("width must be an integer in 16..3840")
    src = _check_source(body.get("source"))
    if not Path(src).is_file():
        raise JobError("source must be a file", 400)
    st = os.stat(src)
    key = f"{src}\0{st.st_mtime_ns}\0{st.st_size}\0{t_ms}\0{width}"
    out = _extract_root() / "_stills" / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".jpg")
    if not out.is_file():
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_name(out.name + f".{secrets.token_hex(4)}.part.jpg")
        try:
            frames._cli(["still", src, "--t-ms", str(t_ms), "--width", str(width), "--out", str(part)], timeout=60)
            os.replace(part, out)
        finally:
            try:
                part.unlink()
            except OSError:
                pass
    size = _jpeg_size(out)
    return {"path": str(out), "url": frame_url(out), "t_ms": t_ms, "width": size[0] if size else width,
            "height": size[1] if size else None}


def export_job_payload(body: dict) -> dict:
    """Validate ``POST /extract/export-job`` into the ``extract`` job payload (``action: export``)."""
    start_ms, end_ms = body.get("start_ms"), body.get("end_ms")
    for value in (start_ms, end_ms):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise JobError("start_ms/end_ms must be non-negative integers")
    if end_ms <= start_ms:
        raise JobError("end_ms must be greater than start_ms")
    fmt = str(body.get("format") or "mp4")
    if fmt not in {"gif", "mp4"}:
        raise JobError("format must be gif or mp4")
    fps = body.get("fps", 24)
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 60:
        raise JobError("fps must be an integer in 1..60")
    size = str(body.get("size") or "native")
    if size not in _SIZES:
        raise JobError("size must be native|player|480p|720p|1080p|1440p|4k")
    src = _check_source(body.get("source"))
    if not Path(src).is_file():
        raise JobError("source must be a file", 400)
    out = _out_for(body, src, "exports")
    payload: dict[str, Any] = {
        "action": "export", "source": src, "start_ms": start_ms, "end_ms": end_ms,
        "format": fmt, "fps": fps, "size": size, "vertical": body.get("vertical") is True,
        "out_dir": str(out),
    }
    colors = body.get("colors")
    if colors is not None:
        if isinstance(colors, bool) or not isinstance(colors, int) or not 16 <= colors <= 256:
            raise JobError("colors must be an integer in 16..256")
        payload["colors"] = colors
    audio = body.get("audio")
    if audio is not None:
        if not isinstance(audio, bool):
            raise JobError("audio must be true or false")
        payload["audio"] = audio
    speed = body.get("speed")
    if speed is not None:
        if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not 0.25 <= speed <= 4:
            raise JobError("speed must be a number in 0.25..4")
        payload["speed"] = speed
    cuts = body.get("cuts_ms")
    if cuts is not None:
        ok = (isinstance(cuts, list) and len(cuts) <= 200 and all(
            isinstance(c, list) and len(c) == 2
            and all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in c) and c[0] < c[1]
            for c in cuts))
        if not ok:
            raise JobError("cuts_ms must be a list of [start_ms, end_ms] integer pairs")
        payload["cuts_ms"] = cuts
    register_root(out)
    return payload


def export_job(body: dict, supervisor: Any) -> dict:
    return supervisor.enqueue("extract", export_job_payload(body))


def delete(body: dict) -> dict:
    """``POST /extract/delete``: move files to ``extract/_trash/<timestamp>/``; never unlinks."""
    paths = body.get("paths")
    if not isinstance(paths, list) or not paths or len(paths) > _MAX_DELETE \
            or not all(isinstance(p, str) for p in paths):
        raise JobError(f"paths must be a list of 1..{_MAX_DELETE} strings")
    trash = _extract_root() / "_trash" / time.strftime("%Y%m%d-%H%M%S")
    moved: list[dict] = []
    skipped: list[dict] = []
    for raw in paths:
        try:
            src = confine(raw)
        except JobError as exc:
            skipped.append({"path": raw, "reason": str(exc)})
            continue
        if _under(src, _extract_root()) and src.relative_to(_extract_root()).parts[0] in _RESERVED:
            skipped.append({"path": raw, "reason": "reserved folder"})
            continue
        if not src.is_file():
            skipped.append({"path": raw, "reason": "not a file" if src.exists() else "missing"})
            continue
        trash.mkdir(parents=True, exist_ok=True)
        dest = trash / src.name
        n = 1
        while dest.exists():
            dest = trash / f"{src.stem}_{n}{src.suffix}"
            n += 1
        try:
            shutil.move(str(src), str(dest))
        except OSError as exc:
            skipped.append({"path": raw, "reason": f"move failed: {exc.strerror or 'error'}"})
            continue
        moved.append({"path": str(src), "trash_path": str(dest)})
    return {"moved": moved, "skipped": skipped, "trash_dir": str(trash) if moved else None}


_T_MS = re.compile(r"_(\d+)ms(?=_|\.)")  # first match: {stem}_snap_1500ms.png, {stem}_300000ms_310000ms.gif -> start
_NATURAL = re.compile(r"(\d+)")


def _natural(name: str) -> list:
    return [int(t) if t.isdigit() else t.lower() for t in _NATURAL.split(name)]


def _jsonl_times(directory: Path) -> dict[str, float]:
    times: dict[str, float] = {}
    for candidate in (directory / "frames.jsonl", directory.parent / "frames.jsonl"):
        try:
            text = candidate.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and isinstance(row.get("blob_path"), str) \
                    and isinstance(row.get("t_ms"), (int, float)):
                times[row["blob_path"]] = row["t_ms"]
    return times


def outputs(query: dict) -> dict:
    """``GET /extract/outputs?dir=``: media in an extract output folder (plus its ``frames/``) for the gallery."""
    directory = confine((query.get("dir") or [""])[0])
    if not directory.is_dir():
        raise JobError("dir is not a folder", 404)
    scan = [directory]
    if (directory / "frames").is_dir():
        scan.append(directory / "frames")
    times = _jsonl_times(directory)
    items: list[dict] = []
    for folder in scan:
        try:
            entries = sorted(os.scandir(folder), key=lambda e: _natural(e.name))
        except OSError:
            continue
        for entry in entries:
            kind = _kind(entry.name)
            if kind == "other" or entry.name.startswith("."):
                continue
            try:
                real = Path(entry.path).resolve()
                if not entry.is_file() or not any(_under(real, r) for r in _allowed_roots()):
                    continue  # symlinks out of the confined roots are never listed
                st = real.stat()
            except OSError:
                continue
            item = {"name": entry.name, "path": str(real), "url": frame_url(real),
                    "thumb_url": frame_url(real, THUMB_W), "size": st.st_size,
                    "mtime": int(st.st_mtime), "kind": kind}
            t_ms = times.get(str(real)) if str(real) in times else times.get(entry.path)
            if t_ms is None:
                m = _T_MS.search(entry.name)
                t_ms = int(m.group(1)) if m else None
            if t_ms is not None:
                item["t_ms"] = t_ms
            items.append(item)
            if len(items) >= _MAX_OUTPUTS:
                break
    return {"dir": str(directory), "items": items, "truncated": len(items) >= _MAX_OUTPUTS}


# Sibling imports come last so the modules can import each other in any order.
from . import frames
from .frames import _check_out_arg, _check_source, _job_store, _out_for
from .previews import _preview_secret
