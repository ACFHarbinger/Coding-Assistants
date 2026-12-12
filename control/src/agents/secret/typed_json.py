"""Typed serde reads: ``serde_json::from_str::<SomeStruct>`` for the small structs P10 reads.

``serde_json.loads`` gives a ``Value``; a derived ``Deserialize`` struct is stricter: a field
of the wrong type fails the whole read, a known field given twice fails it, and unknown fields
are ignored. ``pairs`` keeps duplicate keys so the struct readers can see them. Every reader
raises ``ValueError``; the text is not serde's.
"""

from __future__ import annotations

import json

from src.agents import serde_json

I64 = (-(2**63), 2**63 - 1)


class Pairs(list):
    """A JSON object as its ``(key, value)`` pairs, duplicates kept, in document order."""


def pairs(text: str) -> object:
    """Parse ``text`` with serde_json's rules; objects come back as ``Pairs``."""
    serde_json.loads(text)  # serde's number, surrogate and depth rules first
    return json.loads(text, object_pairs_hook=Pairs, parse_float=serde_json.serde_number,
                      parse_int=serde_json.serde_number)


def fields(value: object, known: tuple[str, ...]) -> dict[str, object]:
    """The known fields of a struct, refusing a known field given twice.

    serde_json also reads a struct from an array, field by field in declaration order; more
    elements than fields is an error, fewer leaves the rest missing (the caller applies the
    defaults or refuses).
    """
    if isinstance(value, list) and not isinstance(value, Pairs):
        if len(value) > len(known):
            raise ValueError("invalid length, expected fewer elements in array")
        return dict(zip(known, value))
    if not isinstance(value, Pairs):
        raise ValueError("expected a struct (a JSON object)")
    found: dict[str, object] = {}
    for key, item in value:
        if key in known:
            if key in found:
                raise ValueError(f"duplicate field `{key}`")
            found[key] = item
    return found


def to_value(value: object) -> object:
    """``Pairs`` back to plain dicts (last duplicate wins, as a ``Value`` map keeps it)."""
    if isinstance(value, Pairs):
        out: dict[str, object] = {}
        for key, item in value:
            out[key] = to_value(item)
        return out
    if isinstance(value, list):
        return [to_value(item) for item in value]
    return value


def string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name}: expected a string")
    return value


def opt_i64(value: object, name: str) -> int | None:
    """``Option<i64>``: null or a whole number in range (a float such as ``1.0`` is refused)."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not I64[0] <= value <= I64[1]:
        raise ValueError(f"{name}: expected i64")
    return value


def string_list(value: object, name: str) -> list[str]:
    if not isinstance(value, list) or isinstance(value, Pairs):
        raise ValueError(f"{name}: expected a sequence")
    return [string(item, name) for item in value]
