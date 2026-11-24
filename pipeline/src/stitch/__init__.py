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
from .pose_graph import PoseGraphResult, solve_pose_graph
from .runner import StitchOutput, run_benchmark, stitch_case, stitch_frames

__all__ = [
    "ABComparisonSession",
    "PairAlignment",
    "PoseGraphResult",
    "StitchOutput",
    "align_pair",
    "build_auto_masks",
    "composite_anchor_view",
    "composite_full_panorama",
    "create_blind_ab_session",
    "record_blind_rating",
    "reveal_blind_ab_session",
    "run_benchmark",
    "solve_pose_graph",
    "stitch_case",
    "stitch_frames",
]
