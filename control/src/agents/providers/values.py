"""serde_json ``Value`` reads and Rust number rules, so the parsers give Rust's answers.

* ``as_i64`` / ``as_u64`` / ``as_f64`` / ``as_str`` / ``get``: ``Value::as_*`` and ``Value::get``
  (``get`` on a non-object is ``None``; ``bool`` is never a number).
* ``loads`` / ``loads_bytes``: ``serde_json::from_str`` / ``from_slice`` (no NaN or Infinity
  literals, numbers read as serde_json 1.0.151 reads them without ``float_roundtrip``, bytes must
  be UTF-8). Raises ``ValueError``.
* ``file_stem`` / ``extension``: ``Path::file_stem`` / ``Path::extension`` (pathlib's ``stem`` and
  ``suffix`` differ from Rust and between Python 3.12 and 3.14).
* ``rust_round``, ``f64_as_int``, ``clamp_f64``, ``sat_add``: ``f64::round`` (half away from
  zero), ``as i32/i64/u64`` (truncating, saturating, NaN to 0), ``f64::clamp``, saturating add.
* ``rust_lines``: ``str::lines`` (split on ``\\n``, drop one trailing ``\\r``).
* ``parse_u32`` / ``parse_u64`` / ``parse_i32`` / ``parse_f64``: ``str::parse`` for those types.
* ``f64_display``: ``f64``'s ``Display`` (shortest digits, never an exponent).
* ``fnv1a64``, ``epoch_secs_to_iso``, ``rfc3339_secs``, ``io_error_text``, ``status_text``.
"""

from __future__ import annotations

import json
import math
import re
from decimal import Decimal

from src.agents.store.clock import Rfc3339Error, parse_rfc3339, rfc3339
from src.agents.store.text import eq_ignore_ascii_case as eq_ascii  # noqa: F401  (re-exported)
from src.agents.store.text import trim

I32 = (-(2**31), 2**31 - 1)
I64 = (-(2**63), 2**63 - 1)
U32_MAX = 2**32 - 1
U64_MAX = 2**64 - 1

# ---------------------------------------------------------------------------- Value reads


def is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value: object) -> bool:
    return is_int(value) or isinstance(value, float)


def as_i64(value: object) -> int | None:
    if is_int(value) and I64[0] <= value <= I64[1]:  # type: ignore[operator]
        return value  # type: ignore[return-value]
    return None


def as_u64(value: object) -> int | None:
    if is_int(value) and 0 <= value <= U64_MAX:  # type: ignore[operator]
        return value  # type: ignore[return-value]
    return None


def as_f64(value: object) -> float | None:
    if is_int(value):
        return float(value)  # type: ignore[arg-type]
    if isinstance(value, float):
        return value
    return None


def as_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def as_bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def get(value: object, key: str) -> object:
    """``Value::get(key)``: ``None`` when ``value`` is not an object or has no ``key``."""
    return value.get(key) if isinstance(value, dict) else None


MISSING = object()


def pick(value: object, *keys: str) -> object:
    """``get(a).or_else(|| get(b))…``: the first key that is present, even when its value is
    JSON null (``None``); ``MISSING`` when none is."""
    if isinstance(value, dict):
        for key in keys:
            if key in value:
                return value[key]
    return MISSING


def pick_value(value: object, *keys: str) -> object:
    """``pick`` with ``MISSING`` read as ``None``, for callers that treat both alike."""
    found = pick(value, *keys)
    return None if found is MISSING else found


def sorted_items(value: dict) -> list[tuple[str, object]]:
    """A serde_json ``Map`` iterates in key order (no ``preserve_order``)."""
    return [(key, value[key]) for key in sorted(value)]


def trimmed_str(value: object, key: str) -> str | None:
    """``get(key).as_str().map(trim).filter(non-empty)``."""
    text = as_str(get(value, key))
    if text is None:
        return None
    text = trim(text)
    return text or None


def _reject_constant(name: str) -> object:
    raise ValueError(f"{name} is not JSON")


