"""``python -m src.agents.workers.memory``: the memory worker (see ``__init__``)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable

from src.agents.workers.memory import vectors
from src.agents.workers.memory.embedder import embedder_for
from src.agents.workers.protocol import serve
from src.shared.errors import JobError


def _params(params: object) -> dict:
    if not isinstance(params, dict):
        raise JobError("params must be an object", 400)
    return params


def _text(params: dict, key: str) -> str:
    value = params.get(key)
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string", 400)
    return value


def _with_db(work: Callable[[sqlite3.Connection, dict], object]) -> Callable[[object], object]:
    """Open the request's hub.db, bring its vectors up to date, run ``work``, close."""

    def handler(raw: object) -> object:
        params = _params(raw)
        conn = vectors.connect(params.get("db"))  # type: ignore[arg-type]
        try:
            vectors.ensure(conn, _LazyEmbedder(params))
            return work(conn, params)
        except sqlite3.Error as exc:
            raise JobError(f"sqlite: {exc}", 500) from exc
        finally:
            conn.close()

    return handler


class _LazyEmbedder:
    """Loads the model only when something is embedded (``knn`` on a current db never does)."""

    def __init__(self, params: dict) -> None:
        self.params = params

    def embed(self, text: str) -> list[float]:
        return embedder_for(self.params).embed(text)


def _embed(raw: object) -> object:
    params = _params(raw)
    return embedder_for(params).embed(_text(params, "text"))


def _upsert(conn: sqlite3.Connection, params: dict) -> object:
    vectors.upsert(conn, _LazyEmbedder(params), _text(params, "memory_id"), _text(params, "text"))
    return None


def _knn(conn: sqlite3.Connection, params: dict) -> object:
    vector = params.get("vector")
    if not isinstance(vector, list) or not all(
            isinstance(x, (int, float)) and not isinstance(x, bool) for x in vector):
        raise JobError("vector must be a list of numbers", 400)
    return vectors.knn(conn, vector)


def _reindex(conn: sqlite3.Connection, params: dict) -> object:
    return vectors.reindex(conn, _LazyEmbedder(params))


def _ensure(raw: object) -> object:
    params = _params(raw)
    conn = vectors.connect(params.get("db"))  # type: ignore[arg-type]
    try:
        return {"rebuilt": vectors.ensure(conn, _LazyEmbedder(params))}
    except sqlite3.Error as exc:
        raise JobError(f"sqlite: {exc}", 500) from exc
    finally:
        conn.close()


serve({
    "embed": _embed,
    "upsert": _with_db(_upsert),
    "knn": _with_db(_knn),
    "reindex": _with_db(_reindex),
    "ensure": _ensure,
})
