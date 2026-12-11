import pytest
from control.src.graph.schema import (
    Edge,
    EdgeRuleError,
    EdgeType,
    Node,
    NodeType,
    check_edge_rule,
    normalize_arxiv_id,
)
from pydantic import ValidationError


def test_paper_requires_authors(prov):
    with pytest.raises(ValidationError, match="authors"):
        Node(type=NodeType.PAPER, title="Some paper", provenance=prov)


def test_stable_ids(prov):
    a = Node(type=NodeType.METHOD, title="Sparse Attention!", provenance=prov)
    b = Node(type=NodeType.METHOD, title="sparse  attention", provenance=prov)
    assert a.id == b.id == "method:sparse-attention"
    p = Node(
        type=NodeType.PAPER,
        title="X",
        attrs={"authors": ["A"], "arxiv_id": "arXiv:2610.07907v2"},
        provenance=prov,
    )
    assert p.id == "paper:arxiv:2610.07907"


def test_edge_ids_stable(prov):
    e1 = Edge(type=EdgeType.CITES, source="a", target="b", provenance=prov)
    e2 = Edge(type=EdgeType.CITES, source="a", target="b", provenance=prov)
    assert e1.id == e2.id


def test_provenance_required():
    with pytest.raises(ValidationError):
        Node(type=NodeType.IDEA, title="x")
    with pytest.raises(ValidationError):
        ProvenanceMissing = Node(type=NodeType.IDEA, title="x", provenance={"added_by": "a"})  # noqa: F841


def test_edge_rules():
    check_edge_rule(EdgeType.CITES, NodeType.PAPER, NodeType.PAPER)
    check_edge_rule(EdgeType.INSPIRED_BY, NodeType.IDEA, NodeType.PAPER)
    with pytest.raises(EdgeRuleError):
        check_edge_rule(EdgeType.CITES, NodeType.IDEA, NodeType.PAPER)
    with pytest.raises(EdgeRuleError):
        check_edge_rule(EdgeType.DECIDED_BY, NodeType.AGENT, NodeType.DECISION)


def test_normalize_arxiv():
    assert normalize_arxiv_id("https://arxiv.org/abs/2612.07395v1") == "2612.07395"
    assert normalize_arxiv_id("arXiv:2612.07395") == "2612.07395"


def test_introduced_in_rules():
    check_edge_rule(EdgeType.INTRODUCED_IN, NodeType.METHOD, NodeType.PAPER)
    check_edge_rule(EdgeType.INTRODUCED_IN, NodeType.DATASET, NodeType.PAPER)
    check_edge_rule(EdgeType.INTRODUCED_IN, NodeType.METRIC, NodeType.PAPER)
    for src in (NodeType.IDEA, NodeType.PAPER, NodeType.EXPERIMENT):
        with pytest.raises(EdgeRuleError):
            check_edge_rule(EdgeType.INTRODUCED_IN, src, NodeType.PAPER)
    with pytest.raises(EdgeRuleError):
        check_edge_rule(EdgeType.INTRODUCED_IN, NodeType.METHOD, NodeType.METHOD)


def test_builds_on_only_from_method():
    check_edge_rule(EdgeType.BUILDS_ON, NodeType.METHOD, NodeType.METHOD)
    check_edge_rule(EdgeType.BUILDS_ON, NodeType.METHOD, NodeType.PAPER)
    for src in (NodeType.IDEA, NodeType.PAPER):
        with pytest.raises(EdgeRuleError):
            check_edge_rule(EdgeType.BUILDS_ON, src, NodeType.METHOD)
    with pytest.raises(EdgeRuleError):
        check_edge_rule(EdgeType.BUILDS_ON, NodeType.METHOD, NodeType.IDEA)
