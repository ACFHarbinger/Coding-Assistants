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

import json
import os
import subprocess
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
    run_dir = Path(str(out_dir)).expanduser()
    # #206 real episodes: a multi-video run writes per-video subdirs plus an
    # aggregate top-level frames.jsonl; accept either shape.
    frames_paths = [run_dir / "frames.jsonl"]
    if not frames_paths[0].is_file() and run_dir.is_dir():
        frames_paths = sorted(run_dir.glob("*/frames.jsonl"))
    frames: list[dict[str, Any]] = []
    for frames_path in frames_paths:
        if not frames_path.is_file():
            continue
        for line in frames_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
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
