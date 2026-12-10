"""Agent records (``store/agents/mod.rs``, ``profile.rs``, ``role.rs``, ``register.rs``).

Each function takes an open ``Hub`` and returns serde-shaped dicts (``AgentRecord`` field
order). Errors are ``StoreError`` with Rust's text.
"""

from __future__ import annotations

import re

from src.agents.store.audit import record_settings_audit_event
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import string_text, to_compact
from src.agents.store.oversight import effective_oversight_roles
from src.agents.store.text import eq_ignore_ascii_case, trim

MAX_NAME_CHARS = 64
MAX_AGENT_ID_LEN = 64
_SEGMENT = re.compile(r"[a-z0-9][a-z0-9._-]*")

_UPSERT_AGENT = """INSERT INTO agents (id, display_name, created_at, custom_display_name)
             VALUES (:id, :name, :now, 0)
             ON CONFLICT(id) DO UPDATE SET
                display_name = CASE
                    WHEN agents.custom_display_name = 1 THEN agents.display_name
                    WHEN :name = agents.id THEN agents.display_name
                    WHEN agents.display_name = agents.id THEN :name
                    ELSE :name
                END"""

_UPSERT_CARD = """INSERT INTO agents (id, display_name, created_at, card_json, custom_display_name)
             VALUES (:id, :name, :now, :card, 0)
             ON CONFLICT(id) DO UPDATE SET
                display_name = CASE
                    WHEN agents.custom_display_name = 1 THEN agents.display_name
                    ELSE :name
                END,
                card_json = :card"""

_LIST = (
    "SELECT id, display_name, created_at, card_json, team_member, avatar_attachment_id, role, "
    "custom_display_name, animated_avatar, vtuber_character, oversight_role "
    "FROM agents ORDER BY id ASC"
)


def upsert_agent(hub: Hub, agent_id: str, display_name: str) -> None:
    """Create an agent, or refresh its name unless the owner renamed it (``upsert_agent``)."""
    hub.conn.execute(_UPSERT_AGENT, {"id": agent_id, "name": display_name, "now": now_rfc3339()})


def agent_card(value: object) -> dict:
    """``AgentCard`` from its serde JSON shape, refusing what serde would refuse."""
    if not isinstance(value, dict):
        raise invalid("card must be an object")
    for key in ("name", "description"):
        if key not in value:
            raise invalid(f"card: missing field `{key}`")
        if not isinstance(value[key], str):
            raise invalid(f"card.{key} must be a string")
    specs = value.get("specializations", [])
    if not isinstance(specs, list) or not all(isinstance(s, str) for s in specs):
        raise invalid("card.specializations must be a list of strings")
    output_format = value.get("output_format")
    if output_format is not None and not isinstance(output_format, str):
        raise invalid("card.output_format must be a string or null")
    return {
        "name": value["name"],
        "description": value["description"],
        "specializations": list(specs),
        "input_schema": value.get("input_schema"),
        "output_format": output_format,
    }


def agent_card_json(card: dict) -> str:
    """``serde_json::to_string(&AgentCard)``: struct field order, compact."""
    fields = ("name", "description", "specializations", "input_schema", "output_format")
    return "{" + ",".join(f"{string_text(k)}:{to_compact(card[k])}" for k in fields) + "}"


def upsert_agent_card(hub: Hub, agent_id: str, card: dict) -> None:
    """Store an agent's card; its name becomes the display name unless the owner renamed it."""
    card = agent_card(card)
    hub.conn.execute(
        _UPSERT_CARD,
        {"id": agent_id, "name": card["name"], "now": now_rfc3339(), "card": agent_card_json(card)},
    )


def list_agents(hub: Hub) -> list[dict]:
    rows = hub.conn.execute(_LIST).fetchall()
    effective = effective_oversight_roles(hub, [r[0] for r in rows])
    return [
        {
            "id": r[0],
            "display_name": r[1],
            "created_at": r[2],
            "card_json": r[3],
            "team_member": bool(r[4]),
            "avatar_attachment_id": r[5],
            "role": r[6],
            "oversight_role": r[10],
            "effective_oversight_role": effective[r[0]],
            "custom_display_name": bool(r[7] or 0),
            "animated_avatar": bool(r[8] or 0),
            "vtuber_character": r[9],
        }
        for r in rows
    ]


def get_agent(hub: Hub, agent_id: str) -> dict:
    found = next((a for a in list_agents(hub) if a["id"] == agent_id), None)
    if found is None:
        raise not_found(agent_id)
    return found


