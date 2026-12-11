"""Chat messages (``store/messages/{mod,send,queries,read_markers}.rs`` and the message half of
``wakes.rs``): sends, team and session fan-out, lists, status, broadcast edits, read markers
and the memory references a message carries.

Records are serde-shaped dicts (``MessageRecord``, ``ReadMarker``, ``MemoryRecord``). Errors
are ``StoreError`` with Rust's text. Like rusqlite here, each statement commits on its own.
"""

from __future__ import annotations

import sqlite3
import uuid

from src.agents.store import sync_lock
from src.agents.store.agents import upsert_agent
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.sessions import get_work_session, is_session_member
from src.agents.store.team import list_team_members
from src.agents.store.text import trim

KINDS = ("message", "handoff", "wake", "system")
STATUSES = ("pending", "acked", "done", "cancelled")
LIST_LIMIT = 200
RECIPIENT_SUBJECT_MAX_ATTEMPTS = 8
MEMORY_REF = "[Memory #"

_MESSAGE_COLUMNS = (
    "id, from_agent, to_agent, workspace_path, task_id, kind, status, subject, body, created_at, acked_at"
)
_MESSAGE_FIELDS = tuple(c.strip() for c in _MESSAGE_COLUMNS.split(","))
_MEMORY_COLUMNS = (
    "id, scope, workspace_path, tier, agent_id, title, body, "
    "tags_json, created_at, updated_at, stale, source_event_id, tool"
)
_MEMORY_FIELDS = tuple(c.strip() for c in _MEMORY_COLUMNS.split(","))


def parse_kind(raw: str) -> str:
    """``MessageKind::parse``."""
    if raw not in KINDS:
        raise invalid(f"unknown message kind: {raw}")
    return raw


def parse_status(raw: str) -> str:
    """``MessageStatus::parse``."""
    if raw not in STATUSES:
        raise invalid(f"unknown status: {raw}")
    return raw


def requires_tagged_send(kind: str) -> bool:
    """Wakes must go through ``send_tagged_message`` so enrollment and policy are recorded."""
    return kind == "wake"


def _message(row: tuple) -> dict:
    return dict(zip(_MESSAGE_FIELDS, row))


def get_message(hub: Hub, message_id: str) -> dict | None:
    row = hub.conn.execute(f"SELECT {_MESSAGE_COLUMNS} FROM messages WHERE id = ?", (message_id,)).fetchone()
    return None if row is None else _message(row)


# ---------------------------------------------------------------------------- sends


def send_message(
    hub: Hub,
    from_agent: str,
    to_agent: str,
    kind: str,
    body: str,
    subject: str | None = None,
    workspace_path: str | None = None,
    task_id: str | None = None,
    context_body: str | None = None,
) -> dict:
    """``send_message_with_context``: both agents are upserted, then the row is written pending."""
    sync_lock.ensure_mutable(hub.data_dir)
    if not trim(body):
        raise invalid("message body must not be empty")
    upsert_agent(hub, from_agent, from_agent)
    upsert_agent(hub, to_agent, to_agent)
    message_id = str(uuid.uuid4())
    hub.conn.execute(
        """INSERT INTO messages(
                id, from_agent, to_agent, workspace_path, task_id,
                kind, status, subject, body, created_at, acked_at, context_body
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)""",
        (message_id, from_agent, to_agent, workspace_path, task_id, kind, "pending", subject, body,
         now_rfc3339(), context_body),
    )
    found = get_message(hub, message_id)
    if found is None:
        raise not_found(message_id)
    return found


def send_message_to_team(
    hub: Hub,
    from_agent: str,
    kind: str,
    body: str,
    subject: str | None = None,
    workspace_path: str | None = None,
    task_id: str | None = None,
) -> list[dict]:
    """One row per enrolled member (not the sender, not ``system``), sharing one subject.

    With nobody to send to, one row goes to the literal recipient ``team``.
    """
    subject = subject if subject is not None else f"team:{uuid.uuid4()}"
    recipients = [a["id"] for a in list_team_members(hub) if a["id"] not in (from_agent, "system")]
    if not recipients:
        return [send_message(hub, from_agent, "team", kind, body, subject, workspace_path, task_id)]
    return [send_message(hub, from_agent, r, kind, body, subject, workspace_path, task_id) for r in recipients]


def reserve_recipient_subject(hub: Hub, base_subject: str, session_id: str | None, recipients: list[str]) -> str:
    """Record one fan-out's recipient set under its subject; a taken subject gets ``:<uuid>``.

    The insert is the reservation, so two concurrent sends never share a row (C14.9).
    """
    recipient_ids_json = to_compact(list(recipients))
    subject = base_subject
    for _ in range(RECIPIENT_SUBJECT_MAX_ATTEMPTS):
        try:
            hub.conn.execute(
                "INSERT INTO message_recipient_sets(subject, session_id, recipient_ids_json, created_at)"
                " VALUES (?, ?, ?, ?)",
                (subject, session_id, recipient_ids_json, now_rfc3339()),
            )
            return subject
        except sqlite3.IntegrityError:
            subject = f"{base_subject}:{uuid.uuid4()}"
    raise invalid(f"could not record a distinct recipient set for subject {base_subject}")


