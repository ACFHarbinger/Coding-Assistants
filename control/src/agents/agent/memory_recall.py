"""Shared memories recalled into a role prompt (``agent/memory_recall.rs``).

The search is ``search_memories_for_workspace_recall`` (``store/models/embeddings.rs``). P5's
``store/memory_vectors.py`` has the hybrid search under it but not this 25-line caller, so it is
ported here. ``RECALL`` is the seam: its default raises ``JobError(..., 501)``, which Rust's error
path turns into "Memory recall skipped" and no recall. Control's start hook
(``src.agents.seam_wiring``) installs ``search_memories_for_workspace_recall`` while it serves.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from src.agents.agent.memory_format import RecallHit, fit_to_budget, format_prompt
from src.agents.memory.text import f32_shortest
from src.agents.settings.store import SettingsStore
from src.agents.store import open_hub
from src.agents.store.hub import Hub
from src.shared.errors import JobError

CHAR_BUDGET = 6_000

# (hub, query, limit, workspace_path) -> [(memory record, f32 score)], best first.
WorkspaceRecall = Callable[[Hub, str, int, str], list]


def unported_recall(_hub: Hub, _query: str, _limit: int, _workspace: str) -> list:
    raise JobError("not ported yet: search_memories_for_workspace_recall", 501)


RECALL: WorkspaceRecall = unported_recall


def search_memories_for_workspace_recall(hub: Hub, query: str, limit: int, workspace_path: str) -> list:
    """Global memories plus this workspace's own, best first, at most ``limit`` (at least one).

    One fused ranking over every scope, then other workspaces' records dropped. Two separate
    hybrid searches cannot be merged by score: an RRF score encodes the rank inside its own result
    set. The search is over-fetched (4x, at least 32) so enough candidates survive the filter."""
    from src.agents.store import memory_vectors

    fetch_limit = max(limit, 1)
    ranked = memory_vectors.search_memories_hybrid(hub, query, max(fetch_limit * 4, 32))
    hits = [(record, score) for record, score in ranked
            if record["scope"] == "global"
            or (record["scope"] == "workspace" and record["workspace_path"] == workspace_path)]
    return hits[:fetch_limit]


def _search(task: str, workspace: str) -> tuple[int, list] | None:
    policy = SettingsStore.open().effective(workspace).orchestration
    if not policy.memory_recall_enabled:
        return None
    with open_hub() as hub:
        hits = RECALL(hub, task, policy.memory_recall_limit, workspace)
    return policy.memory_recall_limit, hits


def append_recalled_memories(prompt: list[str], task: str, workspace: str) -> tuple[int, list[dict]] | None:
    """Append the recall block to ``prompt`` and return ``(limit, memories)`` for the event.

    ``memories`` are ``RecalledMemory`` dicts (camelCase keys, as Tauri sent them)."""
    try:
        found = _search(task, workspace)
    except Exception as err:  # noqa: BLE001 — recall never fails the task
        print(f"Memory recall skipped: {err}", file=sys.stderr)
        return None
    if found is None:
        return None
    limit, hits = found
    recalled = fit_to_budget(
        [RecallHit(record["id"], record.get("title"), record["body"], record["scope"], record["tier"], score)
         for record, score in hits],
        CHAR_BUDGET,
    )
    if not recalled:
        return None
    prompt.append("Recalled Shared Memory (workspace and global; relevance-ranked):\n")
    prompt.append(format_prompt(recalled))
    prompt.append("\n\n")
    return limit, [
        {"id": hit.id, "title": hit.title, "body": hit.body, "scope": hit.scope, "tier": hit.tier,
         "score": f32_shortest(hit.score)}
        for hit in recalled
    ]


def recall_event(role: str, workspace: str, limit: int, memories: list[dict]) -> dict:
    """``MemoryRecallEvent`` (topic ``agent-memory-recall``)."""
    return {"role": role, "workspace": workspace, "limit": limit, "memories": memories}
