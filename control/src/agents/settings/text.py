"""Rust string behaviour the settings port must copy exactly."""

from __future__ import annotations

import re
import unicodedata

# Unicode White_Space, which Rust's ``trim`` and ``split_whitespace`` use. Python's
# ``str.strip()`` also strips U+001C..U+001F, which Rust keeps.
_WHITE_SPACE = "".join(
    map(
        chr,
        (
            0x09,
            0x0A,
            0x0B,
            0x0C,
            0x0D,
            0x20,
            0x85,
            0xA0,
            0x1680,
            *range(0x2000, 0x200B),
            0x2028,
            0x2029,
            0x202F,
            0x205F,
            0x3000,
        ),
    )
)
_SPLIT = re.compile(f"[{re.escape(_WHITE_SPACE)}]+")

_ESCAPES = {"\t": "\\t", "\r": "\\r", "\n": "\\n", '"': '\\"', "\\": "\\\\", "\0": "\\0"}
# Categories Rust's ``escape_debug`` treats as not printable (close enough for messages).
_UNPRINTABLE = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}
_ASCII_LOWER = {code: code + 32 for code in range(ord("A"), ord("Z") + 1)}


def trim(value: str) -> str:
    return value.strip(_WHITE_SPACE)


def split_whitespace(value: str) -> list[str]:
    return [part for part in _SPLIT.split(value) if part]


def ascii_lower(value: str) -> str:
    """``to_ascii_lowercase``: only A-Z change."""
    return value.translate(_ASCII_LOWER)


def is_ascii_alnum(ch: str) -> bool:
    return ch.isascii() and ch.isalnum()


def is_ascii_alpha(ch: str) -> bool:
    return ch.isascii() and ch.isalpha()


def byte_len(value: str) -> int:
    """``str::len``: UTF-8 bytes, not characters."""
    return len(value.encode("utf-8", "surrogatepass"))


def rust_debug(value: str) -> str:
    """``format!("{value:?}")`` for a ``&str``."""
    out = ['"']
    for index, ch in enumerate(value):
        if ch in _ESCAPES:
            out.append(_ESCAPES[ch])
            continue
        category = unicodedata.category(ch)
        unprintable = category in _UNPRINTABLE or (category == "Zs" and ch != " ")
        if unprintable or (index == 0 and category in {"Mn", "Me"}):
            out.append(f"\\u{{{ord(ch):x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)
