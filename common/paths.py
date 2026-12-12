"""Where things are: this checkout, the main checkout, the data root, the hot folder, the bus.

- ``ROGUE_PLAY_DATA``: data root, default ``~/RoguePlay-Data``.
- ``ROGUE_PLAY_HOT``: hot folder, default ``<data root>/hot``.
- ``ROGUE_PLAY_AGENT_BUS``: agent bus file, default the main checkout's
  ``.agent/cache/AGENT_BUS.md``.
- ``ROGUE_PLAY_HOST_ROOT``: the host repository, default the superproject when this code is a
  git submodule, else the checkout this code lives in.

An empty or blank variable means the default.

Two roots exist once this code is a submodule of another repository: :func:`app_root` is where
the code lives, :func:`repo_root` is the host repository whose game, pipeline and ``.agent``
folders the code reads. Standalone, they are the same folder.
"""

from __future__ import annotations

import os
import subprocess
import warnings
from collections.abc import Iterable
from pathlib import Path

HOST_ROOT_ENV = "ROGUE_PLAY_HOST_ROOT"
_APP_ROOT = Path(__file__).resolve().parents[1]
# Git reads these before ``-C``; a hook sets them, and they would point at another repository.
_GIT_LOCATION_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE")


class DataRootInsideRepoWarning(UserWarning):
    """Warning emitted when the data root resolves inside a git repository."""


def app_root() -> Path:
    """The checkout this code lives in (a worktree is its own checkout)."""
    return _APP_ROOT


def _superproject(root: Path) -> Path | None:
    """The working tree of the repository that holds ``root`` as a submodule, else ``None``.

    Reads the ``.git`` file only and starts no process: a submodule's ``.git`` names
    ``<super>/.git/modules/<name>``, and a linked worktree's names ``<main>/.git/worktrees/<name>``.
    """
    marker = root / ".git"
    try:
        line = marker.read_text(encoding="utf-8").strip() if marker.is_file() else ""
        if not line.startswith("gitdir:"):
            return None
        gitdir = (root / line.removeprefix("gitdir:").strip()).resolve()
        for parent in gitdir.parents:
            if parent.name == ".git":
                return None
            if parent.name != "modules":
                continue
            git = parent.parent
            if git.name == ".git":
                return git.parent
            if git.parent.name == "worktrees":  # the superproject is itself a linked worktree
                return Path((git / "gitdir").read_text(encoding="utf-8").strip()).parent
            return None
    except (OSError, ValueError):
        return None
    return None


def repo_root() -> Path:
    """The host repository: ``ROGUE_PLAY_HOST_ROOT``, else the superproject, else :func:`app_root`."""
    raw = os.environ.get(HOST_ROOT_ENV, "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return _superproject(_APP_ROOT) or _APP_ROOT


def main_checkout(start: Path | str | None = None) -> Path:
    """The main checkout of ``start`` (default: the host repository), also from a linked worktree.

    Returns ``start`` itself when git cannot say."""
    root = Path(start).resolve() if start is not None else repo_root()
    if root.is_file():
        root = root.parent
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
    starts = [Path.cwd().resolve(), Path(__file__).resolve(), repo_root(),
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
