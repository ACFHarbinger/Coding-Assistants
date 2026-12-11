"""Typed reads of serde_json values for the remote clients (the ``#[derive(Deserialize)]``
structs in ``crates/hub/src/remote``). Each check raises ``ValueError`` with serde's wording
(``invalid type: string "x", expected i64``) but without serde's line and column.
"""

from __future__ import annotations

import json

I64 = (-(2**63), 2**63 - 1)
U64 = (0, 2**64 - 1)


def _unexpected(value: object) -> str:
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
        return f"string {json.dumps(value, ensure_ascii=False)}"
    if isinstance(value, list):
        return "sequence"
    return "map"


def invalid_type(value: object, expected: str) -> ValueError:
    return ValueError(f"invalid type: {_unexpected(value)}, expected {expected}")


def struct(value: object, name: str) -> dict:
    if not isinstance(value, dict):
        raise invalid_type(value, f"struct {name}")
    return value


def required(obj: dict, key: str) -> object:
    if key not in obj:
        raise ValueError(f"missing field `{key}`")
    return obj[key]


def integer(value: object, low: int, high: int, kind: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise invalid_type(value, kind)
    if not low <= value <= high:
        raise ValueError(f"invalid value: integer `{value}`, expected {kind}")
    return value


def i64(value: object) -> int:
    return integer(value, *I64, "i64")


def u64(value: object) -> int:
    return integer(value, *U64, "u64")


def string(value: object) -> str:
    if not isinstance(value, str):
        raise invalid_type(value, "a string")
    return value


def opt_string(value: object) -> str | None:
    return None if value is None else string(value)


def boolean(value: object) -> bool:
    if not isinstance(value, bool):
        raise invalid_type(value, "a boolean")
    return value


def sequence(value: object) -> list:
    if not isinstance(value, list):
        raise invalid_type(value, "a sequence")
    return value


def u64_key(key: str) -> int:
    """A ``u64`` map key, which serde_json reads from the key string."""
    if not key or not key.isascii() or not key.isdigit() or int(key) > U64[1]:
        raise ValueError(f"invalid value: string {json.dumps(key, ensure_ascii=False)}, expected u64")
    return int(key)


def pretty(value: object) -> str:
    """``serde_json::to_string_pretty`` of a struct whose dicts are already in field order."""
    return json.dumps(value, indent=2, ensure_ascii=False)
