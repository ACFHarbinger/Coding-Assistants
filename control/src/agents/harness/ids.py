"""``HarnessId`` (``crates/hub/src/harness/mod.rs``) as the harness modules use it.

The ids, aliases and executables live in ``settings/harness_ids.py``; this module only words
their refusal as ``HubError::Invalid`` and picks the program a spawn runs. Also Rust's
``Uuid::from_str``, which several harnesses use to check a session id.
"""

from __future__ import annotations

import re

from src.agents.settings import harness_ids
from src.agents.store.errors import StoreError, invalid

HARNESS_IDS = harness_ids.HARNESS_IDS
DEFAULT_OPENCODE_MODEL = harness_ids.DEFAULT_OPENCODE_MODEL
DEFAULT_DEEPSEEK_MODEL = harness_ids.DEFAULT_DEEPSEEK_MODEL

_HEX = "[0-9A-Fa-f]"
_HYPHENATED = f"{_HEX}{{8}}-{_HEX}{{4}}-{_HEX}{{4}}-{_HEX}{{4}}-{_HEX}{{12}}"
_UUID = re.compile(rf"{_HEX}{{32}}|{_HYPHENATED}|\{{{_HYPHENATED}\}}|urn:uuid:{_HYPHENATED}")


def parse(raw: str) -> str:
    """``HarnessId::parse``: the canonical id; ``StoreError`` ``invalid argument: unknown harness: …``."""
    try:
        return harness_ids.parse_harness(raw)
    except ValueError as err:
        raise invalid(str(err).removeprefix("invalid argument: ")) from None


def executable(harness: str) -> str:
    """``HarnessId::executable``: the static program label."""
    return harness_ids.static_executable(harness)


def spawn_program(harness: str) -> str:
    """The program a spawn runs: Cursor and Kimi are resolved on the machine, DeepSeek may be
    ``node`` when only the vendored CLI exists, the rest are static."""
    if harness == "cursor":
        return harness_ids.cursor_executable()
    if harness == "kimi":
        return harness_ids.kimi_executable()
    if harness == "deepseek":
        from src.agents.harness.deepseek_spawn import dsh_command
        return dsh_command()[0]
    return executable(harness)


def is_uuid(text: str) -> bool:
    """``uuid::Uuid::from_str(text).is_ok()`` (uuid 1.25): simple, hyphenated, braced or urn."""
    return _UUID.fullmatch(text) is not None


__all__ = ["DEFAULT_DEEPSEEK_MODEL", "DEFAULT_OPENCODE_MODEL", "HARNESS_IDS", "StoreError", "executable",
           "is_uuid", "parse", "spawn_program"]
