"""One parsed request, and checks on the values that arrive in it."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import parse_qs

from src.shared.errors import JobError


@dataclass(frozen=True)
class Request:
    """What a route's function is given. ``args`` are the path parameters, in order."""

    args: tuple[str | None, ...]
    query: dict[str, list[str]]
    json: dict | None = None
    raw: bytes = b""
    image_name: str | None = None

    @property
    def body(self) -> dict:
        return self.json or {}

    def q(self, key: str, default: str | None = "") -> str | None:
        """The first value of a query parameter."""
        return (self.query.get(key) or [default])[0]


def query_map(raw_query: str) -> dict[str, list[str]]:
    return parse_qs(raw_query, keep_blank_values=False)


def require_integer(value: object, label: str) -> int:
    """``value`` as an int; a bool or anything else is refused."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise JobError(f"{label} must be an integer")
    return value
