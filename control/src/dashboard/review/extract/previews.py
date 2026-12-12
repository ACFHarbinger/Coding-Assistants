"""Signed, cached ffmpeg preview clips: build, cancel, evict and status.

Part of :mod:`src.dashboard.review.extract` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from src.shared.errors import JobError

# -- #207/#214: Faststart H.264/AAC MP4 proxy window for the dashboard player ----------------------------------------------
# Any local video (mkv/AV1/10-bit HEVC/...) is transcoded once per 3-min window
# into $ROGUE_PLAY_DATA/extract/_preview/<id>.mp4 (never next to the source) and
# served with Range + HEAD + private caching by server/handler.py.
# Verified in real WebKit2GTK 4.1 (2.52.6 + GStreamer 1.28.2): baseline H.264 +
# 1s keyframes (-g 24) + +faststart encodes ~13x faster than libtheora, loads in
# 1 HTTP request (vs 6 Range binary searches for unindexed Ogg), and seeks/steps
# without keyframe drops. Superseded builds for the same source are cancelled.

PREVIEW_ID = re.compile(r"^[a-f0-9]{32}$")
_PREVIEW_EXT = "mp4"
_PREVIEW_EXTS = ("mp4", "ogv")
_PREVIEW_TIMEOUT = 3600
_PREVIEW_VF = "scale=-2:'min(480,ih)',format=yuv420p"
_PREVIEW_DEFAULT_MS = 180_000
_PREVIEW_MAX_MS = 600_000
_PREVIEW_KEEP = 20
_PREVIEW_MAX_BYTES = 5 * 1024 ** 3
_PREVIEW_URL_TTL = 3600
_preview_slots = threading.BoundedSemaphore(2)
_preview_secret = secrets.token_bytes(32)  # per-process; signed URLs die on restart
_preview_lock = threading.Lock()
_preview_jobs: dict[str, dict[str, Any]] = {}


def _preview_dir() -> Path:
    root = Path(os.environ.get("ROGUE_PLAY_DATA") or "~/RoguePlay-Data").expanduser()
    return root / "extract" / "_preview"


def preview_id(source: str, start_ms: int = 0, duration_ms: int = _PREVIEW_DEFAULT_MS, ext: str = _PREVIEW_EXT) -> str:
    st = os.stat(source)
    key = f"{source}\0{st.st_mtime_ns}\0{st.st_size}\0{start_ms}\0{duration_ms}\0{ext}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def preview_path(pid: str, ext: str = _PREVIEW_EXT) -> Path:
    """Final cache file for a validated id (raises 404 for anything else)."""
    if not PREVIEW_ID.fullmatch(pid or "") or ext not in _PREVIEW_EXTS:
        raise JobError("not found", 404)
    return _preview_dir() / f"{pid}.{ext}"


def _preview_sig(pid: str, exp: int) -> str:
    return hmac.new(_preview_secret, f"{pid}:{exp}".encode("ascii"), hashlib.sha256).hexdigest()


def sign_preview(pid: str, ttl: int = _PREVIEW_URL_TTL) -> tuple[str, int]:
    exp = int(time.time()) + ttl
    return _preview_sig(pid, exp), exp


def verify_preview(pid: str, sig: object, exp: object) -> bool:
    """True for an unexpired signature minted for exactly this preview id."""
    try:
        exp_i = int(str(exp))
    except ValueError:
        return False
    if exp_i < time.time() or not isinstance(sig, str) or not sig.isascii():
        return False
    return hmac.compare_digest(sig, _preview_sig(pid, exp_i))


def _preview_state(pid: str) -> dict:
    with _preview_lock:
        job = _preview_jobs.get(pid)
        ext = (job or {}).get("ext") or _PREVIEW_EXT
        final = preview_path(pid, ext)
        if not final.is_file() and ext == "mp4":
            alt = preview_path(pid, "ogv")
            if alt.is_file():
                final, ext = alt, "ogv"
        meta = {"start_ms": (job or {}).get("start_ms"), "duration_ms": (job or {}).get("duration_ms")}
        if final.is_file():
            sig, exp = sign_preview(pid)
            url = f"/extract/preview/{pid}.{ext}"
            return {"id": pid, "state": "ready", "progress": 1.0, "url": url,
                    "signed_url": f"{url}?sig={sig}&exp={exp}", "error": None, **meta}
        if job is None:
            raise JobError("preview not found", 404)
        if job["state"] == "ready":  # cache file vanished after the build
            return {"id": pid, "state": "failed", "progress": 0.0, "url": None, "signed_url": None,
                    "error": "preview file is missing; start it again", **meta}
        return {"id": pid, "state": job["state"], "progress": float(job.get("progress") or 0.0),
                "url": None, "signed_url": None, "error": job.get("error"), **meta}


def _evict_previews(keep: Path) -> None:
    """Keep the newest ``_PREVIEW_KEEP`` files and stay under the byte cap; never ``keep``."""
    try:
        candidates = [p for ext in _PREVIEW_EXTS for p in keep.parent.glob(f"*.{ext}")]
        files = [(p.stat(), p) for p in candidates if p.is_file()]
    except OSError:
        return
    files.sort(key=lambda item: item[0].st_mtime, reverse=True)  # newest first
    total = sum(st.st_size for st, _ in files)
    for index in range(len(files) - 1, -1, -1):
        st, path = files[index]
        if path == keep:
            continue
        if index >= _PREVIEW_KEEP or total > _PREVIEW_MAX_BYTES:
            try:
                path.unlink()
                total -= st.st_size
            except OSError:
                pass


def _set_progress(pid: str, value: float) -> None:
    with _preview_lock:
        job = _preview_jobs.get(pid)
        if job is not None and job["state"] == "building":
            job["progress"] = max(0.0, min(0.99, value))


class _PreviewCancelled(Exception):
    """A newer preview window for the same source superseded this encode."""


def _cancel_superseded_previews(source: str, keep_pid: str) -> None:
    """Terminate any in-flight preview build for ``source`` other than ``keep_pid``."""
    procs: list[subprocess.Popen] = []
    with _preview_lock:
        for pid, job in _preview_jobs.items():
            if pid == keep_pid or job.get("source") != source or job.get("state") != "building":
                continue
            ev = job.get("cancel")
            if isinstance(ev, threading.Event):
                ev.set()
            proc = job.get("proc")
            if proc is not None:
                procs.append(proc)
    for proc in procs:
        try:
            proc.terminate()
        except OSError:
            pass


def _run_ffmpeg(cmd: list[str], pid: str, duration_ms: int, cancel: threading.Event | None = None) -> None:
    """Run ffmpeg with ``-progress pipe:1``; update the job's progress (0..1)."""
    if cancel is not None and cancel.is_set():
        raise _PreviewCancelled()
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    with _preview_lock:
        job = _preview_jobs.get(pid)
        if job is not None:
            job["proc"] = proc
    if cancel is not None and cancel.is_set():
        try:
            proc.terminate()
        except OSError:
            pass
    errors: list[str] = []
    assert proc.stderr is not None and proc.stdout is not None

    def read_errors() -> None:
        try:
            errors.extend((proc.stderr.read() or "").splitlines()[-20:])
        finally:
            proc.stderr.close()

    drain = threading.Thread(target=read_errors, daemon=True)
    drain.start()
    deadline = time.monotonic() + _PREVIEW_TIMEOUT
    timer = threading.Timer(_PREVIEW_TIMEOUT, proc.kill)
    timer.start()
    try:
        for line in proc.stdout:
            if cancel is not None and cancel.is_set():
                proc.terminate()
                break
            key, _, val = line.strip().partition("=")
            if key in {"out_time_us", "out_time_ms"} and val.lstrip("-").isdigit() and duration_ms > 0:
                _set_progress(pid, int(val) / 1000.0 / duration_ms)  # both keys are microseconds
        proc.wait()
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        with _preview_lock:
            job = _preview_jobs.get(pid)
            if job is not None and job.get("proc") is proc:
                job["proc"] = None
        proc.stdout.close()
        drain.join(timeout=2)
    if cancel is not None and cancel.is_set():
        raise _PreviewCancelled()
    if time.monotonic() >= deadline:
        raise subprocess.TimeoutExpired(cmd, _PREVIEW_TIMEOUT)
    if proc.returncode != 0:
        raise RuntimeError((errors[-1] if errors else "ffmpeg failed")[:300])


