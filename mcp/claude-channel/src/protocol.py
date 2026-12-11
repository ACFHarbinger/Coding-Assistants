"""MCP payload shaping for the Channel tools (``crates/claude/src/main/protocol.rs``).

No I/O: tool schemas, and the text and ok/error flag of ``reply`` / ``check_inbox`` results.
A ``ToolResult`` is ``(text, is_error)``.
"""

from __future__ import annotations

from events import ChannelEvent

ToolResult = tuple[str, bool]

NO_NEW_MESSAGES = "No new messages."


def reply_tool_schema() -> dict:
    return {
        "name": "reply",
        "description": "Send a reply back to the Coding-Assistants Hub, routed to the original sender or "
                       "session that reached this Channel.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The reply body."},
                "in_reply_to": {"type": "string", "description": "Hub message id this replies to, if known."},
                "session_id": {"type": "string", "description": "Hub session id to reply within, if known."},
            },
            "required": ["text"],
        },
    }


def check_inbox_tool_schema() -> dict:
    return {
        "name": "check_inbox",
        "description": "Read and ack Hub chat traffic addressed to this session: any wake / task-tagged sends "
                       "that were pushed as `notifications/claude/channel` (returned here too, so nothing is "
                       "lost if this client doesn't surface that notification), followed by quieter plain "
                       "messages and handoffs. Call this whenever you want to catch up; nothing is lost by not "
                       "calling it, it just waits here.",
        "inputSchema": {"type": "object", "properties": {}},
    }


def format_quiet_events(events: list[ChannelEvent]) -> str:
    """One ``[kind] from: body`` line per drained quiet event."""
    if not events:
        return NO_NEW_MESSAGES
    return "\n".join(f"[{e.kind}] {e.from_agent}: {e.body}" for e in events)


def format_disturb_events(events: list[ChannelEvent]) -> list[str]:
    """One tagged line per wake / task-tagged event, with the ids a ``reply`` needs."""
    lines = []
    for event in events:
        tag = "WAKE" if event.kind == "wake" else "GOAL"
        session = event.session_id if event.session_id is not None else "-"
        lines.append(f"⚡ [{tag}] {event.from_agent} (session {session}, msg {event.message_id}): {event.body}")
    return lines


def check_inbox_outcome(quiet: list[ChannelEvent] | str, disturb: list[ChannelEvent]) -> ToolResult:
    """``quiet`` is the fresh drain, or the hub error text; buffered ``disturb`` events go first."""
    if isinstance(quiet, str):
        return f"failed to check inbox: {quiet}", True
    if not quiet and not disturb:
        return NO_NEW_MESSAGES, False
    lines = format_disturb_events(disturb)
    if quiet:
        lines.append(format_quiet_events(quiet))
    return "\n".join(lines), False


def reply_outcome(result: dict | str) -> ToolResult:
    """``result`` is the sent ``MessageRecord``, or the hub error text."""
    if isinstance(result, str):
        return f"failed to relay reply: {result}", True
    return f"relayed to Hub as message {result['id']}", False
