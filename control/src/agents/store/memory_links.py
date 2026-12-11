"""Links between memories, the graph walk, topic view and link suggestions (``memory_links.rs``).

``relation`` is free text (``None`` means plain "related"), so research-graph edges such as
``cites`` or ``contradicts`` need no schema change. Duplicate edges are allowed on purpose.
"""

from __future__ import annotations

import json
import uuid

from src.agents.memory.lowercase import to_lowercase
from src.agents.memory.text import split_words, utf8_len
from src.agents.store import memories
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.text import trim

UNATTRIBUTED_AUTHOR = "unattributed"
AUTO_LINK_AUTHOR = "system:auto-link"
AUTO_ACCEPT_THRESHOLD = 0.35
MIN_SUGGEST_SCORE = 0.15
TAG_WEIGHT = 0.6
TOKEN_WEIGHT = 0.4
STOPWORDS = frozenset({
    "the", "and", "for", "are", "was", "were", "that", "this", "with", "from", "into", "onto",
    "have", "has", "had", "not", "but", "you", "your", "our", "their", "its", "it's", "will",
    "would", "should", "could", "can", "may", "might", "must", "than", "then", "when", "what",
    "which", "who", "whom", "these", "those", "there", "here", "over", "under", "about", "also",
})
LINK_SUGGESTION_MODES = ("off", "suggest", "auto")

_LINK_COLUMNS = "id, from_memory_id, to_memory_id, relation, created_by, created_at"


def parse_link_suggestion_mode(value: str) -> str | None:
    """``LinkSuggestionMode::parse``: ``off``, ``suggest`` or ``auto``; None otherwise."""
    return value if value in LINK_SUGGESTION_MODES else None


def _link(row: tuple) -> dict:
    return {"id": row[0], "from_memory_id": row[1], "to_memory_id": row[2], "relation": row[3],
            "created_by": row[4], "created_at": row[5]}


def get_memory_link(hub: Hub, link_id: str) -> dict | None:
    row = hub.conn.execute(f"SELECT {_LINK_COLUMNS} FROM memory_links WHERE id = ?", (link_id,)).fetchone()
    return None if row is None else _link(row)


