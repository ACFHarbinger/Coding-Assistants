"""Control's data root: ``common.paths.data_root`` plus the one-time folder rename."""

from __future__ import annotations

from pathlib import Path

from common import paths as common_paths


def data_root() -> Path:
    root = common_paths.data_root()
    _migrate_legacy_desk_dir(root)
    return root


def _migrate_legacy_desk_dir(root: Path) -> None:
    """One-time move of ``<data>/desk/`` (pre-rename) to ``<data>/dashboard/``."""
    legacy, current = root / "desk", root / "dashboard"
    if legacy.is_dir() and not current.exists():
        try:
            legacy.rename(current)
        except OSError:
            pass
