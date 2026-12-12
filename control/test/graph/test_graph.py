import pytest
from control.src.graph.graph import ResearchGraph
from control.src.graph.schema import EdgeRuleError, EdgeType, GraphError, Node, NodeType


def node(t, title, prov, **attrs):
    return Node(type=t, title=title, attrs=attrs, provenance=prov)


def test_add_and_duplicate(graph, prov):
    n = graph.add_node(node(NodeType.IDEA, "Idea A", prov))
    with pytest.raises(GraphError):
        graph.add_node(n)


def test_update_keeps_id_and_merges_attrs(graph, prov):
    n = graph.add_node(node(NodeType.EXPERIMENT, "Exp", prov, goal="test memory"))
    u = graph.update_node(n.id, summary="updated", attrs={"owner": "agent-a"})
    assert u.id == n.id and u.summary == "updated"
    assert u.attrs == {"goal": "test memory", "owner": "agent-a"}


def test_edge_requires_existing_nodes_and_valid_types(graph, prov):
    idea = graph.add_node(node(NodeType.IDEA, "Idea", prov))
    paper = graph.add_node(node(NodeType.PAPER, "Paper", prov, authors=["A"]))
    with pytest.raises(KeyError):
        graph.link(EdgeType.INSPIRED_BY, idea.id, "paper:missing", prov)
    with pytest.raises(EdgeRuleError):
        graph.link(EdgeType.CITES, idea.id, paper.id, prov)
    e = graph.link(EdgeType.INSPIRED_BY, idea.id, paper.id, prov)
    assert e.provenance.added_by == "tester"


@pytest.fixture
def chain(graph, prov):
    ids = {}
    for key, t, attrs in [
        ("paper", NodeType.PAPER, {"authors": ["A"]}),
        ("idea", NodeType.IDEA, {}),
        ("exp", NodeType.EXPERIMENT, {"goal": "g"}),
        ("run", NodeType.RUN, {"experiment": "exp"}),
        ("res", NodeType.RESULT, {"value": 0.9}),
        ("metric", NodeType.METRIC, {}),
        ("bad", NodeType.RESULT, {"value": 0.1}),
    ]:
        ids[key] = graph.add_node(node(t, key, prov, **attrs)).id
    graph.link(EdgeType.INSPIRED_BY, ids["idea"], ids["paper"], prov)
    graph.link(EdgeType.IMPLEMENTS, ids["exp"], ids["idea"], prov)
    graph.link(EdgeType.PRODUCED, ids["run"], ids["res"], prov)
    graph.link(EdgeType.MEASURED_BY, ids["res"], ids["metric"], prov)
    graph.link(EdgeType.SUPPORTS, ids["res"], ids["idea"], prov)
    graph.link(EdgeType.REFUTES, ids["bad"], ids["idea"], prov)
    return ids


def test_neighborhood(graph, chain):
    nb = graph.neighborhood(chain["idea"], depth=1)
    got = {n.id for n in nb.nodes}
    assert got == {chain["idea"], chain["paper"], chain["exp"], chain["res"], chain["bad"]}
    nb2 = graph.neighborhood(chain["idea"], depth=2)
    assert chain["run"] in {n.id for n in nb2.nodes}
    only_support = graph.neighborhood(chain["idea"], edge_types={EdgeType.SUPPORTS})
    assert {n.id for n in only_support.nodes} == {chain["idea"], chain["res"]}


def test_query(graph, chain):
    assert [n.id for n in graph.query(node_type="Result")] == sorted([chain["res"], chain["bad"]])
    assert [n.id for n in graph.query(text="PAPER")] == [chain["paper"]]
    graph.update_node(chain["idea"], tags=["Memory"])
    assert [n.id for n in graph.query(tag="memory")] == [chain["idea"]]


def test_path(graph, chain):
    assert graph.path(chain["paper"], chain["metric"]) == [
        chain["paper"],
        chain["idea"],
        chain["res"],
        chain["metric"],
    ]
    assert graph.path(chain["paper"], chain["metric"], directed=True) is None
    assert graph.path(chain["bad"], chain["paper"]) is not None


def test_evidence(graph, chain):
    ev = graph.evidence(chain["idea"])
    assert [n.id for _, n in ev.supports] == [chain["res"]]
    assert [n.id for _, n in ev.refutes] == [chain["bad"]]


def test_json_roundtrip_and_diff_friendly(graph, chain, tmp_path):
    out = tmp_path / "g.json"
    graph.export_json(out)
    text = out.read_text()
    assert text.count("\n") >= len(graph.nodes()) + len(graph.edges())
    other = ResearchGraph(":memory:")
    other.import_json(out)
    other.export_json(tmp_path / "g2.json")
    assert (tmp_path / "g2.json").read_text() == text


def test_remove_node_removes_edges(graph, chain):
    graph.remove_node(chain["res"])
    assert all(chain["res"] not in (e.source, e.target) for e in graph.edges())


def test_bad_import_rolls_back_even_when_replacing(graph, chain, tmp_path):
    import json

    before = [n.id for n in graph.nodes()]
    src = tmp_path / "bad.json"
    payload = {
        "nodes": [graph.get_node(chain["idea"]).model_dump(mode="json")],
        "edges": [graph.edges()[0].model_dump(mode="json")],
    }
    src.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="missing endpoint"):
        graph.import_json(src, replace=True)
    assert [n.id for n in graph.nodes()] == before
    assert graph.edges()


def test_connected_node_type_is_stable_across_writes(graph, chain):
    paper = graph.get_node(chain["paper"])
    changed = paper.model_copy(update={"type": NodeType.IDEA})
    for write in (
        lambda: graph.add_node(changed, overwrite=True),
        lambda: graph.update_node(paper.id, type=NodeType.IDEA),
        lambda: graph.upsert_node(changed),
    ):
        with pytest.raises(GraphError, match="node type changed"):
            write()
        assert graph.get_node(paper.id).type == NodeType.PAPER
        assert graph.edges()
