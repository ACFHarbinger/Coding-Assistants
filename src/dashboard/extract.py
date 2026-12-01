"""Dashboard Extract routes (#202, contract: docs/planning/extract-stitch-dashboard-contract.md).

Routes ``POST /extract/probe``, ``POST /extract/snapshot``, ``POST /extract/export``
(synchronous, small) and ``GET /extract/runs/{id}/frames``. The HTTP process
never imports the pipeline (same rule as catalog_bridge): every extractor call
is a stdlib-only subprocess ``python -m pipeline.src.operations ...`` run from the
pipeline package dir, exactly like the job worker. Output-root rules are
enforced pipeline-side (``pipeline.src.operations.dashboard._check_out_dir``) and
re-checked here before spawning: outputs never go under ``~/Downloads/Data``,
``Rogue-Play-Datasets`` or the repo ``game/`` tree; sources are read-only local
paths.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from src.artlab.jobs import JobError, repo_root
from src.pipeline.broker import pipeline_command, worker_environment
from src.pipeline.store import JobStore, database_path

_CLI_TIMEOUT = 300  # snapshot/export are small ranges; extraction goes through jobs
_FORBIDDEN_OUT = ("Rogue-Play-Datasets",)

_stores: dict[str, JobStore] = {}


def _job_store() -> JobStore:
    path = str(database_path())
    store = _stores.get(path)
    if store is None:
        store = JobStore(database_path())
        _stores[path] = store
    return store


def _check_out_arg(value: object, *, source: object = None) -> Path:
    """Reject forbidden output roots before any subprocess runs (mirrors the
    pipeline-side check in pipeline.src.operations.dashboard._check_out_dir). #206:
    sources are read-only — out may not be inside the source or contain it."""
    raw = str(value or "").strip()
    if not raw:
        raise JobError("out is required")
    resolved = Path(raw).expanduser().resolve()
    parts = resolved.parts
    for i, part in enumerate(parts):
        if part in _FORBIDDEN_OUT:
            raise JobError("out may not be under Rogue-Play-Datasets")
        if part == "Downloads" and i + 1 < len(parts) and parts[i + 1] == "Data":
            raise JobError("out may not be under ~/Downloads/Data")
    if resolved.name == "game":
        raise JobError("out may not be the repo game/ directory")
    game = (repo_root() / "game").resolve()
    if resolved == game or game in resolved.parents:
        raise JobError("out may not be the repo game/ directory")
    if source:
        src = Path(str(source)).expanduser().resolve()
        if resolved == src or src in resolved.parents:
            raise JobError("out may not be inside the source (sources are read-only)")
        if resolved in src.parents:
            raise JobError("out may not contain the source (sources are read-only)")
    return resolved


def _out_for(body: dict, src: str, leaf: str) -> Path:
    """``out`` or the contract's ``out_dir``; default ``$ROGUE_PLAY_DATA/extract/<stem>/<leaf>``."""
    raw = body.get("out") or body.get("out_dir")
    if not str(raw or "").strip():
        root = Path(os.environ.get("ROGUE_PLAY_DATA") or "~/RoguePlay-Data").expanduser()
        raw = str(root / "extract" / Path(src).stem / leaf)
    return _check_out_arg(raw, source=src)


