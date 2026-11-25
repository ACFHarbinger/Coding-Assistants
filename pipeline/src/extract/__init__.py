"""Frame extractor v0 for anime episode / clip ingestion (Issue #142).

Clean-room stdlib + system ``ffmpeg``/``ffprobe`` pipeline:

- ``ffmpeg_decode``: ``ffprobe`` stream inspection, 4-signal LGPL IVTC cadence
  pre-gate (bypass clean 23.976p, ``fieldmatch+bwdif+decimate`` on hard 3:2
  CFR telecine, VFR passthrough on hybrid/VFR), and planar-RGB ``zscale``
  8-bit dithered PNG decode compatible with ``import_folder.probe_image``.
- ``sbd``: Shot boundary detection with an optional PySceneDetect 0.7 hook
  and a zero-dependency rolling-baseline fallback with 1-3 frame impact-flash
  bridge rejection.
- ``quality``: Cheap pre-filters emitting the harness ``QUALITY_FLAGS``
  (``blur``, ``border``, ``subtitle``) plus auxiliary fade diagnostics.
- ``dedup``: Motion-compensated 3-regime hold deduplication (``hold``,
  ``pan_static``, ``pose_change``, ``ambiguous``) using a static-cel vs
  background-camera dual-model residual.
- ``runner``: Non-destructive episode/folder extraction writing
  ``frames.jsonl``, ``extractor_report.json`` (``rp-extractor-report@1``),
  and §7.1 catalog rows (``media_type="frame"``, ``parent_video_id``,
  ``t_start``, ``t_end``), plus ``harness/`` benchmark runner.
"""

from __future__ import annotations

from .dedup import DedupDecision, classify_shot_frames, estimate_camera_motion
from .desk import (
    DeskExtractError,
    SIZE_PRESETS,
    data_root,
    export_range,
    extract_frames_smart,
    probe_source,
    scale_filter_for,
    snapshot_frame,
)
from .ffmpeg_decode import (
    CadenceDecision,
    DecodedFrameMeta,
    VideoProbe,
    build_color_filter,
    decode_video_frames,
    detect_cadence,
    probe_video,
)
from .image_ops import RgbFrame, decode_png_rgb, from_stitch_image
from .quality import QualityAssessment, assess_shot_quality
from .runner import (
    ExtractResult,
    FolderExtractResult,
    benchmark_synthetic,
    extract_folder,
    extract_synthetic_case,
    extract_video,
)
from .sbd import ShotSegment, detect_shots

__all__ = [
    "CadenceDecision",
    "DecodedFrameMeta",
    "DedupDecision",
    "DeskExtractError",
    "ExtractResult",
    "FolderExtractResult",
    "QualityAssessment",
    "RgbFrame",
    "SIZE_PRESETS",
    "ShotSegment",
    "VideoProbe",
    "assess_shot_quality",
    "benchmark_synthetic",
    "build_color_filter",
    "classify_shot_frames",
    "data_root",
    "decode_png_rgb",
    "decode_video_frames",
    "detect_cadence",
    "detect_shots",
    "estimate_camera_motion",
    "export_range",
    "extract_folder",
    "extract_frames_smart",
    "extract_synthetic_case",
    "extract_video",
    "from_stitch_image",
    "probe_source",
    "probe_video",
    "scale_filter_for",
    "snapshot_frame",
]
