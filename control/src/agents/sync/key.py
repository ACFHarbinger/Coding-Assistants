"""Local-only ``keys/cloud-sync.key`` (``key.rs``).

32 random bytes, used as the ChaCha20-Poly1305 key as is (no derivation), never uploaded,
copied between devices by the owner. ``repr`` never shows the bytes.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from src.agents.sync.errors import invalid, io_text

KEY_LEN = 32
FILE_NAME = "cloud-sync.key"


def key_path(home: Path) -> Path:
    return Path(home) / "keys" / FILE_NAME


class CloudSyncKey:
    """The replica key. Redacted in ``repr``; not JSON-able."""

    __slots__ = ("_bytes",)

    def __init__(self, data: bytes) -> None:
        if not isinstance(data, (bytes, bytearray)) or len(data) != KEY_LEN:
            raise invalid("cloud-sync.key must be 32 bytes")
        self._bytes = bytes(data)

    def expose(self) -> bytes:
        return self._bytes

    def __repr__(self) -> str:
        return "CloudSyncKey(***)"

    __str__ = __repr__

    @classmethod
    def create(cls, home: Path) -> CloudSyncKey:
        """Generate a new key. Refuses when the file already exists (no silent rotate)."""
        key = cls(secrets.token_bytes(KEY_LEN))
        _write_key(Path(home), key.expose(), create_new=True)
        return key

    @classmethod
    def import_bytes(cls, home: Path, data: bytes) -> CloudSyncKey:
        """Install owner-copied key bytes, replacing any key there."""
        key = cls(data)
        _write_key(Path(home), key.expose(), create_new=False)
        return key

    @classmethod
    def load(cls, home: Path) -> CloudSyncKey:
        try:
            data = key_path(home).read_bytes()
        except OSError as error:
            raise invalid(f"failed to read cloud-sync.key: {io_text(error)}") from error
        return cls(data)


def _write_key(home: Path, data: bytes, create_new: bool) -> None:
    directory = home / "keys"
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise invalid(f"failed to create keys/: {io_text(error)}") from error
    path = key_path(home)
    if create_new and path.exists():
        raise invalid("cloud-sync.key already exists")
    tmp = directory / "cloud-sync.key.tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.fchmod(fd, 0o600)
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError as error:
        raise invalid(f"failed to write cloud-sync.key: {io_text(error)}") from error
    try:
        os.replace(tmp, path)
    except OSError as error:
        raise invalid(f"failed to install cloud-sync.key: {io_text(error)}") from error
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
