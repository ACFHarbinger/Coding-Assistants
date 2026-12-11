"""Hermes Agent ``--usage-file`` spend (``harness/hermes_spend.rs``).

Each report is one call's own figures, recorded as-is. ``output_tokens`` already includes
reasoning. The key is ``<session>:<stem>:<mtime ns>:<fnv1a64 of bytes>``, so a resumed run with
identical counts is distinct while re-polling an unchanged report is not. A report provider
other than ``hermes`` is the gateway.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.spend.turns import HarnessTurnUsage, managed_or_raw_id, nonblank_str
from src.agents.store.text import trim


@dataclass
class HermesUsageTurn:
    turn: HarnessTurnUsage
    via_gateway: str | None

    def to_json(self) -> dict:
        return {**self.turn.to_json(), "via_gateway": self.via_gateway}


hermes_disk_session_id = managed_or_raw_id


def _safe_session_id(session_id: str) -> str:
    ident = hermes_disk_session_id(session_id)
    if ident is None:
        return ""
    return "".join(c for c in ident if (c.isascii() and c.isalnum()) or c in "_-")


def _belongs(value: object, stem: str, session_id: str) -> bool:
    safe = _safe_session_id(session_id)
    if safe and stem == safe:
        return True
    json_id = nonblank_str(v.get(value, "session_id"))
    if json_id is None:
        return False
    return json_id == trim(session_id) or hermes_disk_session_id(session_id) == json_id


def _json_paths(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    try:
        entries = list(os.scandir(path))
    except OSError:
        return []
    files = [Path(e.path) for e in entries if Path(e.path).is_file() and Path(e.path).suffix == ".json"]
    return sorted(files, key=lambda p: os.fsencode(p))


def _sum(left: int | None, right: int | None) -> int | None:
    if left is None:
        return right
    if right is None:
        return left
    total = left + right
    return total if total <= v.U32_MAX else None  # checked_add


def _report(path: Path, session_id: str | None) -> HermesUsageTurn | None:
    try:
        with open(path, "rb") as handle:
            before = os.fstat(handle.fileno())
            raw = handle.read()
            after = os.fstat(handle.fileno())
    except OSError:
        return None
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
        return None
    if before.st_mtime_ns < 0:
        return None
    try:
        value = v.loads_bytes(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(value, dict):
        return None
    stem = path.stem or "unknown"
    if session_id is not None and not _belongs(value, stem, session_id):
        return None
    prompt = v.u32_of(value.get("input_tokens"))
    completion = v.u32_of(value.get("output_tokens"))
    cache = _sum(v.u32_of(value.get("cache_read_tokens")), v.u32_of(value.get("cache_write_tokens")))
    if prompt is None and completion is None and cache is None:
        return None
    session = nonblank_str(value.get("session_id")) or stem
    provider = nonblank_str(value.get("provider"))
    return HermesUsageTurn(
        HarnessTurnUsage("hermes", "hermes", "", nonblank_str(value.get("model")), prompt, completion,
                         cache, f"{session}:{stem}:{before.st_mtime_ns}:{v.fnv1a64(raw):016x}"),
        provider if provider is not None and provider != "hermes" else None)


def hermes_usage_turns(path: Path, session_id: str | None) -> list[HermesUsageTurn]:
    """One report file, or every ``*.json`` in a directory, kept when it matches ``session_id``."""
    return [r for r in (_report(p, session_id) for p in _json_paths(path)) if r is not None]


def record_hermes_session_usage(hub, hub_session_id: str | None, usage_dir: Path,  # noqa: ANN001
                                session_id: str) -> None:
    from src.agents.providers import usage_store

    for report in hermes_usage_turns(usage_dir, session_id):
        turn = report.turn
        usage = usage_store.ProviderUsage(
            provider=turn.provider, actor_agent=turn.actor_agent, prompt_tokens=turn.prompt_tokens,
            completion_tokens=turn.completion_tokens, cache_tokens=turn.cache_tokens, model=turn.model,
            via_gateway=report.via_gateway,
            stamp=usage_store.SliceStamp.registered(None, hub_session_id, turn.actor_agent))
        if turn.usage_key is not None and trim(turn.usage_key):
            usage_store.record_provider_usage_once(hub, usage, turn.usage_key)
        else:
            usage_store.record_provider_usage(hub, usage)
