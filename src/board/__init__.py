"""GitHub Project #34 task board CLI and one-way dashboard-task mirror (#139)."""

from __future__ import annotations

from .client import BoardClient, BoardConfig, BoardError, GhResult, normalize_agent
from .mirror import MirrorSummary, mirror_dashboard_tasks

__all__ = [
    "BoardClient",
    "BoardConfig",
    "BoardError",
    "GhResult",
    "MirrorSummary",
    "mirror_dashboard_tasks",
    "normalize_agent",
]
