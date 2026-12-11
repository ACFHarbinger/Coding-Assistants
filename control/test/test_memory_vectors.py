"""MiniLM vectors and search against ``fixtures/golden/vectors/`` (real model, real vec0).

* ``vectors.json``: every recorded vector, cosine >= 0.9999 (plan §7).
* ``storage.json``: the vec0 layout, upsert row ids, the model marker.
* ``search.json``: plain, semantic and hybrid results over 30 seeded memories.

The stored rows are read back with sqlite-vec in the worker's interpreter (stdlib ``sqlite3``
cannot read a vec0 table).
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
import subprocess
import unittest
from unittest import mock

import golden_support as g
from src.agents import workers
from src.agents.memory.text import memory_text, tags_from_json
from src.agents.store import memories, memory_links, memory_vectors, open_hub
from src.agents.store.jsontext import to_compact
from src.shared.errors import JobError
from test_memory_support import FASTEMBED_REPO_DIR, MemoryHome, model_dir, needs_model, needs_worker

AREA = "vectors"
MIN_COSINE = 0.9999

_READ_ROWS = """
import json, sqlite3, sys, sqlite_vec
conn = sqlite3.connect(sys.argv[1])
conn.enable_load_extension(True)
sqlite_vec.load(conn)
rows = conn.execute("SELECT rowid, memory_id, hex(embedding) FROM memory_vectors ORDER BY rowid").fetchall()
pair = None
if len(sys.argv) > 3:
    pair = conn.execute(
        "SELECT vec_distance_cosine(a.embedding, b.embedding) FROM memory_vectors a, memory_vectors b "
        "WHERE a.memory_id = ? AND b.memory_id = ?", (sys.argv[2], sys.argv[3])).fetchone()[0]
