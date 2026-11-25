"""Clean-room Stitcher v0 for Project Rogue Play (#143).

Pure Python stdlib + NumPy + Pillow. Zero GPL/AGPL code and zero extra installs.
"""

from __future__ import annotations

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
    next_stitch_path,
    poses_sidecar_path,
    resolve_output_dir,
    validate_output_dir,
)
from .pose_graph import PoseGraphResult, solve_pose_graph
from .runner import StitchOutput, run_benchmark, stitch_case, stitch_frames

__all__ = [
    "ALIGNMENT_MODES",
    "PAN_ENGINES",
    "PAN_MODES",
    "STITCH_MODES",
    "ABComparisonSession",
    "LayoutRenderResult",
    "PairAlignment",
    "PoseGraphResult",
    "StitchOutput",
    "align_pair",
    "build_auto_masks",
    "composite_anchor_view",
    "composite_full_panorama",
    "create_blind_ab_session",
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
    "resolve_output_dir",
    "reveal_blind_ab_session",
    "run_benchmark",
    "run_stitch_job",
    "solve_pose_graph",
    "stitch_case",
    "stitch_frames",
    "validate_output_dir",
]
