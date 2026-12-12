"""JSON text exactly as serde_json 1.0.151 writes a ``serde_json::Value``.

Rust hashes and stores JSON text (audit ``event_hash`` input, ``card_json``,
``responsibilities_json``), and the golden fixtures are serde_json's pretty output, so the
Python side must write the same bytes: keys sorted bytewise (serde_json is built without
``preserve_order``), non-ASCII unescaped, serde's escapes and serde's float layout.
"""

from __future__ import annotations

import json
import math
import re
from decimal import Decimal


def _float_text(value: float) -> str:
    """serde_json 1.0.151 (zmij 1.0.23): shortest digits; fixed notation for decimal
    exponents -5..=15, otherwise ``d.ddde±x`` with an unpadded exponent (``2.2e-6``)."""
    if not math.isfinite(value):
        return "null"  # serde_json writes null for NaN and infinities
    text = repr(value)  # also shortest digits; fixed for exponents -4..=15
    match = re.fullmatch(r"(-?)(\d)(?:\.(\d+))?e([+-]\d+)", text)
    if not match:
        return text
    sign, lead, rest, exp = match.group(1), match.group(2), match.group(3) or "", int(match.group(4))
    if exp == -5:
        return f"{sign}0.0000{lead}{rest}"
    mantissa = f"{lead}.{rest}" if rest else lead
    return f"{sign}{mantissa}e{'+' if exp >= 0 else '-'}{abs(exp)}"


def f64_display(value: float) -> str:
    """Rust's ``Display`` for ``f64`` (``format!("{}", x)``): shortest digits, never an
    exponent, ``5`` not ``5.0``, ``NaN``, ``inf``, ``-inf``."""
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    text = format(Decimal(repr(float(value))), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def string_text(value: str) -> str:
    # Same escapes as serde_json: \" \\ \b \f \n \r \t, other C0 controls as \u00xx.
    return json.dumps(value, ensure_ascii=False)


def _write(value: object, out: list[str], indent: int | None, level: int) -> None:
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, int):
        out.append(str(value))
    elif isinstance(value, float):
        out.append(_float_text(value))
    elif isinstance(value, str):
        out.append(string_text(value))
    elif isinstance(value, (list, tuple)):
        if not value:
            out.append("[]")
            return
        out.append("[")
        for i, item in enumerate(value):
            if i:
                out.append(",")
            if indent is not None:
                out.append("\n" + " " * (indent * (level + 1)))
            _write(item, out, indent, level + 1)
        if indent is not None:
            out.append("\n" + " " * (indent * level))
        out.append("]")
    elif isinstance(value, dict):
        if not value:
            out.append("{}")
            return
        out.append("{")
        for i, key in enumerate(sorted(value)):
            if not isinstance(key, str):
                raise TypeError(f"JSON object keys must be strings, got {key!r}")
            if i:
                out.append(",")
            if indent is not None:
                out.append("\n" + " " * (indent * (level + 1)))
            out.append(string_text(key))
            out.append(": " if indent is not None else ":")
            _write(value[key], out, indent, level + 1)
        if indent is not None:
            out.append("\n" + " " * (indent * level))
        out.append("}")
    else:
        raise TypeError(f"not a JSON value: {type(value).__name__}")


def to_compact(value: object) -> str:
    """``serde_json::Value::to_string()``: compact, keys sorted bytewise."""
    out: list[str] = []
    _write(value, out, None, 0)
    return "".join(out)


def to_fixture_text(value: object) -> str:
    """``hub::golden::to_fixture_text``: pretty JSON, sorted keys, trailing newline."""
    out: list[str] = []
    _write(value, out, 2, 0)
    return "".join(out) + "\n"
