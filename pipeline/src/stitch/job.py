"""Desk job entry point ``pipeline.src.stitch.job.run(params, emit)`` (#199).

Implements the Round 10 contract (``docs/planning/extract-stitch-desk-contract.md``):

Params:
  - ``inputs``      : list[str] (ordered image paths; read-only)
  - ``mode``        : ``"canvas"|"horizontal"|"vertical"|"grid"|"panorama"|"sequential"|"gif"``
  - ``spacing``     : int = 0 (px)
  - ``alignment``   : ``"default"|"top_left"|"bottom_right"|"center"|"scaled_grow"|"squish_shrink"``
  - ``gif_ms``      : int = 100 (ms per frame, mode=gif)
  - ``pan_engine``  : ``"asp"|"opencv"`` = ``"asp"`` (mode=panorama)
  - ``pan_mode``    : ``"skip"|"adjacent"`` = ``"skip"`` (ASP only; ignored for opencv)
  - ``out_dir``     : str | None (default ``$ROGUE_PLAY_DATA/stitch``)
  - ``stem``        : str (output filename stem; defaults to first input's stem)
  - ``catalog``     : bool = True (write §7.1 ``media_type="stitch"`` catalog row)

Result dict:
  ``{output_path, n, poses_path, catalog_row, engine_used, mode, width, height, input_count}``
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image as PilImage
from pipeline.src.catalog import db as catalog_db
from pipeline.src.datasets import import_folder

from .layouts import (
    ALIGNMENT_MODES,
    PAN_ENGINES,
    PAN_MODES,
    STITCH_MODES,
    render_stitch,
)
from .naming import (
    adjustments_sidecar_path,
    match_graph_sidecar_path,
    next_stitch_path,
    poses_sidecar_path,
    resolve_output_dir,
    sanitize_stem,
)


def _emit(emit: Callable[[float, str], None] | None, progress: float, status: str) -> None:
    if emit is not None:
        emit(max(0.0, min(1.0, float(progress))), status)


def _compute_dhash_pil(path: Path) -> str | None:
    """Compute a 64-bit difference hash (16 hex chars) from the first frame via Pillow."""
    try:
        with PilImage.open(path) as img:
            gray = img.convert("L").resize((9, 8), PilImage.Resampling.BILINEAR)
            pixels = list(gray.getdata())
    except OSError:
        return None
    bits = 0
    for row in range(8):
        base = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if pixels[base + col] > pixels[base + col + 1] else 0)
    return f"{bits:016x}"


def _build_stitch_catalog_row(
    *,
    output_path: Path,
    width: int,
    height: int,
    mime: str,
    content_tier: str,
    job_id: str | None,
    parent_video_id: str | None = None,
) -> dict[str, Any]:
    """Build a §7.1 ``media_type='stitch'`` row matching ``Catalog.insert_image``."""
    data = output_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    dhash: str | None = None
    if mime == "image/png" and width * height <= 200_000:
        try:
            _, _, _, dhash = import_folder.probe_image(data)
        except (OSError, ValueError):
            dhash = _compute_dhash_pil(output_path)
    else:
        dhash = _compute_dhash_pil(output_path)

    return {
        "id": str(uuid.uuid4()),
        "sha256": sha256,
        "phash": None,
        "dhash": dhash,
        "width": int(width),
        "height": int(height),
        "mime": mime,
        "bytes": len(data),
        "media_type": "stitch",
        "source_site": "owner",
        "source_url": None,
        "source_post_id": None,
        "artist": None,
        "author": "owner",
        "copyright": None,
        "licence": "owner",
        "site_score": None,
        "site_rating": None,
        "content_tier": content_tier,
        "review_state": "inbox",
        "adult_review": None,
        "owner_rating": None,
        "aesthetic_waifu_v3": None,
        "aesthetic_v25": None,
        "caption": None,
        "caption_origin": None,
        "embedding_model": None,
        "embedding_version": None,
        "embedding_vector_id": None,
        "parent_video_id": parent_video_id,
        "t_start": None,
        "t_end": None,
        "storage_tier": "hot",
        "blob_path": str(output_path.resolve()),
        "age_signal": None,
        "filter_version": None,
        "created_at": datetime.now(UTC).isoformat(),
        "ingested_by_job": job_id,
    }


def _parse_grid_dims(params: Mapping[str, Any]) -> tuple[int | None, int | None]:
    grid_rows = params.get("grid_rows")
    grid_cols = params.get("grid_cols")
    grid_size = params.get("grid_size")
    if grid_size is not None and grid_rows is None and grid_cols is None:
        if (
            not isinstance(grid_size, (list, tuple))
            or len(grid_size) != 2
            or not all(isinstance(v, int) and not isinstance(v, bool) for v in grid_size)
        ):
            raise ValueError("grid_size must be a 2-tuple/list of ints [rows, cols]")
        grid_rows, grid_cols = int(grid_size[0]), int(grid_size[1])
    return (
        int(grid_rows) if grid_rows is not None else None,
        int(grid_cols) if grid_cols is not None else None,
    )


def run(
    params: Mapping[str, Any],
    emit: Callable[[float, str], None] | None = None,
) -> dict[str, Any]:
    """Execute one desk ``stitch`` job per the Round 10 shared contract.

    Never overwrites existing outputs and never writes into forbidden dataset
    or ``game/`` directories.
    """
    if not isinstance(params, Mapping):
        raise TypeError("params must be a mapping")

    _emit(emit, 0.05, "Validating stitch parameters")

    mode = str(params.get("mode") or "horizontal")
    if mode not in STITCH_MODES:
        raise ValueError(f"unknown stitch mode {mode!r}; expected one of {STITCH_MODES}")

    alignment = str(params.get("alignment") or "default")
    if alignment not in ALIGNMENT_MODES:
        raise ValueError(
            f"unknown alignment {alignment!r}; expected one of {ALIGNMENT_MODES}"
        )

    spacing = params.get("spacing", 0)
    if not isinstance(spacing, int) or isinstance(spacing, bool) or spacing < 0:
        raise ValueError(f"spacing must be a non-negative integer, got {spacing!r}")

    gif_ms = params.get("gif_ms", 100)
    if not isinstance(gif_ms, int) or isinstance(gif_ms, bool) or gif_ms <= 0:
        raise ValueError(f"gif_ms must be a positive integer, got {gif_ms!r}")

    pan_engine = str(params.get("pan_engine") or "asp")
    if pan_engine not in PAN_ENGINES:
        raise ValueError(
            f"unknown pan_engine {pan_engine!r}; supported engines are {PAN_ENGINES}"
        )

    pan_mode = str(params.get("pan_mode") or "skip")
    if pan_engine == "asp" and pan_mode not in PAN_MODES:
        raise ValueError(f"unknown pan_mode {pan_mode!r}; expected one of {PAN_MODES}")

    raw_inputs = params.get("inputs") or []
    if not isinstance(raw_inputs, (list, tuple)):
        raise TypeError("inputs must be a list of image paths")
    input_paths = [Path(str(p)) for p in raw_inputs]
    canvas_layout = params.get("canvas_layout")

    if not input_paths and not (mode == "canvas" and canvas_layout):
        raise ValueError("inputs must contain at least 1 image path")
    for p in input_paths:
        if not p.is_file():
            raise FileNotFoundError(f"stitch input image not found: {p}")

    if mode == "panorama" and len(input_paths) < 2:
        raise ValueError("panorama mode requires at least 2 input images")

    content_tier = str(params.get("content_tier") or "T1")
    if content_tier not in catalog_db.CONTENT_TIERS:
        raise ValueError(
            f"content_tier must be one of {sorted(catalog_db.CONTENT_TIERS)}, got {content_tier!r}"
        )

    out_dir = resolve_output_dir(params.get("out_dir"))
    raw_stem = params.get("stem")
    if raw_stem is None or not str(raw_stem).strip():
        if input_paths:
            raw_stem = input_paths[0].stem
        elif canvas_layout:
            raw_stem = Path(str(canvas_layout[0]["path"])).stem
        else:
            raw_stem = "stitch"
    stem = sanitize_stem(str(raw_stem))

    ext = ".gif" if mode == "gif" else ".png"
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path, n = next_stitch_path(out_dir, stem, ext=ext)

    grid_rows, grid_cols = _parse_grid_dims(params)

    _emit(emit, 0.20, f"Rendering {mode} stitch ({len(input_paths)} inputs)")
    render_res = render_stitch(
        input_paths,
        output_path,
        mode=mode,
        spacing=spacing,
        alignment=alignment,
        gif_ms=gif_ms,
        pan_engine=pan_engine,
        pan_mode=pan_mode,
        max_skip=int(params.get("max_skip", 4)),
        grid_rows=grid_rows,
        grid_cols=grid_cols,
        canvas_layout=canvas_layout,
        canvas_width=params.get("canvas_width"),
        canvas_height=params.get("canvas_height"),
        canvas_background=str(params.get("canvas_background") or "transparent"),
        opencv_mode=int(params.get("opencv_mode", 1)),
        registration_resol=float(params.get("registration_resol", 0.6)),
        stem=stem,
        emit=emit,
    )

    poses_path: Path | None = None
    if render_res.poses_payload is not None:
        poses_path = poses_sidecar_path(output_path)
        poses_path.write_text(
            json.dumps(render_res.poses_payload, indent=2) + "\n",
            encoding="utf-8",
        )

    match_graph_path: Path | None = None
    if render_res.match_graph_payload is not None:
        match_graph_path = match_graph_sidecar_path(output_path)
        match_graph_path.write_text(
            json.dumps(render_res.match_graph_payload, indent=2) + "\n",
            encoding="utf-8",
        )

    adjustments_path: Path | None = None
    if render_res.adjustments_payload is not None:
        adjustments_path = adjustments_sidecar_path(output_path)
        adjustments_path.write_text(
            json.dumps(render_res.adjustments_payload, indent=2) + "\n",
            encoding="utf-8",
        )

    catalog_row: dict[str, Any] | None = None
    if bool(params.get("catalog", True)):
        _emit(emit, 0.90, "Writing stitch catalog row")
        mime = "image/gif" if ext == ".gif" else "image/png"
        catalog_row = _build_stitch_catalog_row(
            output_path=output_path,
            width=render_res.width,
            height=render_res.height,
            mime=mime,
            content_tier=content_tier,
            job_id=params.get("job_id"),
            parent_video_id=params.get("parent_video_id"),
        )
        cat_path_raw = params.get("catalog_path")
        cat_path = Path(str(cat_path_raw)) if cat_path_raw else catalog_db.default_path()
        with catalog_db.connect(cat_path) as cat:
            inserted_id = cat.insert_image(catalog_row)
            catalog_row["id"] = inserted_id

    _emit(emit, 1.0, f"Wrote {output_path.name}")
    return {
        "output_path": str(output_path),
        "n": n,
        "poses_path": str(poses_path) if poses_path is not None else None,
        "match_graph_path": str(match_graph_path) if match_graph_path is not None else None,
        "adjustments_path": str(adjustments_path) if adjustments_path is not None else None,
        "catalog_row": catalog_row,
        "engine_used": render_res.engine_used,
        "mode": mode,
        "width": render_res.width,
        "height": render_res.height,
        "input_count": len(input_paths) if input_paths else len(canvas_layout or ()),
    }


__all__ = ["run"]
