"""``harness/hermes_spawn.rs``: only ``hermes_disk_session_id`` so far (lane P8 owns the rest)."""

from __future__ import annotations

from src.agents.store.text import trim


def hermes_disk_session_id(session_id: str) -> str | None:
    """The id Hermes files its usage under: ``managed-`` stripped; blank and ``pending`` are None."""
    trimmed = trim(session_id)
    if not trimmed or trimmed == "pending":
        return None
    ident = trimmed.removeprefix("managed-")
    return ident or None
