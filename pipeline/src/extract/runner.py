"""End-to-end episode/folder extractor and ``harness/`` benchmark runner."""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pipeline.src.catalog import db as catalog_db
from pipeline.src.datasets import import_folder

from .dedup import DedupDecision, classify_shot_frames
from .ffmpeg_decode import (
    CadenceDecision,
    VideoProbe,
    decode_analysis_frames,
    detect_cadence,
    probe_video,
    write_selected_frames,
)
from .image_ops import RgbFrame, compute_dhash_from_luma, from_stitch_image, png_dimensions
from .quality import QualityAssessment, assess_shot_quality
from .sbd import ShotSegment, detect_shots

VIDEO_SUFFIXES = frozenset(
    {".mkv", ".mp4", ".mov", ".webm", ".avi", ".ts", ".m4v", ".ogv"}
)
# An unbounded v0 run decodes + analyses every frame of the source; refuse long
# sources unless the caller bounds the work with a range or a max-frames cap.
UNBOUNDED_V0_MAX_SECONDS = 120.0
SCHEMA_EXTRACTOR = "rp-extractor-report@1"
EXTRACTOR_METHOD = "rp-extract-v0"


@dataclass(frozen=True)
class ExtractResult:
    video_path: Path
    out_dir: Path
    parent_video_id: str
    probe: VideoProbe
    cadence: CadenceDecision
    shots: tuple[ShotSegment, ...]
    total_frames: int
    kept_frames: int
    frames_jsonl: Path
    report_json: Path
    catalog_rows_jsonl: Path
    catalog_rows: tuple[dict[str, Any], ...]
    catalog_inserted: int = 0


@dataclass(frozen=True)
class FolderExtractResult:
    folder: Path
    out_dir: Path
    videos: tuple[ExtractResult, ...]
    summary_json: Path
    catalog_rows_jsonl: Path


class UnboundedExtractError(ValueError):
    """v0 was asked to analyse a long source with neither a range nor ``max_frames``."""


def check_v0_bounded(
    duration_s: float | None,
    *,
    range_ms: Mapping[str, Any] | None,
    max_frames: int | None,
    name: str = "source",
) -> None:
    """Fail fast (clear message) on an unbounded v0 run over a long source."""
    if range_ms is not None or (max_frames is not None and max_frames > 0):
        return
    if duration_s is not None and duration_s > UNBOUNDED_V0_MAX_SECONDS:
        raise UnboundedExtractError(
            f"{name} is {duration_s / 60:.1f} min long: v0 analyses every frame, so set a time "
            f"range (start/end) or a max frames limit before extracting "
            f"(sources over {UNBOUNDED_V0_MAX_SECONDS / 60:.0f} min need one of them)."
        )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _default_parent_video_id(video_path: Path) -> str:
    digest = _sha256_file(video_path)[:12]
    stem = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in video_path.stem)
    return f"video:{stem}:{digest}"


def _probe_emitted_png(
    png_path: Path, analysis_frame: RgbFrame
) -> tuple[str, int, str | None, int | None, int | None, str | None]:
    """Return ``(sha256, nbytes, mime, width, height, dhash)`` for an emitted PNG."""
    data = png_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    nbytes = len(data)
    ihdr = png_dimensions(data)
    if ihdr is not None:
        width, height, depth, _colour = ihdr
        if depth == 8 and width * height <= 200_000:
            mime, w, h, dhash = import_folder.probe_image(data)
            return sha256, nbytes, mime, w, h, dhash
        # For large 1080p/4K PNGs, compute exact 9x8 dHash from the already-decoded
        # analysis raster (same aspect, O(1) vs pure-Python full-res zlib scanline loop).
        dhash = compute_dhash_from_luma(
            analysis_frame.luma, analysis_frame.width, analysis_frame.height
        )
        return sha256, nbytes, "image/png", width, height, dhash
    mime, w, h, dhash = import_folder.probe_image(data)
    return sha256, nbytes, mime, w, h, dhash


def _build_catalog_row(
    *,
    png_path: Path,
    analysis_frame: RgbFrame,
    parent_video_id: str,
    t_start: float,
    t_end: float,
    content_tier: str,
    source_site: str,
    licence: str,
    job_id: str | None,
) -> dict[str, Any]:
    sha256, nbytes, mime, width, height, dhash = _probe_emitted_png(
        png_path, analysis_frame
    )
    return {
        "id": str(uuid.uuid4()),
        "sha256": sha256,
        "phash": None,
        "dhash": dhash,
        "width": width,
        "height": height,
        "mime": mime or "image/png",
        "bytes": nbytes,
        "media_type": "frame",
        "source_site": source_site,
        "source_url": None,
        "source_post_id": None,
        "artist": None,
        "author": source_site,
        "copyright": None,
        "licence": licence,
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
        "t_start": t_start,
        "t_end": t_end,
        "storage_tier": "hot",
        "blob_path": str(png_path.resolve()),
        "age_signal": None,
        "filter_version": None,
        "created_at": datetime.now(UTC).isoformat(),
        "ingested_by_job": job_id,
    }


