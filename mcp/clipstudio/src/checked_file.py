"""Open a file without following links, then keep that handle (Rust ``checked_file.rs``).

The path is walked from ``/`` with ``openat(O_NOFOLLOW)`` one component at a
time, so a symlink swapped in after ``classify`` cannot redirect the read.
``revalidate`` re-runs ``classify`` and checks the handle is still the file
at that path with one link.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath

from mcp_bridge import serde_text

from policy import Config, PolicyError, classify

_DIR_FLAGS = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK


class CheckedFile:
    def __init__(self, fd: int) -> None:
        self.fd = fd

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1

    def __enter__(self) -> CheckedFile:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @classmethod
    def open(cls, config: Config, raw: str, write: bool) -> tuple[str, Path, CheckedFile] | None:
        """Classify and open ``raw``; ``None`` when the file does not exist."""
        kind, path = classify(config, raw, write)
        try:
            fd = _open_no_links(path)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise PolicyError(f"validated file open: {serde_text.io_error(exc)}") from None
        except ValueError:
            raise PolicyError("validated file open: invalid path") from None
        opened = cls(fd)
        try:
            opened.revalidate(config, raw, write)
        except BaseException:
            opened.close()
            raise
        return kind, path, opened

    def revalidate(self, config: Config, raw: str, write: bool) -> None:
        _, path = classify(config, raw, write)
        meta = os.fstat(self.fd)
        if not stat.S_ISREG(meta.st_mode):
            raise PolicyError("path is not a regular file")
        try:
            current = os.lstat(path)
        except OSError as exc:
            raise PolicyError(serde_text.io_error(exc)) from None
        if meta.st_nlink != 1 or current.st_dev != meta.st_dev or current.st_ino != meta.st_ino:
            raise PolicyError("file identity changed or hard links are present")


def _open_no_links(path: Path) -> int:
    parts = PurePosixPath(path).parts[1:]
    if not parts:
        raise PolicyError("validated file open: path must name a file")
    directory = os.open("/", os.O_RDONLY | os.O_CLOEXEC)
    try:
        for index, name in enumerate(parts):
            last = index + 1 == len(parts)
            flags = _DIR_FLAGS | (0 if last else os.O_DIRECTORY)
            fd = os.open(name, flags, dir_fd=directory)
            os.close(directory)
            directory = fd
        result, directory = directory, -1
        return result
    finally:
        if directory >= 0:
            os.close(directory)
