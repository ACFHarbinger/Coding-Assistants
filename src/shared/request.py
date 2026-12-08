"""Checks on values that arrive in a request."""

from __future__ import annotations

from src.shared.errors import JobError


def require_integer(value: object, label: str) -> int:
    """``value`` as an int; a bool or anything else is refused."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise JobError(f"{label} must be an integer")
    return value
