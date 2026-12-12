"""Chat channels (``store/agents/mod.rs``: ``list_channels``, ``create_channel``,
``delete_channel``; ``store/mod.rs``: ``slug_channel_id``).

Built-in channels are seeded on open (``seed.seed_default_channels``) and cannot be created
or deleted. A deleted custom channel keeps its row; creating it again revives it.
"""

from __future__ import annotations

from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.seed import BUILTIN_CHANNELS, seed_default_channels
from src.agents.store.text import trim

MAX_SLUG_BYTES = 40
_BUILTIN_IDS = tuple(channel_id for channel_id, _topic in BUILTIN_CHANNELS)
_ASCII_ALNUM = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


def slug_channel_id(name: str) -> str:
    """Lower-case ASCII letters and digits; runs of space, ``-`` and ``_`` become one ``-``."""
    text = trim(name).lstrip("#")
    slug: list[str] = []
    last_dash = False
    for ch in text:
        if ch in _ASCII_ALNUM:
            last_dash = False
            slug.append(ch.lower())
        elif ch in " -_" and not last_dash and slug:
            last_dash = True
            slug.append("-")
    if slug and slug[-1] == "-":
        slug.pop()
    if not slug or len(slug) > MAX_SLUG_BYTES:
        raise invalid("channel name must be 1–40 letters, numbers, or hyphens")
    return "".join(slug)


def list_channels(hub: Hub) -> list[dict]:
    """Built-ins first, then by age."""
    seed_default_channels(hub)
    rows = hub.conn.execute(
        """SELECT id, name, topic, builtin, created_at FROM chat_channels
             WHERE deleted_at IS NULL
             ORDER BY builtin DESC, created_at ASC, id ASC"""
    )
    return [
        {"id": r[0], "name": r[1], "topic": r[2], "builtin": r[3] != 0, "created_at": r[4]} for r in rows
    ]


def create_channel(hub: Hub, name: str, topic: str | None = None) -> dict:
    channel_id = slug_channel_id(name)
    if channel_id in _BUILTIN_IDS:
        raise invalid(f"#{channel_id} is a built-in channel and already exists")
    if channel_id.startswith("session-") or channel_id.startswith("dm-"):
        raise invalid("channel names cannot start with session or dm")
    existing = hub.conn.execute("SELECT deleted_at FROM chat_channels WHERE id = ?", (channel_id,)).fetchone()
    now = now_rfc3339()
    display = f"#{channel_id}"
    if topic is not None:
        topic = trim(topic) or None
    if existing is not None and existing[0] is None:
        raise invalid(f"#{channel_id} already exists")
    if existing is not None:
        hub.conn.execute(
            "UPDATE chat_channels SET name = ?, topic = ?, deleted_at = NULL, created_at = ? WHERE id = ?",
            (display, topic, now, channel_id),
        )
    else:
        hub.conn.execute(
            "INSERT INTO chat_channels(id, name, topic, builtin, created_at, deleted_at) VALUES (?, ?, ?, 0, ?, NULL)",
            (channel_id, display, topic, now),
        )
    found = next((c for c in list_channels(hub) if c["id"] == channel_id), None)
    if found is None:
        raise not_found(channel_id)
    return found


def delete_channel(hub: Hub, channel_id: str) -> None:
    """Mark a custom channel deleted; ``channel_id`` is slugged first, as a name would be."""
    channel_id = slug_channel_id(channel_id)
    if channel_id in _BUILTIN_IDS:
        raise invalid("built-in channels cannot be deleted")
    changed = hub.conn.execute(
        "UPDATE chat_channels SET deleted_at = ? WHERE id = ? AND builtin = 0 AND deleted_at IS NULL",
        (now_rfc3339(), channel_id),
    ).rowcount
    if changed == 0:
        raise not_found(channel_id)
