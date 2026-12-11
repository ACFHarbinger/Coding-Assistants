"""Memories: write, update, list, plain search, staleness, tiers (``store/models/memories.rs``).

A record is a dict with the ``MemoryRecord`` fields in Rust order. Writes do what Rust does
and nothing more: no audit row, no event. After a write or an update the memory's vector is
refreshed through the memory worker, best-effort, as Rust's ``let _ = upsert_memory_vector``;
``promote_memory`` writes no vector, as in Rust (``reindex`` fills it in later).
"""

from __future__ import annotations

import uuid

from src.agents.memory.text import tags_from_json
from src.agents.store import memory_vectors
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

COLUMNS = ("id, scope, workspace_path, tier, agent_id, title, body, "
           "tags_json, created_at, updated_at, stale, source_event_id, tool")

SHORT_TERM, EPISODIC, SEMANTIC = "short_term", "episodic", "semantic"
GLOBAL, WORKSPACE = "global", "workspace"

LIST_LIMIT = 200  # list_memories
SEARCH_LIMIT = 100  # search_memories


def parse_tier(value: str) -> str:
    """``MemoryTier::parse``; returns the stored name."""
    if value in ("short_term", "short-term", "short"):
        return SHORT_TERM
    if value in (EPISODIC, SEMANTIC):
        return value
    raise invalid(f"unknown memory tier: {value} (expected one of: short_term, episodic, semantic)")


def parse_scope(value: str) -> str:
    """``MemoryScope::parse``."""
    if value in (GLOBAL, WORKSPACE):
        return value
    raise invalid(f"unknown scope: {value} (expected one of: global, workspace)")


def record(row: tuple) -> dict:
    """A ``memories`` row (``COLUMNS`` order) as a ``MemoryRecord``."""
    return {
        "id": row[0],
        "scope": row[1],
        "workspace_path": row[2],
        "tier": row[3],
        "agent_id": row[4],
        "title": row[5],
        "body": row[6],
        "tags_json": row[7],
        "created_at": row[8],
        "updated_at": row[9],
        "stale": row[10] != 0,
        "source_event_id": row[11],
        "tool": row[12],
    }


def get_memory(hub: Hub, memory_id: str) -> dict | None:
    row = hub.conn.execute(f"SELECT {COLUMNS} FROM memories WHERE id = ?", (memory_id,)).fetchone()
    return None if row is None else record(row)


def _require(hub: Hub, memory_id: str) -> dict:
    found = get_memory(hub, memory_id)
    if found is None:
        raise not_found(memory_id)
    return found


