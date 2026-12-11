"""``GET /ca/memory/graph`` (plan D3, lane S1): nodes and links in one reply.

The route has no Tauri command and no golden fixture. Its nodes must agree with
``hub_related_memories`` (which the ``store_memory`` fixtures already pin), so every case
checks the node set against ``related_memories`` for the same depth. Cases marked with a Rust
test name are ported from ``crates/hub/src/store/tests/roster_memory.rs``.

Vector upserts are stubbed out: these tests never start the memory worker.
"""

from __future__ import annotations

from unittest import mock

from src.agents.routes import ANY
from src.agents.routes import memory as family
from src.agents.store import memories, memory_links, memory_vectors, open_hub
from src.server import accounts
from support import ServerCase


class GraphCase(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = mock.patch.object(memory_vectors, "try_upsert", lambda *args: None)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.start()

    def write(self, title: str, agent: str | None = "claude", tags: list[str] | None = None) -> str:
        with open_hub() as hub:
            return memories.write_memory(hub, "episodic", "global", agent, None, title,
                                         f"{title} body", tags or [])["id"]

    def link(self, a: str, b: str, relation: str | None = None, by: str = "human") -> str:
        with open_hub() as hub:
            return memory_links.link_memories(hub, a, b, relation, by)["id"]

    def stale(self, memory_id: str) -> None:
        with open_hub() as hub:
            memories.mark_memory_stale(hub, memory_id, True)

    def graph(self, memory_id: str, depth: int | None = None) -> dict:
        path = f"/ca/memory/graph?memory_id={memory_id}" + ("" if depth is None else f"&depth={depth}")
        status, _, payload = self.call("GET", path)
        self.assertEqual(status, 200, payload)
        return payload

    def assert_matches_related(self, memory_id: str, depth: int, reply: dict) -> None:
        with open_hub() as hub:
            related = {found["id"] for found in memory_links.related_memories(hub, memory_id, depth)}
        self.assertEqual({node["id"] for node in reply["nodes"][1:]}, related)


class RowTest(ServerCase):
    def test_row_is_any_and_comes_before_the_id_rows(self) -> None:
        rows = [(row.method, row.path) for row in family.ROUTES]
        self.assertIn(("GET", "/ca/memory/graph"), rows)
        row = family.ROUTES[rows.index(("GET", "/ca/memory/graph"))]
        self.assertEqual(row.role, ANY)
        first_id_row = min(i for i, (_, path) in enumerate(rows) if "{id}" in path)
        self.assertLess(rows.index(("GET", "/ca/memory/graph")), first_id_row)


class GraphShapeTest(GraphCase):
    def test_across_authors_with_duplicate_edges(self) -> None:
        # memory_links_connect_related_memories_across_authors
        claude = self.write("checkout decision", "claude", ["checkout"])
        grok = self.write("payment options", "grok", ["payments"])
        unrelated = self.write("brand palette", "gemini")
        agrees = self.link(claude, grok, "agrees")
        auto = self.link(claude, grok, None, "system:auto-link")

        reply = self.graph(claude)
        self.assertEqual(reply["memory_id"], claude)
        self.assertEqual(reply["depth"], 1)
        self.assertEqual([node["id"] for node in reply["nodes"]], [claude, grok])
        self.assertEqual([node["hops"] for node in reply["nodes"]], [0, 1])
        self.assertNotIn(unrelated, {node["id"] for node in reply["nodes"]})
        # Both edges stay: two observers converging is signal, not a duplicate.
        self.assertEqual({link["id"] for link in reply["links"]}, {agrees, auto})
        self.assertEqual({link["relation"] for link in reply["links"]}, {"agrees", None})
        self.assertEqual(reply["total_nodes"], 2)
        self.assertFalse(reply["truncated"])
        self.assertEqual(reply["node_limit"], family.GRAPH_NODE_LIMIT)
        self.assert_matches_related(claude, 1, reply)

        # Listing from the other end finds the same edges (undirected lookup).
        back = self.graph(grok)
        self.assertEqual([node["id"] for node in back["nodes"]], [grok, claude])
        self.assertEqual({link["id"] for link in back["links"]}, {agrees, auto})

    def test_nodes_are_memory_records_plus_hops(self) -> None:
        a = self.write("a", "claude", ["x"])
        b = self.write("b", None)
        self.link(a, b)
        reply = self.graph(a)
        with open_hub() as hub:
            expected = memories.get_memory(hub, b)
        self.assertEqual(reply["nodes"][1], {**expected, "hops": 1})
        self.assertEqual(set(reply["links"][0]),
                         {"id", "from_memory_id", "to_memory_id", "relation", "created_by", "created_at"})

    def test_lonely_memory_is_a_graph_of_one(self) -> None:
        a = self.write("alone")
        reply = self.graph(a, 3)
        self.assertEqual([node["id"] for node in reply["nodes"]], [a])
        self.assertEqual(reply["links"], [])
        self.assertEqual(reply["total_nodes"], 1)


class GraphWalkTest(GraphCase):
    def chain(self) -> list[str]:
        """a -> b <- c -> d -> e: link direction is ignored by the walk."""
        ids = [self.write(name) for name in "abcde"]
        a, b, c, d, e = ids
        self.link(a, b)
        self.link(c, b)
        self.link(c, d)
        self.link(d, e)
        return ids

    def test_depth_one_to_three(self) -> None:
        a, b, c, d, e = self.chain()
        for depth, expected in ((1, [a, b]), (2, [a, b, c]), (3, [a, b, c, d])):
            with self.subTest(depth=depth):
                reply = self.graph(a, depth)
                self.assertEqual([node["id"] for node in reply["nodes"]], expected)
                self.assertEqual([node["hops"] for node in reply["nodes"]], list(range(depth + 1)))
                self.assertEqual(len(reply["links"]), depth)
                self.assert_matches_related(a, depth, reply)
        self.assertNotIn(e, {node["id"] for node in self.graph(a, 3)["nodes"]})

    def test_from_the_middle_orders_by_hops(self) -> None:
        a, b, c, d, e = self.chain()
        reply = self.graph(c, 2)
        hops = {node["id"]: node["hops"] for node in reply["nodes"]}
        self.assertEqual(hops, {c: 0, b: 1, d: 1, a: 2, e: 2})
        self.assertEqual([node["hops"] for node in reply["nodes"]], sorted(hops.values()))
        self.assertEqual(len(reply["links"]), 4)
        self.assert_matches_related(c, 2, reply)

    def test_a_cycle_keeps_every_edge_once(self) -> None:
        a, b, c = (self.write(name) for name in "abc")
        ab, bc, ca = self.link(a, b), self.link(b, c), self.link(c, a)
        reply = self.graph(a, 3)
        self.assertEqual({node["id"]: node["hops"] for node in reply["nodes"]}, {a: 0, b: 1, c: 1})
        self.assertEqual(sorted(link["id"] for link in reply["links"]), sorted([ab, bc, ca]))
        self.assert_matches_related(a, 3, reply)

    def test_links_to_nodes_past_the_depth_are_left_out(self) -> None:
        a, b, c, d, e = self.chain()
        reply = self.graph(a, 1)
        ends = {end for link in reply["links"] for end in (link["from_memory_id"], link["to_memory_id"])}
        self.assertEqual(ends, {a, b})


class GraphStaleTest(GraphCase):
    def test_stale_centre_is_kept_and_flagged(self) -> None:
        a, b = self.write("a"), self.write("b")
        self.link(a, b)
        self.stale(a)
        reply = self.graph(a)
        self.assertEqual([(node["id"], node["stale"]) for node in reply["nodes"]], [(a, True), (b, False)])
        self.assertEqual(len(reply["links"]), 1)

    def test_stale_neighbours_are_left_out_as_in_related(self) -> None:
        a, b, c = (self.write(name) for name in "abc")
        self.link(a, b)
        self.link(b, c)
        self.stale(b)
        reply = self.graph(a, 2)
        # The walk passes through the stale memory, as related_memories does, so c is a node
        # with no link to the rest of the graph.
        self.assertEqual({node["id"]: node["hops"] for node in reply["nodes"]}, {a: 0, c: 2})
        self.assertEqual(reply["links"], [])
        self.assert_matches_related(a, 2, reply)


class GraphCapTest(GraphCase):
    def test_cap_drops_the_farthest_and_says_so(self) -> None:
        centre = self.write("hub")
        near = [self.write(f"near {i}") for i in range(3)]
        far = [self.write(f"far {i}") for i in range(3)]
        for node in near:
            self.link(centre, node)
        for node in far:
            self.link(near[0], node)
        with open_hub() as hub:
            full = family.memory_graph(hub, centre, 2)
            cut = family.memory_graph(hub, centre, 2, node_limit=4)
        self.assertEqual(full["total_nodes"], 7)
        self.assertFalse(full["truncated"])
        self.assertEqual(cut["total_nodes"], 7)
        self.assertEqual(cut["node_limit"], 4)
        self.assertTrue(cut["truncated"])
        self.assertEqual([node["id"] for node in cut["nodes"]][0], centre)
        self.assertEqual({node["id"] for node in cut["nodes"][1:]}, set(near))
        self.assertEqual(len(cut["links"]), 3)

    def test_route_uses_the_module_limit(self) -> None:
        centre = self.write("hub")
        for i in range(5):
            self.link(centre, self.write(f"leaf {i}"))
        with mock.patch.object(family, "GRAPH_NODE_LIMIT", 3):
            reply = self.graph(centre)
        self.assertEqual((reply["total_nodes"], reply["node_limit"], len(reply["nodes"])), (6, 3, 3))
        self.assertTrue(reply["truncated"])
        self.assertEqual(len(reply["links"]), 2)


class GraphRefusalTest(GraphCase):
    def test_bad_arguments(self) -> None:
        a = self.write("a")
        cases = [
            ("/ca/memory/graph", 400, "memory_id is required"),
            ("/ca/memory/graph?memory_id=", 400, "memory_id is required"),
            (f"/ca/memory/graph?memory_id={a}&depth=0", 400, "depth must be a whole number from 1 to 3"),
            (f"/ca/memory/graph?memory_id={a}&depth=4", 400, "depth must be a whole number from 1 to 3"),
            (f"/ca/memory/graph?memory_id={a}&depth=01", 400, "depth must be a whole number from 1 to 3"),
            (f"/ca/memory/graph?memory_id={a}&depth=-1", 400, "depth must be a whole number from 1 to 3"),
            (f"/ca/memory/graph?memory_id={a}&depth=%D9%A3", 400, "depth must be a whole number from 1 to 3"),
            (f"/ca/memory/graph?memory_id={a}&depth=" + "9" * 5000, 400, "depth must be a whole number from 1 to 3"),
            ("/ca/memory/graph?memory_id=nobody", 404, "not found: nobody"),
        ]
        for path, status, error in cases:
            with self.subTest(path=path[:70]):
                got, _, payload = self.call("GET", path)
                self.assertEqual((got, payload), (status, {"error": error}))

    def test_other_methods_are_405(self) -> None:
        status, _, _ = self.call("POST", "/ca/memory/graph", {})
        self.assertEqual(status, 405)


class GraphRoleTest(GraphCase):
    def test_a_partner_may_read_the_graph(self) -> None:
        a, b = self.write("a"), self.write("b")
        self.link(a, b)
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        status, _, payload = self.call("GET", f"/ca/memory/graph?memory_id={a}", token=partner)
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["nodes"]), 2)
        status, _, _ = self.call("GET", f"/ca/memory/graph?memory_id={a}")
        self.assertEqual(status, 401)