# serde_json de.rs without ``float_roundtrip`` (the CA build does not enable it): a number is a
# u64 significand and a decimal exponent, and the f64 is ``significand as f64`` multiplied or
# divided once by a power of ten. That is not always the correctly rounded value ``float()`` gives.
_POW10 = tuple(float(f"1e{i}") for i in range(309))
_U64_DIV, _U64_MOD = divmod(2**64 - 1, 10)
_I32_DIV, _I32_MOD = divmod(2**31 - 1, 10)
_NUMBER = re.compile(r"(-?)([0-9]+)(?:\.([0-9]+))?(?:[eE]([+-]?)([0-9]+))?")


def _overflows(acc: int, digit: int, div: int, mod: int) -> bool:
    """serde_json's ``overflow!(acc * 10 + digit, MAX)``."""
    return acc >= div and (acc > div or digit > mod)


def _f64_from_parts(positive: bool, significand: int, exponent: int) -> float:
    f = float(significand)
    while True:
        if abs(exponent) < len(_POW10):
            power = _POW10[abs(exponent)]
            if exponent >= 0:
                f *= power
                if math.isinf(f):
                    raise ValueError("number out of range")
            else:
                f /= power
            break
        if f == 0.0:
            break
        if exponent >= 0:
            raise ValueError("number out of range")
        f /= 1e308
        exponent += 308
    return f if positive else -f


def serde_number(token: str) -> int | float:
    """One JSON number token as serde_json's ``Value``: an int for ``U64``/``I64``, else a float.
    ``-0`` and integers outside i64/u64 are floats; ``ValueError`` when the f64 overflows."""
    match = _NUMBER.fullmatch(token)
    if match is None:
        raise ValueError(f"invalid number {token!r}")
    sign, whole, frac, exp_sign, exp_digits = match.groups()
    positive = not sign
    significand = 0
    exponent = 0
    long = False
    for index, char in enumerate(whole):  # parse_integer
        digit = ord(char) - 48
        if _overflows(significand, digit, _U64_DIV, _U64_MOD):
            exponent = len(whole) - index  # parse_long_integer counts the rest
            long = True
            break
        significand = significand * 10 + digit
    if frac is None and exp_digits is None:
        if long:
            return _f64_from_parts(positive, significand, exponent)
        if positive:
            return significand
        if significand == 0 or significand > 2**63:  # "-0" or below i64::MIN
            return -float(significand)
        return -significand
    if frac is not None:  # parse_decimal, then parse_decimal_overflow drops the rest
        for char in frac:
            digit = ord(char) - 48
            if _overflows(significand, digit, _U64_DIV, _U64_MOD):
                break
            significand = significand * 10 + digit
            exponent -= 1
    if exp_digits is None:
        return _f64_from_parts(positive, significand, exponent)
    exp = 0
    for index, char in enumerate(exp_digits):  # parse_exponent
        digit = ord(char) - 48
        if index and _overflows(exp, digit, _I32_DIV, _I32_MOD):
            if significand != 0 and exp_sign != "-":  # parse_exponent_overflow
                raise ValueError("number out of range")
            return 0.0 if positive else -0.0
        exp = exp * 10 + digit
    final = exponent - exp if exp_sign == "-" else exponent + exp
    return _f64_from_parts(positive, significand, max(I32[0], min(I32[1], final)))


def _parse_int(token: str) -> int | float:
    if len(token) < 19 and token != "-0":
        return int(token)
    return serde_number(token)


_SURROGATE = re.compile("[\ud800-\udfff]")


def has_surrogate(text: str) -> bool:
    return _SURROGATE.search(text) is not None


