"""Hook interface for the memory system's retrieval layer.

The memory module queries T2 through ``GraphRetriever`` without depending on storage details.
A ``GraphHit`` resolves to its T1 sources through ``sources``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from .graph import ResearchGraph
from .schema import NodeType


@dataclass
class GraphHit:
    node_id: str
    node_type: str
    title: str
    summary: str
    score: float
    sources: list[str] = field(default_factory=list)  # provenance links -> T1/T2 records
    related: list[tuple[str, str, str]] = field(
        default_factory=list
    )  # (edge type, direction, neighbour id)


@runtime_checkable
class GraphRetriever(Protocol):
    def search(
        self, query: str, limit: int = 10, node_types: set[NodeType] | None = None
    ) -> list[GraphHit]:
        """Rank graph nodes for a task text."""
        ...

    def expand(self, node_id: str, depth: int = 1) -> list[GraphHit]:
        """Neighbourhood of a node, for prefetch at task start."""
        ...


class KeywordGraphRetriever:
    """Baseline retriever: token overlap over title, summary, tags and attrs, plus 1-hop context."""

    def __init__(self, graph: ResearchGraph) -> None:
        self.graph = graph

    def search(
        self, query: str, limit: int = 10, node_types: set[NodeType] | None = None
    ) -> list[GraphHit]:
        tokens = [t for t in _tokens(query)]
        scored: list[tuple[float, str]] = []
        for n in self.graph.nodes():
            if node_types and n.type not in node_types:
                continue
            title = set(_tokens(n.title))
            body = set(
                _tokens(
                    " ".join([n.summary, " ".join(n.tags), " ".join(map(str, n.attrs.values()))])
                )
            )
            score = sum(2.0 for t in tokens if t in title) + sum(1.0 for t in tokens if t in body)
            if score > 0:
                scored.append((score / max(len(tokens), 1), n.id))
        scored.sort(key=lambda s: (-s[0], s[1]))
        return [self._hit(nid, score) for score, nid in scored[:limit]]

    def expand(self, node_id: str, depth: int = 1) -> list[GraphHit]:
        nb = self.graph.neighborhood(node_id, depth=depth)
        return [self._hit(n.id, 1.0 if n.id == node_id else 0.5) for n in nb.nodes]

    def _hit(self, node_id: str, score: float) -> GraphHit:
        n = self.graph.get_node(node_id)
        related = []
        for e in self.graph.store.edges_of(node_id):
            if e.source == node_id:
                related.append((e.type.value, "out", e.target))
            else:
                related.append((e.type.value, "in", e.source))
        return GraphHit(
            node_id=n.id,
            node_type=n.type.value,
            title=n.title,
            summary=n.summary,
            score=round(score, 4),
            sources=[n.provenance.source],
            related=sorted(related),
        )


def _tokens(text: str) -> list[str]:
    import re

    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2]


__all__ = ["GraphHit", "GraphRetriever", "KeywordGraphRetriever"]
