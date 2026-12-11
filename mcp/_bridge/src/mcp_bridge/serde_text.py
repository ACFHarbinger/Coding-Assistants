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
from decimal import Decimal
from typing import Any

# Rust's char::is_whitespace (Unicode White_Space). Python's str.strip()
# also strips U+001C..U+001F, which Rust keeps.
WHITESPACE = (
    "\t\n\x0b\x0c\r \x85\xa0       "
    "         　"
)

_I64_MIN = -(2**63)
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


def _parse_int(token: str) -> int | float:
    value = int(token)
    if _I64_MIN <= value <= _U64_MAX:
        return value
    return float(token)


def _reject_constant(token: str) -> Any:
    raise ValueError(f"invalid number {token}")


def loads(text: str) -> Any:
    """Parse JSON the way ``serde_json::from_str`` reads values.

    Integers outside i64/u64 become floats and ``NaN``/``Infinity`` are
    refused. Raises ``ValueError`` on anything serde would refuse.
    """
    return json.loads(text, parse_int=_parse_int, parse_constant=_reject_constant)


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


def io_error(exc: BaseException) -> str:
    """``std::io::Error`` Display for an OS error."""
    errno = getattr(exc, "errno", None)
    if isinstance(errno, int) and errno > 0:
        return f"{os.strerror(errno)} (os error {errno})"
    return str(exc)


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
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\u{{{ord(ch):x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)
