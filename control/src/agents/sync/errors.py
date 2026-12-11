"""``SyncError`` (``crates/hub/src/sync/mod.rs``) and Rust's text for I/O errors."""

from __future__ import annotations

import os

from src.shared.errors import JobError

# SyncError variant -> (Display text when fixed, HTTP status a route answers with)
_KINDS = {
    "precondition": ("precondition failed", 409),
    "not_found": ("not found", 404),
    "invalid": (None, 400),
}


class SyncError(Exception):
    """``SyncError``: ``str()`` is Rust's ``to_string()``. Never holds tokens, keys or ciphertext."""

    def __init__(self, kind: str, message: str = "") -> None:
        if kind not in _KINDS:
            raise ValueError(f"unknown sync error kind {kind!r}")
        fixed = _KINDS[kind][0]
        super().__init__(fixed if fixed is not None else message)
        self.kind = kind

    def __eq__(self, other: object) -> bool:
        return isinstance(other, SyncError) and (self.kind, str(self)) == (other.kind, str(other))

    __hash__ = Exception.__hash__

    @property
    def status(self) -> int:
        return _KINDS[self.kind][1]

    def job_error(self) -> JobError:
        return JobError(str(self), self.status)


def invalid(message: str) -> SyncError:
    return SyncError("invalid", message)


PRECONDITION = "precondition"
NOT_FOUND = "not_found"


def precondition() -> SyncError:
    return SyncError("precondition")


def not_found() -> SyncError:
    return SyncError("not_found")


def io_text(error: OSError) -> str:
    """``std::io::Error``'s Display for an OS error: ``<strerror> (os error N)``, no path."""
    if error.errno:
        return f"{os.strerror(error.errno)} (os error {error.errno})"
    return error.strerror or type(error).__name__


def io_error(error: OSError) -> SyncError:
    """``io_err``: an I/O failure as ``SyncError::Invalid``."""
    return invalid(io_text(error))
