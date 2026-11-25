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
from .runner import extract_video

Emit = Callable[[float, str], None]


class ExtractJobError(DeskExtractError):
    """An ``extract`` job payload cannot run."""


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
    out_dir = params.get("out_dir")
    if out_dir:
        try:
            out_dir = desk._check_out_dir(Path(str(out_dir)).expanduser())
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
        "bit_depth": bit_depth,
        "max_frames": max_frames,
        "content_tier": content_tier,
        "catalog": bool(params.get("catalog", True)),
        "job_id": params.get("job_id"),
    }


def run(params: Mapping[str, Any], emit: Emit | None = None) -> dict[str, Any]:
    """Run one ``extract`` job. Returns the result dict; never raises on bad
    payloads — it raises :class:`ExtractJobError` (a ValueError) instead."""
    emit = emit or _noop_emit
    p = _validate(params)
    emit(0.02, "probing source")
    source: Path = p["source"]
    out_dir = p["out_dir"] or _default_out_dir(source, os.environ, str(p["job_id"]) if p["job_id"] else None)
    out_dir = desk._check_out_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    videos = [source] if source.is_file() else desk._video_files(source)
    if not videos:
        raise ExtractJobError(f"params: source has no video files: {source}")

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
    mode_used = p["mode"]
    reports: list[str] = []
    try:
        for vi, video in enumerate(videos):
            vid_out = out_dir if len(videos) == 1 else out_dir / video.stem
            frac = 0.05 + 0.85 * vi / len(videos)
            emit(frac, f"extracting {video.name} ({p['mode']})")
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
                )
                mode_used = "v0"
                records = [
                    json.loads(line)
                    for line in res.frames_jsonl.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
                for rec in records:
                    if rec.get("keep", True):
                        all_frames.append(
                            {
                                "path": rec["blob_path"],
                                "t_ms": round(rec["t_start"] * 1000, 3),
                                "index": rec["index"],
                            }
                        )
                all_catalog_rows.extend(res.catalog_rows)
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
                    bit_depth=p["bit_depth"],
                    max_frames=p["max_frames"],
                    content_tier=p["content_tier"],
                    job_id=str(p["job_id"]) if p["job_id"] else None,
                )
                mode_used = res["mode_used"]
                all_frames.extend(res["frames"])
                all_catalog_rows.extend(res["catalog_rows"])
                reports.append(res["report_path"])
                if catalog is not None:
                    for row in res["catalog_rows"]:
                        catalog.insert_image(row)
            emit(0.05 + 0.85 * (vi + 1) / len(videos), f"extracted {video.name}")
    finally:
        if catalog is not None:
            catalog.close()

    emit(0.95, "writing provenance")
    summary = {
        "ok": True,
        "mode_used": mode_used,
        "source": str(source),
        "out_dir": str(out_dir),
        "frames": all_frames,
        "frame_count": len(all_frames),
        "report_path": reports[0] if len(reports) == 1 else str(out_dir / "summary.json"),
        "report_paths": reports,
        "catalog_rows": all_catalog_rows,
        "catalog": p["catalog"],
    }
    if len(reports) > 1:
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    emit(1.0, f"done: {len(all_frames)} frames ({mode_used})")
    return summary
