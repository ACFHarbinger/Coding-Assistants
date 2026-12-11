"""SQLite storage and a git-friendly JSON export."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .schema import Edge, Node, NodeType

_SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS edges (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    source TEXT NOT NULL REFERENCES nodes(id),
    target TEXT NOT NULL REFERENCES nodes(id),
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_edges_source ON edges(source);
CREATE INDEX IF NOT EXISTS idx_edges_target ON edges(target);
CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(type);
"""


class SQLiteStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(_SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # --- nodes ---
    def put_node(self, node: Node) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO nodes (id, type, title, summary, status, tags, data)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                node.id,
                node.type.value,
                node.title,
                node.summary,
                node.status.value,
                json.dumps(sorted(node.tags)),
                node.model_dump_json(),
            ),
        )
        self.conn.commit()

    def get_node(self, node_id: str) -> Node | None:
        row = self.conn.execute("SELECT data FROM nodes WHERE id = ?", (node_id,)).fetchone()
        return Node.model_validate_json(row[0]) if row else None

    def all_nodes(self, node_type: NodeType | None = None) -> list[Node]:
        if node_type is None:
            rows = self.conn.execute("SELECT data FROM nodes ORDER BY id").fetchall()
        else:
            rows = self.conn.execute(
                "SELECT data FROM nodes WHERE type = ? ORDER BY id", (node_type.value,)
            ).fetchall()
        return [Node.model_validate_json(r[0]) for r in rows]

    def delete_node(self, node_id: str) -> None:
        self.conn.execute("DELETE FROM edges WHERE source = ? OR target = ?", (node_id, node_id))
        self.conn.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
        self.conn.commit()

    # --- edges ---
    def put_edge(self, edge: Edge) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO edges (id, type, source, target, data) VALUES (?, ?, ?, ?, ?)",
            (edge.id, edge.type.value, edge.source, edge.target, edge.model_dump_json()),
        )
        self.conn.commit()

    def get_edge(self, edge_id: str) -> Edge | None:
        row = self.conn.execute("SELECT data FROM edges WHERE id = ?", (edge_id,)).fetchone()
        return Edge.model_validate_json(row[0]) if row else None

    def all_edges(self) -> list[Edge]:
        rows = self.conn.execute("SELECT data FROM edges ORDER BY source, type, target").fetchall()
        return [Edge.model_validate_json(r[0]) for r in rows]

    def edges_of(self, node_id: str) -> list[Edge]:
        rows = self.conn.execute(
            "SELECT data FROM edges WHERE source = ? OR target = ? ORDER BY type, source, target",
            (node_id, node_id),
        ).fetchall()
        return [Edge.model_validate_json(r[0]) for r in rows]

    def delete_edge(self, edge_id: str) -> None:
        self.conn.execute("DELETE FROM edges WHERE id = ?", (edge_id,))
        self.conn.commit()


# --- JSON export (one file, sorted keys, one record per line-block; diffs cleanly) ---


def export_json(store: SQLiteStore, path: str | Path) -> None:
    payload = {
        "nodes": [json.loads(n.model_dump_json()) for n in store.all_nodes()],
        "edges": [json.loads(e.model_dump_json()) for e in store.all_edges()],
    }
    Path(path).write_text(_dumps_record_lines(payload), encoding="utf-8")


def import_json(store: SQLiteStore, path: str | Path, replace: bool = False) -> None:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if replace:
        store.conn.execute("DELETE FROM edges")
        store.conn.execute("DELETE FROM nodes")
        store.conn.commit()
    for n in payload.get("nodes", []):
        store.put_node(Node.model_validate(n))
    for e in payload.get("edges", []):
        store.put_edge(Edge.model_validate(e))


def _dumps_record_lines(payload: dict) -> str:
    """Pretty JSON with each node/edge record on its own line, so git diffs are per-record."""

    def records(items: list[dict]) -> str:
        return ",\n".join("    " + json.dumps(i, sort_keys=True, ensure_ascii=False) for i in items)

    nodes = records(payload["nodes"])
    edges = records(payload["edges"])
    out = "{\n"
    out += '  "nodes": [\n' + nodes + ("\n" if nodes else "") + "  ],\n"
    out += '  "edges": [\n' + edges + ("\n" if edges else "") + "  ]\n"
    out += "}\n"
    return out
