from control.src.graph.arxiv import parse_arxiv_atom
from control.src.graph.cli import main
from control.src.graph.retrieval import GraphRetriever, KeywordGraphRetriever
from control.src.graph.seed import seed
from control.src.graph.viz import to_dot, to_mermaid

ATOM = """<?xml version='1.0' encoding='UTF-8'?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2610.07907v1</id>
    <title>Continuous Memory
      Machines</title>
    <published>2026-10-06T07:52:50Z</published>
    <summary>An abstract
      over lines.</summary>
    <author><name>A. One</name></author>
    <author><name>B. Two</name></author>
  </entry>
</feed>"""


def test_parse_atom():
    m = parse_arxiv_atom(ATOM, "2610.07907v1")
    assert m["title"] == "Continuous Memory Machines"
    assert m["authors"] == ["A. One", "B. Two"]
    assert m["published"] == "2026-10-06"
    assert m["abstract"] == "An abstract over lines."


def test_seed_offline_idempotent(graph):
    ids = seed(graph, online=False)
    n_nodes, n_edges = len(graph.nodes()), len(graph.edges())
    seed(graph, online=False)
    assert (len(graph.nodes()), len(graph.edges())) == (n_nodes, n_edges) == (9, 11)
    inspired = [e for e in graph.edges() if e.type == "inspired_by" and e.source == ids["idea"]]
    assert {e.target for e in inspired} >= {ids["cmm"], ids["msa2"]}


def test_viz_exports(graph):
    seed(graph, online=False)
    mmd = to_mermaid(graph.nodes(), graph.edges())
    assert mmd.startswith("graph LR") and "inspired_by" in mmd
    dot = to_dot(graph.nodes(), graph.edges())
    assert dot.startswith("digraph") and dot.rstrip().endswith("}")


def test_retrieval_hook(graph):
    ids = seed(graph, online=False)
    r = KeywordGraphRetriever(graph)
    assert isinstance(r, GraphRetriever)
    hits = r.search("indexer lookahead prefetch")
    assert hits[0].node_id == ids["lookahead"]
    assert hits[0].sources
    expanded = r.expand(ids["idea"])
    assert ids["cmm"] in {h.node_id for h in expanded}


def test_cli_roundtrip(tmp_path, capsys):
    db = str(tmp_path / "g.sqlite")
    assert main(["--db", db, "seed", "--offline"]) == 0
    assert (
        main(
            [
                "--db",
                db,
                "add-node",
                "Result",
                "Recall up",
                "--attr",
                "value=0.8",
                "--by",
                "tester",
                "--source-link",
                "run://1",
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "--db",
                db,
                "add-edge",
                "supports",
                "result:recall-up",
                "idea:plug-and-play-multi-stage-agent-memory-t0-t3",
                "--by",
                "tester",
                "--prov-source",
                "run://1",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert main(["--db", db, "evidence", "idea:plug-and-play-multi-stage-agent-memory-t0-t3"]) == 0
    assert "supports: 1" in capsys.readouterr().out
    assert (
        main(
            [
                "--db",
                db,
                "add-edge",
                "cites",
                "result:recall-up",
                "paper:arxiv:2610.07907",
                "--by",
                "tester",
                "--prov-source",
                "x",
            ]
        )
        == 1
    )
    assert main(["--db", db, "export", "--format", "json", "-o", str(tmp_path / "g.json")]) == 0


def test_seed_methods_use_introduced_in(graph):
    ids = seed(graph, online=False)
    intro = {(e.source, e.target) for e in graph.edges() if e.type == "introduced_in"}
    assert len(intro) == 6
    assert (ids["lookahead"], ids["msa2"]) in intro
    assert (ids["stm_ltm"], ids["cmm"]) in intro
    assert not [e for e in graph.edges() if e.type == "builds_on"]


def test_jsonl_neighborhood_roundtrip(tmp_path):
    db = str(tmp_path / "g.sqlite")
    assert main(["--db", db, "seed", "--offline"]) == 0
    target = tmp_path / "neighbor.jsonl"
    assert (
        main(
            [
                "--db",
                db,
                "export",
                "--format",
                "jsonl",
                "--node",
                "paper:arxiv:2610.07907",
                "--depth",
                "0",
                "-o",
                str(target),
            ]
        )
        == 0
    )
    assert len(target.read_text().splitlines()) == 1
    assert main(["--db", str(tmp_path / "g2.sqlite"), "import", str(target)]) == 0


def test_mermaid_preserves_distinct_ids_with_similar_punctuation(prov):
    from control.src.graph.schema import Edge, EdgeType, Node, NodeType

    a, b = [
        Node(id=ident, type=NodeType.METHOD, title=ident, provenance=prov)
        for ident in ("method:a-b", "method:a_b")
    ]
    edge = Edge(type=EdgeType.CONTRADICTS, source=a.id, target=b.id, provenance=prov)
    lines = to_mermaid([b, a], [edge]).splitlines()
    assert lines[1].lstrip().startswith("n0(") and a.title in lines[1]
    assert lines[2].lstrip().startswith("n1(") and b.title in lines[2]
    assert lines[3].strip() == "n0 -.->|contradicts| n1"
