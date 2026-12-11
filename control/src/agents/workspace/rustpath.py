"""Rust ``std::path`` rules on Unix, for ports that compare or split paths as Rust does.

Rust's ``Path::components`` drops repeated ``/`` and every ``.`` except a leading one, and
keeps ``..``. ``starts_with``, ``==``, ``file_name``, ``parent`` and ``extension`` all work on
those components, not on the text, so ``/etc//x`` starts with ``/etc`` and ``/etcetera`` does
not. ``parent`` and ``with_extension`` answer a slice of the original text, as Rust's do, so
messages that print them keep the caller's spelling. Python's ``os.path`` and ``PurePosixPath`` differ in corners (``//etc`` keeps its double
root, ``basename("/a/b/")`` is empty), hence this module.
"""

from __future__ import annotations

from typing import NamedTuple


class Parts(NamedTuple):
    root: bool  # starts with "/"
    names: tuple[str, ...]  # "." only as the first name of a relative path; ".." kept


def components(path: str) -> Parts:
    """``Path::components`` on Unix."""
    root = path.startswith("/")
    raw = path.split("/")
    names: list[str] = []
    for index, name in enumerate(raw):
        if name == "":
            continue
        if name == "." and not (index == 0 and not root):
            continue
        names.append(name)
    return Parts(root, tuple(names))


def text(parts: Parts) -> str:
    """The path a list of components spells (``/`` for a bare root, ``""`` for nothing)."""
    body = "/".join(parts.names)
    return "/" + body if parts.root else body


def same(a: str, b: str) -> bool:
    """``Path == Path``: equal components."""
    return components(a) == components(b)


def starts_with(path: str, base: str) -> bool:
    """``Path::starts_with``: ``base``'s components are a prefix of ``path``'s."""
    p, b = components(path), components(base)
    return p.root == b.root and p.names[: len(b.names)] == b.names


def file_name(path: str) -> str | None:
    """``Path::file_name``: the last component when it is a normal name."""
    parts = components(path)
    if not parts.names:
        return None
    last = parts.names[-1]
    return None if last in (".", "..") else last


def _floor(path: str) -> int:
    """``len_before_body``: the root ``/`` or a leading ``.`` that the body never trims."""
    return 1 if path.startswith("/") or path == "." or path.startswith("./") else 0


def _back(path: str, floor: int) -> tuple[int, str | None]:
    """``parse_next_component_back``: (bytes taken, name), name None for ``""`` and ``.``."""
    body = path[floor:]
    cut = body.rfind("/")
    name = body[cut + 1:]
    return len(name) + (1 if cut >= 0 else 0), (None if name in ("", ".") else name)


def _last(path: str) -> tuple[str, str | None, int]:
    """``Components::next_back`` over the body: (text left before it, last name, where it ends)."""
    floor = _floor(path)
    rest = path
    while len(rest) > floor:
        end = len(rest)
        size, name = _back(rest, floor)
        rest = rest[: end - size]
        if name is not None:
            return rest, name, end
    return rest, None, len(rest)


def parent(path: str) -> str | None:
    """``Path::parent``: None for a bare root or an empty path.

    Like Rust, the answer is a slice of the original text (``/tmp//a/b`` gives ``/tmp//a``);
    only trailing ``/`` and ``.`` are trimmed from it.
    """
    floor = _floor(path)
    rest, name, _end = _last(path)
    if name is None:
        # The body is empty: a root has no parent, a leading "." (CurDir) has "".
        return "" if floor and not path.startswith("/") else None
    while len(rest) > floor:  # Components::as_path trims the back
        size, trailing = _back(rest, floor)
        if trailing is not None:
            break
        rest = rest[: len(rest) - size]
    return rest


def ancestors(path: str) -> list[str]:
    """``Path::ancestors``: the path, then each parent in turn."""
    out = [path]
    current: str | None = path
    while (current := parent(current)) is not None:
        out.append(current)
    return out


def _split_dot(name: str) -> tuple[str, str | None]:
    """``rsplit_file_at_dot``: (stem, extension); a leading dot alone is not an extension."""
    if name == "..":
        return name, None
    before, dot, after = name.rpartition(".")
    if not dot or before == "":
        return name, None
    return before, after


def file_stem(path: str) -> str | None:
    name = file_name(path)
    return None if name is None else _split_dot(name)[0]


def extension(path: str) -> str | None:
    name = file_name(path)
    return None if name is None else _split_dot(name)[1]


def with_extension(path: str, ext: str) -> str:
    """``PathBuf::set_extension``: replace (or add) the extension; no file name, no change.

    As in Rust, the text is cut after the file stem, so anything after the name (a trailing
    ``/``) goes and anything before it (repeated ``/``) stays.
    """
    _rest, name, end = _last(path)
    if name is None or name == "..":
        return path
    stem = _split_dot(name)[0]
    head = path[: end - len(name) + len(stem)]
    return f"{head}.{ext}" if ext else head
