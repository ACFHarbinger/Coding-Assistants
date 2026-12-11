"""Agent profile images (``crates/hub/src/store/agents/avatar.rs``).

An avatar is an attachment (``store/attachments.py``) that ``agents.avatar_attachment_id``
points at. Any caller may set any agent's avatar, as in Rust. Clearing drops the pointer
only; the attachment file stays, as attachments are never hard-deleted.
"""

from __future__ import annotations

from src.agents.store import agents, attachments
from src.agents.store.errors import not_found
from src.agents.store.hub import Hub


def set_agent_avatar(hub: Hub, agent_id: str, filename: str, mime: str, data: bytes) -> dict:
    """Store ``data`` as an attachment and point the agent at it; the updated ``AgentRecord``."""
    if not any(agent["id"] == agent_id for agent in agents.list_agents(hub)):
        raise not_found(agent_id)
    attachment = attachments.save_attachment(hub, filename, mime, data)
    hub.conn.execute("UPDATE agents SET avatar_attachment_id = ? WHERE id = ?", (attachment["id"], agent_id))
    return agents.get_agent(hub, agent_id)


def clear_agent_avatar(hub: Hub, agent_id: str) -> dict:
    """Null the agent's avatar pointer; ``not found: <id>`` for an unknown agent."""
    updated = hub.conn.execute("UPDATE agents SET avatar_attachment_id = NULL WHERE id = ?", (agent_id,)).rowcount
    if updated == 0:
        raise not_found(agent_id)
    return agents.get_agent(hub, agent_id)
