"""Vector work on the server side: semantic and hybrid search, reindex (``embeddings.rs``).

Embedding and the vec0 table live in the memory worker (``src/agents/workers/memory``); this
module asks it over the worker protocol and does the rest with stdlib ``sqlite3``.

Settings, read from the environment of the control process:

* ``CA_MEMORY_MODEL_DIR``: the fastembed cache (or a dir with ``model.onnx``,
  ``tokenizer.json`` and ``tokenizer_config.json``); default ``<data root>/models/fastembed``, where Rust keeps it.
* ``CA_MEMORY_EMBEDDER``: ``minilm`` (default) or ``test-hash`` (tests only: the Rust
  ``cfg(test)`` stub the ``store_memory`` fixtures were recorded with).

Only the local MiniLM provider is ported. Rust's OpenAI override
(``CA_MEMORY_EMBEDDING_PROVIDER=openai`` or ``embedding_provider`` in settings) is not.

Ranking, as Rust, with fixed tie-breaks where Rust has none:

* **Semantic:** vec0 KNN over every row, then live rows that pass the filters, nearest
  first, ``LIMIT max(limit, 1)``, and only then drop similarity <= 0.05. Similarity is
  ``clamp(1 - distance, -1, 1)`` in f32. Equal distances keep vec0's order.
* **Hybrid:** lexical leg = plain search, filtered, first ``2 * limit``; semantic leg =
  semantic search with ``2 * limit``. Each hit scores ``1 / (60 + rank0 + 1)`` per leg, in
  f32, summed. Sorted by score, highest first; **equal scores by body, then id** (Rust leaves
  them in ``HashMap`` order; the golden recorder sorts them by body). Then
  ``max(limit, 1)`` are kept.
"""

from __future__ import annotations

import os
import sys

from src.agents import workers
from src.agents.memory.text import f32, memory_text
from src.agents.store import memories
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.text import trim
from src.shared.errors import JobError

WORKER = "memory"
TIMEOUT = 300.0  # the first call on a hub.db may re-embed every memory
RRF_K = 60.0
MIN_SIMILARITY = f32(0.05)


def embedder_params(hub: Hub) -> dict:
    model_dir = os.environ.get("CA_MEMORY_MODEL_DIR", "").strip()
    return {
        "embedder": os.environ.get("CA_MEMORY_EMBEDDER", "").strip() or "minilm",
        "model_dir": model_dir or str(hub.data_dir / "models" / "fastembed"),
    }


def _db(hub: Hub) -> str:
    return str(hub.data_dir / "hub.db")


def call(hub: Hub, method: str, params: dict) -> object:
    """One memory-worker call with this hub's db and embedder. A worker that cannot start is 503."""
    try:
        return workers.call(WORKER, method, {"db": _db(hub), **embedder_params(hub), **params}, TIMEOUT)
    except OSError as exc:
        raise JobError(f"worker {WORKER} could not start ({type(exc).__name__})", 503) from exc


def upsert_memory_vector(hub: Hub, memory_id: str, title: str | None, body: str, tags: list[str]) -> None:
    call(hub, "upsert", {"memory_id": memory_id, "text": memory_text(title, body, tags)})


def try_upsert(hub: Hub, memory_id: str, title: str | None, body: str, tags: list[str]) -> None:
    """Rust's ``let _ = self.upsert_memory_vector(..)``: a failure leaves the memory without a vector."""
    try:
        upsert_memory_vector(hub, memory_id, title, body, tags)
    except JobError:
        pass


def reindex_memory_vectors(hub: Hub) -> int:
    """Embed every memory that has no vector; returns how many. Worker errors propagate."""
    count = call(hub, "reindex", {})
    if isinstance(count, bool) or not isinstance(count, int):
        raise JobError(f"worker {WORKER} sent a bad reply", 502)
    return count


def _rrf(rank: int) -> float:
    return f32(1.0 / f32(RRF_K + rank + 1.0))


def _passes(record: dict, scope: str | None, tier: str | None, workspace_path: str | None,
            tool: str | None) -> bool:
    return ((scope is None or record["scope"] == scope)
            and (tier is None or record["tier"] == tier)
            and (workspace_path is None or record["workspace_path"] == workspace_path)
            and (tool is None or record["tool"] == tool))


def _records(hub: Hub, ids: list[str]) -> dict[str, dict]:
    found: dict[str, dict] = {}
    unique = list(dict.fromkeys(ids))
    for start in range(0, len(unique), 500):
        chunk = unique[start:start + 500]
        marks = ",".join("?" * len(chunk))
        for row in hub.conn.execute(f"SELECT {memories.COLUMNS} FROM memories WHERE id IN ({marks})", chunk):
            found[row[0]] = memories.record(row)
    return found


def search_memories_semantic(
    hub: Hub,
    query: str,
    limit: int,
    scope: str | None = None,
    tier: str | None = None,
    workspace_path: str | None = None,
    tool: str | None = None,
) -> list[tuple[dict, float]]:
    """``(record, similarity)`` pairs, nearest first. An embedder failure gives no hits."""
    trimmed = trim(query)
    if not trimmed:
        raise invalid("semantic search query must not be empty")
    try:
        vector = workers.call(WORKER, "embed", {"text": trimmed, **embedder_params(hub)}, TIMEOUT)
    except (JobError, OSError) as exc:
        print(f"Semantic search embedding unavailable, returning no vector matches: {exc}", file=sys.stderr)
        return []
    nearest = call(hub, "knn", {"vector": vector})
    if not isinstance(nearest, list):
        raise JobError(f"worker {WORKER} sent a bad reply", 502)
    by_id = _records(hub, [str(pair[0]) for pair in nearest])
    hits: list[tuple[dict, float]] = []
    for memory_id, distance in nearest:
        found = by_id.get(memory_id)
        if found is None or found["stale"] or not _passes(found, scope, tier, workspace_path, tool):
            continue
        hits.append((found, f32(distance)))
    hits.sort(key=lambda hit: hit[1])  # stable: equal distances keep vec0's order
    out: list[tuple[dict, float]] = []
    for found, distance in hits[:max(limit, 1)]:
        similarity = min(max(f32(1.0 - distance), -1.0), 1.0)
        if similarity > MIN_SIMILARITY:
            out.append((found, similarity))
    return out


def search_memories_hybrid(
    hub: Hub,
    query: str,
    limit: int,
    scope: str | None = None,
    tier: str | None = None,
    workspace_path: str | None = None,
    tool: str | None = None,
) -> list[tuple[dict, float]]:
    """Reciprocal Rank Fusion of plain and semantic search (see the module docstring)."""
    trimmed = trim(query)
    if not trimmed:
        raise invalid("hybrid search query must not be empty")
    semantic = search_memories_semantic(hub, trimmed, limit * 2, scope, tier, workspace_path, tool)
    lexical = [m for m in memories.search_memories(hub, trimmed, tool)
               if _passes(m, scope, tier, workspace_path, None)][:limit * 2]
    fused: dict[str, list] = {}
    for rank, found in enumerate(lexical):
        fused[found["id"]] = [found, _rrf(rank)]
    for rank, (found, _similarity) in enumerate(semantic):
        if found["id"] in fused:
            fused[found["id"]][1] = f32(fused[found["id"]][1] + _rrf(rank))
        else:
            fused[found["id"]] = [found, _rrf(rank)]
    ranked = sorted(fused.values(), key=lambda pair: (-pair[1], pair[0]["body"], pair[0]["id"]))
    return [(found, score) for found, score in ranked[:max(limit, 1)]]
