"""Desk Extract routes (#202, contract: docs/planning/extract-stitch-desk-contract.md).

Routes ``POST /extract/probe``, ``POST /extract/snapshot``, ``POST /extract/export``
(synchronous, small) and ``GET /extract/runs/{id}/frames``. The HTTP process
never imports the pipeline (same rule as catalog_bridge): every extractor call
is a stdlib-only subprocess ``python -m pipeline.src.extract ...`` run from the
pipeline package dir, exactly like the job worker. Output-root rules are
enforced pipeline-side (``pipeline.src.extract.desk._check_out_dir``) and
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
    pipeline-side check in pipeline.src.extract.desk._check_out_dir). #206:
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
    """Run ``python -m pipeline.src.extract <args>`` and parse its JSON stdout."""
    cmd = command or [pipeline_command()[0], "-m", "pipeline.src.extract", *args]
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
    args = ["snapshot", src, "--t-ms", str(t_ms),
            "--out", str(_out_for(body, src, "snapshots"))]
    size = str(body.get("size") or "native")
    if size not in {"native", "player", "480p", "720p", "1080p", "1440p", "4k"}:
        raise JobError("size must be native|player|480p|720p|1080p|1440p|4k")
    args += ["--size", size]
    if body.get("vertical") is True:
        args.append("--vertical")
    return _cli(args)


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
    args = ["export", src,
            "--start-ms", str(start_ms), "--end-ms", str(end_ms),
            "--format", fmt, "--fps", str(fps),
            "--out", str(_out_for(body, src, "exports"))]
    size = str(body.get("size") or "native")
    if size not in {"native", "player", "480p", "720p", "1080p", "1440p", "4k"}:
        raise JobError("size must be native|player|480p|720p|1080p|1440p|4k")
    args += ["--size", size]
    if body.get("vertical") is True:
        args.append("--vertical")
    return _cli(args)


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
                frames.append({
                    "index": row.get("index"),
                    "path": row.get("blob_path"),
                    "t_ms": row.get("t_ms"),
                    "mode": row.get("mode"),
                    "episode": row.get("episode"),
                })
    return {
        "job_id": job_id,
        "kind": job["kind"],
        "state": job["state"],
        "source": payload.get("source"),
        "out_dir": str(run_dir),
        "frames": frames,
    }


# -- #207: Ogg Theora proxy for the in-browser player (the desk webview plays .ogv clips; H.264 is not reliable there) ------------------------------
# Any local video (mkv/AV1/...) is transcoded once into a cache under
# $ROGUE_PLAY_DATA/extract/_preview/ (never next to the source) and served with
# Range support by artlab/server.py (GET /extract/preview/<id>.ogv).

PREVIEW_ID = re.compile(r"^[a-f0-9]{32}$")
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


def preview_id(source: str, start_ms: int = 0, duration_ms: int = _PREVIEW_DEFAULT_MS) -> str:
    st = os.stat(source)
    key = f"{source}\0{st.st_mtime_ns}\0{st.st_size}\0{start_ms}\0{duration_ms}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def preview_path(pid: str) -> Path:
    """Final cache file for a validated id (raises 404 for anything else)."""
    if not PREVIEW_ID.fullmatch(pid or ""):
        raise JobError("not found", 404)
    return _preview_dir() / f"{pid}.ogv"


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
    final = preview_path(pid)
    with _preview_lock:
        job = _preview_jobs.get(pid)
        meta = {"start_ms": (job or {}).get("start_ms"), "duration_ms": (job or {}).get("duration_ms")}
        if final.is_file():
            sig, exp = sign_preview(pid)
            url = f"/extract/preview/{pid}.ogv"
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
        files = [(p.stat(), p) for p in keep.parent.glob("*.ogv")]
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


def _run_ffmpeg(cmd: list[str], pid: str, duration_ms: int) -> None:
    """Run ffmpeg with ``-progress pipe:1``; update the job's progress (0..1)."""
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    errors: list[str] = []
    drain = threading.Thread(target=lambda: errors.extend((proc.stderr.read() or "").splitlines()[-20:]),
                             daemon=True)
    drain.start()
    deadline = time.monotonic() + _PREVIEW_TIMEOUT
    timer = threading.Timer(_PREVIEW_TIMEOUT, proc.kill)
    timer.start()
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
            key, _, val = line.strip().partition("=")
            if key in {"out_time_us", "out_time_ms"} and val.lstrip("-").isdigit() and duration_ms > 0:
                _set_progress(pid, int(val) / 1000.0 / duration_ms)  # both keys are microseconds
        proc.wait()
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
        drain.join(timeout=2)
    if time.monotonic() >= deadline:
        raise subprocess.TimeoutExpired(cmd, _PREVIEW_TIMEOUT)
    if proc.returncode != 0:
        raise RuntimeError((errors[-1] if errors else "ffmpeg failed")[:300])


def _preview_build(pid: str, source: str, start_ms: int = 0, duration_ms: int = _PREVIEW_DEFAULT_MS) -> None:
    final = preview_path(pid)
    part = final.with_name(final.name + ".part")
    error: str | None = None
    try:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found")
        final.parent.mkdir(parents=True, exist_ok=True)
        cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-progress", "pipe:1", "-nostats",
               "-ss", f"{start_ms / 1000:.3f}", "-i", source, "-t", f"{duration_ms / 1000:.3f}",
               "-map", "0:v:0", "-map", "0:a:0?", "-vf", _PREVIEW_VF,
               "-c:v", "libtheora", "-q:v", "5", "-pix_fmt", "yuv420p",
               "-c:a", "libvorbis", "-q:a", "3", "-f", "ogg", str(part)]
        with _preview_slots:  # at most 2 concurrent encodes
            _run_ffmpeg(cmd, pid, duration_ms)
            os.replace(part, final)
        _evict_previews(final)
    except subprocess.TimeoutExpired:
        error = "preview build timed out"
    except (OSError, RuntimeError) as exc:
        error = str(exc)[:300] or "preview build failed"
    if error is not None:
        try:
            part.unlink()
        except OSError:
            pass
    with _preview_lock:
        job = _preview_jobs.get(pid)
        if job is not None:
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
    pid = preview_id(src, start_ms, duration_ms)
    meta = {"start_ms": start_ms, "duration_ms": duration_ms}
    if preview_path(pid).is_file():
        with _preview_lock:
            _preview_jobs[pid] = {"state": "ready", "error": None, "progress": 1.0, **meta}
        return _preview_state(pid)
    with _preview_lock:
        job = _preview_jobs.get(pid)
        if job is None or job["state"] in {"failed", "ready"}:  # ready here means the file is gone
            _preview_jobs[pid] = {"state": "building", "error": None, "progress": 0.0, **meta}
            threading.Thread(target=_preview_build, args=(pid, src, start_ms, duration_ms), daemon=True,
                             name=f"preview-{pid[:8]}").start()
    return _preview_state(pid)


def preview_status(pid: str) -> dict:
    """``GET /extract/preview/<id>/status``."""
    return _preview_state(pid)