def extract_video(
    video_path: Path | str,
    out_dir: Path | str,
    *,
    parent_video_id: str | None = None,
    bit_depth: int = 8,
    max_frames: int | None = None,
    prefer_scenedetect: bool = True,
    content_tier: str = "T1",
    source_site: str = "owner",
    licence: str = "owner",
    job_id: str | None = None,
    catalog: catalog_db.Catalog | None = None,
    keep_only_in_catalog: bool = False,
    range_ms: Mapping[str, Any] | None = None,
) -> ExtractResult:
    """Extract frames, shot segments, quality flags, hold labels, and catalog rows from one video.

    Only KEPT frames are written as PNGs (and get catalog rows; dropped frames
    have ``blob_path: null`` in ``frames.jsonl``), so ``keep_only_in_catalog`` is
    now always in effect. ``max_frames`` caps how many consecutive frames are
    decoded/analysed from the start of the range (temporal dedup needs
    consecutive frames); use a range to analyse a later part. An unbounded call
    (no range, no ``max_frames``) on a source longer than
    :data:`UNBOUNDED_V0_MAX_SECONDS` raises :class:`UnboundedExtractError`.
    """
    vpath = Path(video_path)
    odir = Path(out_dir)
    odir.mkdir(parents=True, exist_ok=True)
    pvid = parent_video_id or _default_parent_video_id(vpath)

    probe = probe_video(vpath)
    check_v0_bounded(probe.duration, range_ms=range_ms, max_frames=max_frames, name=vpath.name)
    cadence = detect_cadence(vpath, probe)
    start_s = duration_s = None
    if range_ms is not None:
        start_ms, end_ms = int(range_ms.get("start_ms", 0)), int(range_ms.get("end_ms", 0))
        if probe.duration:
            end_ms = min(end_ms, int(probe.duration * 1000))
        if start_ms < 0 or end_ms <= start_ms:
            raise ValueError("range needs 0 <= start_ms < end_ms inside the video")
        start_s, duration_s = start_ms / 1000.0, (end_ms - start_ms) / 1000.0
    # Pass 1: stream-decode small analysis rasters only (no PNG per frame).
    decoded = decode_analysis_frames(
        vpath,
        probe=probe,
        cadence=cadence,
        max_frames=max_frames,
        start_s=start_s,
        duration_s=duration_s,
    )
    analysis_frames = [d.analysis_frame for d in decoded]
    shots = detect_shots(
        analysis_frames,
        video_path=vpath,
        # PySceneDetect scans the WHOLE file and reports absolute frame numbers,
        # which neither match a range/max_frames subset nor come cheap (minutes
        # on a full 1080p episode); use the stdlib detector on the decoded frames.
        prefer_scenedetect=prefer_scenedetect and range_ms is None and not max_frames,
    )

    per_frame_qa: list[QualityAssessment | None] = [None] * len(decoded)
    per_frame_dedup: list[DedupDecision | None] = [None] * len(decoded)
    per_frame_shot: list[int] = [0] * len(decoded)

    global_hold_offset = 0
    for shot in shots:
        shot_frames = analysis_frames[shot.start_index : shot.end_index]
        qa_shot = assess_shot_quality(shot_frames)
        dd_shot = classify_shot_frames(shot_frames, qa_shot)
        max_local_hold = 0
        for local_i, (qa_item, dd_item) in enumerate(zip(qa_shot, dd_shot, strict=True)):
            g_idx = shot.start_index + local_i
            per_frame_shot[g_idx] = shot.shot_id
            per_frame_qa[g_idx] = qa_item
            max_local_hold = max(max_local_hold, dd_item.hold_id)
            per_frame_dedup[g_idx] = DedupDecision(
                index=g_idx,
                label=dd_item.label,
                hold_id=global_hold_offset + dd_item.hold_id,
                keep=dd_item.keep,
                camera_tx=dd_item.camera_tx,
                camera_ty=dd_item.camera_ty,
                camera_scale=dd_item.camera_scale,
                static_block_max=dd_item.static_block_max,
                dual_block_max=dd_item.dual_block_max,
                reason=dd_item.reason,
            )
        global_hold_offset += max_local_hold + 1

    # Pass 2: write full-resolution PNGs for the KEPT frames only.
    kept_idx = [i for i, dd in enumerate(per_frame_dedup) if dd is not None and dd.keep]
    png_paths = write_selected_frames(
        vpath,
        odir / "frames",
        kept_idx,
        probe=probe,
        cadence=cadence,
        bit_depth=bit_depth,
        start_s=start_s,
        duration_s=duration_s,
    )

    frame_records: list[dict[str, Any]] = []
    report_frames: list[dict[str, Any]] = []
    catalog_rows: list[dict[str, Any]] = []
    inserted = 0

    for meta in decoded:
        idx = meta.index
        qa = per_frame_qa[idx]
        dd = per_frame_dedup[idx]
        assert qa is not None and dd is not None
        flags = list(qa.flags)
        png_path = png_paths.get(idx)  # None for dropped frames: nothing written

        frame_records.append(
            {
                "index": idx,
                "parent_video_id": pvid,
                "t_ms": round(meta.t_start * 1000, 3),
                "t_start": meta.t_start,
                "t_end": meta.t_end,
                "shot_id": per_frame_shot[idx],
                "label": dd.label,
                "hold_id": dd.hold_id,
                "keep": dd.keep,
                "flags": flags,
                "aux_flags": list(qa.aux_flags),
                "sharpness": round(qa.sharpness, 3),
                "camera": {
                    "tx": round(dd.camera_tx, 4),
                    "ty": round(dd.camera_ty, 4),
                    "scale": round(dd.camera_scale, 4),
                },
                "reason": dd.reason,
                "cadence_mode": cadence.mode,
                "blob_path": str(png_path.resolve()) if png_path is not None else None,
            }
        )
        report_frames.append(
            {
                "index": idx,
                "t_start": meta.t_start,
                "t_end": meta.t_end,
                "label": dd.label,
                "hold_id": dd.hold_id,
                "flags": flags,
            }
        )

        if png_path is not None:
            row = _build_catalog_row(
                png_path=png_path,
                analysis_frame=meta.analysis_frame,
                parent_video_id=pvid,
                t_start=meta.t_start,
                t_end=meta.t_end,
                content_tier=content_tier,
                source_site=source_site,
                licence=licence,
                job_id=job_id,
            )
            catalog_rows.append(row)
            if catalog is not None:
                catalog.insert_image(row)
                inserted += 1

    frames_jsonl = odir / "frames.jsonl"
    frames_jsonl.write_text(
        "\n".join(json.dumps(rec, separators=(",", ":")) for rec in frame_records) + "\n",
        encoding="utf-8",
    )

    report_payload = {
        "schema": SCHEMA_EXTRACTOR,
        "case_id": vpath.stem,
        "method": EXTRACTOR_METHOD,
        "parent_video_id": pvid,
        "frames": report_frames,
    }
    report_json = odir / "extractor_report.json"
    report_json.write_text(json.dumps(report_payload, indent=2) + "\n", encoding="utf-8")

    catalog_rows_jsonl = odir / "catalog_rows.jsonl"
    catalog_rows_jsonl.write_text(
        "\n".join(json.dumps(row, separators=(",", ":")) for row in catalog_rows) + "\n",
        encoding="utf-8",
    )

    kept_count = sum(1 for rec in frame_records if rec["keep"])
    return ExtractResult(
        video_path=vpath,
        out_dir=odir,
        parent_video_id=pvid,
        probe=probe,
        cadence=cadence,
        shots=tuple(shots),
        total_frames=len(decoded),
        kept_frames=kept_count,
        frames_jsonl=frames_jsonl,
        report_json=report_json,
        catalog_rows_jsonl=catalog_rows_jsonl,
        catalog_rows=tuple(catalog_rows),
        catalog_inserted=inserted,
    )


