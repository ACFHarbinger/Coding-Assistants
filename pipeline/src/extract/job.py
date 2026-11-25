"""``extract`` job kind (Round 10 issue #198, contract: docs/planning/extract-stitch-desk-contract.md).

The worker (added in #202) calls ``run(params, emit)``; ``frames`` stays as an
alias for ``extract``. ``params`` follow the contract:

```
source: str                       # video file or episode folder (local path, read-only)
out_dir: str | null               # default $ROGUE_PLAY_DATA/extract/<stem>/<run-id>
range: {start_ms: int, end_ms: int} | null
mode: "interval" | "scene" | "mpdecimate" | "v0"   # v0 = SBD + hold dedup (default)
interval: int = 1                 # frames, 1-1000, mode=interval
scene_threshold: 0.1 | 0.2 | 0.4 | 0.6             # mode=scene
size: "native"|"player"|"480p"|"720p"|"1080p"|"1440p"|"4k"
vertical: bool = false
bit_depth: 8 | 16
max_frames: int | null
content_tier: "T0"|"T1"|"T2"
catalog: bool = true
```

Result: ``{ok, mode_used, frames: [{path, t_ms, ...}], report_path,
catalog_rows, ...}``. The run writes ``frames.jsonl`` and
``extractor_report.json`` (``rp-extractor-report@1``) per video and, when
``catalog`` is true, ``catalog_rows.jsonl`` plus rows in the hot catalog DB.
CPU-only ffmpeg subprocess; stdlib only; sources are read-only; outputs go
under ``$ROGUE_PLAY_DATA`` (default ``~/RoguePlay-Data``) or the caller-picked
``out_dir`` — never ``~/Downloads/Data``, ``Rogue-Play-Datasets/Outfits`` or
``game/``.
"""

from __future__ import annotations

import json
import os
import signal
import threading
import time
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from pipeline.src.catalog import db as catalog_db

from . import desk
from .desk import (
    BIT_DEPTHS,
    CONTENT_TIERS,
    EXTRACT_MODES,
    INTERVAL_MAX,
    INTERVAL_MIN,
    SCENE_THRESHOLDS,
    SIZE_PRESETS,
    DeskExtractError,
)
from .ffmpeg_decode import DecodeError, probe_video
from .runner import UnboundedExtractError, check_v0_bounded, extract_video

Emit = Callable[[float, str], None]


class ExtractJobError(DeskExtractError):
    """An ``extract`` job payload cannot run."""


class _Cancelled(BaseException):
    """Desk cancel (SIGTERM/SIGINT) arrived mid-run; the partial run is on disk."""


