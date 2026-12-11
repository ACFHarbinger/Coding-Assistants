"""Routes Claude's ``reply`` tool output back into the hub (``channels/claude/reply.rs``)."""

from __future__ import annotations

import uuid

import control_path  # noqa: F401  (puts CA control on sys.path)
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.messages import get_message, mark_read, send_message, send_session_message
from src.agents.store.text import trim

from events import CLAUDE_AGENT_ID


def record_channel_reply(hub: Hub, in_reply_to: str | None, session_id: str | None, body: str) -> dict:
    """Send ``body`` from ``claude`` to the sender of ``in_reply_to`` (else ``human``).

    With ``session_id`` it is a session post with its own unique subject
    (``channel:session:<id>:reply:<uuid>``), and Claude's read marker for the session moves
    to now. Returns the ``MessageRecord``.
    """
    if not trim(body):
        raise invalid("Channel reply body must not be empty")
    recipient = "human"
    if in_reply_to is not None:
        original = get_message(hub, in_reply_to)
        if original is not None:
            recipient = original["from_agent"]
    # Each reply gets its own subject: a fixed one collided with itself and the chat view's
    # per-post dedup hid every earlier reply.
    subject = None if session_id is None else f"channel:session:{session_id}:reply:{uuid.uuid4()}"
    if session_id is None:
        return send_message(hub, CLAUDE_AGENT_ID, recipient, "message", body, subject)
    sent = send_session_message(hub, CLAUDE_AGENT_ID, session_id, [recipient], body, subject)
    try:
        mark_read(hub, CLAUDE_AGENT_ID, f"channel:session:{session_id}")
    except Exception:  # noqa: BLE001  (Rust ignores the result: `let _ =`)
        pass
    if not sent:
        raise invalid("Channel reply produced no recipient")
    return sent[0]
