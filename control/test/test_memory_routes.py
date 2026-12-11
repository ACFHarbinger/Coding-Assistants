"""``/ca/memory`` over HTTP, roles, worker outages, and rules the fixtures do not reach."""

from __future__ import annotations

import ast
import contextlib
import io
import os
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

from src.agents import workers
from src.agents.memory import consolidation
from src.agents.memory.text import f32, f32_shortest
from src.agents.routes import ANY, OVERSEER
from src.agents.routes import memory as family
from src.agents.store import memories, memory_links, memory_vectors, open_hub
from src.agents.store.memory_consolidation import consolidation_clusters
from src.server import accounts
from support import ServerCase
from test_memory_support import MemoryHome, needs_worker

CONTROL = Path(__file__).resolve().parents[1]


def _restart_worker() -> None:
    """Stop the shared memory worker so the next call starts one with the current environment."""
    workers.worker(memory_vectors.WORKER).stop()


class StdlibOnlyTest(unittest.TestCase):
    """The server-side memory code imports only the standard library and ``src``."""

    def test_imports(self) -> None:
        files = [CONTROL / "src/agents/routes/memory.py", *sorted((CONTROL / "src/agents/memory").glob("*.py")),
                 *sorted((CONTROL / "src/agents/store").glob("memor*.py"))]
        self.assertGreaterEqual(len(files), 8)
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                for name in names:
                    top = name.split(".")[0]
                    with self.subTest(file=path.name, module=name):
                        self.assertTrue(top == "src" or top == "__future__" or top in sys.stdlib_module_names)


class RouteRowsTest(unittest.TestCase):
    def test_nineteen_rows_and_their_roles(self) -> None:
        self.assertEqual(len(family.ROUTES), 19)
        overseer = {(row.method, row.path) for row in family.ROUTES if row.role == OVERSEER}
        self.assertEqual(overseer, {("POST", "/ca/memory/reindex"), ("POST", "/ca/memory/consolidate")})
        self.assertTrue(all(row.role in (ANY, OVERSEER) for row in family.ROUTES))

    def test_f32_shortest(self) -> None:
        self.assertEqual(f32_shortest(0.6651396751403809), 0.6651397)
        self.assertEqual(f32_shortest(f32(1 / 61) + f32(1 / 63)), 0.03226646)
        self.assertEqual(f32(f32_shortest(0.032786883413791656)), 0.032786883413791656)
        self.assertEqual(f32_shortest(0.0), 0.0)


class CountArgumentTest(ServerCase):
    """``usize`` counts: anything past ``usize::MAX`` or 20 digits is a 400, never a 500."""

    def test_huge_counts_are_refused(self) -> None:
        self.start()
        nines = "9" * 4400  # int() itself refuses strings this long
        usize_max = 2**64 - 1
        refused = f"must be a whole number, 0 or more up to {usize_max}"
        cases = [
            ("GET", f"/ca/memory/search/semantic?query=x&limit={nines}", None, f"limit {refused}"),
            ("GET", f"/ca/memory/search/hybrid?query=x&limit={usize_max + 1}", None, f"limit {refused}"),
            ("GET", f"/ca/memory/nobody/related?depth={nines}", None,
             "depth must be a whole number, 0 or more up to 255"),
            ("GET", f"/ca/memory/nobody/link-suggestions?limit={nines}", None, f"limit {refused}"),
            ("GET", f"/ca/memory/nobody/link-suggestions?limit=0{usize_max}", None, f"limit {refused}"),
            ("POST", "/ca/memory/compact", {"keep_newest": usize_max + 1}, f"keep_newest {refused}"),
            ("POST", "/ca/memory/nobody/link-suggestions", {"mode": "suggest", "limit": 10**30}, f"limit {refused}"),
            # json.loads refuses this before the route runs: still a 400
            ("POST", "/ca/memory/compact", b'{"keep_newest": ' + nines.encode() + b"}", "request body is not valid JSON: number out of range"),
        ]
        for method, path, body, error in cases:
            with self.subTest(method=method, path=path[:60]):
                got, _, out = self.call(method, path, body)
                self.assertEqual((got, out), (400, {"error": error}))

    def test_largest_counts_are_taken(self) -> None:
        self.start()
        for value in (2**63, 2**64 - 1):
            with self.subTest(value=value):
                got, _, out = self.call("GET", f"/ca/memory/nobody/link-suggestions?limit={value}")
                self.assertEqual((got, out), (404, {"error": "not found: nobody"}))
                got, _, out = self.call("POST", "/ca/memory/compact", {"keep_newest": value})
                self.assertEqual(got, 200, out)