def send_session_message(
    hub: Hub,
    from_agent: str,
    session_id: str,
    to: list[str],
    body: str,
    subject: str | None = None,
    workspace_path: str | None = None,
    task_id: str | None = None,
) -> list[dict]:
    """An untagged work-session post to named members of that session (C10)."""
    if not trim(body):
        raise invalid("message body must not be empty")
    if get_work_session(hub, session_id) is None:
        raise not_found(f"work session {session_id} does not exist")
    recipients: list[str] = []
    for agent_id in to:
        if agent_id not in ("system", from_agent) and agent_id not in recipients:
            if not is_session_member(hub, session_id, agent_id):
                raise invalid(f"recipient {agent_id} is not a member of work session {session_id}")
            recipients.append(agent_id)
    if not recipients:
        raise invalid("session message requires at least one recipient")
    if subject is None:
        subject = f"channel:session:{session_id}:{uuid.uuid4()}"
    subject = reserve_recipient_subject(hub, subject, session_id, recipients)
    return [
        send_message(hub, from_agent, r, "message", body, subject, workspace_path, task_id) for r in recipients
    ]


# ---------------------------------------------------------------------------- reads


def list_messages(hub: Hub, to_agent: str | None = None, status: str | None = None) -> list[dict]:
    """Newest first, at most 200."""
    sql = f"SELECT {_MESSAGE_COLUMNS} FROM messages WHERE 1=1"
    params: list[str] = []
    if to_agent is not None:
        sql += " AND to_agent = ?"
        params.append(to_agent)
    if status is not None:
        sql += " AND status = ?"
        params.append(status)
    sql += f" ORDER BY created_at DESC LIMIT {LIST_LIMIT}"
    return [_message(row) for row in hub.conn.execute(sql, params)]


def list_channel_messages(hub: Hub, channel: str, limit: int) -> list[dict]:
    """``channel:<name>`` posts and ``channel:<name>:...`` threads, newest first; limit 1..=200."""
    trimmed = trim(channel)
    name = trimmed[len("channel:"):] if trimmed.startswith("channel:") else trimmed
    if not name:
        raise invalid("channel must not be empty")
    subject = f"channel:{name}"
    rows = hub.conn.execute(
        f"""SELECT {_MESSAGE_COLUMNS}
            FROM messages
            WHERE subject = ? OR subject LIKE ?
            ORDER BY created_at DESC
            LIMIT ?""",
        (subject, f"{subject}:%", min(max(limit, 1), LIST_LIMIT)),
    )
    return [_message(row) for row in rows]


def poll_messages(hub: Hub, to_agent: str, mark_acked: bool = True) -> list[dict]:
    """An agent's pending messages; with ``mark_acked`` they are acked and returned acked."""
    pending = list_messages(hub, to_agent, "pending")
    if not mark_acked:
        return pending
    now = now_rfc3339()
    for message in pending:
        hub.conn.execute(
            "UPDATE messages SET status = ?, acked_at = ? WHERE id = ?", ("acked", now, message["id"])
        )
    return [m for m in (get_message(hub, p["id"]) for p in pending) if m is not None]


# ---------------------------------------------------------------------------- status and edits


def set_message_status(hub: Hub, message_id: str, status: str) -> dict:
    """``acked`` and ``done`` stamp ``acked_at``; other statuses keep the old stamp."""
    acked = now_rfc3339() if status in ("acked", "done") else None
    changed = hub.conn.execute(
        "UPDATE messages SET status = ?, acked_at = COALESCE(?, acked_at) WHERE id = ?",
        (status, acked, message_id),
    ).rowcount
    found = get_message(hub, message_id) if changed else None
    if found is None:
        raise not_found(message_id)
    return found


def update_message_body(hub: Hub, message_id: str, body: str) -> dict:
    if not trim(body):
        raise invalid("message body must not be empty")
    changed = hub.conn.execute("UPDATE messages SET body = ? WHERE id = ?", (body, message_id)).rowcount
    found = get_message(hub, message_id) if changed else None
    if found is None:
        raise not_found(message_id)
    return found


def delete_message(hub: Hub, message_id: str) -> None:
    """Soft delete: the row is cancelled, not removed."""
    if hub.conn.execute("UPDATE messages SET status = ? WHERE id = ?", ("cancelled", message_id)).rowcount == 0:
        raise not_found(message_id)


