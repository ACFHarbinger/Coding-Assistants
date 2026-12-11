"""The research graph API: typed, validated operations over a store."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from .schema import (
    Edge,
    EdgeType,
    GraphError,
    Node,
    NodeType,
    Provenance,
    check_edge_rule,
)
from .storage import SQLiteStore, export_json, import_json


@dataclass
class Neighborhood:
    center: Node
    nodes: list[Node] = field(default_factory=list)  # includes center
    edges: list[Edge] = field(default_factory=list)


@dataclass
class Evidence:
    target: Node
    supports: list[tuple[Edge, Node]] = field(default_factory=list)
    refutes: list[tuple[Edge, Node]] = field(default_factory=list)
    contradicts: list[tuple[Edge, Node]] = field(default_factory=list)


class ResearchGraph:
    def __init__(self, store: SQLiteStore | str | Path = ":memory:") -> None:
        self.store = store if isinstance(store, SQLiteStore) else SQLiteStore(store)

    # ---------- nodes ----------
    def add_node(self, node: Node, overwrite: bool = False) -> Node:
        if not overwrite and self.store.get_node(node.id):
            raise GraphError(f"node {node.id!r} already exists; use update_node")
        self.store.put_node(node)
        return node

    def update_node(self, node_id: str, **changes: object) -> Node:
        node = self.get_node(node_id)
        data = node.model_dump()
        attrs = changes.pop("attrs", None)
        data.update({k: v for k, v in changes.items() if v is not None})
        if attrs:
            data["attrs"] = {**data.get("attrs", {}), **attrs}  # type: ignore[dict-item]
        data["id"] = node_id  # ids are stable across updates
        updated = Node.model_validate(data)
        self.store.put_node(updated)
        return updated

    def get_node(self, node_id: str) -> Node:
        node = self.store.get_node(node_id)
        if node is None:
            raise KeyError(f"no node {node_id!r}")
        return node

    def has_node(self, node_id: str) -> bool:
        return self.store.get_node(node_id) is not None

    def upsert_node(self, node: Node) -> Node:
        """Add a node, or merge into the existing one with the same id (keeps its provenance)."""
        existing = self.store.get_node(node.id)
        if existing is None:
            return self.add_node(node)
        return self.update_node(
            node.id,
            type=node.type,
            title=node.title,
            summary=existing.summary or node.summary,
            status=node.status,
            date=node.date,
            tags=sorted(set(existing.tags) | set(node.tags)),
            attrs=node.attrs,
        )

    def nodes(self, node_type: NodeType | None = None) -> list[Node]:
        return self.store.all_nodes(node_type)

    def remove_node(self, node_id: str) -> None:
        self.get_node(node_id)
        self.store.delete_node(node_id)

    # ---------- edges ----------
    def add_edge(self, edge: Edge, overwrite: bool = False) -> Edge:
        src = self.get_node(edge.source)
        tgt = self.get_node(edge.target)
        check_edge_rule(edge.type, src.type, tgt.type)
        if not overwrite and self.store.get_edge(edge.id):
            raise GraphError(f"edge {edge.id!r} already exists; use update_edge")
        self.store.put_edge(edge)
        return edge

    def link(
        self,
        edge_type: EdgeType | str,
        source: str,
        target: str,
        provenance: Provenance,
        note: str = "",
    ) -> Edge:
        edge = Edge(
            type=EdgeType(edge_type), source=source, target=target, note=note, provenance=provenance
        )
        return self.add_edge(edge, overwrite=True)

    def update_edge(self, edge_id: str, **changes: object) -> Edge:
        edge = self.store.get_edge(edge_id)
        if edge is None:
            raise KeyError(f"no edge {edge_id!r}")
        data = edge.model_dump()
        data.update({k: v for k, v in changes.items() if v is not None})
        updated = Edge.model_validate(data)
        self.add_edge(updated, overwrite=True)
        return updated

    def edges(self) -> list[Edge]:
        return self.store.all_edges()

    # ---------- queries ----------
    def neighborhood(
        self,
        node_id: str,
        depth: int = 1,
        edge_types: set[EdgeType] | None = None,
        direction: str = "both",
    ) -> Neighborhood:
        center = self.get_node(node_id)
        seen = {node_id}
        frontier = deque([(node_id, 0)])
        edges: dict[str, Edge] = {}
        while frontier:
            current, d = frontier.popleft()
            if d >= depth:
                continue
            for e in self.store.edges_of(current):
                if edge_types and e.type not in edge_types:
                    continue
                if direction == "out" and e.source != current:
                    continue
                if direction == "in" and e.target != current:
                    continue
                edges[e.id] = e
                other = e.target if e.source == current else e.source
                if other not in seen:
                    seen.add(other)
                    frontier.append((other, d + 1))
        nodes = sorted((self.get_node(i) for i in seen), key=lambda n: n.id)
        return Neighborhood(
            center=center, nodes=nodes, edges=sorted(edges.values(), key=lambda e: e.id)
        )

    def query(
        self,
        node_type: NodeType | str | None = None,
        text: str | None = None,
        tag: str | None = None,
        status: str | None = None,
    ) -> list[Node]:
        candidates = self.store.all_nodes(NodeType(node_type) if node_type else None)
        out = []
        needle = text.lower() if text else None
        for n in candidates:
            if tag and tag.lower() not in {t.lower() for t in n.tags}:
                continue
            if status and n.status.value != status:
                continue
            if needle:
                haystack = " ".join(
                    [
                        n.id,
                        n.title,
                        n.summary,
                        " ".join(n.tags),
                        " ".join(map(str, n.attrs.values())),
                    ]
                ).lower()
                if not all(tok in haystack for tok in needle.split()):
                    continue
            out.append(n)
        return out

    def path(self, source: str, target: str, directed: bool = False) -> list[str] | None:
        """Shortest path as a list of node ids (undirected by default), or None."""
        self.get_node(source)
        self.get_node(target)
        prev: dict[str, str | None] = {source: None}
        queue = deque([source])
        while queue:
            cur = queue.popleft()
            if cur == target:
                break
            for e in self.store.edges_of(cur):
                if directed and e.source != cur:
                    continue
                nxt = e.target if e.source == cur else e.source
                if nxt not in prev:
                    prev[nxt] = cur
                    queue.append(nxt)
        if target not in prev:
            return None
        out: list[str] = []
        cur: str | None = target
        while cur is not None:
            out.append(cur)
            cur = prev[cur]
        return list(reversed(out))

    def evidence(self, node_id: str) -> Evidence:
        """What supports, refutes or contradicts a node."""
        target = self.get_node(node_id)
        ev = Evidence(target=target)
        for e in self.store.edges_of(node_id):
            if e.type in (EdgeType.SUPPORTS, EdgeType.REFUTES) and e.target == node_id:
                getattr(ev, e.type.value).append((e, self.get_node(e.source)))
            elif e.type == EdgeType.CONTRADICTS:
                other = e.source if e.target == node_id else e.target
                ev.contradicts.append((e, self.get_node(other)))
        return ev

    # ---------- export / import ----------
    def export_json(self, path: str | Path) -> None:
        export_json(self.store, path)

    def import_json(
        self, path: str | Path, replace: bool = False, *, format: str | None = None
    ) -> None:
        import_json(self.store, path, replace=replace, format=format)
