"""Pull frame range, camera size and level references out of a ``.tnz``.

Port of Rust ``parse_tnz``. A ``.tnz`` is Toonz scene XML, but the Rust code
does not parse XML: it scans the text for tags and ``name="value"`` pairs, and
a missing field comes back as ``null``. The scan is reproduced here as it is,
quirks included (``<scene`` also matches ``<sceneProperties``; ``name="`` also
matches ``xname="``; a tag that never closes runs to the end of the text).
"""

from __future__ import annotations

import re
from typing import Any

NOTE = "parsed from the .tnz XML directly; OpenToonz has no scripting API to query a live scene"
# str::parse::<i64>: an optional sign and ASCII digits, nothing else.
_I64 = re.compile(r"[+-]?[0-9]+", re.ASCII)
_I64_MIN, _I64_MAX = -(2**63), 2**63 - 1


def _value(segment: str, name: str) -> str | None:
    """The text between ``name="`` and the next quote inside ``segment``."""
    key = f'{name}="'
    found = segment.find(key)
    if found < 0:
        return None
    start = found + len(key)
    end = segment.find('"', start)
    if end < 0:
        return None
    return segment[start:end]


def _attr(xml: str, tag: str, name: str) -> str | None:
    """Attribute ``name`` of the first ``<tag`` (up to the first ``>`` after it)."""
    opened = xml.find(f"<{tag}")
    if opened < 0:
        return None
    closed = xml.find(">", opened)
    if closed < 0:
        return None
    return _value(xml[opened:closed], name)


def _parse_i64(text: str | None) -> int | None:
    if text is None or _I64.fullmatch(text) is None:
        return None
    # int() refuses digit strings over 4300 long; i64 has at most 19 digits.
    digits = text.lstrip("+-").lstrip("0")
    if len(digits) > 19:
        return None
    number = int(digits or "0")
    if text.startswith("-"):
        number = -number
    return number if _I64_MIN <= number <= _I64_MAX else None


def _first(*candidates: str | None) -> str | None:
    """``Option::or_else``: the first one that is present, even if it is empty."""
    for candidate in candidates:
        if candidate is not None:
            return candidate
    return None


def _levels(xml: str) -> list[dict[str, Any]]:
    levels = []
    at = xml.find("<level ")
    while at >= 0:
        end = xml.find("/>", at)
        segment = xml[at : end if end >= 0 else len(xml)]
        levels.append(
            {
                "name": _value(segment, "name"),
                "type": _value(segment, "type"),
                "path": _first(_value(segment, "scenePath"), _value(segment, "path")),
            }
        )
        at = xml.find("<level ", at + len("<level "))
    return levels


def parse_tnz(xml: str, path: str) -> dict[str, Any]:
    """The ``scene_info`` result for the text of a ``.tnz`` read from ``path``."""
    levels = _levels(xml)
    # frame_count: an unparsable value of the first source is null, with no fallback.
    frame_count = _first(_attr(xml, "scene", "frameCount"), _attr(xml, "frameCount", "value"))
    return {
        "path": path,
        "frame_count": _parse_i64(frame_count),
        "camera_width": _first(_attr(xml, "camera", "width"), _attr(xml, "res", "x")),
        "camera_height": _first(_attr(xml, "camera", "height"), _attr(xml, "res", "y")),
        "level_count": len(levels),
        "levels": levels,
        "note": NOTE,
    }
