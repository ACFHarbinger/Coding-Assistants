"""GitHub Project #34 task board CLI and one-way desk-task mirror (#139)."""

from __future__ import annotations

from .client import BoardClient, BoardConfig, BoardError, GhResult, normalize_agent
from .mirror import MirrorSummary, mirror_desk_tasks

__all__ = [
    "BoardClient",
    "BoardConfig",
    "BoardError",
    "GhResult",
    "MirrorSummary",
    "mirror_desk_tasks",
    "normalize_agent",
]
