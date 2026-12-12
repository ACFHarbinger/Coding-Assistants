"""Episodic vectors: embeddings from the memory worker, vector and hybrid search.

Embedding uses only the memory worker's ``embed`` method (``workers/memory``), with the
embedder the memory family uses (``CA_MEMORY_EMBEDDER``, ``CA_MEMORY_MODEL_DIR``). The worker's
other methods migrate whatever ``db`` they are given, so they are never pointed at episodic.db.
The vectors are stored here as 384 little-endian f32 and compared in Python (cosine over every
stored vector; fine for phase 1, an ANN index is later work).

* ``fill``: embed events that have no vector for the current embedder, lowest id first.
  Text is ``title``, a blank line and ``body``. Events with blank text get no vector.
* ``search``: mode ``fts`` (the default), ``vector`` or ``hybrid``. Hybrid is Reciprocal Rank
  Fusion (k = 60) of the first ``2 * limit`` FTS hits and vector hits; equal scores go by id.
  When the embedder is unavailable, vector hits are empty and hybrid is FTS alone.
"""

from __future__ import annotations

import math
import sqlite3
import struct
import sys
from types import SimpleNamespace

from src.agents import paths, workers
from src.agents.episodic import store
from src.agents.memory import VECTOR_DIMENSIONS
from src.agents.store import memory_vectors
from src.shared.errors import JobError

WORKER = memory_vectors.WORKER
TIMEOUT = 300.0
RRF_K = 60.0
MIN_SIMILARITY = 0.05
MODES = ("fts", "vector", "hybrid")
_PACK = struct.Struct(f"<{VECTOR_DIMENSIONS}f")


def embedder_params() -> dict:
    """The memory family's embedder settings for this data root."""
    return memory_vectors.embedder_params(SimpleNamespace(data_dir=paths.data_root()))  # type: ignore[arg-type]


def embed(text: str, params: dict | None = None) -> list[float]:
    """One embedding from the memory worker. A worker that cannot start is 503."""
    try:
        vector = workers.call(WORKER, "embed", {"text": text, **(params or embedder_params())}, TIMEOUT)
    except OSError as exc:
        raise JobError(f"worker {WORKER} could not start ({type(exc).__name__})", 503) from exc
    if (not isinstance(vector, list) or len(vector) != VECTOR_DIMENSIONS
            or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in vector)):
        raise JobError(f"worker {WORKER} sent a bad reply", 502)
    return [float(x) for x in vector]


def pack(vector: list[float]) -> bytes:
    return _PACK.pack(*vector)


def unpack(blob: bytes) -> tuple[float, ...]:
    return _PACK.unpack(blob)


def event_text(title: str | None, body: str) -> str:
    return f"{title}\n\n{body}" if title and title.strip() else body


def fill(conn: sqlite3.Connection, max_events: int | None = None) -> dict:
    """Embed events without a vector for the current embedder; returns the counts."""
    params = embedder_params()
    model = params["embedder"]
    rows = conn.execute(
        """SELECT e.id, e.title, e.body FROM events e
           WHERE NOT EXISTS (SELECT 1 FROM vectors v WHERE v.event_id = e.id AND v.model = ?)
           ORDER BY e.id""", (model,)).fetchall()
    added = blank = 0
    more = False
    for event_id, title, body in rows:
        text = event_text(title, body)
        if not text.strip():
            blank += 1
            continue
        if max_events is not None and added >= max_events:
            more = True
            break
        vector = embed(text, params)
        conn.execute("""INSERT INTO vectors(event_id, model, vector) SELECT ?, ?, ?
                        WHERE NOT EXISTS (SELECT 1 FROM vectors WHERE event_id = ? AND model = ?)""",
                     (event_id, model, pack(vector), event_id, model))
        added += 1
    return {"model": model, "added": added, "blank": blank, "more": more}


def _cosine(a: tuple[float, ...] | list[float], b: tuple[float, ...] | list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm > 1e-12 else 0.0


def search_vector(conn: sqlite3.Connection, query: str, limit: int, filters: dict) -> list[tuple[dict, float]]:
    """``(event, cosine similarity)`` pairs, best first, similarity above 0.05; ties by id."""
    store.query_words(query)
    store.filter_sql(filters)
    params = embedder_params()
    try:
        wanted = embed(query.strip(), params)
    except JobError as exc:
        print(f"Episodic vector search unavailable, returning no vector matches: {exc}", file=sys.stderr)
        return []
    where, args = store.filter_sql(filters)
    scored: list[tuple[float, int]] = []
    for event_id, blob in conn.execute(
            f"SELECT v.event_id, v.vector FROM vectors v JOIN events e ON e.id = v.event_id "
            f"WHERE v.model = ?{where}", [params["embedder"], *args]):
        similarity = _cosine(wanted, unpack(blob))
        if similarity > MIN_SIMILARITY:
            scored.append((similarity, event_id))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    top = scored[:limit]
    found = store.events_by_id(conn, [event_id for _s, event_id in top])
    return [(found[event_id], similarity) for similarity, event_id in top if event_id in found]


def search(conn: sqlite3.Connection, query: str, mode: str, limit: int, filters: dict) -> list[tuple[dict, float]]:
    if mode not in MODES:
        raise JobError(f"mode must be one of {', '.join(MODES)}")
    store.query_words(query)  # refuse a bad query or time bound before any embedding
    store.filter_sql(filters)
    if mode == "fts":
        return store.search_fts(conn, query, limit, filters)
    if mode == "vector":
        return search_vector(conn, query, limit, filters)
    lexical = store.search_fts(conn, query, limit * 2, filters)
    semantic = search_vector(conn, query, limit * 2, filters)
    fused: dict[int, list] = {}
    for leg in (lexical, semantic):
        for rank, (event, _score) in enumerate(leg):
            entry = fused.setdefault(event["id"], [event, 0.0])
            entry[1] += 1.0 / (RRF_K + rank + 1.0)
    ranked = sorted(fused.values(), key=lambda pair: (-pair[1], pair[0]["id"]))
    return [(event, score) for event, score in ranked[:limit]]
