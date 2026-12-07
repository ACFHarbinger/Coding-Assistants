# Ported from Project-Dark-Star control/src/controllers/paths.py at 7d720ab; adapted for Rogue Play.
"""Locate the Rogue Play data root and warn if it resolves inside a git repository."""

from __future__ import annotations

import os
import warnings
from collections.abc import Iterable
from pathlib import Path


class DataRootInsideRepoWarning(UserWarning):
    """Warning emitted when ``ROGUE_PLAY_DATA`` resolves inside a git repository."""


def git_roots(extra_starts: Iterable[Path] = ()) -> list[Path]:
    """Return unique enclosing git repository roots (handles both ``.git`` dirs and worktree files)."""
    roots: list[Path] = []
    starts = [Path.cwd().resolve(), Path(__file__).resolve(), *(Path(p).resolve() for p in extra_starts)]
    for start in starts:
        for parent in (start, *start.parents):
            if (parent / ".git").exists():
                resolved = parent.resolve()
                if resolved not in roots:
                    roots.append(resolved)
                break
    return roots


def is_inside_repo(root: Path, roots: Iterable[Path] | None = None) -> Path | None:
    """Return the enclosing git repo root if ``root`` resolves inside one, else ``None``."""
    resolved = Path(root).expanduser().resolve()
    repo_list = list(roots) if roots is not None else git_roots()
    for repo in repo_list:
        repo_res = Path(repo).resolve()
        if resolved == repo_res or repo_res in resolved.parents:
            return repo_res
    return None


def warn_if_inside_repo(root: Path, roots: Iterable[Path] | None = None, *, stacklevel: int = 2) -> Path | None:
    """Emit :class:`DataRootInsideRepoWarning` if ``root`` resolves inside a git repo.

    Warning-only (never raises) so existing callers and test fixtures keep working.
    """
    repo = is_inside_repo(root, roots=roots)
    if repo is not None:
        resolved = Path(root).expanduser().resolve()
        warnings.warn(
            f"ROGUE_PLAY_DATA resolves inside the git repository ({repo}): {resolved}; "
            "keep the data root outside the repository.",
            DataRootInsideRepoWarning,
            stacklevel=stacklevel,
        )
    return repo


def resolve_data_root(explicit: Path | str | None = None) -> Path:
    """Return the resolved data root (``explicit`` or ``$ROGUE_PLAY_DATA``, default ``~/RoguePlay-Data``)."""
    if explicit is not None:
        raw = str(explicit).strip()
    else:
        raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    root = (Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data").resolve()
    warn_if_inside_repo(root, stacklevel=3)
    return root
