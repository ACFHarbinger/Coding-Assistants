"""What the commands print: serde_json's pretty and compact text, keeping field order.

A Rust struct serializes its fields in declaration order; the store returns its records as dicts
in that order, so the pretty printer keeps dict order. ``serde_json::Value`` maps (``json!``) sort
their keys; use ``compact_sorted`` for those.
"""

from __future__ import annotations

from typing import TextIO

from src.agents.store.jsontext import _float_text, string_text, to_compact


def _write(value: object, out: list[str], level: int) -> None:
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
            out.append(",\n" if i else "\n")
            out.append("  " * (level + 1))
            _write(item, out, level + 1)
        out.append("\n" + "  " * level + "]")
    elif isinstance(value, dict):
        if not value:
            out.append("{}")
            return
        out.append("{")
        for i, (key, item) in enumerate(value.items()):
            out.append(",\n" if i else "\n")
            out.append("  " * (level + 1) + string_text(str(key)) + ": ")
            _write(item, out, level + 1)
        out.append("\n" + "  " * level + "}")
    else:
        raise TypeError(f"not a JSON value: {type(value).__name__}")


def pretty(value: object) -> str:
    """``serde_json::to_string_pretty`` of a struct-shaped value (dict order kept)."""
    out: list[str] = []
    _write(value, out, 0)
    return "".join(out)


def compact_sorted(value: object) -> str:
    """``json!({...}).to_string()``: compact, keys sorted."""
    return to_compact(value)


def lossy(text: str) -> str:
    """``to_string_lossy``: undecodable argv bytes (``surrogateescape``) print as U+FFFD.

    Rust only prints such bytes through a path's ``display()``; a Rust ``String`` cannot hold
    them. Python's ``replace`` follows the same maximal-subpart rule as ``from_utf8_lossy``.
    """
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        try:
            raw = text.encode("utf-8", "surrogateescape")
        except UnicodeEncodeError:  # a surrogate that is not an escaped byte
            raw = text.encode("utf-8", "surrogatepass")
        return raw.decode("utf-8", "replace")
    return text


def println(stream: TextIO, text: str = "") -> None:
    stream.write(lossy(text) + "\n")
    stream.flush()


def print_pretty(stream: TextIO, value: object) -> None:
    println(stream, pretty(value))