def write_memory(
    hub: Hub,
    tier: str,
    scope: str,
    agent_id: str | None,
    workspace_path: str | None,
    title: str | None,
    body: str,
    tags: list[str],
    source_event_id: str | None = None,
) -> dict:
    """``write_memory_with_source``. ``tier`` and ``scope`` are already parsed."""
    if scope == WORKSPACE and workspace_path is None:
        raise invalid("workspace scope requires --workspace")
    if not trim(body):
        raise invalid("memory body must not be empty")
    memory_id = str(uuid.uuid4())
    now = now_rfc3339()
    hub.conn.execute(
        """
            INSERT INTO memories(
                id, scope, workspace_path, tier, agent_id, title, body,
                tags_json, created_at, updated_at, stale, source_event_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
        (memory_id, scope, workspace_path, tier, agent_id, title, body, to_compact(list(tags)),
         now, now, source_event_id),
    )
    written = _require(hub, memory_id)
    memory_vectors.try_upsert(hub, written["id"], title, body, list(tags))
    return written


def update_memory(hub: Hub, memory_id: str, title: str | None, body: str, tags: list[str] | None) -> dict:
    """``update_memory``: a ``None`` title clears it; ``None`` tags keep the stored ones."""
    now = now_rfc3339()
    if not trim(body):
        raise invalid("memory body must not be empty")
    if tags is not None:
        changed = hub.conn.execute(
            "UPDATE memories SET title = ?, body = ?, tags_json = ?, updated_at = ? WHERE id = ?",
            (title, body, to_compact(list(tags)), now, memory_id),
        ).rowcount
    else:
        changed = hub.conn.execute(
            "UPDATE memories SET title = ?, body = ?, updated_at = ? WHERE id = ?",
            (title, body, now, memory_id),
        ).rowcount
    if changed == 0:
        raise not_found(memory_id)
    updated = _require(hub, memory_id)
    memory_vectors.try_upsert(hub, updated["id"], title, body, tags_from_json(updated["tags_json"]))
    return updated


def list_memories(
    hub: Hub,
    scope: str | None = None,
    tier: str | None = None,
    workspace_path: str | None = None,
    include_stale: bool = False,
) -> list[dict]:
    """Newest first, at most 200."""
    sql = f"""
            SELECT {COLUMNS}
            FROM memories WHERE 1=1
            """
    params: list[object] = []
    if not include_stale:
        sql += " AND stale = 0"
    if scope is not None:
        sql += " AND scope = ?"
        params.append(scope)
    if tier is not None:
        sql += " AND tier = ?"
        params.append(tier)
    if workspace_path is not None:
        sql += " AND workspace_path = ?"
        params.append(workspace_path)
    sql += f" ORDER BY created_at DESC LIMIT {LIST_LIMIT}"
    return [record(row) for row in hub.conn.execute(sql, params)]


def search_memories(hub: Hub, query: str, tool: str | None = None) -> list[dict]:
    """``search_memories_impl``: a ``LIKE %query%`` over body, title and tags, newest first.

    Live rows only; LIKE folds ASCII case only, and ``%`` or ``_`` in the query are wildcards.
    """
    pattern = f"%{trim(query)}%"
    if not trim(query):
        raise invalid("search query must not be empty")
    sql = f"""
            SELECT {COLUMNS}
            FROM memories
            WHERE stale = 0 AND (body LIKE ?1 OR IFNULL(title, '') LIKE ?1 OR tags_json LIKE ?1)
            """
    params: list[object] = [pattern]
    if tool is not None:
        sql += " AND tool = ?2"
        params.append(tool)
    sql += f" ORDER BY created_at DESC LIMIT {SEARCH_LIMIT}"
    return [record(row) for row in hub.conn.execute(sql, params)]


def mark_memory_stale(hub: Hub, memory_id: str, stale: bool) -> None:
    changed = hub.conn.execute(
        "UPDATE memories SET stale = ?, updated_at = ? WHERE id = ?",
        (1 if stale else 0, now_rfc3339(), memory_id),
    ).rowcount
    if changed == 0:
        raise not_found(memory_id)


def delete_memory(hub: Hub, memory_id: str) -> None:
    """Deletes the row; its links cascade. Its vector stays, as in Rust (search skips it)."""
    if hub.conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,)).rowcount == 0:
        raise not_found(memory_id)


_PROMOTIONS = {(SHORT_TERM, EPISODIC), (SHORT_TERM, SEMANTIC), (EPISODIC, SEMANTIC)}


def promote_memory(hub: Hub, memory_id: str, to_tier: str) -> dict:
    """Copy a live memory into a higher tier and mark the source stale (no demotion)."""
    source = _require(hub, memory_id)
    if source["stale"]:
        raise invalid("cannot promote a stale memory")
    from_tier = parse_tier(source["tier"])
    if from_tier == to_tier:
        return source
    if (from_tier, to_tier) not in _PROMOTIONS:
        raise invalid(f"cannot promote {from_tier} → {to_tier}")
    new_id = str(uuid.uuid4())
    now = now_rfc3339()
    title = source["title"] if source["title"] is not None else f"promoted from {from_tier}"
    body = f"{source['body']}\n\n---\n_Promoted from `{from_tier}` (`{memory_id}`) at {now}_\n"
    hub.conn.execute(
        """
            INSERT INTO memories(
                id, scope, workspace_path, tier, agent_id, title, body,
                tags_json, created_at, updated_at, stale, source_event_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
        (new_id, source["scope"], source["workspace_path"], to_tier, source["agent_id"], title, body,
         source["tags_json"], now, now, memory_id),
    )
    mark_memory_stale(hub, memory_id, True)
    return _require(hub, new_id)


def compact_short_term(hub: Hub, keep_newest: int) -> dict:
    """Keep the newest ``keep_newest`` live short-term memories; promote the rest to episodic."""
    short = list_memories(hub, None, SHORT_TERM, None, False)
    if len(short) <= keep_newest:
        return {"examined": len(short), "promoted": 0, "kept": len(short), "skipped": 0}
    kept, to_promote = short[:keep_newest], short[keep_newest:]
    promoted = skipped = 0
    for memory in to_promote:
        try:
            promote_memory(hub, memory["id"], EPISODIC)
            promoted += 1
        except Exception:  # noqa: BLE001 — Rust counts any error as skipped
            skipped += 1
    return {"examined": len(kept) + len(to_promote), "promoted": promoted, "kept": len(kept),
            "skipped": skipped}