@needs_worker
class MemoryHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"CA_MEMORY_EMBEDDER": "test-hash"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, body: str, **fields) -> dict:
        payload = {"tier": "short_term", "scope": "global", "body": body, **fields}
        status, _, out = self.call("POST", "/ca/memory", payload)
        self.assertEqual(status, 200, out)
        return out

    def test_write_list_search_and_scores(self) -> None:
        self.start()
        first = self.write("Retry the checkout payment call three times.", title="Checkout", tags=["checkout"])
        self.write("Release notes ship on Fridays.", agent="gemini")
        status, _, listed = self.call("GET", "/ca/memory?tier=short-term")
        self.assertEqual((status, [m["id"] for m in listed][-1]), (200, first["id"]))
        status, _, found = self.call("GET", "/ca/memory/search?query=checkout")
        self.assertEqual([m["id"] for m in found], [first["id"]])
        status, _, hits = self.call("GET", "/ca/memory/search/semantic?query=checkout%20payment&limit=1")
        self.assertEqual((status, len(hits), hits[0]["id"]), (200, 1, first["id"]))
        self.assertEqual(hits[0]["score"], f32_shortest(hits[0]["score"]))  # an f32, as Tauri sent it
        status, _, fused = self.call("GET", "/ca/memory/search/hybrid?query=checkout")
        self.assertEqual((status, fused[0]["id"], fused[0]["score"]), (200, first["id"], 0.032786883))
        status, _, topic = self.call("GET", "/ca/memory/topic?query=e")
        self.assertEqual((status, list(topic)), (200, ["gemini", "unattributed"]))

    def test_bad_arguments(self) -> None:
        self.start()
        cases = [
            ("POST", "/ca/memory", {"tier": "short", "scope": "global"}, 400, "body must be a string"),
            ("POST", "/ca/memory", {"tier": "x", "scope": "global", "body": "b"}, 400,
             "invalid argument: unknown memory tier: x (expected one of: short_term, episodic, semantic)"),
            ("POST", "/ca/memory", {"tier": "short", "scope": "global", "body": "b", "tags": "x"}, 400,
             "tags must be a list of strings or null"),
            ("GET", "/ca/memory?include_stale=yes", None, 400, "include_stale must be true or false"),
            ("GET", "/ca/memory/search/semantic?query=x&limit=-1", None, 400, 
             "limit must be a whole number, 0 or more up to 18446744073709551615"),
            ("GET", "/ca/memory/nobody/related?depth=256", None, 400,
             "depth must be a whole number, 0 or more up to 255"),
            ("PATCH", "/ca/memory/nobody", {"body": "x"}, 404, "not found: nobody"),
            ("POST", "/ca/memory/nobody/stale", {"stale": 1}, 400, "stale must be true or false"),
            ("POST", "/ca/memory/nobody/link-suggestions", {"mode": "always"}, 400,
             "unknown link_suggestion_mode: always"),
            ("POST", "/ca/memory/consolidate", {"model_config": None}, 400, "model_config must be an object"),
        ]
        for method, path, body, status, error in cases:
            with self.subTest(method=method, path=path):
                got, _, out = self.call(method, path, body)
                self.assertEqual((got, out), (status, {"error": error}))

    def test_partner_may_not_reindex_or_consolidate(self) -> None:
        overseer = accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        for path in ("/ca/memory/reindex", "/ca/memory/consolidate"):
            with self.subTest(path=path):
                self.assertEqual(self.call("POST", path, {}, token=partner)[0], 403)
        self.assertEqual(self.call("GET", "/ca/memory", token=partner)[0], 200)
        self.assertEqual(self.call("POST", "/ca/memory/reindex", {}, token=overseer)[:3:2], (200, 0))


