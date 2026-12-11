# Research graph seed

The research graph seeded from the three papers: 212 nodes and 468 edges.
Each node and edge carries a source pointer in `provenance.source` (a `file:line`, arXiv or DOI).
`graph.jsonl` is the interchange file; `graph.json`, `graph.dot` and `overview.mmd` are the same graph as JSON, Graphviz and Mermaid.
Import into a scratch database: `just rgraph --db <path>/graph.sqlite import control/src/graph/seed/graph.jsonl`