def _clean_display_name(display_name: str) -> str:
    trimmed = trim(display_name)
    if not trimmed:
        raise invalid("display name cannot be empty")
    if len(trimmed) > MAX_NAME_CHARS:
        raise invalid("display name exceeds maximum length of 64 characters")
    return trimmed


def set_agent_display_name(hub: Hub, agent_id: str, display_name: str) -> dict:
    """Rename any roster identity and audit it (``set_agent_display_name``).

    Names are unique ignoring ASCII case. An unchanged name is a no-op without an audit row.
    As in Rust, the rename is stored before the audit row, so a sync lock refuses the call
    after the name has already changed.
    """
    trimmed = _clean_display_name(display_name)
    agents = list_agents(hub)
    current = next((a for a in agents if a["id"] == agent_id), None)
    if current is None:
        raise not_found(agent_id)
    collision = next(
        (a for a in agents if a["id"] != agent_id and eq_ignore_ascii_case(a["display_name"], trimmed)),
        None,
    )
    if collision is not None:
        raise invalid(f"display name '{trimmed}' is already in use by agent '{collision['id']}'")
    if current["display_name"] == trimmed:
        return current
    old_name = current["display_name"]
    hub.conn.execute(
        "UPDATE agents SET display_name = ?, custom_display_name = 1 WHERE id = ?", (trimmed, agent_id)
    )
    record_settings_audit_event(hub, f"agent.{agent_id}.display_name", agent_id, f"rename:{old_name}->{trimmed}")
    return get_agent(hub, agent_id)


def set_agent_role(hub: Hub, agent_id: str, role: str | None) -> dict:
    """Set or clear an agent's team role label and audit it (``set_agent_role``).

    ``None`` or blank clears it; otherwise it is trimmed and at most 64 characters.
    """
    cleaned: str | None = None
    if role is not None:
        cleaned = trim(role) or None
        if cleaned is not None and len(cleaned) > MAX_NAME_CHARS:
            raise invalid("team role exceeds maximum length of 64 characters")
    current = next((a for a in list_agents(hub) if a["id"] == agent_id), None)
    if current is None:
        raise not_found(agent_id)
    if current["role"] == cleaned:
        return current
    old_role = current["role"] if current["role"] is not None else "<none>"
    hub.conn.execute("UPDATE agents SET role = ? WHERE id = ?", (cleaned, agent_id))
    action = f"set_role:{old_role}->{cleaned}" if cleaned is not None else f"clear_role:{old_role}"
    record_settings_audit_event(hub, f"agent.{agent_id}.role", agent_id, action)
    return get_agent(hub, agent_id)


def validate_agent_id(agent_id: str) -> None:
    """``<name>`` or ``<team>/<name>``; each segment ``[a-z0-9][a-z0-9._-]*``."""
    if not agent_id or len(agent_id) > MAX_AGENT_ID_LEN:
        raise invalid(f"agent id must be 1-{MAX_AGENT_ID_LEN} characters")
    segments = agent_id.split("/")
    if len(segments) > 2:
        raise invalid("agent id may contain at most one '/' (<team>/<name>)")
    for segment in segments:
        if not _SEGMENT.fullmatch(segment):
            raise invalid(
                f"agent id '{agent_id}' must use lowercase letters, digits, '.', '_' or '-' in each segment"
            )


def register_agent(hub: Hub, agent_id: str, display_name: str) -> dict:
    """Register a new identity with a fixed name (``register_agent``); idempotent."""
    validate_agent_id(agent_id)
    trimmed = _clean_display_name(display_name)
    agents = list_agents(hub)
    existing = next((a for a in agents if a["id"] == agent_id), None)
    if existing is not None:
        if existing["display_name"] == trimmed:
            return existing
        raise invalid(f"agent '{agent_id}' is already registered as '{existing['display_name']}'")
    collision = next((a for a in agents if eq_ignore_ascii_case(a["display_name"], trimmed)), None)
    if collision is not None:
        raise invalid(f"display name '{trimmed}' is already in use by agent '{collision['id']}'")
    hub.conn.execute(
        "INSERT INTO agents (id, display_name, created_at, custom_display_name) VALUES (?, ?, ?, 1)",
        (agent_id, trimmed, now_rfc3339()),
    )
    record_settings_audit_event(hub, f"agent.{agent_id}.register", agent_id, f"register:{trimmed}")
    return get_agent(hub, agent_id)