def _check_source(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        raise JobError("source is required")
    path = Path(raw).expanduser()
    if not path.exists():
        raise JobError("source does not exist", 404)
    return str(path.resolve())


def _cli(args: list[str], *, command: list[str] | None = None, timeout: int = _CLI_TIMEOUT) -> dict:
    """Run ``python -m pipeline.src.operations <args>`` and parse its JSON stdout."""
    cmd = command or [pipeline_command()[0], "-m", "pipeline.src.operations", *args]
    env = worker_environment(database_path())
    try:
        proc = subprocess.run(
            cmd, env=env, cwd=repo_root() / "pipeline",
            capture_output=True, text=True, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise JobError("extract call timed out", 504) from exc
    except OSError as exc:
        raise JobError(f"extract call failed to start: {exc}", 500) from exc
    out = proc.stdout.strip()
    if proc.returncode != 0:
        detail = (proc.stderr.strip().splitlines() or ["extract call failed"])[-1]
        raise JobError(detail, 400)
    try:
        value = json.loads(out)
    except json.JSONDecodeError as exc:
        raise JobError("extract call returned invalid JSON", 500) from exc
    if not isinstance(value, dict):
        raise JobError("extract call returned invalid JSON", 500)
    return value


def probe(body: dict) -> dict:
    return _cli(["probe", _check_source(body.get("source"))])


def snapshot(body: dict) -> dict:
    t_ms = body.get("t_ms")
    if isinstance(t_ms, bool) or not isinstance(t_ms, int) or t_ms < 0:
        raise JobError("t_ms must be a non-negative integer")
    src = _check_source(body.get("source"))
    out = _out_for(body, src, "snapshots")
    register_root(out)
    args = ["snapshot", src, "--t-ms", str(t_ms), "--out", str(out)]
    size = str(body.get("size") or "native")
    if size not in {"native", "player", "480p", "720p", "1080p", "1440p", "4k"}:
        raise JobError("size must be native|player|480p|720p|1080p|1440p|4k")
    args += ["--size", size]
    if body.get("vertical") is True:
        args.append("--vertical")
    res = _cli(args)
    out_path = res.get("output_path") or res.get("path")
    if isinstance(out_path, str) and out_path:
        res["url"] = frame_url(out_path)
        res["thumb_url"] = frame_url(out_path, THUMB_W)
    return res


def export_range(body: dict) -> dict:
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
    src = _check_source(body.get("source"))
    out = _out_for(body, src, "exports")
    register_root(out)
    args = ["export", src,
            "--start-ms", str(start_ms), "--end-ms", str(end_ms),
            "--format", fmt, "--fps", str(fps),
            "--out", str(out)]
    size = str(body.get("size") or "native")
    if size not in {"native", "player", "480p", "720p", "1080p", "1440p", "4k"}:
        raise JobError("size must be native|player|480p|720p|1080p|1440p|4k")
    args += ["--size", size]
    if body.get("vertical") is True:
        args.append("--vertical")
    return _cli(args)


def frame_row(row: dict) -> dict:
    """Add ``url``/``thumb_url`` (signed ``/extract/frame`` links) to a frame row."""
    path = row.get("path")
    if isinstance(path, str) and path:
        row["url"] = frame_url(path)
        row["thumb_url"] = frame_url(path, THUMB_W)
    else:
        row["url"] = row["thumb_url"] = None
    return row


def run_frames(job_id: str) -> dict:
    """``GET /extract/runs/{id}/frames``: kept frames of a finished extract run.

    Reads the job row for its payload (source/out_dir) and the run's
    ``frames.jsonl`` provenance written by the worker — never a client report.
    """
    job = _job_store().get(job_id)
    if job["kind"] not in {"extract", "frames"}:
        raise JobError("job is not an extract run", 404)
    payload = job.get("payload") or {}
    out_dir = payload.get("out_dir")
    if not out_dir:
        source = str(payload.get("source") or "")
        stem = Path(source).stem if source else job_id
        data_root = Path(os.environ.get("ROGUE_PLAY_DATA") or "~/RoguePlay-Data").expanduser()
        out_dir = str(data_root / "extract" / stem / job_id)
    # Re-validate: the stored payload predates/bypasses create-time checks.
    run_dir = _check_out_arg(out_dir)
    # #206 real episodes: a multi-video run writes per-video subdirs plus an
    # aggregate top-level frames.jsonl; accept either shape.
    frames_paths = [run_dir / "frames.jsonl"]
    if not frames_paths[0].is_file() and run_dir.is_dir():
        frames_paths = sorted(run_dir.glob("*/frames.jsonl"))
    frames: list[dict[str, Any]] = []
    for frames_path in frames_paths:
        if not frames_path.is_file():
            continue
        try:
            text = frames_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue  # torn/malformed provenance line: skip, never 500
            if not isinstance(row, dict):
                continue
            if row.get("keep", True):
                frames.append(frame_row({
                    "index": row.get("index"),
                    "path": row.get("blob_path"),
                    "t_ms": row.get("t_ms"),
                    "mode": row.get("mode"),
                    "episode": row.get("episode"),
                }))
    return {
        "job_id": job_id,
        "kind": job["kind"],
        "state": job["state"],
        "source": payload.get("source"),
        "out_dir": str(run_dir),
        "frames": frames,
    }


# -- #207/#214: Faststart H.264/AAC MP4 proxy window for the dashboard player ----------------------------------------------
# Any local video (mkv/AV1/10-bit HEVC/...) is transcoded once per 3-min window
# into $ROGUE_PLAY_DATA/extract/_preview/<id>.mp4 (never next to the source) and
# served with Range + HEAD + private caching by artlab/server.py.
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
    drain = threading.Thread(target=lambda: errors.extend((proc.stderr.read() or "").splitlines()[-20:]),
                             daemon=True)
    drain.start()
    deadline = time.monotonic() + _PREVIEW_TIMEOUT
    timer = threading.Timer(_PREVIEW_TIMEOUT, proc.kill)
    timer.start()
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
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
    return hmac.new(_preview_secret, f"frame:{path}:{exp}".encode("utf-8"), hashlib.sha256).hexdigest()[:40]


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
                    _cli(["thumb", str(path), "--width", str(w), "--out", str(part)], timeout=60)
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
            _cli(["still", src, "--t-ms", str(t_ms), "--width", str(width), "--out", str(part)], timeout=60)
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
