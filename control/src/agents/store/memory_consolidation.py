"""Consolidation's store half: plan clusters, write a summary (``models/consolidation.rs``).

The LLM call between the two lives in ``src.agents.memory.consolidation``.
"""

from __future__ import annotations

from src.agents.memory.text import split_words, tags_from_json, utf8_len
from src.agents.store import memories, memory_links
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub

AUTHOR = "system:consolidation"
TITLE = "Consolidated memory"
RELATION = "consolidated_into"


def _ascii_lower(word: str) -> str:
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in word)


def _words(found: dict) -> list[str]:
    text = f"{found['title'] or ''} {found['body']} {found['tags_json']}"
    return [_ascii_lower(w) for w in split_words(text) if utf8_len(w) > 2]


def _overlap(left: dict, right: dict) -> int:
    """Words of ``right`` (repeats counted) that also occur in ``left``."""
    left_words = set(_words(left))
    return sum(1 for word in _words(right) if word in left_words)


def _same_scope(left: dict, right: dict) -> bool:
    return left["scope"] == right["scope"] and left["workspace_path"] == right["workspace_path"]


def consolidation_clusters(hub: Hub) -> list[list[dict]]:
    """Groups of two or more live short-term memories in one scope that share 2+ words.

    Newest first; each memory joins the first group holding a memory it overlaps with.
    """
    clusters: list[list[dict]] = []
    for found in memories.list_memories(hub, None, memories.SHORT_TERM, None, False):
        for cluster in clusters:
            if any(_same_scope(other, found) and _overlap(other, found) >= 2 for other in cluster):
                cluster.append(found)
                break
        else:
            clusters.append([found])
    return [cluster for cluster in clusters if len(cluster) >= 2]


def apply_consolidation(hub: Hub, cluster: list[dict], summary: str) -> dict:
    """Write the episodic summary, link every source to it, then mark the sources stale."""
    if not cluster:
        raise invalid("empty consolidation cluster")
    first = cluster[0]
    scope = memories.parse_scope(first["scope"])
    tags = sorted({tag for found in cluster for tag in tags_from_json(found["tags_json"])})
    written = memories.write_memory(hub, memories.EPISODIC, scope, AUTHOR, first["workspace_path"],
                                    TITLE, summary, tags)
    for source in cluster:
        memory_links.link_memories(hub, source["id"], written["id"], RELATION, AUTHOR)
        memories.mark_memory_stale(hub, source["id"], True)
    return written