def link_memories(hub: Hub, from_memory_id: str, to_memory_id: str, relation: str | None,
                  created_by: str) -> dict:
    """Draw a directed edge between two existing memories."""
    if from_memory_id == to_memory_id:
        raise invalid("a memory cannot be linked to itself")
    for memory_id in (from_memory_id, to_memory_id):
        if memories.get_memory(hub, memory_id) is None:
            raise not_found(memory_id)
    if not trim(created_by):
        raise invalid("created_by must not be empty")
    link_id = str(uuid.uuid4())
    hub.conn.execute(
        """
            INSERT INTO memory_links(id, from_memory_id, to_memory_id, relation, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
        (link_id, from_memory_id, to_memory_id, relation, created_by, now_rfc3339()),
    )
    found = get_memory_link(hub, link_id)
    if found is None:
        raise not_found(link_id)
    return found


def unlink_memories(hub: Hub, link_id: str) -> None:
    if hub.conn.execute("DELETE FROM memory_links WHERE id = ?", (link_id,)).rowcount == 0:
        raise not_found(link_id)


def list_memory_links(hub: Hub, memory_id: str) -> list[dict]:
    """Every link touching the memory, either direction, newest first."""
    rows = hub.conn.execute(
        f"""
            SELECT {_LINK_COLUMNS}
            FROM memory_links
            WHERE from_memory_id = ?1 OR to_memory_id = ?1
            ORDER BY created_at DESC
            """,
        (memory_id,),
    )
    return [_link(row) for row in rows]


def related_memories(hub: Hub, memory_id: str, depth: int) -> list[dict]:
    """Live memories up to ``depth`` hops away, ignoring link direction, newest first."""
    if depth == 0:
        return []
    columns = ", ".join(f"m.{name.strip()}" for name in memories.COLUMNS.split(","))
    rows = hub.conn.execute(
        f"""
            WITH RECURSIVE walk(memory_id, hops) AS (
                SELECT ?1, 0
                UNION
                SELECT
                    CASE WHEN l.from_memory_id = w.memory_id
                         THEN l.to_memory_id ELSE l.from_memory_id END,
                    w.hops + 1
                FROM memory_links l
                JOIN walk w
                  ON l.from_memory_id = w.memory_id OR l.to_memory_id = w.memory_id
                WHERE w.hops < ?2
            )
            SELECT DISTINCT
                {columns}
            FROM memories m
            JOIN walk w ON w.memory_id = m.id
            WHERE w.memory_id != ?1 AND m.stale = 0
            ORDER BY m.created_at DESC
            """,
        (memory_id, depth),
    )
    return [memories.record(row) for row in rows]


def memories_for_topic(hub: Hub, query: str) -> dict[str, list[dict]]:
    """Plain search results grouped by author (``unattributed`` for none), authors sorted."""
    grouped: dict[str, list[dict]] = {}
    for found in memories.search_memories(hub, query):
        key = found["agent_id"] if found["agent_id"] is not None else UNATTRIBUTED_AUTHOR
        grouped.setdefault(key, []).append(found)
    return {key: grouped[key] for key in sorted(grouped)}


def _tokenize(text: str) -> set[str]:
    return {w for w in split_words(to_lowercase(text)) if utf8_len(w) >= 3 and w not in STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    union = len(a | b)
    return 0.0 if union == 0 else len(a & b) / union


def _tags(tags_json: str) -> set[str]:
    try:
        value = json.loads(tags_json)
    except (TypeError, ValueError):
        return set()
    if not isinstance(value, list) or not all(isinstance(t, str) for t in value):
        return set()
    return {to_lowercase(t) for t in value}


def _words(found: dict) -> set[str]:
    return _tokenize(f"{found['title'] or ''} {found['body']}")


def suggest_links_for_memory(hub: Hub, memory_id: str, limit: int) -> list[dict]:
    """Score other live memories on tag and word overlap; best ``limit`` at or above 0.15.

    Read-only. ``reason`` lists shared tags sorted (Rust's order comes from a ``HashSet``) and
    at most five shared words, sorted. Equal scores keep ``list_memories`` order.
    """
    source = memories.get_memory(hub, memory_id)
    if source is None:
        raise not_found(memory_id)
    source_tags = _tags(source["tags_json"])
    source_words = _words(source)
    linked = {end for link in list_memory_links(hub, memory_id)
              for end in (link["from_memory_id"], link["to_memory_id"])}
    scored: list[dict] = []
    for candidate in memories.list_memories(hub, None, None, None, False):
        if candidate["id"] == memory_id or candidate["id"] in linked:
            continue
        candidate_tags = _tags(candidate["tags_json"])
        tag_score = _jaccard(source_tags, candidate_tags)
        candidate_words = _words(candidate)
        token_score = _jaccard(source_words, candidate_words)
        score = TAG_WEIGHT * tag_score + TOKEN_WEIGHT * token_score
        if score < MIN_SUGGEST_SCORE:
            continue
        reasons = []
        if tag_score > 0.0:
            reasons.append("shared tags: " + ", ".join(sorted(source_tags & candidate_tags)))
        if token_score > 0.0:
            reasons.append("shared terms: " + ", ".join(sorted(source_words & candidate_words)[:5]))
        scored.append({"candidate": candidate, "score": score, "reason": "; ".join(reasons)})
    scored.sort(key=lambda item: -item["score"])
    return scored[:limit]


def apply_link_suggestions(hub: Hub, memory_id: str, mode: str, limit: int) -> list[dict]:
    """``off``: nothing. ``suggest``: the candidates. ``auto``: also link those scoring >= 0.35."""
    if mode == "off":
        return []
    suggestions = suggest_links_for_memory(hub, memory_id, limit)
    if mode == "auto":
        for suggestion in suggestions:
            if suggestion["score"] >= AUTO_ACCEPT_THRESHOLD:
                link_memories(hub, memory_id, suggestion["candidate"]["id"], None, AUTO_LINK_AUTHOR)
    return suggestions
