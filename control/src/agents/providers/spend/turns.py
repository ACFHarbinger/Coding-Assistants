"""``HarnessTurnUsage`` and ``record_harness_turn_usage`` (``harness/spend.rs``).

A captured CLI-harness turn: reply text plus whatever usage figures its transcript reported
(``None`` = not reported). ``usage_key`` is the durable spend identity
(``<transcript session>:<provider message id>``); recording a key twice is a no-op.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.store.text import trim


@dataclass
class HarnessTurnUsage:
    provider: str
    actor_agent: str
    text: str = ""
    model: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cache_tokens: int | None = None
    usage_key: str | None = None

    def to_json(self) -> dict:
        return {"provider": self.provider, "actor_agent": self.actor_agent, "text": self.text,
                "model": self.model, "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens, "cache_tokens": self.cache_tokens,
                "usage_key": self.usage_key}


def record_harness_turn_usage(hub, hub_session_id: str | None, turn: HarnessTurnUsage) -> dict | None:  # noqa: ANN001
    """One ``provider.usage`` audit row for a turn (none without a measurement or on a seen key)."""
    from src.agents.providers import usage_store

    usage = usage_store.ProviderUsage(
        provider=turn.provider, actor_agent=turn.actor_agent, prompt_tokens=turn.prompt_tokens,
        completion_tokens=turn.completion_tokens, cache_tokens=turn.cache_tokens, model=turn.model,
        stamp=usage_store.SliceStamp.registered(None, hub_session_id, turn.actor_agent))
    if turn.usage_key is not None and trim(turn.usage_key):
        return usage_store.record_provider_usage_once(hub, usage, turn.usage_key)
    return usage_store.record_provider_usage(hub, usage)


def read_text(path: Path) -> str | None:
    """``fs::read_to_string``: ``None`` when missing, unreadable or not UTF-8."""
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def tail_start(count: int, tail_lines: int) -> int:
    return max(count - tail_lines, 0)


def file_stem(path: Path) -> str | None:
    """``Path::file_stem`` as UTF-8 (``None`` for an empty name)."""
    return path.stem if path.name else None


def u32_field(usage: object, key: str) -> int | None:
    return v.u32_of(v.get(usage, key))


def nonblank_str(value: object) -> str | None:
    text = v.as_str(value)
    if text is None:
        return None
    return trim(text) or None


# ---------------------------------------------------------------------------- disk session ids
# Ported from crates/hub/src/harness/*_spawn.rs (lane P8's spawn code); kept private here so
# the spend parsers do not wait on that port.

_HEX = set("0123456789abcdefABCDEF")


def uuid_parses(text: str) -> bool:
    """``uuid::Uuid::from_str``: simple, hyphenated, braced or ``urn:uuid:`` forms."""
    if text.startswith("urn:uuid:"):
        text = text[len("urn:uuid:"):]
    elif text.startswith("{") and text.endswith("}"):
        text = text[1:-1]
    if len(text) == 32:
        return all(c in _HEX for c in text)
    if len(text) != 36:
        return False
    groups = text.split("-")
    return [len(g) for g in groups] == [8, 4, 4, 4, 12] and all(c in _HEX for g in groups for c in g)


def managed_or_raw_id(session_id: str) -> str | None:
    """``kimi_disk_session_id`` / ``hermes_disk_session_id``: ``managed-`` stripped."""
    trimmed = trim(session_id)
    if not trimmed or trimmed == "pending":
        return None
    ident = trimmed.removeprefix("managed-")
    return ident or None


def uuid_disk_id(session_id: str) -> str | None:
    """``qwen_disk_session_id`` / ``vibe_disk_session_id``: a UUID, ``managed-`` allowed."""
    trimmed = trim(session_id)
    if uuid_parses(trimmed):
        return trimmed
    trailing = trimmed.removeprefix("managed-")
    if trailing != trimmed and uuid_parses(trailing):
        return trailing
    return None