def extract_folder(
    folder_path: Path | str,
    out_dir: Path | str,
    *,
    bit_depth: int = 8,
    max_frames_per_video: int | None = None,
    prefer_scenedetect: bool = True,
    content_tier: str = "T1",
    source_site: str = "owner",
    licence: str = "owner",
    job_id: str | None = None,
    catalog: catalog_db.Catalog | None = None,
    keep_only_in_catalog: bool = False,
) -> FolderExtractResult:
    """Run :func:`extract_video` over every video file in ``folder_path`` (sorted)."""
    folder = Path(folder_path)
    if not folder.is_dir():
        raise FileNotFoundError(f"episode folder not found: {folder}")
    odir = Path(out_dir)
    odir.mkdir(parents=True, exist_ok=True)

    video_files = sorted(
        p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_SUFFIXES
    )
    if not video_files:
        raise ValueError(f"no video files found in {folder}")

    results: list[ExtractResult] = []
    all_rows: list[dict[str, Any]] = []
    for vpath in video_files:
        rel_stem = vpath.relative_to(folder).with_suffix("")
        sub_out = odir / str(rel_stem).replace("/", "__")
        res = extract_video(
            vpath,
            sub_out,
            bit_depth=bit_depth,
            max_frames=max_frames_per_video,
            prefer_scenedetect=prefer_scenedetect,
            content_tier=content_tier,
            source_site=source_site,
            licence=licence,
            job_id=job_id,
            catalog=catalog,
            keep_only_in_catalog=keep_only_in_catalog,
        )
        results.append(res)
        all_rows.extend(res.catalog_rows)

    combined_catalog_jsonl = odir / "catalog_rows.jsonl"
    combined_catalog_jsonl.write_text(
        "\n".join(json.dumps(r, separators=(",", ":")) for r in all_rows) + "\n",
        encoding="utf-8",
    )

    summary = {
        "schema": "rp-extractor-folder-summary@1",
        "folder": str(folder.resolve()),
        "videos": [
            {
                "video": str(r.video_path),
                "parent_video_id": r.parent_video_id,
                "cadence_mode": r.cadence.mode,
                "shots": len(r.shots),
                "total_frames": r.total_frames,
                "kept_frames": r.kept_frames,
                "report_json": str(r.report_json),
                "frames_jsonl": str(r.frames_jsonl),
            }
            for r in results
        ],
    }
    summary_json = odir / "folder_summary.json"
    summary_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    return FolderExtractResult(
        folder=folder,
        out_dir=odir,
        videos=tuple(results),
        summary_json=summary_json,
        catalog_rows_jsonl=combined_catalog_jsonl,
    )


