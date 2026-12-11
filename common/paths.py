"""Where things are: this checkout, the main checkout, the data root, the hot folder, the bus.

- ``ROGUE_PLAY_DATA``: data root, default ``~/RoguePlay-Data``.
- ``ROGUE_PLAY_HOT``: hot folder, default ``<data root>/hot``.
- ``ROGUE_PLAY_AGENT_BUS``: agent bus file, default the main checkout's
  ``.agent/cache/AGENT_BUS.md``.

An empty or blank variable means the default.
"""

from __future__ import annotations

import os
import subprocess
import warnings
from collections.abc import Iterable
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
# Git reads these before ``-C``; a hook sets them, and they would point at another repository.
_GIT_LOCATION_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE")


class DataRootInsideRepoWarning(UserWarning):
    """Warning emitted when the data root resolves inside a git repository."""


def repo_root() -> Path:
    """The checkout this code runs from (a worktree is its own checkout)."""
    return _REPO_ROOT


def main_checkout(start: Path | str | None = None) -> Path:
    """The main checkout of ``start`` (default: this checkout), also from a linked worktree.

    Returns ``start`` itself when git cannot say."""
    root = Path(start).resolve() if start is not None else _REPO_ROOT
    env = {k: v for k, v in os.environ.items() if k not in _GIT_LOCATION_ENV}
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, timeout=10, check=True, env=env).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return root
    return Path(out).parent if out and Path(out).name == ".git" else root


def git_roots(extra_starts: Iterable[Path] = ()) -> list[Path]:
    """Enclosing git repository roots of the working folder, this code and ``extra_starts``."""
    roots: list[Path] = []
    starts = [Path.cwd().resolve(), Path(__file__).resolve(),
              *(Path(p).resolve() for p in extra_starts)]
    for start in starts:
        for parent in (start, *start.parents):
            if (parent / ".git").exists():  # a folder, or a file in a linked worktree
                if parent not in roots:
                    roots.append(parent)
                break
    return roots


def is_inside_repo(root: Path, roots: Iterable[Path] | None = None) -> Path | None:
    """The git repository root that holds ``root``, else ``None``."""
    resolved = Path(root).expanduser().resolve()
    for repo in list(roots) if roots is not None else git_roots():
        repo_resolved = Path(repo).resolve()
        if resolved == repo_resolved or repo_resolved in resolved.parents:
            return repo_resolved
    return None


def warn_if_inside_repo(root: Path, roots: Iterable[Path] | None = None, *,
                        stacklevel: int = 2) -> Path | None:
    """Emit :class:`DataRootInsideRepoWarning` if ``root`` is inside a git repository.

    A warning only, never an error."""
    repo = is_inside_repo(root, roots=roots)
    if repo is not None:
        warnings.warn(
            f"ROGUE_PLAY_DATA resolves inside the git repository ({repo}): "
            f"{Path(root).expanduser().resolve()}; keep the data root outside the repository.",
            DataRootInsideRepoWarning,
            stacklevel=stacklevel,
        )
    return repo


def data_root(explicit: Path | str | None = None) -> Path:
    """The resolved data root: ``explicit``, else ``ROGUE_PLAY_DATA``, else the default."""
    raw = str(explicit if explicit is not None else os.environ.get("ROGUE_PLAY_DATA", "")).strip()
    root = (Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data").resolve()
    warn_if_inside_repo(root, stacklevel=3)
    return root


def hot_root() -> Path:
    """The resolved hot folder: ``ROGUE_PLAY_HOT``, else ``<data root>/hot``."""
    raw = os.environ.get("ROGUE_PLAY_HOT", "").strip()
    return Path(raw).expanduser().resolve() if raw else data_root() / "hot"


def bus_file() -> Path:
    """The agent bus: ``ROGUE_PLAY_AGENT_BUS``, else the main checkout's."""
    raw = os.environ.get("ROGUE_PLAY_AGENT_BUS", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return main_checkout() / ".agent" / "cache" / "AGENT_BUS.md"