def _created_second(created_at: str) -> str:
    """``created_at.get(..19).unwrap_or(&created_at)`` (bytes, on a char boundary)."""
    raw = created_at.encode("utf-8")
    if len(raw) < 19:
        return created_at
    try:
        return raw[:19].decode("utf-8")
    except UnicodeDecodeError:
        return created_at


def broadcast_group_ids(hub: Hub, message_id: str) -> list[str]:
    """Every copy of one broadcast.

    A subject with two or more colons (``team:<uuid>``, ``channel:general:standup``) groups by
    exact subject; otherwise copies share sender, body, subject and ``created_at`` second.
    """
    anchor = get_message(hub, message_id)
    if anchor is None:
        raise not_found(message_id)
    subject = anchor["subject"]
    if subject is not None and subject.count(":") >= 2:
        return [r[0] for r in hub.conn.execute("SELECT id FROM messages WHERE subject = ?", (subject,))]
    rows = hub.conn.execute(
        """SELECT id FROM messages
            WHERE from_agent = ? AND body = ?
              AND subject IS ?
              AND substr(created_at, 1, 19) = ?""",
        (anchor["from_agent"], anchor["body"], subject, _created_second(anchor["created_at"])),
    )
    return [r[0] for r in rows]


def update_broadcast(hub: Hub, message_id: str, body: str) -> list[dict]:
    """Edit every copy of a team or channel broadcast (CA-106)."""
    if not trim(body):
        raise invalid("message body must not be empty")
    return [update_message_body(hub, i, body) for i in broadcast_group_ids(hub, message_id)]


def delete_broadcast(hub: Hub, message_id: str) -> int:
    """Cancel every copy of a broadcast; returns how many rows."""
    ids = broadcast_group_ids(hub, message_id)
    for i in ids:
        delete_message(hub, i)
    return len(ids)


# ---------------------------------------------------------------------------- read markers


def mark_read(hub: Hub, agent_id: str, scope: str, at: str | None = None) -> dict:
    """Record that ``agent_id`` read ``scope`` as of ``at`` (now). A marker only moves forward."""
    if not trim(agent_id) or not trim(scope):
        raise invalid("mark_read requires a non-empty agent_id and scope")
    hub.conn.execute(
        """INSERT INTO read_markers(agent_id, scope, last_read_at)
            VALUES (?, ?, ?)
            ON CONFLICT(agent_id, scope) DO UPDATE SET
                last_read_at = excluded.last_read_at
            WHERE excluded.last_read_at > read_markers.last_read_at""",
        (agent_id, scope, at if at is not None else now_rfc3339()),
    )
    row = hub.conn.execute(
        "SELECT agent_id, scope, last_read_at FROM read_markers WHERE agent_id = ? AND scope = ?",
        (agent_id, scope),
    ).fetchone()
    return {"agent_id": row[0], "scope": row[1], "last_read_at": row[2]}


def list_read_markers(hub: Hub, scope: str) -> list[dict]:
    rows = hub.conn.execute(
        "SELECT agent_id, scope, last_read_at FROM read_markers WHERE scope = ? ORDER BY agent_id", (scope,)
    )
    return [{"agent_id": r[0], "scope": r[1], "last_read_at": r[2]} for r in rows]


# ---------------------------------------------------------------------------- memory references


def parse_memory_references(body: str) -> list[str]:
    """The ids in ``[Memory #<id>]`` markers: a full UUID or a hex prefix, each once, in order."""
    references: list[str] = []
    remaining = body
    while (start := remaining.find(MEMORY_REF)) != -1:
        after = remaining[start + len(MEMORY_REF):]
        end = after.find("]")
        if end == -1:
            break
        candidate = after[:end]
        if (
            candidate
            and len(candidate) <= 36
            and all(c in "0123456789abcdefABCDEF-" for c in candidate)
            and candidate not in references
        ):
            references.append(candidate)
        remaining = after[end + 1:]
    return references


def _memory(row: tuple) -> dict:
    record = dict(zip(_MEMORY_FIELDS, row))
    record["stale"] = record["stale"] != 0
    return record


def _borrowed_get_memory(hub: Hub, memory_id: str) -> dict | None:
    """``get_memory`` (lane P5 owns memories)."""
    row = hub.conn.execute(f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE id = ?", (memory_id,)).fetchone()
    return None if row is None else _memory(row)


def list_message_memories(hub: Hub, message_id: str) -> list[dict]:
    """The memories a message references. A prefix resolves only when it matches one memory."""
    message = get_message(hub, message_id)
    if message is None:
        raise not_found(message_id)
    resolved: list[dict] = []
    for reference in parse_memory_references(message["body"]):
        exact = _borrowed_get_memory(hub, reference)
        if exact is not None:
            resolved.append(exact)
            continue
        matches = hub.conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE id LIKE ? ORDER BY id ASC LIMIT 2",
            (f"{reference}%",),
        ).fetchall()
        if len(matches) == 1:
            resolved.append(_memory(matches[0]))
    return resolved
