"""What serde_json 1.0.151 (no ``float_roundtrip``) reads, for values Python's ``json`` reads.

Python's ``json.loads`` takes ``NaN``, ``Infinity``, ``1e400`` and lone surrogate escapes, and
keeps every integer exact. serde_json refuses the first four, and reads an integer past
u64 / i64 as an ``f64`` (written back as ``1e+29``), through ``f64_from_parts``: the digits that fit a
u64, times a power of ten from its table. ``serde_number`` follows that from the literal text;
``serde_value`` applies it to an already parsed value (where only integers keep their text).
"""

from __future__ import annotations

import json
import math
import re

U64_MAX = 2**64 - 1
I64_MIN_MAGNITUDE = 2**63
_I32_MAX = 2**31 - 1
_I32_MIN = -(2**31)
_POW10 = tuple(float(f"1e{k}") for k in range(309))  # serde_json's POW10 table
_SURROGATE = re.compile("[\ud800-\udfff]")


class SerdeError(ValueError):
    """A JSON value serde_json would refuse to read."""


def _digit(text: str, i: int) -> int | None:
    if i < len(text) and "0" <= text[i] <= "9":
        return ord(text[i]) - 48
    return None


def _from_parts(positive: bool, significand: int, exponent: int) -> float:
    f = float(significand)
    while True:
        k = abs(exponent) if exponent != _I32_MIN else None  # wrapping_abs(i32::MIN) misses the table
        if k is not None and k <= 308:
            if exponent >= 0:
                f *= _POW10[k]
                if math.isinf(f):
                    raise SerdeError("number out of range")
            else:
                f /= _POW10[k]
            break
        if f == 0.0:
            break
        if exponent >= 0:
            raise SerdeError("number out of range")
        f /= 1e308
        exponent += 308
    return f if positive else -f


def _exponent(text: str, i: int, positive: bool, significand: int, start: int) -> float:
    i += 1  # 'e' / 'E'
    positive_exp = True
    if i < len(text) and text[i] in "+-":
        positive_exp = text[i] == "+"
        i += 1
    exp = _digit(text, i)
    if exp is None:
        raise SerdeError("invalid number")
    i += 1
    while (d := _digit(text, i)) is not None:
        i += 1
        if exp * 10 + d > _I32_MAX:
            if significand != 0 and positive_exp:
                raise SerdeError("number out of range")
            return 0.0 if positive else -0.0
        exp = exp * 10 + d
    final = start + exp if positive_exp else start - exp
    return _from_parts(positive, significand, max(_I32_MIN, min(_I32_MAX, final)))


def _decimal(text: str, i: int, positive: bool, significand: int, before: int) -> float:
    i += 1  # '.'
    after = 0
    while (d := _digit(text, i)) is not None:
        if significand * 10 + d > U64_MAX:
            while _digit(text, i) is not None:  # parse_decimal_overflow ignores the rest
                i += 1
            break
        significand = significand * 10 + d
        after -= 1
        i += 1
    if i < len(text) and text[i] in "eE":
        return _exponent(text, i, positive, significand, before + after)
    return _from_parts(positive, significand, before + after)


def serde_number(text: str) -> int | float:
    """A JSON number literal as serde_json reads it into a ``Value``; ``SerdeError`` if refused."""
    positive = not text.startswith("-")
    i = 0 if positive else 1
    significand = 0
    first = _digit(text, i)
    if first is None:
        raise SerdeError("invalid number")
    i += 1
    if first != 0:
        significand = first
        while (d := _digit(text, i)) is not None:
            if significand * 10 + d > U64_MAX:  # parse_long_integer: the rest only scale
                exponent = 0
                while _digit(text, i) is not None:
                    i += 1
                    exponent += 1
                if i < len(text) and text[i] == ".":
                    return _decimal(text, i, positive, significand, exponent)
                if i < len(text) and text[i] in "eE":
                    return _exponent(text, i, positive, significand, exponent)
                return _from_parts(positive, significand, exponent)
            significand = significand * 10 + d
            i += 1
    if i < len(text) and text[i] == ".":
        return _decimal(text, i, positive, significand, 0)
    if i < len(text) and text[i] in "eE":
        return _exponent(text, i, positive, significand, 0)
    if positive:
        return significand
    if significand == 0 or significand > I64_MIN_MAGNITUDE:
        return -float(significand)  # -0 and anything below i64::MIN are f64
    return -significand


def _check_text(text: str) -> None:
    if _SURROGATE.search(text):
        raise SerdeError("lone surrogate in a string")


def serde_value(value: object) -> object:
    """A copy of a parsed JSON value with integers read as serde_json reads them.

    Refuses non-finite floats, integers no f64 holds and strings with lone surrogates.
    Iterative, so a deeply nested body cannot exhaust the stack.
    """
    root = [value]
    stack: list[tuple[list | dict, object]] = [(root, 0)]
    while stack:
        holder, key = stack.pop()
        item = holder[key]  # type: ignore[index]
        if item is None or isinstance(item, bool):
            continue
        if isinstance(item, int):
            try:
                digits = str(item)
            except ValueError:  # past Python's int-to-str digit limit, far past f64
                raise SerdeError("number out of range") from None
            holder[key] = serde_number(digits)  # type: ignore[index]
        elif isinstance(item, float):
            if not math.isfinite(item):
                raise SerdeError("number out of range")
        elif isinstance(item, str):
            _check_text(item)
        elif isinstance(item, list):
            copy = list(item)
            holder[key] = copy  # type: ignore[index]
            stack.extend((copy, i) for i in range(len(copy)))
        elif isinstance(item, dict):
            copied: dict = {}
            for name, inner in item.items():
                _check_text(name)
                copied[name] = inner
            holder[key] = copied  # type: ignore[index]
            stack.extend((copied, name) for name in copied)
        else:
            raise SerdeError(f"not a JSON value: {type(item).__name__}")
    return root[0]


def _no_constant(name: str) -> object:
    raise SerdeError(f"{name} is not JSON")


def serde_loads(text: str) -> object:
    """``serde_json::from_str::<Value>`` for text Python's parser accepts (it does the syntax)."""
    value = json.loads(text, parse_int=serde_number, parse_float=serde_number, parse_constant=_no_constant)
    stack = [value]
    while stack:  # numbers are done; only strings and keys are left to check
        item = stack.pop()
        if isinstance(item, str):
            _check_text(item)
        elif isinstance(item, list):
            stack.extend(item)
        elif isinstance(item, dict):
            for name, inner in item.items():
                _check_text(name)
                stack.append(inner)
    return value
