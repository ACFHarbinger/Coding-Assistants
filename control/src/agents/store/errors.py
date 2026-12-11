"""The store's error, worded like the Rust ``HubError`` so route errors match the fixtures."""

from __future__ import annotations

from src.shared.errors import JobError

# HubError variant -> (Display prefix, HTTP status a route answers with)
_KINDS = {
    "sqlite": ("sqlite", 500),
    "io": ("io", 500),
    "invalid": ("invalid argument", 400),
    "not_found": ("not found", 404),
    # Not a Rust variant: the schema gate refuses a hub.db this code does not understand.
    "schema": ("unsupported hub.db", 500),
}


class StoreError(Exception):
    """``HubError``: ``str()`` is Rust's ``to_string()``, e.g. ``not found: nobody``."""

    def __init__(self, kind: str, message: str) -> None:
        if kind not in _KINDS:
            raise ValueError(f"unknown store error kind {kind!r}")
        super().__init__(f"{_KINDS[kind][0]}: {message}")
        self.kind = kind
        self.message = message

    @property
    def status(self) -> int:
        return _KINDS[self.kind][1]

    def job_error(self) -> JobError:
        """The same text as a refused request."""
        return JobError(str(self), self.status)


def invalid(message: str) -> StoreError:
    return StoreError("invalid", message)


def not_found(message: str) -> StoreError:
    return StoreError("not_found", message)
