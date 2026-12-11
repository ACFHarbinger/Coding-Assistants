"""Cumulative per-agent usage counters (``policies/mod.rs``: ``agent_metrics``).

Token counts are estimates unless a provider adapter reports exact values. Each record adds
one provider call.
"""

from __future__ import annotations

from src.agents.store.agents import upsert_agent
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub


def list_agent_metrics(hub: Hub) -> list[dict]:
    rows = hub.conn.execute(
        "SELECT agent_id, lines_written, tokens_used, tokens_cached, provider_calls, output_chars, updated_at"
        " FROM agent_metrics ORDER BY agent_id"
    ).fetchall()
    return [
        {
            "agent_id": r[0],
            "lines_written": r[1],
            "tokens_used": r[2],
            "tokens_cached": r[3],
            "provider_calls": r[4],
            "output_chars": r[5],
            "updated_at": r[6],
        }
        for r in rows
    ]


def record_agent_metrics(
    hub: Hub, agent_id: str, lines_written: int, tokens_used: int, tokens_cached: int, output_chars: int
) -> dict:
    """Add one call's counters to the agent's totals; increments must be >= 0."""
    if any(v < 0 for v in (lines_written, tokens_used, tokens_cached, output_chars)):
        raise invalid("metric increments must be non-negative")
    upsert_agent(hub, agent_id, agent_id)
    hub.conn.execute(
        "INSERT INTO agent_metrics(agent_id, lines_written, tokens_used, tokens_cached, provider_calls,"
        " output_chars, updated_at) VALUES (?, ?, ?, ?, 1, ?, ?)"
        " ON CONFLICT(agent_id) DO UPDATE SET"
        " lines_written = lines_written + excluded.lines_written,"
        " tokens_used = tokens_used + excluded.tokens_used,"
        " tokens_cached = tokens_cached + excluded.tokens_cached,"
        " provider_calls = provider_calls + 1,"
        " output_chars = output_chars + excluded.output_chars,"
        " updated_at = excluded.updated_at",
        (agent_id, lines_written, tokens_used, tokens_cached, output_chars, now_rfc3339()),
    )
    found = next((m for m in list_agent_metrics(hub) if m["agent_id"] == agent_id), None)
    if found is None:
        raise not_found(agent_id)
    return found
