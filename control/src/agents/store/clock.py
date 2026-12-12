"""Timestamps written the way the Rust store writes them."""

from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timezone

_lock = threading.Lock()
_last_ns = 0


def now_ns() -> int:
    """Wall-clock nanoseconds, strictly increasing within this process."""
    global _last_ns
    with _lock:
        now = max(time.time_ns(), _last_ns + 1)
        _last_ns = now
        return now


def rfc3339(ns: int) -> str:
    """``DateTime<Utc>::to_rfc3339()``: ``+00:00``, and 0, 3, 6 or 9 fraction digits."""
    seconds, nanos = divmod(ns, 1_000_000_000)
    base = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    if nanos == 0:
        frac = ""
    elif nanos % 1_000_000 == 0:
        frac = f".{nanos // 1_000_000:03d}"
    elif nanos % 1_000 == 0:
        frac = f".{nanos // 1_000:06d}"
    else:
        frac = f".{nanos:09d}"
    return f"{base}{frac}+00:00"


def now_rfc3339() -> str:
    """``Utc::now().to_rfc3339()``."""
    return rfc3339(now_ns())


# RFC 3339 parsing: a port of chrono 0.4.45 ``DateTime::parse_from_rfc3339`` (the
# version in Cargo.lock), so Python accepts exactly the strings Rust accepts.


class Rfc3339Error(ValueError):
    """chrono's ParseError; ``str()`` is chrono's Display text."""


_OUT_OF_RANGE = "input is out of range"
_INVALID = "input contains invalid characters"
_TOO_SHORT = "premature end of input"
_TOO_LONG = "trailing input"


def _days_in_month(year: int, month: int) -> int:
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    return 30 if month in (4, 6, 9, 11) else 31


def _days_from_civil(year: int, month: int, day: int) -> int:
    """Days since 1970-01-01 in the proleptic Gregorian calendar (year 0 included)."""
    year -= month <= 2
    era = (year if year >= 0 else year - 399) // 400
    yoe = year - era * 400
    doy = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def parse_rfc3339(text: str) -> int:
    """Port of chrono 0.4.45 ``parse_rfc3339``. Returns UTC nanoseconds since the epoch.

    Raises ``Rfc3339Error`` with chrono's message for anything chrono refuses.
    """
    raw = text.encode("utf-8")
    if len(raw) < 19:
        raise Rfc3339Error(_TOO_SHORT)

    def digit(i: int) -> int:
        if 0x30 <= raw[i] <= 0x39:
            return raw[i] - 0x30
        raise Rfc3339Error(_INVALID)

    year = digit(0) * 1000 + digit(1) * 100 + digit(2) * 10 + digit(3)
    if raw[4:5] != b"-":
        raise Rfc3339Error(_INVALID)
    month = digit(5) * 10 + digit(6)
    if raw[7:8] != b"-":
        raise Rfc3339Error(_INVALID)
    day = digit(8) * 10 + digit(9)
    if not (1 <= month <= 12 and 1 <= day <= _days_in_month(year, month)):
        raise Rfc3339Error(_OUT_OF_RANGE)
    if raw[10:11] not in (b"t", b"T", b" "):
        raise Rfc3339Error(_INVALID)
    hour = digit(11) * 10 + digit(12)
    if raw[13:14] != b":":
        raise Rfc3339Error(_INVALID)
    minute = digit(14) * 10 + digit(15)
    if raw[16:17] != b":":
        raise Rfc3339Error(_INVALID)
    second = digit(17) * 10 + digit(18)
    extra = 0
    if second == 60:  # rfc3339 allows leap seconds
        second, extra = 59, 1_000_000_000
    rest = raw[19:]
    nano = extra
    if rest[:1] == b".":
        run = re.match(rb"[0-9]*", rest[1:]).group(0)
        if not run:
            raise Rfc3339Error(_INVALID if len(rest) > 1 else _TOO_SHORT)
        nano += int(run[:9].ljust(9, b"0"))
        rest = rest[1 + len(run):]
    if hour > 23 or minute > 59 or second > 59 or nano >= 2_000_000_000:
        raise Rfc3339Error(_OUT_OF_RANGE)
    offset, rest = _rfc3339_offset(rest)
    if rest:
        raise Rfc3339Error(_TOO_LONG)
    if not -86_400 < offset < 86_400:
        raise Rfc3339Error(_OUT_OF_RANGE)
    seconds = _days_from_civil(year, month, day) * 86_400 + hour * 3600 + minute * 60 + second
    return (seconds - offset) * 1_000_000_000 + nano


def _rfc3339_offset(rest: bytes) -> tuple[int, bytes]:
    """chrono ``scan::timezone_offset(s, colon, allow_zulu, !missing_minutes, minus_sign)``."""
    if rest[:1] in (b"Z", b"z"):
        return 0, rest[1:]
    if rest[:1] == b"+":
        negative, rest = False, rest[1:]
    elif rest[:1] == b"-":
        negative, rest = True, rest[1:]
    elif rest.startswith("\u2212".encode()):  # MINUS SIGN
        negative, rest = True, rest[3:]
    elif not rest:
        raise Rfc3339Error(_TOO_SHORT)
    else:
        raise Rfc3339Error(_INVALID)
    if len(rest) < 2:
        raise Rfc3339Error(_TOO_SHORT)
    if not (rest[:1].isdigit() and rest[1:2].isdigit()):
        raise Rfc3339Error(_INVALID)
    hours = int(rest[:2])
    rest = rest[2:]
    if rest[:1] != b":":
        raise Rfc3339Error(_INVALID if rest else _TOO_SHORT)
    rest = rest[1:]
    if len(rest) < 2:
        raise Rfc3339Error(_TOO_SHORT)
    m1, m2 = rest[0], rest[1]
    if 0x30 <= m1 <= 0x35 and 0x30 <= m2 <= 0x39:
        minutes = (m1 - 0x30) * 10 + (m2 - 0x30)
    elif 0x36 <= m1 <= 0x39 and 0x30 <= m2 <= 0x39:
        raise Rfc3339Error(_OUT_OF_RANGE)
    else:
        raise Rfc3339Error(_INVALID)
    seconds = hours * 3600 + minutes * 60
    return (-seconds if negative else seconds), rest[2:]


def is_rfc3339(text: str) -> bool:
    try:
        parse_rfc3339(text)
    except Rfc3339Error:
        return False
    return True
