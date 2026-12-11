"""``memory_vectors``: the vec0 table, written and queried as ``embeddings.rs`` does."""

from __future__ import annotations

import os
import sqlite3
import struct
import sys

import sqlite_vec

from src.agents.memory import LOCAL_EMBEDDING_MODEL, VECTOR_DIMENSIONS
from src.agents.memory.text import memory_text, tags_from_json
from src.agents.store import schema
from src.shared.errors import JobError

BUSY_TIMEOUT_MS = 5000


def vector_to_blob(vector: list[float]) -> bytes:
    """``vector_to_blob``: little-endian f32."""
    if len(vector) != VECTOR_DIMENSIONS:
        raise JobError(f"vector must have {VECTOR_DIMENSIONS} numbers", 400)
    return struct.pack(f"<{VECTOR_DIMENSIONS}f", *vector)


def connect(db: str) -> sqlite3.Connection:
    """A connection to an existing hub.db with sqlite-vec loaded."""
    if not isinstance(db, str) or not db or not os.path.isfile(db):
        raise JobError("hub.db does not exist", 404)
    conn = sqlite3.connect(db, timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    try:
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
    except BaseException:
        conn.close()
        raise
    return conn


def marker(conn: sqlite3.Connection) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = 'embedding_model'").fetchone()
    return None if row is None else row[0]


def ensure(conn: sqlite3.Connection, embedder) -> int | None:
    """The vector part of ``HubStore::migrate``. Returns how many memories were re-embedded.

    ``None`` means nothing needed doing, or the rebuild failed (it is retried next time).
    """
    schema.add_memory_vectors(conn)
    if marker(conn) == LOCAL_EMBEDDING_MODEL:
        return None
    # A changed embedding space makes every stored distance wrong: rebuild best-effort.
    conn.execute("DELETE FROM memory_vectors")
    conn.execute("DELETE FROM meta WHERE key = 'embedding_model'")
    try:
        count = reindex(conn, embedder)
    except Exception as exc:  # noqa: BLE001 — Rust logs and carries on
        print(f"Memory vector rebuild skipped: {exc}", file=sys.stderr)
        return None
    if marker(conn) != "mixed":
        conn.execute(
            "INSERT INTO meta(key, value) VALUES ('embedding_model', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (LOCAL_EMBEDDING_MODEL,),
        )
    return count


def upsert(conn: sqlite3.Connection, embedder, memory_id: str, text: str) -> None:
    """``upsert_memory_vector`` after the text is built: delete, then insert."""
    blob = vector_to_blob(embedder.embed(text))
    conn.execute("DELETE FROM memory_vectors WHERE memory_id = ?", (memory_id,))
    conn.execute("INSERT INTO memory_vectors (embedding, memory_id) VALUES (?, ?)", (blob, memory_id))


def reindex(conn: sqlite3.Connection, embedder) -> int:
    """``reindex_memory_vectors``: embed every memory that has no vector. Errors propagate."""
    rows = conn.execute(
        """
            SELECT m.id, m.title, m.body, m.tags_json
            FROM memories m
            LEFT JOIN memory_vectors v ON m.id = v.memory_id
            WHERE v.memory_id IS NULL
            """
    ).fetchall()
    for memory_id, title, body, tags_json in rows:
        upsert(conn, embedder, memory_id, memory_text(title, body, tags_from_json(tags_json)))
    return len(rows)


def knn(conn: sqlite3.Connection, vector: list[float]) -> list[list]:
    """Every stored row by cosine distance, nearest first (``k`` = the row count, as Rust)."""
    count = conn.execute("SELECT COUNT(*) FROM memory_vectors").fetchone()[0]
    if count == 0:
        return []
    rows = conn.execute(
        """
                SELECT memory_id, distance
                FROM memory_vectors
                WHERE embedding MATCH ? AND k = ?
                ORDER BY distance
            """,
        (vector_to_blob(vector), count),
    ).fetchall()
    return [[memory_id, distance] for memory_id, distance in rows]
