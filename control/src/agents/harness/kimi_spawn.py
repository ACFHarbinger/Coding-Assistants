"""``harness/kimi_spawn.rs``: only ``kimi_disk_session_id`` so far (lane P8 owns the rest)."""

from __future__ import annotations

from src.agents.store.text import trim


def kimi_disk_session_id(session_id: str) -> str | None:
    """The id Kimi's session directory uses: ``managed-`` stripped; blank and ``pending`` are None."""
    trimmed = trim(session_id)
    if not trimmed or trimmed == "pending":
        return None
    ident = trimmed.removeprefix("managed-")
    return ident or None
