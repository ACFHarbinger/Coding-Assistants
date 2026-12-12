"""Where sync finds provider credentials (``secret::resolve``), injectable.

Rust asks the secret backend (keyring or vault) first, then the environment; an empty value
counts as missing. The backend is lane P10's (keyring), so here it is a lookup function set with
``set_backend``; with none set only environment variables are read. Values are wrapped in
``Secret`` so a ``repr`` never shows them.
"""

from __future__ import annotations

import os
from collections.abc import Callable

Lookup = Callable[[str], "str | None"]

_backend: Lookup | None = None


class Secret:
    """``SecretString``: ``repr`` is ``SecretString(***)``; ``expose()`` gives the value."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def expose(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "SecretString(***)"

    __str__ = __repr__


def set_backend(lookup: Lookup | None) -> Lookup | None:
    """Install the secret backend (``None`` for environment only); returns the previous one."""
    global _backend
    previous, _backend = _backend, lookup
    return previous


def resolve(key: str) -> Secret | None:
    """The backend's non-empty value, else the environment's, else None."""
    if _backend is not None:
        try:
            value = _backend(key)
        except Exception:  # noqa: BLE001 — Rust ignores a backend error and falls back
            value = None
        if value:
            return Secret(value)
    value = os.environ.get(key)
    return Secret(value) if value else None
