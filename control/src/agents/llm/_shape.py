"""Typed reads of provider JSON, as ``serde`` derive reads it into the Rust structs (not a Rust
module). Each check raises ``ShapeError`` with serde's wording (``missing field `id```,
``invalid type: null, expected a string``); serde's `` at line L column C`` suffix is not kept.

Only the fields the LLM clients read, the ones serde requires, and the optional top-level
scalars of a completion (``service_tier``, ``system_fingerprint``, ``obfuscation``) are
checked; nested optional objects (``logprobs``, ``tool_calls``, token details, ``metadata``,
``moderation``) are not.
"""

from __future__ import annotations

U32_MAX = 2**32 - 1


class ShapeError(ValueError):
    """The JSON did not fit the Rust type."""


def describe(value: object) -> str:
    """serde's ``Unexpected`` text for a JSON value."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return f"boolean `{'true' if value else 'false'}`"
    if isinstance(value, int):
        return f"integer `{value}`"
    if isinstance(value, float):
        return f"floating point `{value!r}`"
    if isinstance(value, str):
        return f'string "{value}"'
    if isinstance(value, list):
        return "sequence"
    return "map"


def obj(value: object, name: str) -> dict:
    if not isinstance(value, dict):
        raise ShapeError(f"invalid type: {describe(value)}, expected struct {name}")
    return value


def required(value: dict, key: str) -> object:
    if key not in value:
        raise ShapeError(f"missing field `{key}`")
    return value[key]


def string(value: object) -> str:
    if not isinstance(value, str):
        raise ShapeError(f"invalid type: {describe(value)}, expected a string")
    return value


def opt_string(value: dict, key: str) -> str | None:
    item = value.get(key)
    return None if item is None else string(item)


def u32(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ShapeError(f"invalid type: {describe(value)}, expected u32")
    if not 0 <= value <= U32_MAX:
        raise ShapeError(f"invalid value: integer `{value}`, expected u32")
    return value


def seq(value: object) -> list:
    if not isinstance(value, list):
        raise ShapeError(f"invalid type: {describe(value)}, expected a sequence")
    return value


def variant(value: object, allowed: tuple[str, ...]) -> str:
    if not isinstance(value, str):
        raise ShapeError(f"invalid type: {describe(value)}, expected enum")
    if value not in allowed:
        names = ", ".join(f"`{name}`" for name in allowed)
        raise ShapeError(f"unknown variant `{value}`, expected one of {names}")
    return value


def opt_variant(value: dict, key: str, allowed: tuple[str, ...]) -> str | None:
    item = value.get(key)
    return None if item is None else variant(item, allowed)


def pointer(value: object, *tokens: str) -> object:
    """``serde_json::Value::pointer``: an object takes the token as a key, an array as an index
    (no sign, no leading zero). ``None`` when the path does not exist."""
    for token in tokens:
        if isinstance(value, dict):
            if token not in value:
                return None
            value = value[token]
        elif isinstance(value, list):
            if not token.isdigit() or not token.isascii() or (token.startswith("0") and token != "0"):
                return None
            index = int(token)
            if index >= len(value):
                return None
            value = value[index]
        else:
            return None
    return value
