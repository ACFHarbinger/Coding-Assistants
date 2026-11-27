"""ASP Match Graph and Adjustments sidecars + re-run compositor (#205).

Produces and consumes the two sidecar files written next to ``poses.json``
on ASP panorama runs:

  - ``rp-stitch-match-graph@1`` (``*_match_graph.json`` or ``match_graph.json``):
    Nodes (per-frame solved poses) and edges (pairwise alignment scores,
    ``"adjacent"`` vs ``"skip"`` edge source, solver residuals, IRLS weights,
    and inlier flags) for future Match Graph, Hybrid HITL, Animation Clusters,
    and blind A/B views.
  - ``rp-stitch-adjustments@1`` (``*_adjustments.json`` or ``adjustments.json``):
    Human-editable per-frame ``(dtx, dty, dscale)`` offsets and ``enabled``
    toggles that :func:`rerun_from_adjustments` applies directly through the
    ASP compositor without re-running alignment, writing a new non-overwriting
    ``{stem}_stitch{N}.png`` plus updated sidecars.

See ``docs/planning/asp-sidecars-schema.md`` for the field contract.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image as PilImage
from pipeline.src.catalog import db as catalog_db

from .composite import composite_full_panorama
from .fft_align import build_auto_masks, rgb_to_luma
from .naming import (
    adjustments_sidecar_path,
    next_stitch_path,
    poses_sidecar_path,
    sanitize_stem,
    validate_output_dir,
)
from .pose_graph import EdgeDiagnostic, SolvedPose
from .runner import StitchOutput

SCHEMA_MATCH_GRAPH = "rp-stitch-match-graph@1"
SCHEMA_ADJUSTMENTS = "rp-stitch-adjustments@1"
SCHEMA_POSES = "rp-stitch-poses@1"
_RESAMPLE = PilImage.Resampling.LANCZOS
_MIN_SCALE = 0.05
_MAX_SCALE = 20.0


def _emit(emit: Callable[[float, str], None] | None, progress: float, status: str) -> None:
    if emit is not None:
        emit(max(0.0, min(1.0, float(progress))), status)


def _open_rgb_flat(path: Path) -> PilImage.Image:
    with PilImage.open(path) as img:
        if img.mode == "RGB":
            return img.copy()
        if "A" in img.getbands() or img.mode in ("P", "LA", "PA"):
            rgba = img.convert("RGBA")
            bg = PilImage.new("RGBA", rgba.size, (255, 255, 255, 255))
            bg.alpha_composite(rgba)
            return bg.convert("RGB")
        return img.convert("RGB")


def _finite_float(val: Any, field: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise TypeError(f"{field} must be a finite number, got {val!r}")
    out = float(val)
    if not math.isfinite(out):
        raise ValueError(f"{field} must be finite, got {val!r}")
    return out


def build_match_graph_payload(
    out: StitchOutput,
    *,
    input_paths: Sequence[Path],
    output_path: Path,
    poses_path: Path | None = None,
) -> dict[str, Any]:
    """Build ``rp-stitch-match-graph@1`` JSON payload from an ASP ``StitchOutput``."""
    diags = out.poses.edge_diagnostics
    aligned_by_idx = len(diags) == len(out.alignments)
    diag_by_pair: dict[tuple[int, int], EdgeDiagnostic] = (
        {} if aligned_by_idx else {(d.src_index, d.dst_index): d for d in diags}
    )

    edges: list[dict[str, Any]] = []
    adjacent_count = 0
    skip_count = 0
    valid_count = 0
    inlier_count = 0
    outlier_count = 0

    for idx, a in enumerate(out.alignments):
        span = abs(int(a.dst_index) - int(a.src_index))
        source = "adjacent" if span == 1 else "skip"
        if source == "adjacent":
            adjacent_count += 1
        else:
            skip_count += 1

        diag = diags[idx] if aligned_by_idx else diag_by_pair.get((a.src_index, a.dst_index))
        is_valid = bool(a.valid)
        is_inlier = bool(diag.inlier) if diag is not None else is_valid
        residual_px = diag.residual_px if diag is not None else None
        weight_x = float(diag.weight_x) if diag is not None else (1.0 if is_valid else 0.0)
        weight_y = float(diag.weight_y) if diag is not None else (1.0 if is_valid else 0.0)

        if is_valid:
            valid_count += 1
            if is_inlier:
                inlier_count += 1
            else:
                outlier_count += 1

        edges.append(
            {
                "src_index": int(a.src_index),
                "dst_index": int(a.dst_index),
                "span": span,
                "source": source,
                "ux": float(a.ux),
                "uy": float(a.uy),
                "rel_scale": float(a.rel_scale),
                "ncc_peak": float(a.ncc_peak),
                "psr": float(a.psr),
                "overlap_pixels": int(a.overlap_pixels),
                "huber_loss": float(a.huber_loss),
                "used_zoom": bool(a.used_zoom),
                "valid": is_valid,
                "inlier": is_inlier,
                "residual_px": float(residual_px) if residual_px is not None else None,
                "weight_x": weight_x,
                "weight_y": weight_y,
            }
        )

    nodes = [
        {
            "index": idx,
            "path": str(input_paths[idx]) if idx < len(input_paths) else None,
            "is_anchor": idx == out.poses.anchor,
            "tx": float(p.tx),
            "ty": float(p.ty),
            "scale": float(p.scale),
        }
        for idx, p in enumerate(out.poses.poses)
    ]

    return {
        "schema": SCHEMA_MATCH_GRAPH,
        "engine": "asp",
        "method": out.method,
        "pan_mode": out.mode,
        "anchor": int(out.poses.anchor),
        "output_path": str(output_path),
        "poses_path": str(poses_path) if poses_path is not None else None,
        "summary": {
            "node_count": len(nodes),
            "total_edges": len(edges),
            "adjacent_edges": adjacent_count,
            "skip_edges": skip_count,
            "valid_edges": valid_count,
            "inlier_edges": inlier_count,
            "outlier_edges": outlier_count,
            "mean_residual_px": float(out.poses.mean_residual_px),
            "blending_mode": str(out.blending_mode),
            "animation_cluster_count": int(out.animation_cluster_count),
            "animation_cluster_pixels": int(out.animation_cluster_pixels),
            "animation_cluster_pct": float(out.animation_cluster_pct),
        },
        "nodes": nodes,
        "edges": edges,
    }


def build_adjustments_payload(
    out: StitchOutput,
    *,
    input_paths: Sequence[Path],
    output_path: Path,
    stem: str,
    poses_path: Path | None = None,
    match_graph_path: Path | None = None,
    adjustments_path: Path | None = None,
) -> dict[str, Any]:
    """Build an editable ``rp-stitch-adjustments@1`` payload with zero initial deltas."""
    adj_hint_target = str(adjustments_path) if adjustments_path is not None else "<adjustments.json>"
    frames = [
        {
            "index": idx,
            "path": str(input_paths[idx]) if idx < len(input_paths) else "",
            "enabled": True,
            "base_tx": float(p.tx),
            "base_ty": float(p.ty),
            "base_scale": float(p.scale),
            "dtx": 0.0,
            "dty": 0.0,
            "dscale": 0.0,
            "note": "",
        }
        for idx, p in enumerate(out.poses.poses)
    ]
    return {
        "schema": SCHEMA_ADJUSTMENTS,
        "engine": "asp",
        "pan_mode": out.mode,
        "anchor": int(out.poses.anchor),
        "stem": stem,
        "source_output_path": str(output_path),
        "poses_path": str(poses_path) if poses_path is not None else None,
        "match_graph_path": str(match_graph_path) if match_graph_path is not None else None,
        "re_run_hint": f"python3 -m pipeline.src.stitch apply-adjustments {adj_hint_target}",
        "frames": frames,
    }


def load_adjustments(path: Path | str) -> dict[str, Any]:
    """Load and validate an ``rp-stitch-adjustments@1`` JSON file."""
    adj_path = Path(path)
    if not adj_path.is_file():
        raise FileNotFoundError(f"adjustments file not found: {adj_path}")
    try:
        doc = json.loads(adj_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{adj_path}: invalid JSON: {exc}") from exc

    if not isinstance(doc, Mapping):
        raise TypeError(f"{adj_path}: adjustments document must be a JSON object")
    if doc.get("schema") != SCHEMA_ADJUSTMENTS:
        raise ValueError(
            f"{adj_path}: expected schema {SCHEMA_ADJUSTMENTS!r}, got {doc.get('schema')!r}"
        )
    frames = doc.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError(f"{adj_path}: 'frames' must be a non-empty list")

    anchor = doc.get("anchor", 0)
    if isinstance(anchor, bool) or not isinstance(anchor, int) or not (0 <= anchor < len(frames)):
        raise ValueError(f"{adj_path}: anchor {anchor!r} out of range for {len(frames)} frames")

    validated_frames: list[dict[str, Any]] = []
    enabled_count = 0
    for idx, raw in enumerate(frames):
        if not isinstance(raw, Mapping):
            raise TypeError(f"{adj_path}: frames[{idx}] must be an object")
        fpath_raw = str(raw.get("path") or "").strip()
        if not fpath_raw:
            raise ValueError(f"{adj_path}: frames[{idx}].path must be a non-empty path")
        enabled = raw.get("enabled", True)
        if not isinstance(enabled, bool):
            raise TypeError(f"{adj_path}: frames[{idx}].enabled must be a boolean")
        base_tx = _finite_float(raw.get("base_tx", 0.0), f"frames[{idx}].base_tx")
        base_ty = _finite_float(raw.get("base_ty", 0.0), f"frames[{idx}].base_ty")
        base_scale = _finite_float(raw.get("base_scale", 1.0), f"frames[{idx}].base_scale")
        dtx = _finite_float(raw.get("dtx", 0.0), f"frames[{idx}].dtx")
        dty = _finite_float(raw.get("dty", 0.0), f"frames[{idx}].dty")
        dscale = _finite_float(raw.get("dscale", 0.0), f"frames[{idx}].dscale")
        eff_scale = base_scale + dscale
        if enabled:
            enabled_count += 1
            if not (_MIN_SCALE <= eff_scale <= _MAX_SCALE):
                raise ValueError(
                    f"{adj_path}: frames[{idx}] effective scale {eff_scale} outside "
                    f"[{_MIN_SCALE}, {_MAX_SCALE}]"
                )
        validated_frames.append(
            {
                "index": int(raw.get("index", idx)),
                "path": fpath_raw,
                "enabled": enabled,
                "base_tx": base_tx,
                "base_ty": base_ty,
                "base_scale": base_scale,
                "dtx": dtx,
                "dty": dty,
                "dscale": dscale,
                "note": str(raw.get("note") or ""),
            }
        )

    if enabled_count < 1:
        raise ValueError(f"{adj_path}: at least one frame must have enabled=true")

    out_doc = dict(doc)
    out_doc["anchor"] = anchor
    out_doc["frames"] = validated_frames
    return out_doc


def rerun_from_adjustments(
    adjustments_path: Path | str,
    *,
    out_dir: Path | str | None = None,
    stem: str | None = None,
    catalog: bool = False,
    catalog_path: Path | str | None = None,
    content_tier: str = "T1",
    job_id: str | None = None,
    emit: Callable[[float, str], None] | None = None,
) -> dict[str, Any]:
    """Re-composite an ASP panorama directly from an edited ``rp-stitch-adjustments@1`` file.

    Applies per-frame ``(dtx, dty, dscale)`` overrides and ``enabled`` flags
    without re-running FFT alignment, writing a new non-overwriting
    ``{stem}_stitch{N}.png`` plus updated ``*_poses.json`` and
    ``*_adjustments.json`` sidecars.
    """
    adj_file = Path(adjustments_path).resolve()
    _emit(emit, 0.05, f"Loading adjustments from {adj_file.name}")
    doc = load_adjustments(adj_file)

    if content_tier not in catalog_db.CONTENT_TIERS:
        raise ValueError(
            f"content_tier must be one of {sorted(catalog_db.CONTENT_TIERS)}, got {content_tier!r}"
        )

    target_dir = validate_output_dir(out_dir if out_dir is not None else adj_file.parent)
    raw_stem = stem if (stem is not None and str(stem).strip()) else doc.get("stem")
    if not raw_stem:
        raw_stem = Path(str(doc["frames"][0]["path"])).stem
    clean_stem = sanitize_stem(str(raw_stem))

    enabled_entries: list[tuple[int, dict[str, Any], Path]] = []
    for pos, entry in enumerate(doc["frames"]):
        if not entry["enabled"]:
            continue
        p = Path(entry["path"])
        if not p.is_absolute():
            p = (adj_file.parent / p).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"adjusted frame image not found: {p}")
        enabled_entries.append((pos, entry, p))

    _emit(emit, 0.25, f"Loading {len(enabled_entries)} enabled frames")
    images = [_open_rgb_flat(p) for _, _, p in enabled_entries]
    base_size = images[0].size
    frames_rgb = [
        np.asarray(im if im.size == base_size else im.resize(base_size, _RESAMPLE), dtype=np.uint8)
        for im in images
    ]

    # Map original anchor index into the enabled subset (fallback to first enabled frame).
    orig_anchor = int(doc["anchor"])
    anchor_sub = 0
    for sub_idx, (orig_idx, _, _) in enumerate(enabled_entries):
        if orig_idx == orig_anchor:
            anchor_sub = sub_idx
            break

    eff_poses = tuple(
        SolvedPose(
            tx=float(entry["base_tx"] + entry["dtx"]),
            ty=float(entry["base_ty"] + entry["dty"]),
            scale=float(entry["base_scale"] + entry["dscale"]),
        )
        for _, entry, _ in enabled_entries
    )

    _emit(emit, 0.55, "Compositing adjusted ASP panorama")
    lumas = [rgb_to_luma(frame) for frame in frames_rgb]
    valid_masks, auto_fg = build_auto_masks(lumas)
    comp_diag: dict[str, Any] = {}
    pano_rgb, origin = composite_full_panorama(
        frames_rgb,
        eff_poses,
        valid_masks,
        anchor=anchor_sub,
        foreground_mask=auto_fg,
        diagnostics=comp_diag,
    )

    target_dir.mkdir(parents=True, exist_ok=True)
    output_path, n = next_stitch_path(target_dir, clean_stem, ext=".png")

    _emit(emit, 0.80, f"Saving {output_path.name} and updated sidecars")
    pano_img = PilImage.fromarray(pano_rgb, mode="RGB")
    pano_img.save(output_path, format="PNG")

    poses_path = poses_sidecar_path(output_path)
    new_adj_path = adjustments_sidecar_path(output_path)
    src_match_graph = doc.get("match_graph_path")

    poses_doc: dict[str, Any] = {
        "schema": SCHEMA_POSES,
        "engine": "asp",
        "method": "stitcher_v0_adjusted",
        "mode": str(doc.get("pan_mode") or "skip"),
        "pan_mode": str(doc.get("pan_mode") or "skip"),
        "adjusted": True,
        "source_adjustments_path": str(adj_file),
        "match_graph_path": src_match_graph,
        "adjustments_path": str(new_adj_path),
        "inputs": [str(p) for _, _, p in enabled_entries],
        "output_path": str(output_path),
        "anchor": anchor_sub,
        "auto_foreground_pixels": int(np.count_nonzero(auto_fg)),
        "blending_mode": str(comp_diag.get("blending_mode", "median")),
        "animation_cluster_count": int(comp_diag.get("animation_cluster_count", 0)),
        "animation_cluster_pixels": int(comp_diag.get("animation_cluster_pixels", 0)),
        "animation_cluster_pct": float(comp_diag.get("animation_cluster_pct", 0.0)),
        "panorama_origin": [float(origin[0]), float(origin[1])],
        "poses": [
            {
                "index": int(entry["index"]),
                "path": str(p),
                "tx": float(pose.tx),
                "ty": float(pose.ty),
                "scale": float(pose.scale),
                "dtx": float(entry["dtx"]),
                "dty": float(entry["dty"]),
                "dscale": float(entry["dscale"]),
            }
            for (_, entry, p), pose in zip(enabled_entries, eff_poses, strict=True)
        ],
    }
    poses_path.write_text(json.dumps(poses_doc, indent=2) + "\n", encoding="utf-8")

    updated_adj: dict[str, Any] = {
        "schema": SCHEMA_ADJUSTMENTS,
        "engine": "asp",
        "pan_mode": str(doc.get("pan_mode") or "skip"),
        "anchor": orig_anchor,
        "stem": clean_stem,
        "source_output_path": str(output_path),
        "source_adjustments_path": str(adj_file),
        "poses_path": str(poses_path),
        "match_graph_path": src_match_graph,
        "re_run_hint": f"python3 -m pipeline.src.stitch apply-adjustments {new_adj_path}",
        "frames": doc["frames"],
    }
    new_adj_path.write_text(json.dumps(updated_adj, indent=2) + "\n", encoding="utf-8")

    catalog_row: dict[str, Any] | None = None
    if catalog:
        from .job import _build_stitch_catalog_row

        _emit(emit, 0.92, "Writing adjusted stitch catalog row")
        catalog_row = _build_stitch_catalog_row(
            output_path=output_path,
            width=pano_img.width,
            height=pano_img.height,
            mime="image/png",
            content_tier=content_tier,
            job_id=job_id,
        )
        cat_db_path = Path(str(catalog_path)) if catalog_path else catalog_db.default_path()
        with catalog_db.connect(cat_db_path) as cat:
            inserted_id = cat.insert_image(catalog_row)
            catalog_row["id"] = inserted_id

    _emit(emit, 1.0, f"Wrote adjusted panorama {output_path.name}")
    return {
        "output_path": str(output_path),
        "n": n,
        "poses_path": str(poses_path),
        "match_graph_path": src_match_graph,
        "adjustments_path": str(new_adj_path),
        "catalog_row": catalog_row,
        "engine_used": "asp",
        "adjusted": True,
        "enabled_frames": len(enabled_entries),
        "total_frames": len(doc["frames"]),
        "width": pano_img.width,
        "height": pano_img.height,
    }


__all__ = [
    "SCHEMA_ADJUSTMENTS",
    "SCHEMA_MATCH_GRAPH",
    "SCHEMA_POSES",
    "build_adjustments_payload",
    "build_match_graph_payload",
    "load_adjustments",
    "rerun_from_adjustments",
]
