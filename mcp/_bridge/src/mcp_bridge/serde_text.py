"""Text the way the Rust bridges wrote it.

The Rust servers format JSON with ``serde_json`` (keys sorted, floats by
``zmij``), trim with Unicode ``White_Space`` and print ``std::io::Error`` as
``<strerror> (os error <n>)``. Results must match them byte for byte, so the
Python servers format through these helpers instead of ``json.dumps`` and
``str(exc)``.
"""

from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from decimal import Decimal
from typing import Any

# Rust's char::is_whitespace (Unicode White_Space). Python's str.strip()
# also strips U+001C..U+001F, which Rust keeps.
WHITESPACE = (
    "\t\n\x0b\x0c\r \x85\xa0       "
    "         　"
)

_U64_MAX = 2**64 - 1


def trim(text: str) -> str:
    """``str::trim``."""
    return text.strip(WHITESPACE)


def trim_start(text: str) -> str:
    """``str::trim_start``."""
    return text.lstrip(WHITESPACE)


def rust_lines(text: str) -> list[str]:
    """``str::lines``: split on ``\\n``, drop one trailing ``\\r`` per line."""
    if not text:
        return []
    parts = text.split("\n")
    if parts[-1] == "":
        parts.pop()
    return [part[:-1] if part.endswith("\r") else part for part in parts]


_SURROGATE = re.compile("[\ud800-\udfff]")


def loads(text: str) -> Any:
    """``serde_json::from_str::<Value>`` (see ``serde_de``).

    Integers outside i64/u64 become floats, ``-0`` is ``-0.0``, and floats
    round as serde's default build rounds them. Raises ``serde_de.SerdeError``
    (a ``ValueError``) with serde's message on anything serde refuses.
    """
    from .serde_de import from_str

    return from_str(text)


def lossy(text: str) -> str:
    """``Path::display`` / ``to_string_lossy``: undecodable bytes become U+FFFD.

    ``os`` hands back undecodable file-name bytes as surrogate escapes; any
    other lone surrogate is replaced too, so the text always encodes as UTF-8.
    """
    if not _SURROGATE.search(text):
        return text
    raw = text.encode("utf-8", "surrogateescape") if _escapes_only(text) else None
    if raw is None:
        return _SURROGATE.sub("\ufffd", text)
    return raw.decode("utf-8", "replace")


def _escapes_only(text: str) -> bool:
    return all("\udc80" <= ch <= "\udcff" for ch in _SURROGATE.findall(text))


def format_float(value: float) -> str:
    """A finite f64 as ``serde_json`` 1.0.151 prints it (the ``zmij`` crate).

    Shortest round-trip digits; fixed notation while the leading digit's
    exponent is in -5..=15, else ``d.ddde+N`` / ``de-N``.
    """
    if not math.isfinite(value):
        return "null"
    if value == 0.0:
        return "-0.0" if math.copysign(1.0, value) < 0 else "0.0"
    sign = "-" if value < 0 else ""
    # repr gives the shortest round-trip digits; Decimal splits them out.
    _, digit_tuple, exponent = Decimal(repr(abs(value))).as_tuple()
    raw = "".join(str(d) for d in digit_tuple)
    digits = raw.rstrip("0")
    exponent += len(raw) - len(digits)
    length = len(digits)
    dec_exp = length + exponent - 1  # value = d.ddd * 10^dec_exp
    if -5 <= dec_exp <= 15:
        if exponent >= 0:
            body = digits + "0" * exponent + ".0"
        elif dec_exp >= 0:
            body = digits[: dec_exp + 1] + "." + digits[dec_exp + 1 :]
        else:
            body = "0." + "0" * (-dec_exp - 1) + digits
    else:
        mantissa = digits[0] + ("." + digits[1:] if length > 1 else "")
        body = f"{mantissa}e{'+' if dec_exp >= 0 else '-'}{abs(dec_exp)}"
    return sign + body


def _scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return format_float(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    raise TypeError(f"not JSON: {type(value).__name__}")


def dumps(value: Any) -> str:
    """``serde_json::to_string`` (compact, keys sorted)."""
    if isinstance(value, dict):
        items = sorted(value.items())
        return "{" + ",".join(f"{_scalar(k)}:{dumps(v)}" for k, v in items) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(dumps(v) for v in value) + "]"
    return _scalar(value)


def dumps_pretty(value: Any, indent: str = "") -> str:
    """``serde_json::to_string_pretty`` (two spaces, keys sorted)."""
    inner = indent + "  "
    if isinstance(value, dict):
        if not value:
            return "{}"
        items = sorted(value.items())
        body = ",\n".join(f"{inner}{_scalar(k)}: {dumps_pretty(v, inner)}" for k, v in items)
        return "{\n" + body + "\n" + indent + "}"
    if isinstance(value, (list, tuple)):
        if not value:
            return "[]"
        body = ",\n".join(inner + dumps_pretty(v, inner) for v in value)
        return "[\n" + body + "\n" + indent + "]"
    return _scalar(value)


def canonical(value: Any) -> str:
    """A key for ``serde_json::Value`` equality: ``1``, ``1.0`` and ``true`` differ."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return dumps(value)
    if isinstance(value, int):
        return f"i{value}"
    if isinstance(value, float):
        # serde compares floats by value, so 0.0 == -0.0.
        return f"f{abs(value) if value == 0 else value!r}"
    if isinstance(value, dict):
        return "{" + ",".join(f"{dumps(k)}:{canonical(v)}" for k, v in sorted(value.items())) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical(v) for v in value) + "]"
    raise TypeError(f"not JSON: {type(value).__name__}")


def as_u64(value: Any) -> int | None:
    """``Value::as_u64``: a non-negative integer, else ``None`` (bools are not numbers)."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= _U64_MAX else None


def as_str(value: Any) -> str | None:
    """``Value::as_str``."""
    return value if isinstance(value, str) else None


def get(arguments: Any, key: str) -> Any:
    """``Value::get`` on an object; ``None`` for a missing key or a non-object."""
    if isinstance(arguments, dict):
        return arguments.get(key)
    return None


# std's error for a path with an interior NUL (run_path_with_cstr).
NUL_PATH = "file name contained an unexpected NUL byte"


def io_error(exc: BaseException) -> str:
    """``std::io::Error`` Display for an OS error or a path with a NUL byte."""
    errno = getattr(exc, "errno", None)
    if isinstance(errno, int) and errno > 0:
        return f"{os.strerror(errno)} (os error {errno})"
    if isinstance(exc, ValueError) and "null" in str(exc):
        return NUL_PATH
    return str(exc)


# Categories Rust's ``is_printable`` treats as unprintable (space excepted),
# plus the grapheme extenders ``{:?}`` escapes (approximated by Mn/Me).
_UNPRINTABLE = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp", "Zs", "Mn", "Me"}


def debug_str(text: str) -> str:
    """``{:?}`` of a Rust string."""
    out = ['"']
    for ch in text:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\0":
            out.append("\\0")
        elif ch != " " and unicodedata.category(ch) in _UNPRINTABLE:
            out.append(f"\\u{{{ord(ch):x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)