def _import_stitch_harness() -> tuple[Any, Any, Any]:
    """Import ``stitch_harness`` (adding repo ``harness/src`` if needed)."""
    try:
        from stitch_harness import cases, gates, generator

        return cases, gates, generator
    except ImportError:
        repo_root = Path(__file__).resolve().parents[3]
        harness_src = repo_root / "harness" / "src"
        if harness_src.is_dir() and str(harness_src) not in sys.path:
            sys.path.insert(0, str(harness_src))
        from stitch_harness import cases, gates, generator

        return cases, gates, generator


def extract_synthetic_case(case: Any) -> Any:
    """Run the extractor's real quality + MC hold dedup pipeline on a ``SyntheticCase``.

    Does NOT read ground-truth labels, poses, or flags — only the rendered pixels
    and frame timing (``index``, ``t_start``, ``t_end``, ``parent_video_id``).
    Returns a ``stitch_harness.cases.ExtractorReport`` (``rp-extractor-report@1``).
    """
    cases_mod, _gates_mod, _gen_mod = _import_stitch_harness()
    rgb_frames = [from_stitch_image(sf.image) for sf in case.frames]
    qa = assess_shot_quality(rgb_frames)
    decisions = classify_shot_frames(rgb_frames, qa)

    frame_reports = []
    for sf, q_item, d_item in zip(case.frames, qa, decisions, strict=True):
        frame_reports.append(
            cases_mod.ExtractorFrameReport(
                index=sf.truth.index,
                t_start=sf.truth.t_start,
                t_end=sf.truth.t_end,
                label=d_item.label,
                hold_id=d_item.hold_id,
                flags=q_item.flags,
            )
        )
    return cases_mod.ExtractorReport(
        case_id=case.case_id,
        method=EXTRACTOR_METHOD,
        parent_video_id=case.parent_video_id,
        frames=tuple(frame_reports),
    )


def benchmark_synthetic(
    *, case_ids: Sequence[str] | None = None, seed: int = 137
) -> list[tuple[Any, Any]]:
    """Run ``extract_synthetic_case`` and score via ``stitch_harness.gates.score_extractor``."""
    _cases_mod, gates_mod, gen_mod = _import_stitch_harness()
    ids = tuple(case_ids) if case_ids is not None else gen_mod.CASE_IDS
    scored: list[tuple[Any, Any]] = []
    for cid in ids:
        case = gen_mod.generate(cid, seed=seed)
        report = extract_synthetic_case(case)
        score = gates_mod.score_extractor(case, report)
        scored.append((report, score))
    return scored
