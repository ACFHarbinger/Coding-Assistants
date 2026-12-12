"""Seed the graph with the two memory papers and Cross's agent memory design idea."""

from __future__ import annotations

from .arxiv import fetch_arxiv_metadata, paper_node_from_metadata
from .graph import ResearchGraph
from .schema import EdgeType, Node, NodeType, Provenance, Status

CMM_ID = "2610.07907"
MSA2_ID = "2612.07395"

DESIGN_SOURCE = "research-memory/design.md"


def _method(title: str, summary: str, source: str, added_by: str, tags: list[str]) -> Node:
    return Node(
        type=NodeType.METHOD,
        title=title,
        summary=summary,
        tags=tags,
        provenance=Provenance(added_by=added_by, source=source),
    )


def seed(
    graph: ResearchGraph, added_by: str = "rogue-play-cross", online: bool = True
) -> dict[str, str]:
    """Insert seed nodes and edges idempotently. Returns ids by short key."""
    if online:
        cmm = paper_node_from_metadata(
            fetch_arxiv_metadata(CMM_ID), added_by, tags=["memory", "recurrent"]
        )
        msa2 = paper_node_from_metadata(
            fetch_arxiv_metadata(MSA2_ID), added_by, tags=["attention", "long-context"]
        )
    else:
        from .seed_offline import OFFLINE_METADATA

        cmm = paper_node_from_metadata(
            OFFLINE_METADATA[CMM_ID], added_by, tags=["memory", "recurrent"]
        )
        msa2 = paper_node_from_metadata(
            OFFLINE_METADATA[MSA2_ID], added_by, tags=["attention", "long-context"]
        )

    cmm_src = f"https://arxiv.org/abs/{CMM_ID}"
    msa2_src = f"https://arxiv.org/abs/{MSA2_ID}"
    prov = lambda src: Provenance(added_by=added_by, source=src)

    methods = {
        "stm_ltm": _method(
            "Distinct matrix-valued short- and long-term memory",
            "CMM splits recurrent state into a short-term store tracking recent activity and a "
            "persistent long-term store, both matrix-valued with distinct roles.",
            cmm_src,
            added_by,
            ["memory", "t3"],
        ),
        "joint_transformer": _method(
            "Shared Transformer updating both memory stores",
            "One Transformer jointly updates the short- and long-term stores through bidirectional "
            "read-write, so each store can reorganize itself and read from or write to the other.",
            cmm_src,
            added_by,
            ["memory", "t3"],
        ),
        "nlm": _method(
            "Neuron-level models over activity history",
            "Each neuron has its own parameters that learn to use its recent activation history for "
            "computation, inherited from the Continuous Thought Machine.",
            cmm_src,
            added_by,
            ["memory"],
        ),
        "index_branch": _method(
            "Index Branch with softmax-pooled key compression",
            "MSA2's indexer scores KV blocks by a max over multi-head logits using only low-precision "
            "matrix multiplications and max reductions; learned softmax pooling compresses index keys.",
            msa2_src,
            added_by,
            ["sparse-attention", "retrieval"],
        ),
        "main_branch": _method(
            "Main Branch: shared-KV MQA with fine-grained blocks",
            "Shared-KV multi-query attention with expanded query heads and larger head dimensions, "
            "raising arithmetic intensity and allowing 16-token block selection.",
            msa2_src,
            added_by,
            ["sparse-attention"],
        ),
        "lookahead": _method(
            "2-layer indexer lookahead",
            "The indexer of layer n reads hidden states from two layers earlier, moving index scoring "
            "and KV loading off the critical path and enabling full KV-cache offloading in decoding.",
            msa2_src,
            added_by,
            ["sparse-attention", "prefetch"],
        ),
    }

    idea = Node(
        type=NodeType.IDEA,
        title="Plug-and-play multi-stage agent memory (T0-T3)",
        summary=(
            "A memory module beside the agent: T1 episodic log database, T2 curated semantic memory "
            "and research graph, T3 per-agent Titans-style nets for surprising and charged events. "
            "T3 emits cues resolved against T1/T2; prefetch at task start."
        ),
        status=Status.ACTIVE,
        tags=["memory", "multi-agent", "design"],
        provenance=prov(DESIGN_SOURCE),
    )

    ids: dict[str, str] = {}
    for key, node in [("cmm", cmm), ("msa2", msa2), *methods.items(), ("idea", idea)]:
        ids[key] = graph.upsert_node(node).id

    links = [
        (EdgeType.INTRODUCED_IN, "stm_ltm", "cmm"),
        (EdgeType.INTRODUCED_IN, "joint_transformer", "cmm"),
        (EdgeType.INTRODUCED_IN, "nlm", "cmm"),
        (EdgeType.INTRODUCED_IN, "index_branch", "msa2"),
        (EdgeType.INTRODUCED_IN, "main_branch", "msa2"),
        (EdgeType.INTRODUCED_IN, "lookahead", "msa2"),
        (EdgeType.INSPIRED_BY, "idea", "cmm"),
        (EdgeType.INSPIRED_BY, "idea", "msa2"),
        (EdgeType.INSPIRED_BY, "idea", "stm_ltm"),
        (EdgeType.INSPIRED_BY, "idea", "index_branch"),
        (EdgeType.INSPIRED_BY, "idea", "lookahead"),
    ]
    for et, s, t in links:
        src = (
            cmm_src
            if s in ("cmm", "stm_ltm", "joint_transformer", "nlm")
            else (
                msa2_src
                if s in ("msa2", "index_branch", "main_branch", "lookahead")
                else DESIGN_SOURCE
            )
        )
        if s == "idea":
            src = DESIGN_SOURCE
        graph.link(et, ids[s], ids[t], prov(src))
    return ids
