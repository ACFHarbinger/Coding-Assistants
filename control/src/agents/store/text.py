"""Rust ``str`` behaviour the store's validation depends on."""

from __future__ import annotations

import re

# char::is_whitespace (Unicode White_Space). Python's str.strip() also strips U+001C-U+001F.
_WHITE_SPACE = (
    "\t\n\x0b\x0c\r \x85\xa0        "
    "        　"
)


def trim(text: str) -> str:
    """``str::trim``."""
    return text.strip(_WHITE_SPACE)


_SPLIT = re.compile(f"[{re.escape(_WHITE_SPACE)}]+")


def split_whitespace(text: str) -> list[str]:
    """``str::split_whitespace`` (``str.split()`` also splits on U+001C-U+001F)."""
    return [part for part in _SPLIT.split(text) if part]


def rust_lines(text: str) -> list[str]:
    """``str::lines``: split on ``\\n``; a ``\\r`` goes only with the ``\\n`` after it.

    A bare ``\\r`` ending the text stays on the last line (``"baz\\r"`` -> ``["baz\\r"]``).
    """
    if not text:
        return []
    parts = text.split("\n")
    if text.endswith("\n"):
        parts.pop()
        return [p[:-1] if p.endswith("\r") else p for p in parts]
    return [p[:-1] if p.endswith("\r") else p for p in parts[:-1]] + parts[-1:]


def eq_ignore_ascii_case(a: str, b: str) -> bool:
    """``str::eq_ignore_ascii_case``: only ASCII letters fold."""
    return a.encode("utf-8").lower() == b.encode("utf-8").lower()


def is_absolute(path: str) -> bool:
    """``Path::is_absolute`` on Unix."""
    return path.startswith("/")


def parse_i64(text: str) -> int | None:
    """``str::parse::<i64>()``: optional sign, ASCII digits, nothing else; None on failure."""
    if not re.fullmatch(r"[+-]?[0-9]+", text):
        return None
    value = int(text)
    return value if -(2**63) <= value < 2**63 else None


def opt_trimmed(value: str | None) -> str | None:
    """``value.map(str::trim).filter(|v| !v.is_empty())``."""
    if value is None:
        return None
    value = trim(value)
    return value or None
