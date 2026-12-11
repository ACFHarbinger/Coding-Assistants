"""Typed schema for the research graph: node types, edge types, provenance and rules."""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class NodeType(StrEnum):
    PAPER = "Paper"
    METHOD = "Method"
    DATASET = "Dataset"
    METRIC = "Metric"
    EXPERIMENT = "Experiment"
    RUN = "Run"
    RESULT = "Result"
    IDEA = "Idea"
    DECISION = "Decision"
    AGENT = "Agent"
    ARTIFACT = "Artifact"


class EdgeType(StrEnum):
    CITES = "cites"
    BUILDS_ON = "builds_on"
    CONTRADICTS = "contradicts"
    IMPLEMENTS = "implements"
    EVALUATES_ON = "evaluates_on"
    MEASURED_BY = "measured_by"
    PRODUCED = "produced"
    SUPPORTS = "supports"
    REFUTES = "refutes"
    INSPIRED_BY = "inspired_by"
    DECIDED_BY = "decided_by"
    SUPERSEDES = "supersedes"
    INTRODUCED_IN = "introduced_in"


class Status(StrEnum):
    IDEA = "idea"
    ACTIVE = "active"
    DONE = "done"
    DROPPED = "dropped"


N = NodeType
E = EdgeType

# Per-type fields that every node of that type must carry in ``attrs``.
REQUIRED_ATTRS: dict[NodeType, tuple[str, ...]] = {
    N.PAPER: ("authors",),
    N.METHOD: (),
    N.DATASET: (),
    N.METRIC: (),
    N.EXPERIMENT: ("goal",),
    N.RUN: ("experiment",),
    N.RESULT: ("value",),
    N.IDEA: (),
    N.DECISION: ("statement",),
    N.AGENT: ("kind",),  # human | cli | model ...
    N.ARTIFACT: ("locator",),  # path, branch, PR or URL
}

_CLAIM = {N.IDEA, N.DECISION, N.METHOD}
_EVIDENCE = {N.RESULT, N.EXPERIMENT, N.PAPER}
_SUPERSEDABLE = {N.IDEA, N.DECISION, N.METHOD, N.PAPER, N.EXPERIMENT}

# Allowed (source type, target type) pairs for each edge type.
EDGE_RULES: dict[EdgeType, set[tuple[NodeType, NodeType]]] = {
    E.CITES: {(N.PAPER, N.PAPER)},
    E.BUILDS_ON: {(N.METHOD, N.METHOD), (N.METHOD, N.PAPER)},
    E.INTRODUCED_IN: {(N.METHOD, N.PAPER), (N.DATASET, N.PAPER), (N.METRIC, N.PAPER)},
    E.CONTRADICTS: {
        (a, b)
        for a in {N.PAPER, N.METHOD, N.RESULT, N.IDEA}
        for b in {N.PAPER, N.METHOD, N.RESULT, N.IDEA}
    },
    E.IMPLEMENTS: {
        (N.ARTIFACT, N.METHOD),
        (N.ARTIFACT, N.IDEA),
        (N.EXPERIMENT, N.METHOD),
        (N.EXPERIMENT, N.IDEA),
        (N.RUN, N.METHOD),
    },
    E.EVALUATES_ON: {(N.EXPERIMENT, N.DATASET), (N.RUN, N.DATASET), (N.METHOD, N.DATASET)},
    E.MEASURED_BY: {(N.RESULT, N.METRIC), (N.EXPERIMENT, N.METRIC), (N.RUN, N.METRIC)},
    E.PRODUCED: {
        (N.RUN, N.RESULT),
        (N.EXPERIMENT, N.RESULT),
        (N.RUN, N.ARTIFACT),
        (N.EXPERIMENT, N.ARTIFACT),
        (N.AGENT, N.ARTIFACT),
    },
    E.SUPPORTS: {(a, b) for a in _EVIDENCE for b in _CLAIM},
    E.REFUTES: {(a, b) for a in _EVIDENCE for b in _CLAIM},
    E.INSPIRED_BY: {
        (a, b)
        for a in {N.IDEA, N.METHOD, N.EXPERIMENT}
        for b in {N.PAPER, N.METHOD, N.IDEA, N.RESULT, N.DECISION}
    },
    E.DECIDED_BY: {(N.DECISION, N.AGENT)},
    E.SUPERSEDES: {(a, b) for a in _SUPERSEDABLE for b in _SUPERSEDABLE},
}


class GraphError(ValueError):
    """Base class for graph validation errors."""


class EdgeRuleError(GraphError):
    """An edge connects node types its edge type does not allow."""


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(microsecond=0)


def slugify(text: str, max_len: int = 64) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].strip("-") or "node"


def normalize_arxiv_id(arxiv_id: str) -> str:
    """Strip URL prefixes and version suffixes: 'https://arxiv.org/abs/1234.5678v2' -> '1234.5678'."""
    s = arxiv_id.strip()
    s = re.sub(r"^arxiv:\s*", "", s, flags=re.IGNORECASE)
    m = re.search(r"arxiv\.org/(?:abs|pdf)/(.+?)(?:\.pdf)?$", s)
    if m:
        s = m.group(1)
    return re.sub(r"v\d+$", "", s)


class Provenance(BaseModel):
    """Who added a node or edge, when, and where it came from."""

    model_config = ConfigDict(extra="forbid")

    added_by: str = Field(min_length=1)
    added_at: dt.datetime = Field(default_factory=utc_now)
    source: str = Field(min_length=1, description="Source link: URL, log ref, commit, bus entry")


class Node(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = ""
    type: NodeType
    title: str = Field(min_length=1)
    summary: str = ""
    status: Status = Status.ACTIVE
    date: dt.date | None = None
    tags: list[str] = Field(default_factory=list)
    attrs: dict[str, object] = Field(default_factory=dict)
    provenance: Provenance

    @model_validator(mode="after")
    def _check(self) -> Node:
        if not self.id:
            self.id = make_node_id(self.type, self.title, self.attrs)
        missing = [k for k in REQUIRED_ATTRS[self.type] if self.attrs.get(k) in (None, "", [])]
        if missing:
            raise ValueError(f"{self.type} node requires attrs: {', '.join(missing)}")
        return self


class Edge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = ""
    type: EdgeType
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    note: str = ""
    provenance: Provenance

    @model_validator(mode="after")
    def _assign_id(self) -> Edge:
        if not self.id:
            self.id = make_edge_id(self.type, self.source, self.target)
        return self


def make_node_id(node_type: NodeType, title: str, attrs: dict[str, object] | None = None) -> str:
    """Stable, readable ids. Papers with an arXiv id use it; everything else uses a title slug."""
    attrs = attrs or {}
    prefix = node_type.value.lower()
    if node_type is NodeType.PAPER and attrs.get("arxiv_id"):
        return f"paper:arxiv:{normalize_arxiv_id(str(attrs['arxiv_id']))}"
    return f"{prefix}:{slugify(title)}"


def make_edge_id(edge_type: EdgeType, source: str, target: str) -> str:
    digest = hashlib.sha1(f"{edge_type}|{source}|{target}".encode()).hexdigest()[:10]
    return f"edge:{edge_type}:{digest}"


def check_edge_rule(edge_type: EdgeType, source_type: NodeType, target_type: NodeType) -> None:
    if (source_type, target_type) not in EDGE_RULES[edge_type]:
        allowed = ", ".join(sorted(f"{a}->{b}" for a, b in EDGE_RULES[edge_type]))
        raise EdgeRuleError(
            f"'{edge_type}' cannot connect {source_type} -> {target_type}; allowed: {allowed}"
        )
