"""Clean-room Stitcher v0 for Project Rogue Play (#143).

Pure Python stdlib + NumPy + Pillow. Zero GPL/AGPL code and zero extra installs.
"""

from __future__ import annotations

from .asp_sidecars import (
    SCHEMA_ADJUSTMENTS,
    SCHEMA_MATCH_GRAPH,
    SCHEMA_POSES,
    build_adjustments_payload,
    build_match_graph_payload,
    load_adjustments,
    rerun_from_adjustments,
)
from .blind_ab import (
    ABComparisonSession,
    create_blind_ab_session,
    record_blind_rating,
    reveal_blind_ab_session,
)
from .composite import composite_anchor_view, composite_full_panorama
from .fft_align import PairAlignment, align_pair, build_auto_masks
from .job import run as run_stitch_job
from .layouts import (
    ALIGNMENT_MODES,
    PAN_ENGINES,
    PAN_MODES,
    STITCH_MODES,
    LayoutRenderResult,
    render_canvas,
    render_gif,
    render_grid,
    render_horizontal,
    render_panorama,
    render_sequential,
    render_stitch,
    render_vertical,
)
from .naming import (
    adjustments_sidecar_path,
    match_graph_sidecar_path,
    next_stitch_path,
    poses_sidecar_path,
    resolve_output_dir,
    validate_output_dir,
)
from .pose_graph import EdgeDiagnostic, PoseGraphResult, solve_pose_graph
from .runner import StitchOutput, run_benchmark, stitch_case, stitch_frames

__all__ = [
    "ALIGNMENT_MODES",
    "PAN_ENGINES",
    "PAN_MODES",
    "SCHEMA_ADJUSTMENTS",
    "SCHEMA_MATCH_GRAPH",
    "SCHEMA_POSES",
    "STITCH_MODES",
    "ABComparisonSession",
    "EdgeDiagnostic",
    "LayoutRenderResult",
    "PairAlignment",
    "PoseGraphResult",
    "StitchOutput",
    "adjustments_sidecar_path",
    "align_pair",
    "build_adjustments_payload",
    "build_auto_masks",
    "build_match_graph_payload",
    "composite_anchor_view",
    "composite_full_panorama",
    "create_blind_ab_session",
    "load_adjustments",
    "match_graph_sidecar_path",
    "next_stitch_path",
    "poses_sidecar_path",
    "record_blind_rating",
    "render_canvas",
    "render_gif",
    "render_grid",
    "render_horizontal",
    "render_panorama",
    "render_sequential",
    "render_stitch",
    "render_vertical",
    "rerun_from_adjustments",
    "resolve_output_dir",
    "reveal_blind_ab_session",
    "run_benchmark",
    "run_stitch_job",
    "solve_pose_graph",
    "stitch_case",
    "stitch_frames",
    "validate_output_dir",
]