def _video_complete(vid_out: Path) -> tuple[bool, list[dict[str, Any]], list[dict[str, Any]]]:
    """#206 resume check: a per-video run dir is complete when ``frames.jsonl``
    and a non-empty ``extractor_report.json`` both exist. Returns
    ``(complete, frame_records, catalog_rows)``; catalog rows are loaded from
    ``catalog_rows.jsonl`` so a resumed run never re-inserts them."""
    fj, rj = vid_out / "frames.jsonl", vid_out / "extractor_report.json"
    if not fj.is_file() or not rj.is_file():
        return False, [], []
    try:
        report = json.loads(rj.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False, [], []
    if not report.get("frames"):
        return False, [], []

    def _lines(path: Path) -> list[dict[str, Any]]:
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
        return rows

    cj = vid_out / "catalog_rows.jsonl"
    catalog_rows = _lines(cj) if cj.is_file() else []
    return True, _lines(fj), catalog_rows


def _noop_emit(_progress: float, _status: str) -> None:
    return None


def _default_out_dir(source: Path, env: Mapping[str, str], job_id: str | None = None) -> Path:
    stem = source.stem if source.is_file() else source.name
    # #202: a desk job uses the job id as the run id so GET /extract/runs/{id}
    # can find the run directory; direct callers get a timestamped run id.
    run_id = job_id if job_id else f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
    return desk.data_root(env) / "extract" / stem / run_id


def _validate(params: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(params, Mapping):
        raise ExtractJobError("params must be a mapping")
    source_raw = str(params.get("source") or "").strip()
    if not source_raw:
        raise ExtractJobError("params: source is required")
    source = Path(source_raw).expanduser()
    if not source.exists():
        raise ExtractJobError(f"params: source does not exist: {source}")

    mode = str(params.get("mode") or "v0")
    if mode not in EXTRACT_MODES:
        raise ExtractJobError(f"params: mode must be one of {sorted(EXTRACT_MODES)}")
    interval = int(params.get("interval", 1))
    if not (INTERVAL_MIN <= interval <= INTERVAL_MAX):
        raise ExtractJobError(f"params: interval must be in [{INTERVAL_MIN}, {INTERVAL_MAX}]")
    scene_threshold = params.get("scene_threshold", 0.2)
    try:
        scene_threshold = float(scene_threshold)
    except (TypeError, ValueError) as exc:
        raise ExtractJobError("params: scene_threshold must be a number") from exc
    if scene_threshold not in SCENE_THRESHOLDS:
        raise ExtractJobError(f"params: scene_threshold must be one of {SCENE_THRESHOLDS}")
    size = str(params.get("size") or "native")
    if size not in SIZE_PRESETS:
        raise ExtractJobError(f"params: size must be one of {sorted(SIZE_PRESETS)}")
    fit = str(params.get("fit") or "pad")
    if fit not in desk.FIT_MODES:
        raise ExtractJobError(f"params: fit must be one of {desk.FIT_MODES}")
    smart = params.get("smart") or None
    if smart is not None and smart not in desk.SMART_METHODS:
        raise ExtractJobError(f"params: smart must be one of {desk.SMART_METHODS} or null")
    naming = str(params.get("naming") or "index")
    if naming not in desk.NAMING_MODES:
        raise ExtractJobError(f"params: naming must be one of {desk.NAMING_MODES}")
    bit_depth = int(params.get("bit_depth", 8))
    if bit_depth not in BIT_DEPTHS:
        raise ExtractJobError(f"params: bit_depth must be one of {BIT_DEPTHS}")
    content_tier = str(params.get("content_tier") or "T1")
    if content_tier not in CONTENT_TIERS:
        raise ExtractJobError(f"params: content_tier must be one of {CONTENT_TIERS}")
    max_frames = params.get("max_frames")
    if max_frames is not None:
        max_frames = int(max_frames)
        if max_frames <= 0:
            raise ExtractJobError("params: max_frames must be positive")
    range_ms = params.get("range")
    if range_ms is not None:
        if not isinstance(range_ms, Mapping):
            raise ExtractJobError("params: range must be {start_ms, end_ms}")
        start_ms, end_ms = int(range_ms.get("start_ms", 0)), int(range_ms.get("end_ms", 0))
        if start_ms < 0 or end_ms <= start_ms:
            raise ExtractJobError("params: range needs 0 <= start_ms < end_ms")
    if mode == "v0" and range_ms is None and max_frames is None:
        # Fail fast, before any output dir exists: unbounded v0 over a long source.
        probe_targets = [source] if source.is_file() else desk._video_files(source)
        for target in probe_targets:
            try:
                dur = probe_video(target, sample_frames=0).duration
            except DecodeError:
                continue  # unreadable files fail later with the real decode error
            try:
                check_v0_bounded(dur, range_ms=None, max_frames=None, name=target.name)
            except UnboundedExtractError as exc:
                raise ExtractJobError(f"params: {exc}") from exc
    out_dir = params.get("out_dir")
    if out_dir:
        try:
            # #206 read-only sources: out_dir may not be inside the source or
            # contain it.
            out_dir = desk._check_out_dir(Path(str(out_dir)).expanduser(), source=source)
        except DeskExtractError as exc:
            raise ExtractJobError(str(exc)) from exc
    return {
        "source": source,
        "out_dir": out_dir,
        "range": range_ms,
        "mode": mode,
        "interval": interval,
        "scene_threshold": scene_threshold,
        "size": size,
        "vertical": bool(params.get("vertical", False)),
        "fit": fit,
        "smart": smart,
        "naming": naming,
        "bit_depth": bit_depth,
        "max_frames": max_frames,
        "content_tier": content_tier,
        "catalog": bool(params.get("catalog", True)),
        "resume": bool(params.get("resume", True)),
        "job_id": params.get("job_id"),
    }


def _install_cancel_handlers(event: threading.Event) -> list:
    """SIGTERM/SIGINT (desk cancel) -> raise _Cancelled in the main thread.

    Returns the previous handlers so the caller can restore them; installs
    nothing off the main thread (tests pass their own event instead).
    """
    if threading.current_thread() is not threading.main_thread():
        return []

    def _on_signal(signum: int, frame: Any) -> None:
        event.set()
        raise _Cancelled()

    installed = []
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            installed.append((sig, signal.signal(sig, _on_signal)))
        except (ValueError, OSError):
            pass
    return installed


def _restore_handlers(installed: list) -> None:
    for sig, previous in installed:
        try:
            signal.signal(sig, previous)
        except (ValueError, OSError):
            pass


def _write_summary(out_dir: Path, summary: dict[str, Any]) -> None:
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def run(params: Mapping[str, Any], emit: Emit | None = None) -> dict[str, Any]:
    """Run one ``extract`` job. Returns the result dict; raises
    :class:`ExtractJobError` (a ValueError) on bad payloads and
    :class:`_Cancelled` (a BaseException) when the desk cancels mid-run —
    in that case a partial ``summary.json`` (``state: "cancelled"``) is
    already on disk and a later run with the same out_dir resumes (#206).

    #206 hardening: a folder source is a queue of videos processed in sorted
    order with per-video progress; ``resume`` (default true) skips videos
    whose per-video ``frames.jsonl`` + ``extractor_report.json`` are complete;
    multi-video runs also write an aggregate top-level ``frames.jsonl`` (rows
    carry ``episode``) and always write ``summary.json``. Sources stay
    read-only: out_dir may not be inside the source or contain it.
    """
    emit = emit or _noop_emit
    if isinstance(params, Mapping) and params.get("action") == "export":
        # Export job (WP-A): GIF/MP4 range export with progress + SIGTERM cancel.
        from .export import run_export

        return run_export(params, emit)
    p = _validate(params)
    emit(0.02, "probing source")
    source: Path = p["source"]
    out_dir = p["out_dir"] or _default_out_dir(source, os.environ, str(p["job_id"]) if p["job_id"] else None)
    out_dir = desk._check_out_dir(out_dir, source=source)
    out_dir.mkdir(parents=True, exist_ok=True)

    videos = [source] if source.is_file() else desk._video_files(source)
    if not videos:
        raise ExtractJobError(f"params: source has no video files: {source}")
    multi = len(videos) > 1

    event = params.get("_cancel_event")
    if not isinstance(event, threading.Event):
        event = threading.Event()
    installed = _install_cancel_handlers(event)

    catalog = None
    if p["catalog"]:
        # Tests may point the job at a temp catalog via the optional
        # catalog_path key; production uses the hot-root default.
        catalog_path = (
            Path(str(params["catalog_path"])).expanduser()
            if params.get("catalog_path")
            else catalog_db.default_path()
        )
        catalog = catalog_db.connect(catalog_path)

    all_frames: list[dict[str, Any]] = []
    all_catalog_rows: list[dict[str, Any]] = []
    agg_records: list[dict[str, Any]] = []  # aggregate rows for multi-video runs
    mode_used = p["mode"]
    reports: list[str] = []
    video_states: list[dict[str, Any]] = []
    try:
        for vi, video in enumerate(videos):
            if event.is_set():
                raise _Cancelled()
            vid_out = out_dir if not multi else out_dir / video.stem
            emit(0.05 + 0.85 * vi / len(videos),
                 f"queue {vi + 1}/{len(videos)}: {video.name} ({p['mode']})")
            done, records, cat_rows = (
                _video_complete(vid_out) if p["resume"] else (False, [], [])
            )
            if done:
                state = "resumed"
                mode_used = p["mode"]
                reports.append(str(vid_out / "extractor_report.json"))
                all_catalog_rows.extend(cat_rows)  # already inserted on the first run
            else:
                state = "done"
                if p["mode"] == "v0":
                    res = extract_video(
                        video,
                        vid_out,
                        bit_depth=p["bit_depth"],
                        max_frames=p["max_frames"],
                        prefer_scenedetect=True,
                        content_tier=p["content_tier"],
                        job_id=str(p["job_id"]) if p["job_id"] else None,
                        catalog=catalog,
                        range_ms=p["range"],
                    )
                    mode_used = "v0"
                    records = [
                        json.loads(line)
                        for line in res.frames_jsonl.read_text(encoding="utf-8").splitlines()
                        if line.strip()
                    ]
                    cat_rows = list(res.catalog_rows)
                    reports.append(str(res.report_json))
                else:
                    res = desk.extract_frames_smart(
                        video,
                        vid_out,
                        range_ms=p["range"],
                        mode=p["mode"],
                        interval=p["interval"],
                        scene_threshold=p["scene_threshold"],
                        size=p["size"],
                        vertical=p["vertical"],
                        fit=p["fit"],
                        smart=p["smart"],
                        naming=p["naming"],
                        bit_depth=p["bit_depth"],
                        max_frames=p["max_frames"],
                        content_tier=p["content_tier"],
                        job_id=str(p["job_id"]) if p["job_id"] else None,
                    )
                    mode_used = res["mode_used"]
                    records = [
                        {
                            "index": f["index"],
                            "blob_path": f["path"],
                            "t_start": f["t_ms"] / 1000.0,
                            "t_ms": f["t_ms"],
                            "mode": mode_used,
                            "keep": True,
                        }
                        for f in res["frames"]
                    ]
                    cat_rows = list(res["catalog_rows"])
                    reports.append(res["report_path"])
                    if catalog is not None:
                        for row in cat_rows:
                            catalog.insert_image(row)
            for rec in records:
                if rec.get("keep", True):
                    all_frames.append(
                        {
                            "path": rec["blob_path"],
                            "t_ms": rec.get("t_ms", round(rec.get("t_start", 0.0) * 1000, 3)),
                            "index": rec["index"],
                            **({"episode": video.stem} if multi else {}),
                        }
                    )
                if multi:
                    agg_records.append({**rec, "episode": video.stem})
            all_catalog_rows.extend(cat_rows)
            video_states.append({
                "video": video.name,
                "state": state,
                "frames": sum(1 for r in records if r.get("keep", True)),
                "out_dir": str(vid_out),
                "report_path": reports[-1],
            })
            if multi:
                # Crash-safe-ish aggregate: rewritten after every finished video.
                (out_dir / "frames.jsonl").write_text(
                    "\n".join(json.dumps(r, separators=(",", ":")) for r in agg_records) + "\n",
                    encoding="utf-8",
                )
            emit(0.05 + 0.85 * (vi + 1) / len(videos),
                 f"{state} {video.name} ({video_states[-1]['frames']} frames)")
    except _Cancelled:
        video_states.append({
            "video": video.name,
            "state": "cancelled",
            "frames": 0,
            "out_dir": str(out_dir if not multi else out_dir / video.stem),
            "report_path": None,
        })
        if multi and agg_records:
            (out_dir / "frames.jsonl").write_text(
                "\n".join(json.dumps(r, separators=(",", ":")) for r in agg_records) + "\n",
                encoding="utf-8",
            )
        summary = {
            "ok": False,
            "state": "cancelled",
            "mode_used": mode_used,
            "source": str(source),
            "out_dir": str(out_dir),
            "frames": all_frames,
            "frame_count": len(all_frames),
            "report_paths": reports,
            "videos": video_states,
            "catalog": p["catalog"],
            "resume": p["resume"],
        }
        _write_summary(out_dir, summary)
        raise
    finally:
        _restore_handlers(installed)
        if catalog is not None:
            catalog.close()

    emit(0.95, "writing provenance")
    summary = {
        "ok": True,
        "state": "ok",
        "mode_used": mode_used,
        "source": str(source),
        "out_dir": str(out_dir),
        "frames": all_frames,
        "frame_count": len(all_frames),
        "report_path": reports[0] if len(reports) == 1 else str(out_dir / "summary.json"),
        "report_paths": reports,
        "videos": video_states,
        "catalog_rows": all_catalog_rows,
        "catalog": p["catalog"],
        "resume": p["resume"],
    }
    _write_summary(out_dir, summary)  # #206: always, so runs are resumable/inspectable
    emit(1.0, f"done: {len(all_frames)} frames ({mode_used})")
    return summary