def _preview_build(
    pid: str,
    source: str,
    start_ms: int = 0,
    duration_ms: int = _PREVIEW_DEFAULT_MS,
    ext: str = _PREVIEW_EXT,
) -> None:
    final = preview_path(pid, ext)
    part = final.with_name(f"{final.name}.{secrets.token_hex(4)}.part")
    error: str | None = None
    cancelled = False
    with _preview_lock:
        job = _preview_jobs.get(pid)
        cancel = job.get("cancel") if isinstance(job, dict) else None
    try:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found")
        final.parent.mkdir(parents=True, exist_ok=True)
        if ext == "ogv":
            codec_args = [
                "-c:v", "libtheora", "-q:v", "5", "-pix_fmt", "yuv420p",
                "-c:a", "libvorbis", "-q:a", "3", "-f", "ogg",
            ]
        else:
            codec_args = [
                "-c:v", "libx264", "-preset", "ultrafast", "-profile:v", "baseline", "-level", "3.1",
                "-crf", "25", "-pix_fmt", "yuv420p", "-g", "24", "-keyint_min", "24", "-sc_threshold", "0",
                "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-f", "mp4",
            ]
        cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-progress", "pipe:1", "-nostats",
               "-ss", f"{start_ms / 1000:.3f}", "-i", source, "-t", f"{duration_ms / 1000:.3f}",
               "-map", "0:v:0", "-map", "0:a:0?", "-vf", _PREVIEW_VF,
               *codec_args, str(part)]
        with _preview_slots:  # at most 2 concurrent encodes
            _run_ffmpeg(cmd, pid, duration_ms, cancel)
            os.replace(part, final)
        _evict_previews(final)
    except _PreviewCancelled:
        cancelled = True
    except subprocess.TimeoutExpired:
        error = "preview build timed out"
    except (OSError, RuntimeError) as exc:
        error = str(exc)[:300] or "preview build failed"
    if error is not None or cancelled:
        try:
            part.unlink()
        except OSError:
            pass
    with _preview_lock:
        job = _preview_jobs.get(pid)
        if job is not None and (job.get("cancel") is cancel):
            if cancelled:
                job["state"] = "failed"
                job["error"] = "superseded by a newer preview window"
                job["progress"] = 0.0
            else:
                job["state"] = "failed" if error else "ready"
                job["error"] = error
                job["progress"] = 0.0 if error else 1.0


