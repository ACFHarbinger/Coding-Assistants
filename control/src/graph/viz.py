"""Mermaid and GraphViz export for subgraphs."""

from __future__ import annotations

from collections.abc import Iterable

from .schema import Edge, EdgeType, Node, NodeType

_SHAPES = {
    NodeType.PAPER: ("[", "]"),
    NodeType.METHOD: ("([", "])"),
    NodeType.IDEA: ("{{", "}}"),
    NodeType.DECISION: (">", "]"),
    NodeType.RESULT: ("[(", ")]"),
    NodeType.EXPERIMENT: ("[[", "]]"),
    NodeType.RUN: ("[[", "]]"),
}


def _label(text: str) -> str:
    return text.replace('"', "#quot;").replace("|", "/")


def to_mermaid(nodes: Iterable[Node], edges: Iterable[Edge], direction: str = "LR") -> str:
    nodes = sorted(nodes, key=lambda n: n.id)
    edges = sorted(edges, key=lambda e: e.id)
    ids = {node.id: f"n{i}" for i, node in enumerate(nodes)}
    lines = [f"graph {direction}"]
    for n in nodes:
        left, right = _SHAPES.get(n.type, ("(", ")"))
        lines.append(f'  {ids[n.id]}{left}"{_label(n.title)}<br/><i>{n.type}</i>"{right}')
    for e in edges:
        if e.source in ids and e.target in ids:
            arrow = "-.->" if e.type in (EdgeType.REFUTES, EdgeType.CONTRADICTS) else "-->"
            lines.append(f"  {ids[e.source]} {arrow}|{e.type}| {ids[e.target]}")
    return "\n".join(lines) + "\n"


def to_dot(nodes: Iterable[Node], edges: Iterable[Edge], name: str = "research_graph") -> str:
    nodes = sorted(nodes, key=lambda n: n.id)
    edges = sorted(edges, key=lambda e: e.id)
    ids = {n.id for n in nodes}

    def q(s: str) -> str:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    lines = [f"digraph {name} {{", "  rankdir=LR;", "  node [shape=box, style=rounded];"]
    for n in nodes:
        label = f"{n.title} ({n.type})"
        lines.append(f"  {q(n.id)} [label={q(label)}];")
    for e in edges:
        if e.source in ids and e.target in ids:
            style = ", style=dashed" if e.type in (EdgeType.REFUTES, EdgeType.CONTRADICTS) else ""
            lines.append(f"  {q(e.source)} -> {q(e.target)} [label={q(e.type.value)}{style}];")
    lines.append("}")
    return "\n".join(lines) + "\n"
