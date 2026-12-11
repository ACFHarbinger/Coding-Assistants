"""Rust ``std::fs`` / ``Path`` behaviour the capture adapters depend on.

Workspaces stay plain ``str`` (``Path::to_string_lossy`` of the caller's string): ``pathlib``
drops a trailing or doubled slash and Rust does not, and the workspace is a store key and part
of every transcript directory name.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.spend.turns import read_text
from src.agents.store.text import rust_lines, trim

__all__ = ["canonicalize", "lossy", "join", "is_file", "is_dir", "mtime", "entries", "newest",
           "tail_values", "read_text", "file_name", "parent"]


def lossy(text: str) -> str:
    """``to_string_lossy``: bytes that are not UTF-8 (surrogate escapes here) become U+FFFD."""
    if not v.has_surrogate(text):
        return text
    return text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def canonicalize(path: str) -> str:
    """``path.canonicalize().unwrap_or_else(|_| path)``, as a string."""
    if not path:
        return path
    try:
        return lossy(os.path.realpath(path, strict=True))
    except (OSError, ValueError):
        return path


def join(base: str, *parts: str) -> str:
    """``Path::join``: an absolute part replaces what came before (``os.path.join`` agrees)."""
    return os.path.join(base, *parts)


def is_file(path: str) -> bool:
    try:
        return os.path.isfile(path)
    except ValueError:  # an embedded NUL
        return False


def is_dir(path: str) -> bool:
    try:
        return os.path.isdir(path)
    except ValueError:
        return False


def mtime(path: str) -> int | None:
    """``fs::metadata(path)?.modified()`` in nanoseconds (follows symlinks)."""
    try:
        return os.stat(path).st_mtime_ns
    except (OSError, ValueError):
        return None


def entries(directory: str) -> Iterator[str]:
    """``fs::read_dir(dir)``'s paths in the order the OS gives them (nothing when unreadable)."""
    try:
        with os.scandir(directory) as it:
            names = [entry.name for entry in it]
    except (OSError, ValueError):
        return iter(())
    return (os.path.join(directory, name) for name in names)


def newest(candidates: Iterator[tuple[int, str]]) -> str | None:
    """``max_by_key(modified)``: on a tie the later candidate wins, as in Rust."""
    best: tuple[int, str] | None = None
    for stamp, path in candidates:
        if best is None or stamp >= best[0]:
            best = (stamp, path)
    return None if best is None else best[1]


def file_name(path: str) -> str | None:
    """``Path::file_name`` (``None`` for ``..``, ``/`` or empty)."""
    stripped = path.rstrip("/")
    if not stripped:
        return None
    name = stripped.rsplit("/", 1)[-1]
    if name in ("", "."):
        # "a/." has file_name "a"; Rust normalises the trailing "." away.
        return file_name(stripped[:-1]) if name == "." else None
    return None if name == ".." else name


def parent(path: str) -> str | None:
    """``Path::parent`` for the joined paths the adapters build (always ``<dir>/<name>``)."""
    stripped = path.rstrip("/")
    if "/" not in stripped:
        return "" if stripped else None
    head = stripped.rsplit("/", 1)[0]
    return head or "/"


def tail_values(path: str, tail_lines: int, *, trimmed: bool = True,
                keep: Callable[[str], bool] | None = None) -> Iterator[object]:
    """Each JSON value in the last ``tail_lines`` lines of a UTF-8 file.

    ``fs::read_to_string`` then ``str::lines``; a blank line (after ``trim`` when ``trimmed``)
    or one ``serde_json`` refuses is skipped. Nothing when the file is unreadable.
    """
    raw = read_text(Path(path))
    if raw is None:
        return
    lines = rust_lines(raw)
    for line in lines[max(len(lines) - tail_lines, 0):]:
        if trimmed:
            line = trim(line)
            if not line:
                continue
        try:
            yield v.loads(line)
        except ValueError:
            continue
