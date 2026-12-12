"""SQLite storage and a git-friendly JSON export."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from pathlib import Path

from .schema import Edge, GraphError, Node, NodeType, check_edge_rule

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
        with self.conn:
            self._write_node(node)

    def _write_node(self, node: Node) -> None:
        cursor = self.conn.execute(
            "INSERT INTO nodes (id, type, title, summary, status, tags, data)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET title=excluded.title, summary=excluded.summary,"
            " status=excluded.status, tags=excluded.tags, data=excluded.data"
            " WHERE nodes.type=excluded.type",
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

        if cursor.rowcount == 0:
            raise GraphError(f"node type changed for {node.id}")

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
        with self.conn:
            self._write_edge(edge)

    def _write_edge(self, edge: Edge) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO edges (id, type, source, target, data) VALUES (?, ?, ?, ?, ?)",
            (edge.id, edge.type.value, edge.source, edge.target, edge.model_dump_json()),
        )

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
    write_graph(path, store.all_nodes(), store.all_edges(), format="json")


def write_graph(
    path: str | Path, nodes: Sequence[Node], edges: Sequence[Edge], *, format: str
) -> None:
    records = {
        "nodes": [n.model_dump(mode="json") for n in nodes],
        "edges": [e.model_dump(mode="json") for e in edges],
    }
    if format == "jsonl":
        text = "".join(
            json.dumps({kind: row}, sort_keys=True, ensure_ascii=False) + "\n"
            for kind, rows in (("node", records["nodes"]), ("edge", records["edges"]))
            for row in rows
        )
    elif format == "json":
        text = _dumps_record_lines(records)
    else:
        raise ValueError(f"unknown graph format: {format}")
    Path(path).write_text(text, encoding="utf-8")


def _read_graph(path: Path, format: str) -> tuple[list[Node], list[Edge]]:
    if format == "jsonl":
        rows = {"node": [], "edge": []}
        with path.open(encoding="utf-8") as source:
            for lineno, line in enumerate(source, 1):
                if not line.strip():
                    continue
                record = json.loads(line)
                if (
                    not isinstance(record, dict)
                    or len(record) != 1
                    or not record.keys() <= rows.keys()
                ):
                    raise ValueError(f"expected a node or edge record at line {lineno}")
                kind, value = next(iter(record.items()))
                rows[kind].append(value)
        nodes, edges = rows["node"], rows["edge"]
    elif format == "json":
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or not {"nodes", "edges"} <= record.keys():
            raise ValueError("expected graph JSON containing nodes and edges")
        nodes, edges = record["nodes"], record["edges"]
        if not isinstance(nodes, list) or not isinstance(edges, list):
            raise ValueError("nodes and edges must be arrays")
    else:
        raise ValueError(f"unknown graph format: {format}")
    return [Node.model_validate(n) for n in nodes], [Edge.model_validate(e) for e in edges]


def import_json(
    store: SQLiteStore, path: str | Path, replace: bool = False, *, format: str | None = None
) -> None:
    source = Path(path)
    nodes, edges = _read_graph(source, format or ("jsonl" if source.suffix == ".jsonl" else "json"))
    with store.conn:
        if replace:
            store.conn.execute("DELETE FROM edges")
            store.conn.execute("DELETE FROM nodes")
        for node in nodes:
            store._write_node(node)
        for edge in edges:
            src, dst = store.get_node(edge.source), store.get_node(edge.target)
            if src is None or dst is None:
                raise ValueError(f"missing endpoint for edge {edge.id}")
            check_edge_rule(edge.type, src.type, dst.type)
            store._write_edge(edge)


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