def _check_no_surrogates(value: object) -> None:
    """serde_json refuses a ``\\uXXXX`` escape that leaves a lone UTF-16 surrogate; Python's
    decoder keeps it in the ``str``."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            if _SURROGATE.search(item):
                raise ValueError("lone leading surrogate in hex escape")
        elif isinstance(item, dict):
            for key, child in item.items():
                if _SURROGATE.search(key):
                    raise ValueError("lone leading surrogate in hex escape")
                stack.append(child)
        elif isinstance(item, list):
            stack.extend(item)


# serde_json's recursion limit: 127 nested arrays/objects parse, 128 fail (de.rs remaining_depth).
MAX_DEPTH = 127


def check_depth(text: str) -> None:
    """Refuse nesting deeper than serde_json allows, before ``json.loads`` can recurse."""
    depth = 0
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError("recursion limit exceeded")
        elif char in "]}":
            depth -= 1


def loads(text: str) -> object:
    """``serde_json::from_str::<Value>``; raises ``ValueError``."""
    check_depth(text)
    value = json.loads(text, parse_constant=_reject_constant, parse_float=serde_number,
                       parse_int=_parse_int)
    if "\\u" in text or _SURROGATE.search(text):
        _check_no_surrogates(value)
    return value


def loads_bytes(raw: bytes) -> object:
    """``serde_json::from_slice::<Value>``; invalid UTF-8 is an error."""
    return loads(raw.decode("utf-8"))


def _split_file_at_dot(path: object) -> tuple[str | None, str | None] | None:
    """std's ``rsplit_file_at_dot`` on ``Path::file_name`` (``None`` for ``..``, ``/`` or "")."""
    from pathlib import PurePath

    name = PurePath(path).name  # type: ignore[arg-type]
    if not name or name == "..":
        return None
    before, dot, after = name.rpartition(".")
    if not dot:
        return None, name
    if not before:
        return name, None
    return before, after


def file_stem(path: object) -> str | None:
    """``Path::file_stem``: the name before its last dot, unless that would be empty
    (``"..x"`` gives ``"."``, ``"sess."`` gives ``"sess"``, ``".x"`` gives ``".x"``)."""
    parts = _split_file_at_dot(path)
    if parts is None:
        return None
    before, after = parts
    return before if before is not None else after


def extension(path: object) -> str | None:
    """``Path::extension``: the text after the last dot, when something comes before it."""
    parts = _split_file_at_dot(path)
    if parts is None:
        return None
    before, after = parts
    return after if before is not None else None


def to_text(value: object) -> str:
    """``Value::to_string()``: compact, keys sorted."""
    from src.agents.store.jsontext import to_compact

    return to_compact(value)


# ---------------------------------------------------------------------------- numbers


def rust_round(x: float) -> float:
    """``f64::round``: half away from zero."""
    if not math.isfinite(x):
        return x
    whole = math.floor(abs(x))
    if abs(x) - whole >= 0.5:
        whole += 1
    return float(math.copysign(whole, x))


def f64_as_int(x: float, bounds: tuple[int, int]) -> int:
    """``x as iN/uN``: truncate toward zero, saturate at the bounds, NaN to 0."""
    if math.isnan(x):
        return 0
    if x == math.inf:
        return bounds[1]
    if x == -math.inf:
        return bounds[0]
    return max(bounds[0], min(bounds[1], int(x)))


def as_i32(x: float) -> int:
    return f64_as_int(x, I32)


def to_i64(x: float) -> int:
    return f64_as_int(x, I64)


def to_u64(x: float) -> int:
    return f64_as_int(x, (0, U64_MAX))


def clamp_f64(x: float, low: float, high: float) -> float:
    """``f64::clamp``: NaN stays NaN."""
    if math.isnan(x):
        return x
    return max(low, min(high, x))


def clamp_int(x: int, low: int, high: int) -> int:
    return max(low, min(high, x))


def sat_add(a: int, b: int, high: int = U64_MAX) -> int:
    return min(a + b, high)


def u32_of(value: object) -> int | None:
    """``value.as_u64().and_then(|n| u32::try_from(n).ok())``."""
    number = as_u64(value)
    return number if number is not None and number <= U32_MAX else None


_UNSIGNED = re.compile(r"\+?[0-9]+")
_SIGNED = re.compile(r"[+-]?[0-9]+")
_FLOAT = re.compile(
    r"[+-]?(?:inf|infinity|nan|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)", re.IGNORECASE
)


def parse_u32(text: str) -> int | None:
    if not _UNSIGNED.fullmatch(text):
        return None
    value = int(text)
    return value if value <= U32_MAX else None


def parse_u64(text: str) -> int | None:
    if not _UNSIGNED.fullmatch(text):
        return None
    value = int(text)
    return value if value <= U64_MAX else None


def parse_i32(text: str) -> int | None:
    if not _SIGNED.fullmatch(text):
        return None
    value = int(text)
    return value if I32[0] <= value <= I32[1] else None


