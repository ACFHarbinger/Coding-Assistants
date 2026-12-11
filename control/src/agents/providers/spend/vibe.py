"""Mistral Vibe session spend (``harness/vibe_spend.rs``).

``meta.json`` ``stats.session_*_tokens`` are cumulative. Each poll records the increase over the
session's previous absolute snapshot, kept in the key
``{session}:abs:{generation}:{prompt}:{completion}:{cache}`` (``na`` for an absent bucket). An
omitted counter keeps its last value; a lower one is a reset. Overlapping polls are settled by
``commit_absolute_spend`` (a stale commit retries, at most 8 times).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import usage_store
from src.agents.providers import values as v
from src.agents.providers.spend.turns import nonblank_str, read_text
from src.agents.store.errors import StoreError


@dataclass(frozen=True)
class _Counts:
    prompt: int | None
    completion: int | None
    cache: int | None

    def any(self) -> bool:
        return self.prompt is not None or self.completion is not None or self.cache is not None

    def fill_from(self, prev: _Counts) -> _Counts:
        return _Counts(self.prompt if self.prompt is not None else prev.prompt,
                       self.completion if self.completion is not None else prev.completion,
                       self.cache if self.cache is not None else prev.cache)

    def increase_over(self, prev: _Counts) -> _Counts:
        return _Counts(_increase(prev.prompt, self.prompt), _increase(prev.completion, self.completion),
                       _increase(prev.cache, self.cache))


def _increase(previous: int | None, nxt: int | None) -> int | None:
    if nxt is None:
        return None
    if previous is None or nxt < previous:
        return nxt
    return nxt - previous if nxt > previous else None


def _bucket(value: int | None) -> str:
    return "na" if value is None else str(value)


def absolute_key(session_id: str, generation: int, counts: _Counts) -> str:
    return (f"{session_id}:abs:{generation}:{_bucket(counts.prompt)}:{_bucket(counts.completion)}:"
            f"{_bucket(counts.cache)}")


def _parse_bucket(part: str) -> tuple[bool, int | None]:
    if part == "na":
        return True, None
    number = v.parse_u32(part)
    return (number is not None), number


def parse_absolute(session_id: str, key: str) -> tuple[int, _Counts] | None:
    prefix = f"{session_id}:abs:"
    if not key.startswith(prefix):
        return None
    parts = key[len(prefix):].split(":")
    if len(parts) != 4:
        return None
    generation = v.parse_u64(parts[0])
    if generation is None:
        return None
    buckets = [_parse_bucket(part) for part in parts[1:]]
    if not all(ok for ok, _ in buckets):
        return None
    return generation, _Counts(*(value for _, value in buckets))


def record_vibe_session_spend(hub, messages_path: Path, capture_session_id: str | None,  # noqa: ANN001
                              hub_session_id: str | None) -> None:
    """Record one session's cumulative snapshot from the ``meta.json`` beside ``messages_path``."""
    raw = read_text(messages_path.parent / "meta.json")
    if raw is None:
        return
    try:
        meta = v.loads(raw)
    except ValueError:
        return
    stats = v.get(meta, "stats")
    if not isinstance(stats, dict):
        return
    absolute = _Counts(v.u32_of(stats.get("session_prompt_tokens")),
                       v.u32_of(stats.get("session_completion_tokens")),
                       v.u32_of(stats.get("session_cached_tokens")))
    if not absolute.any():
        return
    session_id = nonblank_str(v.get(meta, "session_id"))
    if session_id is None and capture_session_id is not None:
        session_id = nonblank_str(capture_session_id)
    if session_id is None:
        return
    for _ in range(8):
        try:
            previous_key = usage_store.latest_absolute_spend_key(hub, session_id)
        except (StoreError, OSError, sqlite3.Error):
            return
        prior = parse_absolute(session_id, previous_key) if previous_key is not None else None
        filled = absolute.fill_from(prior[1]) if prior is not None else absolute
        delta = filled.increase_over(prior[1]) if prior is not None else filled
        if not delta.any():
            return
        generation = min(prior[0] + 1, v.U64_MAX) if prior is not None else 1
        usage = usage_store.ProviderUsage(
            "mistral", "mistral", delta.prompt, delta.completion, delta.cache,
            stamp=usage_store.SliceStamp.registered(None, hub_session_id, "mistral"))
        try:
            outcome = usage_store.commit_absolute_spend(hub, session_id, previous_key, usage,
                                                        absolute_key(session_id, generation, filled))
        except (StoreError, OSError, sqlite3.Error):
            return
        if outcome != usage_store.STALE:
            return
