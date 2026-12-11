"""``HarnessTurnUsage`` and ``record_harness_turn_usage`` (``harness/spend.rs``).

A captured CLI-harness turn: reply text plus whatever usage figures its transcript reported
(``None`` = not reported). ``usage_key`` is the durable spend identity
(``<transcript session>:<provider message id>``); recording a key twice is a no-op.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.store.errors import StoreError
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
    """One ``provider.usage`` audit row for a turn (none without a measurement or on a seen key).

    Best effort, as Rust (``let _ = recorded;``): a store error is dropped and ``None`` returned,
    so a capture loop goes on to its next turn.
    """
    from src.agents.providers import usage_store

    usage = usage_store.ProviderUsage(
        provider=turn.provider, actor_agent=turn.actor_agent, prompt_tokens=turn.prompt_tokens,
        completion_tokens=turn.completion_tokens, cache_tokens=turn.cache_tokens, model=turn.model,
        stamp=usage_store.SliceStamp.registered(None, hub_session_id, turn.actor_agent))
    return record_usage_dropping_errors(hub, usage, turn.usage_key)


def record_usage_dropping_errors(hub, usage, usage_key: str | None) -> dict | None:  # noqa: ANN001
    """``record_provider_usage_once`` for a non-blank key, else ``record_provider_usage``; any
    store error is swallowed (Rust's spend recorders discard the ``Result``)."""
    from src.agents.providers import usage_store

    try:
        if usage_key is not None and trim(usage_key):
            return usage_store.record_provider_usage_once(hub, usage, usage_key)
        return usage_store.record_provider_usage(hub, usage)
    except (StoreError, OSError, sqlite3.Error, ValueError):  # ValueError: e.g. a str SQLite cannot encode
        return None


def read_text(path: Path) -> str | None:
    """``fs::read_to_string``: ``None`` when missing, unreadable or not UTF-8."""
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def tail_start(count: int, tail_lines: int) -> int:
    return max(count - tail_lines, 0)


def utf8_name(name: str) -> str | None:
    """``OsStr::to_str``: ``None`` for a name that is not valid UTF-8 (Python keeps those bytes
    as surrogate escapes)."""
    return None if v.has_surrogate(name) else name


def file_stem(path: Path) -> str | None:
    """``Path::file_stem().and_then(to_str)`` (``None`` for an empty or non-UTF-8 name)."""
    stem = v.file_stem(path)
    return utf8_name(stem) if stem is not None else None


def u32_field(usage: object, key: str) -> int | None:
    return v.u32_of(v.get(usage, key))


def nonblank_str(value: object) -> str | None:
    text = v.as_str(value)
    if text is None:
        return None
    return trim(text) or None



# ---------------------------------------------------------------------------- disk session ids


def _borrowed_disk_session_id(session_id: str) -> str | None:
    """``kimi_disk_session_id`` / ``hermes_disk_session_id`` (``crates/hub/src/harness/*_spawn.rs``,
    lane P8's spawn code, borrowed here so the spend parsers do not wait on it): ``managed-``
    stripped, blank and ``pending`` are ``None``."""
    trimmed = trim(session_id)
    if not trimmed or trimmed == "pending":
        return None
    ident = trimmed.removeprefix("managed-")
    return ident or None