def parse_i64(text: str) -> int | None:
    if not _SIGNED.fullmatch(text):
        return None
    value = int(text)
    return value if I64[0] <= value <= I64[1] else None


def parse_f64(text: str) -> float | None:
    """``str::parse::<f64>``: no whitespace or underscores; ``inf`` and ``NaN`` are accepted."""
    if not _FLOAT.fullmatch(text):
        return None
    return float(text)


def f64_display(x: float) -> str:
    """``format!("{x}")`` for an ``f64``."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    text = format(Decimal(repr(x)), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def fmt_2(x: float) -> str:
    """``format!("{x:.2}")``."""
    return f"{x:.2f}"


# ---------------------------------------------------------------------------- text


def rust_lines(text: str) -> list[str]:
    """``str::lines``."""
    if not text:
        return []
    parts = text.split("\n")
    if parts[-1] == "":
        parts.pop()
    return [part[:-1] if part.endswith("\r") else part for part in parts]


def fnv1a64(data: bytes) -> int:
    value = 0xCBF29CE484222325
    for byte in data:
        value ^= byte
        value = (value * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def stable_line_id(raw: str) -> str:
    """``line:<fnv1a64 hex>`` of a raw line, as the spend parsers key unidentified lines."""
    return f"line:{fnv1a64(raw.encode('utf-8')):016x}"


# ---------------------------------------------------------------------------- time


def epoch_secs_to_iso(secs: int) -> str | None:
    """``Utc.timestamp_opt(secs, 0).single().map(|dt| dt.to_rfc3339())``."""
    try:
        return rfc3339(secs * 1_000_000_000)
    except (OverflowError, OSError, ValueError):
        return None


def rfc3339_secs(text: str) -> int | None:
    """``DateTime::parse_from_rfc3339(text).ok().map(|dt| dt.timestamp())``."""
    try:
        return parse_rfc3339(text) // 1_000_000_000
    except Rfc3339Error:
        return None


# ---------------------------------------------------------------------------- errors


def io_error_text(exc: OSError) -> str:
    """``std::io::Error``'s ``Display``: ``<strerror> (os error <n>)``."""
    if exc.errno is not None and exc.strerror:
        return f"{exc.strerror} (os error {exc.errno})"
    return str(exc)


# The `http` crate's canonical reasons, for `StatusCode`'s Display (`401 Unauthorized`).
_REASONS = {
    100: "Continue", 101: "Switching Protocols", 102: "Processing",
    200: "OK", 201: "Created", 202: "Accepted", 203: "Non Authoritative Information",
    204: "No Content", 205: "Reset Content", 206: "Partial Content", 207: "Multi-Status",
    208: "Already Reported", 226: "IM Used",
    300: "Multiple Choices", 301: "Moved Permanently", 302: "Found", 303: "See Other",
    304: "Not Modified", 305: "Use Proxy", 307: "Temporary Redirect", 308: "Permanent Redirect",
    400: "Bad Request", 401: "Unauthorized", 402: "Payment Required", 403: "Forbidden",
    404: "Not Found", 405: "Method Not Allowed", 406: "Not Acceptable",
    407: "Proxy Authentication Required", 408: "Request Timeout", 409: "Conflict", 410: "Gone",
    411: "Length Required", 412: "Precondition Failed", 413: "Payload Too Large",
    414: "URI Too Long", 415: "Unsupported Media Type", 416: "Range Not Satisfiable",
    417: "Expectation Failed", 418: "I'm a teapot", 421: "Misdirected Request",
    422: "Unprocessable Entity", 423: "Locked", 424: "Failed Dependency", 426: "Upgrade Required",
    428: "Precondition Required", 429: "Too Many Requests",
    431: "Request Header Fields Too Large", 451: "Unavailable For Legal Reasons",
    500: "Internal Server Error", 501: "Not Implemented", 502: "Bad Gateway",
    503: "Service Unavailable", 504: "Gateway Timeout", 505: "HTTP Version Not Supported",
    506: "Variant Also Negotiates", 507: "Insufficient Storage", 508: "Loop Detected",
    510: "Not Extended", 511: "Network Authentication Required",
}


def status_text(code: int) -> str:
    """``reqwest::StatusCode``'s ``Display``."""
    return f"{code} {_REASONS.get(code, '<unknown status code>')}"
