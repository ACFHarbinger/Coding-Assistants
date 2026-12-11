"""``SecretString`` (``crates/hub/src/secret/string.rs``): a credential value that does not print.

``repr``, ``str`` and ``format`` all give ``SecretString(***)``; ``json.dumps`` refuses it. The
only way out is ``expose()``, used to build one outbound header or child environment.
"""

from __future__ import annotations

from src.agents.store.text import trim


class SecretString:
    """A credential value in memory. Never serialized, never logged."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def expose(self) -> str:
        """The raw secret. Use it at once; do not store, format or log it."""
        return self._value

    def is_empty(self) -> bool:
        """True when the value is blank after Rust's ``str::trim``."""
        return not trim(self._value)

    def __repr__(self) -> str:
        return "SecretString(***)"

    __str__ = __repr__

    def __format__(self, spec: str) -> str:
        return "SecretString(***)"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, SecretString) and self._value == other._value

    def __hash__(self) -> int:
        return hash(self._value)

    def __reduce__(self) -> tuple:
        raise TypeError("a SecretString cannot be pickled")