def _window_arg(body: dict, key: str, default: int, lo: int, hi: int) -> int:
    value = body.get(key, default)
    if value is None:
        value = default
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise JobError(f"{key} must be an integer in {lo}..{hi}")
    return value


def preview_start(body: dict) -> dict:
    """``POST /extract/preview``: start or reuse a proxy build for a window of a source."""
    raw = str(body.get("source") or "").strip()
    src = _check_source(raw)
    if not Path(src).is_file():
        raise JobError("source must be a file", 400)
    start_ms = _window_arg(body, "start_ms", 0, 0, 10 ** 9)
    duration_ms = _window_arg(body, "duration_ms", _PREVIEW_DEFAULT_MS, 1000, _PREVIEW_MAX_MS)
    ext = str(body.get("format") or _PREVIEW_EXT).strip().lower()
    if ext not in _PREVIEW_EXTS:
        raise JobError(f"format must be one of {_PREVIEW_EXTS}")
    pid = preview_id(src, start_ms, duration_ms, ext)
    meta = {"start_ms": start_ms, "duration_ms": duration_ms, "source": src, "ext": ext}
    _cancel_superseded_previews(src, pid)
    if preview_path(pid, ext).is_file():
        with _preview_lock:
            _preview_jobs[pid] = {"state": "ready", "error": None, "progress": 1.0, **meta}
        return _preview_state(pid)
    with _preview_lock:
        job = _preview_jobs.get(pid)
        if job is None or job["state"] in {"failed", "ready"}:  # ready here means the file is gone
            _preview_jobs[pid] = {
                "state": "building", "error": None, "progress": 0.0,
                "cancel": threading.Event(), "proc": None, **meta,
            }
            threading.Thread(target=_preview_build, args=(pid, src, start_ms, duration_ms, ext), daemon=True,
                             name=f"preview-{pid[:8]}").start()
    return _preview_state(pid)


def preview_status(pid: str) -> dict:
    """``GET /extract/preview/<id>/status``."""
    return _preview_state(pid)


# Sibling imports come last so the modules can import each other in any order.
from .frames import _check_source
