"""``std::fs::create_dir_all`` as Rust runs it on the ``--home`` text, before ``HubStore::open``.

``Path::parent`` drops trailing ``.`` components, so ``h/.`` (and ``./h/.``, ``h//x/.``) never
creates its last directory: the final ``mkdir("h/.")`` fails with ``ENOENT`` when ``h`` is new.
``pathlib``'s ``mkdir(parents=True)`` normalises the text first and succeeds; this keeps Rust's
result. Works on the raw bytes, so a non-UTF-8 home is fine.
"""

from __future__ import annotations

import os


def _before_body(raw: bytes) -> int:
    """``Components::len_before_body``: the root ``/`` or a leading ``.`` component."""
    if raw.startswith(b"/"):
        return 1
    return 1 if raw == b"." or raw.startswith(b"./") else 0


def _next_back(path: bytes, before: int) -> tuple[int, bytes | None]:
    """``parse_next_component_back``: its byte size and the component, None for ``""`` / ``.``."""
    body = path[before:]
    cut = body.rfind(b"/")
    comp = body if cut < 0 else body[cut + 1:]
    size = len(comp) if cut < 0 else len(comp) + 1
    return size, None if comp in (b"", b".") else comp


def _trim_right(path: bytes, before: int) -> bytes:
    while len(path) > before:
        size, comp = _next_back(path, before)
        if comp is not None:
            break
        path = path[:len(path) - size]
    return path


def parent(raw: bytes) -> bytes | None:
    """``Path::parent`` on Unix: None for the root and for an empty path."""
    before = _before_body(raw)
    path = _trim_right(raw, before)
    if len(path) <= before:
        if raw.startswith(b"/") or not path:
            return None
        return b""  # Path::new(".").parent() is Some("")
    size, _ = _next_back(path, before)
    return _trim_right(path[:len(path) - size], before)


def create_dir_all(path: bytes) -> None:
    """``DirBuilder::create_dir_all``; raises the ``OSError`` Rust's ``io::Error`` carries."""
    if path == b"":
        return
    try:
        os.mkdir(path)
        return
    except FileNotFoundError:
        pass
    except OSError:
        if os.path.isdir(path):
            return
        raise
    up = parent(path)
    if up is None:
        raise OSError("failed to create whole tree")
    create_dir_all(up)
    try:
        os.mkdir(path)
    except OSError:
        if not os.path.isdir(path):
            raise