@needs_worker
class MemoryStoreTest(MemoryHome):
    def test_delete_leaves_the_vector_and_search_skips_it(self) -> None:
        with open_hub() as hub:
            kept = memories.write_memory(hub, "semantic", "global", None, None, None, "deploy window rules", [])
            gone = memories.write_memory(hub, "semantic", "global", None, None, None, "deploy window rules", [])
            memories.delete_memory(hub, gone["id"])
            hits = memory_vectors.search_memories_semantic(hub, "deploy window", 10)
            self.assertEqual([r["id"] for r, _ in hits], [kept["id"]])
            self.assertEqual(memory_vectors.call(hub, "knn", {"vector": [0.0] * 383 + [1.0]}).__len__(), 2)

    def test_promote_writes_no_vector_until_reindex(self) -> None:
        with open_hub() as hub:
            source = memories.write_memory(hub, "short_term", "global", None, None, None, "note", [])
            memories.promote_memory(hub, source["id"], "episodic")
            self.assertEqual(memory_vectors.reindex_memory_vectors(hub), 1)
            self.assertEqual(memory_vectors.reindex_memory_vectors(hub), 0)

    def test_a_changed_model_marker_rebuilds_every_vector(self) -> None:
        with open_hub() as hub:
            for body in ("one", "two", "three"):
                memories.write_memory(hub, "semantic", "global", None, None, None, body, [])
            hub.conn.execute("UPDATE meta SET value = 'openai-text-embedding-3-small-384' WHERE key = 'embedding_model'")
            self.assertEqual(memory_vectors.call(hub, "ensure", {}), {"rebuilt": 3})
            self.assertEqual(memory_vectors.call(hub, "ensure", {}), {"rebuilt": None})
            marker = hub.conn.execute("SELECT value FROM meta WHERE key = 'embedding_model'").fetchone()[0]
        self.assertEqual(marker, "minilm-l6-v2")

    def test_consolidation_without_an_llm_client_changes_nothing(self) -> None:
        with open_hub() as hub:
            for body in ("checkout retry backoff", "checkout retry idempotency"):
                memories.write_memory(hub, "short_term", "global", None, None, None, body, [])
            self.assertEqual(len(consolidation_clusters(hub)), 1)
        report = consolidation.consolidate({"provider": "none"}, None)
        self.assertEqual(report, {"clusters": 1, "consolidated": 0, "skipped": 1, "notice": consolidation.SKIPPED})
        with open_hub() as hub:
            self.assertEqual(len(memories.list_memories(hub)), 2)

    def test_injected_summarizer_gets_rusts_prompt(self) -> None:
        with open_hub() as hub:
            for body in ("checkout retry backoff", "checkout retry idempotency"):
                memories.write_memory(hub, "short_term", "global", None, None, None, body, [])
        prompts: list[tuple] = []

        def summarize(config, prompt, workspace):
            prompts.append((config, prompt, workspace))
            return "Checkout retries use backoff and an idempotency key."

        report = consolidation.consolidate({"provider": "x"}, "/work", summarize)
        self.assertEqual(report["consolidated"], 1)
        self.assertEqual(prompts, [({"provider": "x"}, consolidation.PROMPT.format(
            source="- checkout retry idempotency\n- checkout retry backoff"), "/work")])
        with open_hub() as hub:
            live = memories.list_memories(hub)
            self.assertEqual([(m["tier"], m["agent_id"]) for m in live], [("episodic", "system:consolidation")])
            links = memory_links.list_memory_links(hub, live[0]["id"])
        self.assertEqual({link["relation"] for link in links}, {"consolidated_into"})


@needs_worker
class WorkerOutageTest(MemoryHome):
    """Rust swallows embedder failures on write and search; reindex reports them."""

    EMBEDDER = "minilm"

    def setUp(self) -> None:
        super().setUp()
        _restart_worker()
        self.addCleanup(_restart_worker)
        quiet = contextlib.redirect_stderr(io.StringIO())  # the server logs each degraded search
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def test_missing_model(self) -> None:
        with mock.patch.dict(os.environ, {"CA_MEMORY_MODEL_DIR": str(self.home / "no-model")}):
            with open_hub() as hub:
                written = memories.write_memory(hub, "semantic", "global", None, None, None, "kept anyway", [])
                self.assertEqual(memory_vectors.search_memories_semantic(hub, "kept", 5), [])
                with self.assertRaises(Exception) as caught:
                    memory_vectors.reindex_memory_vectors(hub)
        self.assertEqual(getattr(caught.exception, "status", None), 503)
        self.assertIn("local MiniLM embedding unavailable", str(caught.exception))
        self.assertNotIn(str(self.home), str(caught.exception))
        self.assertEqual(written["body"], "kept anyway")
        conn = sqlite3.connect(self.home / "hub.db")
        try:  # a failed rebuild leaves the marker unset, so the next call tries again
            self.assertIsNone(conn.execute("SELECT value FROM meta WHERE key = 'embedding_model'").fetchone())
        finally:
            conn.close()

    def test_worker_that_cannot_start(self) -> None:
        with mock.patch.dict(os.environ, {"CA_WORKER_PYTHON": str(self.home / "no-python")}):
            _restart_worker()
            with open_hub() as hub:
                memories.write_memory(hub, "semantic", "global", None, None, None, "kept anyway", [])
                self.assertEqual(memory_vectors.search_memories_semantic(hub, "kept", 5), [])
                with self.assertRaises(Exception) as caught:
                    memory_vectors.reindex_memory_vectors(hub)
                self.assertEqual(getattr(caught.exception, "status", None), 503)
                self.assertEqual(len(memories.list_memories(hub)), 1)


if __name__ == "__main__":
    unittest.main()
