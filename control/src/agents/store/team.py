"""The standing team roster (``store/agents/mod.rs``: ``list_team_members``, ``set_team_member``;
``store/messages/mod.rs``: ``is_team_member``)."""

from __future__ import annotations

from src.agents.store.agents import list_agents
from src.agents.store.errors import not_found
from src.agents.store.hub import Hub


def list_team_members(hub: Hub) -> list[dict]:
    """Enrolled agents, as ``AgentRecord``s in id order."""
    return [agent for agent in list_agents(hub) if agent["team_member"]]


def set_team_member(hub: Hub, agent_id: str, enrolled: bool) -> dict:
    """Enroll or drop a known agent; an unknown id is not found."""
    changed = hub.conn.execute(
        "UPDATE agents SET team_member = ? WHERE id = ?", (1 if enrolled else 0, agent_id)
    ).rowcount
    if changed == 0:
        raise not_found(agent_id)
    found = next((a for a in list_agents(hub) if a["id"] == agent_id), None)
    if found is None:
        raise not_found(agent_id)
    return found


def is_team_member(hub: Hub, agent_id: str) -> bool:
    row = hub.conn.execute("SELECT team_member FROM agents WHERE id = ?", (agent_id,)).fetchone()
    return row is not None and row[0] != 0