print(json.dumps({"rows": rows, "distance": pair}))
"""


def read_vectors(db: str, pair: tuple[str, str] | None = None) -> dict:
    """``{"rows": [[rowid, memory_id, hex], ...], "distance": cosine distance of ``pair``}``."""
    done = subprocess.run([workers.python_command(), "-c", _READ_ROWS, db, *(pair or ())],
                          capture_output=True, text=True, timeout=60, check=True)
    return json.loads(done.stdout)


def floats(hex_text: str) -> list[float]:
    import struct

    raw = bytes.fromhex(hex_text)
    return list(struct.unpack(f"<{len(raw) // 4}f", raw))


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def marker(home) -> str | None:
    conn = sqlite3.connect(home / "hub.db")
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'embedding_model'").fetchone()
    finally:
        conn.close()
    return None if row is None else row[0]


@needs_model
class VectorFixtureTest(MemoryHome):
    EMBEDDER = "minilm"

    def test_every_recorded_vector_is_reproduced(self) -> None:
        fixture = g.load_fixture(AREA, "vectors.json")
        with open_hub() as hub:
            for text in fixture["texts"]:
                memory_vectors.upsert_memory_vector(hub, text["key"], None, text["text"], [])
        stored = {memory_id: floats(blob) for _, memory_id, blob in read_vectors(str(self.home / "hub.db"))["rows"]}
        self.assertEqual(len(stored), len(fixture["texts"]))
        worst = 1.0
        for text in fixture["texts"]:
            mine = stored[text["key"]]
            self.assertEqual(len(mine), fixture["dimension"])
            similarity = cosine(mine, text["vector"])
            worst = min(worst, similarity)
            self.assertGreaterEqual(similarity, MIN_COSINE, text["key"])
            self.assertAlmostEqual(math.sqrt(sum(x * x for x in mine)), text["l2_norm"], places=5)
        self.assertGreaterEqual(worst, MIN_COSINE)
        self.assertEqual(marker(self.home), fixture["model"]["hub_model_id"])

    def test_storage_layout_and_upsert_row_ids(self) -> None:
        fixture = g.load_fixture(AREA, "storage.json")
        example = fixture["example_row"]
        with open_hub() as hub:
            memory_vectors.upsert_memory_vector(hub, "row-a", None, example["text"], [])
            memory_vectors.upsert_memory_vector(
                hub, "row-b", None, "SQLite stores memory vectors in a vec0 virtual table.", [])
            memory_vectors.upsert_memory_vector(hub, "row-a", None, example["text"], [])
        found = read_vectors(str(self.home / "hub.db"), ("row-a", "row-b"))
        rows = found["rows"]
        self.assertEqual([[rowid, memory_id] for rowid, memory_id, _ in rows], fixture["row_ids_in_order"])
        self.assertEqual(len(rows), fixture["row_count_after_upserts"])
        rowid, _, blob = next(row for row in rows if row[1] == "row-a")
        self.assertEqual(rowid, example["rowid"])
        self.assertEqual(len(blob) // 2, fixture["bytes_per_vector"])
        self.assertGreaterEqual(cosine(floats(blob), floats(example["embedding_hex"])), MIN_COSINE)
        for mine, recorded in zip(floats(blob)[:4], example["first_4_floats"]):
            self.assertAlmostEqual(mine, recorded, places=4)
        self.assertAlmostEqual(found["distance"], fixture["example_distance"]["vec_distance_cosine"], places=4)

        conn = sqlite3.connect(self.home / "hub.db")
        try:
            schema = [{"type": t, "name": n, "sql": s} for t, n, s in conn.execute(
                "SELECT type, name, sql FROM sqlite_master WHERE name LIKE 'memory_vectors%' ORDER BY name")]
        finally:
            conn.close()
        self.assertEqual(schema, fixture["schema"])
        self.assertEqual(marker(self.home), fixture["meta_embedding_model"])


def _round6(value: float) -> float:
    rounded = round(value * 1e6) / 1e6
    return 0.0 if rounded == 0.0 else rounded


@needs_model
class SearchFixtureTest(MemoryHome):
    """``search.json``: every leg and result. Similarities agree to 1e-5 (the vectors to 0.9999+)."""

    EMBEDDER = "minilm"

    def setUp(self) -> None:
        super().setUp()
        self.fixture = g.load_fixture(AREA, "search.json")
        self.keys: dict[str, str] = {}
        with open_hub() as hub:
            for seed in self.fixture["seeds"]["memories"]:
                written = memories.write_memory(hub, seed["tier"], seed["scope"], seed["agent_id"],
                                                seed["workspace_path"], seed["title"], seed["body"], seed["tags"])
                self.keys[written["id"]] = seed["id"]
            self.assertEqual(memory_vectors.reindex_memory_vectors(hub), 0, "every seed has a vector")

    def semantic(self, case: dict) -> None:
        with open_hub() as hub:
            hits = memory_vectors.search_memories_semantic(hub, case["query"], case["limit"], None, case["tier"])
        self.assertEqual([self.keys[r["id"]] for r, _ in hits], [hit["id"] for hit in case["results"]], case["query"])
        for (_, similarity), hit in zip(hits, case["results"]):
            self.assertAlmostEqual(similarity, hit["similarity"], delta=1e-5)

    def hybrid(self, case: dict) -> None:
        with open_hub() as hub:
            hits = memory_vectors.search_memories_hybrid(hub, case["query"], case["limit"], case["scope"], None,
                                                         case["workspace_path"])
            semantic = memory_vectors.search_memories_semantic(hub, case["query"], case["limit"] * 2, case["scope"],
                                                               None, case["workspace_path"])
        self.assertEqual([self.keys[r["id"]] for r, _ in semantic], case["legs"]["semantic_top_2x_limit"])
        self.assertIsNone(case["boundary_tie"])
        # The recorder lists equal scores by seed key; this port orders them by body, then id.
        canonical = sorted(((self.keys[r["id"]], _round6(score)) for r, score in hits), key=lambda p: (-p[1], p[0]))
        self.assertEqual([{"id": key, "score": score} for key, score in canonical], case["results"], case["query"])
        for (first, a), (second, b) in zip(hits, hits[1:]):
            self.assertGreaterEqual(a, b)
            if a == b:
                self.assertLessEqual((first["body"], first["id"]), (second["body"], second["id"]))

    def test_plain_semantic_and_hybrid_cases(self) -> None:
        for case in self.fixture["cases"]:
            with self.subTest(query=case["query"]):
                with open_hub() as hub:
                    plain = [self.keys[r["id"]] for r in memories.search_memories(hub, case["query"])]
                self.assertEqual(plain, case["plain"]["results"])
                self.semantic(case["semantic"])
                self.hybrid(case["hybrid"])

    def test_filtered_cases(self) -> None:
        for case in self.fixture["filtered_cases"]:
            with self.subTest(call=case["call"], query=case["query"]):
                if case["call"] == "search_memories_hybrid":
                    self.hybrid(case)
                else:
                    self.semantic(case)

    def test_a_tie_is_ordered_by_body(self) -> None:
        sqlite_case = next(c for c in self.fixture["cases"] if c["query"] == "sqlite")["hybrid"]
        self.assertEqual(sqlite_case["results"][0]["score"], sqlite_case["results"][1]["score"])
        with open_hub() as hub:
            hits = memory_vectors.search_memories_hybrid(hub, "sqlite", 5)
        tied = [r["body"] for r, score in hits if score == hits[0][1]]
        self.assertEqual(len(tied), 2)
        self.assertEqual(tied, sorted(tied))


@needs_model
class FlatModelDirTest(MemoryHome):
    """``CA_MEMORY_MODEL_DIR`` naming a plain directory of model files (symlinks; nothing copied).

    fastembed takes the 256-token limit from ``tokenizer_config.json``. Without that file the
    worker must refuse, not fall back to 512 tokens (cosine 0.917 on the 3881-char text).
    """

    EMBEDDER = "minilm"

    def setUp(self) -> None:
        super().setUp()
        source = model_dir()
        candidates = [source] + sorted((source / FASTEMBED_REPO_DIR / "snapshots").glob("*"))
        self.snapshot = next(c for c in candidates if (c / "model.onnx").is_file())
        self.flat = self.home.parent / "flat-model"
        self.flat.mkdir()
        for name in ("model.onnx", "tokenizer.json"):
            (self.flat / name).symlink_to((self.snapshot / name).resolve())

    def embed(self, text: str) -> list[float]:
        with mock.patch.dict(os.environ, {"CA_MEMORY_MODEL_DIR": str(self.flat)}), open_hub() as hub:
            return memory_vectors.call(hub, "embed", {"text": text})

    def test_missing_tokenizer_config_is_503(self) -> None:
        with self.assertRaises(JobError) as caught:
            self.embed("hello")
        self.assertEqual(caught.exception.status, 503)
        self.assertIn("tokenizer_config.json", str(caught.exception))

    def test_long_text_truncates_at_256_tokens(self) -> None:
        name = "tokenizer_config.json"
        (self.flat / name).symlink_to((self.snapshot / name).resolve())
        fixture = g.load_fixture(AREA, "vectors.json")
        longest = max(fixture["texts"], key=lambda text: len(text["text"]))
        self.assertGreater(len(longest["text"]), 2000)  # well past 512 tokens
        self.assertGreaterEqual(cosine(self.embed(longest["text"]), longest["vector"]), MIN_COSINE)


class RustSeededRowsTest(MemoryHome):
    """List, links, related and topic on ``schema/seeded-hub.db`` give the rows Rust seeded.

    The outputs are normalised with the normaliser that reproduces ``seeded-rows.json``, so
    ``<uuid:n>`` and ``<ts:n>`` mean the same rows on both sides. No worker is needed.
    """

    def setUp(self) -> None:
        super().setUp()
        self.home.mkdir(parents=True)
        g.reassemble_seeded_db(self.home)
        conn = g.read_connection(self.home / "hub.db")
        try:
            raw: dict[str, object] = {}
            for table in g.table_names(conn):  # as g.seeded_rows builds it, keeping the normaliser
                if table == "memory_vectors":
                    continue
                try:
                    rows = g.query_objects(conn, f'SELECT rowid AS _rowid, * FROM "{table}"')
                except sqlite3.OperationalError:
                    rows = g.query_objects(conn, f'SELECT * FROM "{table}"')
                rows.sort(key=to_compact)
                raw[table] = rows
        finally:
            conn.close()
        self.norm = g.Normalizer.new()
        self.seeded = g.load_fixture("schema", "seeded-rows.json")
        # The recorder's numbering. stdlib sqlite3 cannot read the vec0 table; its shadow tables are here.
        expected = {table: rows for table, rows in self.seeded.items() if table != "memory_vectors"}
        self.assertEqual(self.norm.normalize(raw), expected)
        self.rows = {row["id"]: row for row in self.seeded["memories"]}
        self.links = {row["id"]: row for row in self.seeded["memory_links"]}

    def record(self, memory_id: str) -> dict:
        """A seeded ``memories`` row as the ``MemoryRecord`` Rust returns (``stale`` a bool)."""
        row = self.rows[memory_id]
        return {key: (value != 0 if key == "stale" else value) for key, value in row.items() if key != "_rowid"}

    def link(self, link_id: str) -> dict:
        return {key: value for key, value in self.links[link_id].items() if key != "_rowid"}

    def test_reads_match_the_seeded_rows(self) -> None:
        self.assertEqual(sorted(self.rows), ["<uuid:6>", "<uuid:7>", "<uuid:8>"])
        newest_first = sorted(self.rows, key=lambda memory_id: self.rows[memory_id]["created_at"], reverse=True)
        self.assertEqual(newest_first, ["<uuid:8>", "<uuid:7>", "<uuid:6>"])  # <ts:28>, <ts:27>, <ts:26>
        with open_hub() as hub:
            listed = memories.list_memories(hub, include_stale=True)
            raw_ids = {self.norm.normalize(m["id"]): m["id"] for m in listed}
            first = raw_ids["<uuid:6>"]
            links = memory_links.list_memory_links(hub, first)
            related = memory_links.related_memories(hub, first, 1)
            far = memory_links.related_memories(hub, raw_ids["<uuid:7>"], 2)
            topic = memory_links.memories_for_topic(hub, "testing")
        # ORDER BY created_at DESC, as memories.rs and memory_links.rs
        self.assertEqual(self.norm.normalize(listed), [self.record(i) for i in newest_first])
        self.assertEqual(self.norm.normalize(links), [self.link("<uuid:10>"), self.link("<uuid:9>")])
        self.assertEqual([m["relation"] for m in links], ["cites", "builds_on"])
        self.assertEqual(self.norm.normalize(related), [self.record("<uuid:8>"), self.record("<uuid:7>")])
        self.assertEqual(self.norm.normalize(far), [self.record("<uuid:8>"), self.record("<uuid:6>")])
        # both tagged "testing"; grouped by author in BTreeMap order
        self.assertEqual(self.norm.normalize(topic), {"alpha": [self.record("<uuid:6>")],
                                                      "beta": [self.record("<uuid:7>")]})
        self.assertEqual(list(topic), ["alpha", "beta"])


@needs_worker
class RustWrittenHubTest(MemoryHome):
    """``schema/seeded-hub.db``: a hub.db whose vec0 table Rust wrote (sqlite-vec 0.1.8-alpha.1).

    Rust recorded it under ``cfg(test)``, so its vectors come from the hash stub, which the
    worker's ``test-hash`` embedder must reproduce bit for bit.
    """

    def test_worker_reads_and_writes_a_rust_vector_table(self) -> None:
        self.home.mkdir(parents=True)
        g.reassemble_seeded_db(self.home)
        db = str(self.home / "hub.db")
        with open_hub() as hub:
            self.assertEqual(memory_vectors.call(hub, "ensure", {}), {"rebuilt": None})  # marker is current
            seeded = memories.list_memories(hub, include_stale=True)
            self.assertEqual(len(seeded), 3)
            stored = {memory_id: floats(blob) for _, memory_id, blob in read_vectors(db)["rows"]}
            self.assertEqual(set(stored), {m["id"] for m in seeded})
            for found in seeded:
                text = memory_text(found["title"], found["body"], tags_from_json(found["tags_json"]))
                mine = memory_vectors.call(hub, "embed", {"text": text})
                self.assertEqual(mine, stored[found["id"]], found["id"])
            self.assertEqual(memory_vectors.reindex_memory_vectors(hub), 0)
            first = seeded[0]
            memory_vectors.upsert_memory_vector(hub, first["id"], first["title"], first["body"],
                                                tags_from_json(first["tags_json"]))
            rows = read_vectors(db)["rows"]
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[-1][:2], [4, first["id"]])  # upsert deletes, then appends
            hits = memory_vectors.search_memories_semantic(hub, first["body"], 3)
            self.assertEqual(hits[0][0]["id"], first["id"])
        conn = sqlite3.connect(db)
        try:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
