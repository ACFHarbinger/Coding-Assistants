"""Harness captures in the hub (``crates/hub/src/store/agents/capture.rs``).

A capture is a message from a harness into a session transcript (or the team feed), plus a
``harness_captures`` row keyed by a SHA-256 of ``harness\\0agent\\0session\\0body``. Polling the
same text again writes nothing, so capture is safe to repeat.
"""

from __future__ import annotations

import hashlib
import uuid

from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.messages import send_message
from src.agents.store.text import trim


def content_hash(harness: str, agent_id: str, session_id: str | None, body: str) -> str:
    """``harness_capture_content_hash``."""
    text = f"{harness}\0{agent_id}\0{session_id or ''}\0{body}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_harness_capture(hub: Hub, harness: str, agent_id: str, session_id: str | None, body: str,
                           workspace_path: str | None) -> dict | None:
    """Post ``body`` as a message from ``agent_id`` unless this exact capture was seen before.

    With a session the message goes to ``session:<id>`` with its own
    ``channel:session:<id>:capture:<uuid>`` subject; without one it goes to ``team``.
    Returns the ``MessageRecord``, or ``None`` for a repeat.
    """
    if not trim(harness) or not trim(agent_id):
        raise invalid("harness capture requires harness and agent_id")
    if not trim(body):
        raise invalid("harness capture body must not be empty")
    digest = content_hash(harness, agent_id, session_id, body)
    seen = hub.conn.execute(
        """SELECT id FROM harness_captures
           WHERE harness = ? AND agent_id = ? AND IFNULL(session_id, '') = IFNULL(?, '')
             AND content_hash = ?""",
        (harness, agent_id, session_id, digest)).fetchone()
    if seen is not None:
        return None
    subject = None if session_id is None else f"channel:session:{session_id}:capture:{uuid.uuid4()}"
    to_agent = "team" if session_id is None else f"session:{session_id}"
    message = send_message(hub, agent_id, to_agent, "message", body, subject, workspace_path, None)
    hub.conn.execute(
        """INSERT INTO harness_captures(
               id, harness, agent_id, session_id, content_hash, message_id, body, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (str(uuid.uuid4()), harness, agent_id, session_id, digest, message["id"], body, now_rfc3339()))
    return message


def mark_harness_capture_seen(hub: Hub, harness: str, agent_id: str, session_id: str | None, body: str,
                              message_id: str | None) -> None:
    """Record ``body`` as already captured without posting it (content delivered another way)."""
    hub.conn.execute(
        """INSERT OR IGNORE INTO harness_captures(
               id, harness, agent_id, session_id, content_hash, message_id, body, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (str(uuid.uuid4()), harness, agent_id, session_id,
         content_hash(harness, agent_id, session_id, body), message_id, body, now_rfc3339()))
