"""The episodic store: schema, ids, times, append-only rows and full-text search."""

from __future__ import annotations

import ast
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

from src.agents.episodic import store
from src.shared.errors import JobError
from test_episodic_support import EpisodicHome

CONTROL = Path(__file__).resolve().parents[1]


class StdlibOnlyTest(unittest.TestCase):
    def test_imports(self) -> None:
        files = [CONTROL / "src/agents/routes/episodic.py", *sorted((CONTROL / "src/agents/episodic").glob("*.py"))]
        self.assertGreaterEqual(len(files), 6)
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
                        self.assertTrue(top in ("src", "__future__") or top in sys.stdlib_module_names)
                        self.assertFalse(name.startswith("src.agents.workers."), "workers run out of process")


class ValuesTest(unittest.TestCase):
    def test_event_id_is_stable_and_fits_63_bits(self) -> None:
        first = store.event_id("rp_bus:ev-cross-0001")
        self.assertEqual(first, store.event_id("rp_bus:ev-cross-0001"))
        self.assertNotEqual(first, store.event_id("rp_bus:ev-cross-0002"))
        for key in ("", "git:" + "f" * 40, "ca_bus:é"):
            self.assertTrue(0 <= store.event_id(key) < 2**63)

    def test_normalize_ts(self) -> None:
        cases = {
            "2026-12-09T17:15:00Z": "2026-12-09T17:15:00.000000000Z",
            "2026-12-09T17:15:00z": "2026-12-09T17:15:00.000000000Z",
            "2026-12-09 17:15:00+00:00": "2026-12-09T17:15:00.000000000Z",
            "2026-12-11T09:05:00.250+00:00": "2026-12-11T09:05:00.250000000Z",
            "2026-12-11T09:05:00.123456789+00:00": "2026-12-11T09:05:00.123456789Z",
            "2026-01-01T00:30:00+01:00": "2025-12-31T23:30:00.000000000Z",
            "2026-12-31T23:30:00-01:30": "2027-01-01T01:00:00.000000000Z",
            "0001-01-01T00:30:00+01:00": "0001-01-01T00:30:00+01:00",  # before year 1 in UTC: kept
            "2026-13-01T00:00:00Z": "2026-13-01T00:00:00Z",
            "2026-12-09T17:15:00+24:00": "2026-12-09T17:15:00+24:00",
            "2026-12-09T17:15:00.1234567891Z": "2026-12-09T17:15:00.1234567891Z",
            "2026-12-09": "2026-12-09",
            "yesterday": "yesterday",
        }
        for raw, want in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(store.normalize_ts(raw), want)

    def test_canonical_json(self) -> None:
        self.assertEqual(store.canonical_json({"b": 1, "a": ["é", None]}), '{"a":["é",null],"b":1}')

    def test_match_query_quotes_every_word(self) -> None:
        self.assertEqual(store.match_query('foo-bar "x" NEAR'), '"foo-bar" """x""" "NEAR"')
        with self.assertRaises(JobError) as caught:
            store.match_query("  \t ")
        self.assertEqual(caught.exception.status, 400)


def _add(conn, key: str, body: str, **fields) -> dict | None:
    defaults = {"kind": "rp_bus", "source": "rp-bus", "ts": "2026-12-09T17:15:00Z"}
    return store.insert_event(conn, key=key, body=body, **{**defaults, **fields})


class StoreTest(EpisodicHome):
    def test_own_file_and_schema_version(self) -> None:
        with store.opened() as conn:
            self.assertEqual(conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()[0], "1")
        self.assertTrue((self.home / "episodic.db").is_file())
        self.assertFalse((self.home / "hub.db").exists())

    def test_a_newer_schema_is_refused(self) -> None:
        with store.opened() as conn:
            conn.execute("UPDATE meta SET value = '2' WHERE key = 'schema_version'")
        with self.assertRaises(JobError) as caught:
            store.connect()
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("schema version 2", str(caught.exception))

    def test_events_and_vectors_are_append_only(self) -> None:
        with store.opened() as conn:
            added = _add(conn, "rp_bus:ev-one-00001", "first")
            conn.execute("INSERT INTO vectors(event_id, model, vector) VALUES (?, 'test-hash', x'00')", (added["id"],))
            for sql in ("UPDATE events SET body = 'changed'", "DELETE FROM events",
                        "UPDATE vectors SET model = 'x'", "DELETE FROM vectors"):
                with self.subTest(sql=sql), self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                    conn.execute(sql)
            self.assertEqual(store.get_event(conn, "rp_bus:ev-one-00001")["body"], "first")

    def test_a_repeated_key_is_not_inserted(self) -> None:
        with store.opened() as conn:
            self.assertIsNotNone(_add(conn, "rp_bus:ev-one-00001", "first"))
            self.assertIsNone(_add(conn, "rp_bus:ev-one-00001", "second"))
            self.assertEqual(store.get_event(conn, "rp_bus:ev-one-00001")["body"], "first")

    def test_an_id_collision_is_refused(self) -> None:
        with store.opened() as conn, mock.patch.object(store, "event_id", return_value=7):
            _add(conn, "rp_bus:ev-one-00001", "first")
            with self.assertRaises(JobError) as caught:
                _add(conn, "rp_bus:ev-two-00002", "second")
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("collision", str(caught.exception))

    def test_search_filters_and_ties(self) -> None:
        with store.opened() as conn:
            _add(conn, "rp_bus:ev-a-000001", "Déjà vu in the replay", actor="claude")
            _add(conn, "rp_bus:ev-b-000002", "deja vu again", actor="kimi", ts="2026-12-10T00:00:00Z")
            _add(conn, "git:abc", "same words here", kind="git", source="git-repo", title="tie")
            _add(conn, "git:abd", "same words here", kind="git", source="git-repo", title="tie")
            keys = lambda hits: [event["key"] for event, _score in hits]  # noqa: E731
            self.assertEqual(sorted(keys(store.search_fts(conn, "deja", 10, {}))),
                             ["rp_bus:ev-a-000001", "rp_bus:ev-b-000002"])  # diacritics folded
            self.assertEqual(keys(store.search_fts(conn, "deja", 10, {"actor": "kimi"})), ["rp_bus:ev-b-000002"])
            self.assertEqual(keys(store.search_fts(conn, "deja", 10, {"since": "2026-12-09T23:00:00+00:00"})),
                             ["rp_bus:ev-b-000002"])
            self.assertEqual(keys(store.search_fts(conn, "deja", 10, {"until": "2026-12-09T18:00:00Z"})),
                             ["rp_bus:ev-a-000001"])
            ties = keys(store.search_fts(conn, "same words", 10, {"kind": "git", "source": "git-repo"}))
            self.assertEqual(ties, sorted(ties, key=store.event_id))
            self.assertEqual(keys(store.search_fts(conn, "same words", 1, {})), ties[:1])
            for query in ('foo-bar', '"', "AND", "NEAR(", "*", "title:x", "c++", "(", "^"):
                with self.subTest(query=query):
                    store.search_fts(conn, query, 5, {})  # no syntax error, whatever the words

    def test_sources_and_counts(self) -> None:
        with store.opened() as conn:
            store.source(conn, "rp-bus", "rp_bus", "/x/events.jsonl")
            store.save_cursor(conn, "rp-bus", {"offset": 10}, 3)
            self.assertEqual(store.list_sources(conn), [{"name": "rp-bus", "kind": "rp_bus",
                                                         "location": "/x/events.jsonl",
                                                         "cursor": {"offset": 10}, "events": 3}])
            self.assertEqual(store.counts(conn), {"events": 0, "vectors": 0})
