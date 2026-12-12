"""Workspace-relative file IO for in-process agents (``src-tauri/src/core/file_tools.rs``).

Every path is resolved against ``work_dir``. Absolute paths, ``..`` and symlinks are refused,
so a model marker cannot leave the workspace. Errors are ``FileToolError`` with Rust's text.
Files are read and written as bytes (UTF-8), with no newline translation.
"""

from __future__ import annotations

import errno
import itertools
import os
import stat
from pathlib import Path

from src.agents.providers.values import io_error_text
from src.agents.store.text import trim

# Largest file a model-directed append or line edit may produce.
MAX_WRITE_BYTES = 1024 * 1024

_CUR, _PARENT = ".", ".."
_COUNTER = itertools.count()


class FileToolError(Exception):
    """A refused or failed file operation; ``str()`` is Rust's error string."""


def utf8_len(text: str) -> int:
    return len(text.encode("utf-8", "surrogatepass"))


def _encode(text: str) -> bytes:
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError as err:
        raise FileToolError("content is not valid UTF-8") from err


def split_lines(content: str) -> list[str]:
    """Lines of ``content``; a final ``\\n`` does not start another line."""
    if not content:
        return []
    lines = content.split("\n")
    if content.endswith("\n"):
        lines.pop()
    return lines


def bounded(content: str) -> None:
    size = utf8_len(content)
    if size > MAX_WRITE_BYTES:
        raise FileToolError(f"content is {size} bytes; the limit is {MAX_WRITE_BYTES}")


def _components(relative: str) -> list[str]:
    """``Path::components`` of a relative Unix path: empty parts dropped, ``.`` kept only first."""
    out: list[str] = []
    for index, part in enumerate(relative.split("/")):
        if part == "" or (part == _CUR and index > 0):
            continue
        out.append(part)
    return out


def resolve_workspace_path(work_dir: Path | str, relative: str) -> Path:
    """Resolve ``relative`` inside ``work_dir``. An empty ``work_dir`` is not accessible (it is
    never the process's working directory).

    The returned path is lexical for components that do not exist yet; every existing
    component must be a real directory (or a regular file at the end). Symlinks are refused.
    """
    relative = trim(relative)
    if not relative:
        raise FileToolError("path is empty")
    if "\0" in relative:
        raise FileToolError("path contains NUL")
    if relative.startswith("/"):
        raise FileToolError("absolute paths are not allowed")
    try:
        if not os.fspath(work_dir):
            # ``Path("")`` would be the process cwd; Rust's ``"".canonicalize()`` is NotFound.
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT))
        root = Path(os.path.realpath(work_dir, strict=True))
    except OSError as err:
        raise FileToolError(f"workspace is not accessible: {io_error_text(err)}") from err
    components = _components(relative)
    if not components:
        raise FileToolError("path is empty")
    acc = root
    for index, name in enumerate(components):
        if name == _CUR:
            continue
        if name == _PARENT:
            raise FileToolError("path escapes the workspace")
        acc = acc / name
        last = index + 1 == len(components)
        try:
            mode = os.lstat(acc).st_mode
        except FileNotFoundError:
            for rest in components[index + 1:]:
                if rest == _CUR:
                    continue
                if rest == _PARENT:
                    raise FileToolError("path escapes the workspace") from None
                acc = acc / rest
            break
        except OSError as err:
            raise FileToolError(io_error_text(err)) from err
        if stat.S_ISLNK(mode):
            raise FileToolError("refusing to follow a symlink")
        if stat.S_ISDIR(mode):
            if last:
                raise FileToolError("path is a directory")
        elif stat.S_ISREG(mode):
            if not last:
                raise FileToolError("path passes through a non-directory")
        else:
            raise FileToolError("path is not a regular file")
    if acc == root or root not in acc.parents:
        raise FileToolError("path escapes the workspace")
    try:
        if stat.S_ISDIR(os.lstat(acc).st_mode):
            raise FileToolError("path is a directory")
    except OSError:
        pass
    return acc


def _read_text(path: Path) -> str:
    """``tokio::fs::read_to_string``."""
    try:
        raw = path.read_bytes()
    except OSError as err:
        raise FileToolError(io_error_text(err)) from err
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as err:
        raise FileToolError("stream did not contain valid UTF-8") from err


def _sibling_tmp(path: Path) -> Path:
    return path.with_name(f".{path.name or 'file'}.{os.getpid()}.{next(_COUNTER)}.write-bridge.tmp")


def write_atomic(path: Path, content: str) -> None:
    """Write a sibling temp file (created new), then rename it over ``path``."""
    data = _encode(content)
    parent = path.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        raise FileToolError(io_error_text(err)) from err
    tmp = _sibling_tmp(path)
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    except OSError as err:
        raise FileToolError(f"failed to create temporary file: {io_error_text(err)}") from err
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
    except OSError as err:
        _remove(tmp)
        raise FileToolError(io_error_text(err)) from err
    try:
        os.rename(tmp, path)
    except OSError as err:
        _remove(tmp)
        raise FileToolError(f"failed to replace {path}: {io_error_text(err)}") from err


def _remove(path: Path) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


class FileTools:
    """``FileTools``: file IO rooted at ``work_dir``."""

    def __init__(self, work_dir: str) -> None:
        # The text as given: ``Path("")`` is ``.``, and an empty workspace must stay refused.
        self.work_dir = work_dir

    def read_file(self, relative_path: str) -> str:
        return _read_text(resolve_workspace_path(self.work_dir, relative_path))

    def write_file(self, relative_path: str, content: str) -> None:
        write_atomic(resolve_workspace_path(self.work_dir, relative_path), content)

    def append_file(self, relative_path: str, content: str) -> None:
        bounded(content)
        full = resolve_workspace_path(self.work_dir, relative_path)
        try:
            existing = _read_text(full)
        except FileToolError as err:
            if not isinstance(err.__cause__, FileNotFoundError):
                raise
            existing = ""
        bounded(existing)
        combined = existing + content
        bounded(combined)
        write_atomic(full, combined)

    def edit_lines(self, relative_path: str, start_line: int, end_line: int, replacement: str) -> None:
        if start_line == 0 or end_line < start_line:
            raise FileToolError("line numbers start at 1")
        bounded(replacement)
        full = resolve_workspace_path(self.work_dir, relative_path)
        existing = _read_text(full)
        bounded(existing)
        had_trailing_newline = existing.endswith("\n")
        lines = split_lines(existing)
        if start_line > len(lines) or end_line > len(lines):
            raise FileToolError(f"file has {len(lines)} lines; cannot edit {start_line}-{end_line}")
        updated = lines[:start_line - 1]
        if replacement:
            updated.extend(replacement.split("\n"))
        updated.extend(lines[end_line:])
        out = "\n".join(updated)
        if out and had_trailing_newline and not out.endswith("\n"):
            out += "\n"
        bounded(out)
        write_atomic(full, out)
