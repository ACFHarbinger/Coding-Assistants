"""``/ca/episodic`` over HTTP: roles, refusals, search modes and vectors from the memory worker."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

from src.agents import events, workers
from src.agents.episodic import vectors
from src.agents.routes import ANY, OVERSEER
from src.agents.routes import episodic as family
from src.agents.store import open_hub, sync_lock
from src.agents.store.audit import list_audit_events
from src.server import accounts
from support import ServerCase
from test_episodic_support import dump, make_repo, seed_hub, write_rp_bus
from test_memory_support import needs_worker


def _stop_worker() -> None:
    workers.worker(vectors.WORKER).stop()


class RouteRowsTest(unittest.TestCase):
    def test_rows_and_roles(self) -> None:
        rows = {(row.method, row.path): row.role for row in family.ROUTES}
        self.assertEqual(rows, {("GET", "/ca/episodic/search"): ANY, ("GET", "/ca/episodic/sources"): ANY,
                                ("GET", "/ca/episodic/event"): ANY, ("POST", "/ca/episodic/ingest"): OVERSEER})


class EpisodicServerCase(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        inputs = tempfile.TemporaryDirectory(prefix="ca-episodic-inputs-")
        self.addCleanup(inputs.cleanup)
        self.inputs = Path(inputs.name)
        (self.inputs / "models").mkdir()
        patcher = mock.patch.dict(os.environ, {"CA_MEMORY_EMBEDDER": "test-hash",
                                               "CA_MEMORY_MODEL_DIR": str(self.inputs / "models")})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(_stop_worker)
        self.bus = write_rp_bus(self.inputs / "events.jsonl")
        self.repo = make_repo(self.inputs / "repo")
        self.start()

    def ingest(self, body: dict, token: str | None = None):
        return self.call("POST", "/ca/episodic/ingest", body, token=token)

    def search(self, **query) -> tuple[int, object]:
        status, _headers, payload = self.call("GET", "/ca/episodic/search?" + urlencode(query))
        return status, payload


class RoutesTest(EpisodicServerCase):
    def test_ingest_search_sources_event(self) -> None:
        status, _h, result = self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.assertEqual(status, 200)
        self.assertEqual((result["source"], result["added"], result["skipped"], result["more"]),
                         ("rp-bus", 4, 2, False))
        status, _h, result = self.ingest({"kind": "git", "path": str(self.repo), "source": "rp-repo"})
        self.assertEqual((status, result["added"]), (200, 5))
        status, hits = self.search(query="episodic")
        self.assertEqual(status, 200)
        self.assertEqual([hit["key"] for hit in hits], ["rp_bus:ev-cross-0001"])
        self.assertNotIn("id", hits[0])
        self.assertIsInstance(hits[0]["score"], float)
        status, hits = self.search(query="add", kind="git", limit="2")
        self.assertEqual(len(hits), 2)
        self.assertTrue(all(hit["kind"] == "git" for hit in hits))
        status, _h, sources = self.call("GET", "/ca/episodic/sources")
        self.assertEqual(status, 200)
        self.assertEqual([s["name"] for s in sources["sources"]], ["rp-bus", "rp-repo"])
        self.assertEqual((sources["events"], sources["vectors"]), (9, 0))
        status, _h, event = self.call("GET", "/ca/episodic/event?key=rp_bus%3Aev-kimi-0002")
        self.assertEqual((status, event["actor"], event["ts"]), (200, "kimi", "2026-12-09T17:16:00.000000000Z"))
        self.assertNotIn("id", event)
        status, _h, error = self.call("GET", "/ca/episodic/event?key=rp_bus%3Aev-none-0000")
        self.assertEqual((status, error["error"]), (404, "no episodic event rp_bus:ev-none-0000"))

    def test_hub_sources_over_http(self) -> None:
        seed_hub()
        for kind, added in (("ca_bus", 4), ("ca_messages", 2), ("ca_captures", 2)):
            status, _h, result = self.ingest({"kind": kind})
            self.assertEqual((status, result["added"]), (200, added), kind)
        status, hits = self.search(query="tokenizers")
        self.assertEqual([hit["key"] for hit in hits], ["ca_captures:c-0001"])

    def test_refusals(self) -> None:
        cases = [
            ("POST", {"kind": "rp_bus", "path": "relative.jsonl"}, "path must be an absolute path"),
            ("POST", {"kind": "rp_bus", "path": str(self.bus), "max_events": 0}, "max_events must be"),
            ("POST", {"kind": "rp_bus", "path": str(self.bus), "max_events": "2"}, "max_events must be"),
            ("POST", {"kind": "rp_bus", "path": str(self.bus), "rescan": "yes"}, "rescan must be a boolean"),
            ("POST", {"kind": 3}, "kind must be a string"),
            ("POST", {"kind": "vectors", "path": "/x"}, "vectors takes only max_events"),
            ("POST", {"kind": "everything"}, "kind must be one of"),
            ("POST", {"kind": "git", "path": str(self.inputs / "models")}, "not a git repository"),
        ]
        for _method, body, text in cases:
            with self.subTest(body=body):
                status, _h, error = self.ingest(body)
                self.assertEqual(status, 400)
                self.assertIn(text, error["error"])
        for query, text in (({}, "query must not be empty"), ({"query": "  "}, "query must not be empty"),
                            ({"query": "x", "limit": "0"}, "limit must be"),
                            ({"query": "x", "limit": "201"}, "limit must be"),
                            ({"query": "x", "limit": "ten"}, "limit must be"),
                            ({"query": "x", "mode": "graph"}, "mode must be one of")):
            with self.subTest(query=query):
                status, error = self.search(**query)
                self.assertEqual(status, 400)
                self.assertIn(text, error["error"])
        status, _h, error = self.call("GET", "/ca/episodic/event")
        self.assertEqual((status, error["error"]), (400, "key must not be empty"))

    def test_search_syntax_never_fails(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        for query in ('foo-bar', '"', "NOT", "a OR", "*", "body:x", "NEAR(a b)"):
            with self.subTest(query=query):
                self.assertEqual(self.search(query=query)[0], 200)

    def test_a_nul_is_a_400_not_a_500(self) -> None:
        # Verifier repro (fix round 1): GET /ca/episodic/search?query=%00x was a 500.
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        for raw in ("%00x", "a%00", "%00"):
            for mode in ("fts", "vector", "hybrid"):
                with self.subTest(query=raw, mode=mode):
                    status, _h, error = self.call("GET", f"/ca/episodic/search?mode={mode}&query={raw}")
                    self.assertEqual((status, error), (400, {"error": "query must not contain a NUL character"}))
        status, _h, error = self.call("GET", "/ca/episodic/search?query=replay&since=2026%00")
        self.assertEqual((status, error["error"]), (400, "since must be an RFC 3339 time, like 2026-12-11T09:00:00Z"))
        self.assertEqual(self.call("GET", "/ca/episodic/search?query=replay&actor=a%00b")[:3:2], (200, []))
        self.assertEqual(self.call("GET", "/ca/episodic/event?key=rp_bus%3Aev%00")[0], 404)

    def test_a_bad_time_bound_is_a_400(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        for mode in ("fts", "vector", "hybrid"):
            for name, value in (("since", "garbage"), ("until", "2027-01-01")):
                with self.subTest(mode=mode, name=name):
                    status, error = self.search(query="replay", mode=mode, **{name: value})
                    self.assertEqual(status, 400)
                    self.assertIn(f"{name} must be an RFC 3339 time", error["error"])
        status, hits = self.search(query="replay", since="2026-12-09T17:20:30.5Z", until="2026-12-09T17:20:30.5Z")
        self.assertEqual((status, [hit["key"] for hit in hits]), (200, ["rp_bus:ev-claude-0003"]))

    def test_partner_may_search_but_not_ingest(self) -> None:
        overseer = accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.assertEqual(self.ingest({"kind": "rp_bus", "path": str(self.bus)}, token=partner)[0], 403)
        self.assertEqual(self.ingest({"kind": "rp_bus", "path": str(self.bus)}, token=overseer)[0], 200)
        for path in ("/ca/episodic/search?query=episodic", "/ca/episodic/sources",
                     "/ca/episodic/event?key=rp_bus%3Aev-cross-0001"):
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path, token=partner)[0], 200)
        self.assertEqual(self.call("GET", "/ca/episodic/sources")[0], 401)


class AuditAndEventTest(EpisodicServerCase):
    """One audit row per ingest call, one ``episodic-changed`` event when events were added."""

    def audit_rows(self) -> list[dict]:
        with open_hub() as hub:
            rows = [row for row in list_audit_events(hub.conn) if row["operation"] == "episodic.ingest"]
        return [{**row, "process": json.loads(row["process_json"])} for row in rows]

    def changed(self) -> list[dict]:
        return [event["payload"] for event in events.log().since(0) if event["topic"] == "episodic-changed"]

    def test_ingest_writes_one_audit_row_and_one_event(self) -> None:
        status, _h, result = self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.assertEqual((status, result["added"], result["skipped"]), (200, 4, 2))
        (row,) = self.audit_rows()
        self.assertEqual(row["status"], "approved")  # it never lands in the review queue
        with open_hub() as hub:
            self.assertEqual([r for r in list_audit_events(hub.conn, True) if r["operation"] == "episodic.ingest"], [])
        self.assertEqual(row["process"], {"kind": "rp_bus", "source": "rp-bus", "sources": 1, "added": 4,
                                          "skipped": 2})
        self.assertEqual((row["path"], row["root_path"]), ("episodic.db", str(self.home)))
        self.assertEqual(self.changed(), [{"added": 4, "sources": 1}])

    def test_the_row_holds_counts_never_text(self) -> None:
        seed_hub()
        self.ingest({"kind": "ca_messages"})
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        for row in self.audit_rows():
            self.assertEqual(set(row["process"]), {"kind", "source", "sources", "added", "skipped"})
            for text in ("Kickoff", "FTS5", "episodic store", "Déjà vu", str(self.bus)):
                self.assertNotIn(text, row["process_json"])

    def test_a_repeat_adds_nothing_and_stays_silent_but_is_audited(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        seq = events.log().latest()
        status, _h, result = self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.assertEqual((status, result["added"]), (200, 0))
        self.assertEqual(events.log().latest(), seq)
        self.assertEqual(self.changed(), [{"added": 4, "sources": 1}])
        self.assertEqual([row["process"]["added"] for row in self.audit_rows()], [4, 0])

    def test_each_call_with_additions_publishes_its_own_event(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus), "max_events": 1})
        self.ingest({"kind": "git", "path": str(self.repo), "source": "rp-repo"})
        self.assertEqual(self.changed(), [{"added": 1, "sources": 1}, {"added": 5, "sources": 1}])
        self.assertEqual(len(self.audit_rows()), 2)

    def test_a_failed_call_records_nothing(self) -> None:
        for body in ({"kind": "rp_bus", "path": "relative.jsonl"}, {"kind": "everything"},
                     {"kind": "git", "path": str(self.inputs / "models")}, {"kind": "rp_bus"},
                     {"kind": "vectors", "path": "/x"}):
            with self.subTest(body=body):
                self.assertEqual(self.ingest(body)[0], 400)
        self.assertEqual(self.audit_rows(), [])
        self.assertEqual(events.log().latest(), 0)

    def test_a_refused_role_records_nothing(self) -> None:
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.assertEqual(self.ingest({"kind": "rp_bus", "path": str(self.bus)}, token=partner)[0], 403)
        self.assertEqual(self.audit_rows(), [])
        self.assertEqual(self.changed(), [])

    def test_a_failed_audit_write_still_publishes_what_was_added(self) -> None:
        with mock.patch.object(family, "record_audit_event", side_effect=RuntimeError("disk full")):
            with redirect_stderr(io.StringIO()):
                status, _h, _error = self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.assertEqual(status, 500)
        self.assertEqual(self.changed(), [{"added": 4, "sources": 1}])

    def test_a_sync_lock_refuses_before_anything_is_written(self) -> None:
        # The audit write is refused under the sync lock, so the call must fail before ingesting.
        with mock.patch.object(sync_lock, "is_held", return_value=True):
            for body in ({"kind": "rp_bus", "path": str(self.bus)}, {"kind": "vectors"}):
                with self.subTest(body=body):
                    status, _h, error = self.ingest(body)
                    self.assertEqual(status, 400)
                    self.assertIn("locked for cloud sync", json.dumps(error))
        self.assertEqual(self.audit_rows(), [])
        self.assertEqual(self.changed(), [])
        status, _h, sources = self.call("GET", "/ca/episodic/sources")
        self.assertEqual((status, sources["events"]), (200, 0))
        # Once the lock clears the same call adds everything and is audited with the real count.
        status, _h, result = self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.assertEqual((status, result["added"]), (200, 4))
        self.assertEqual([row["process"]["added"] for row in self.audit_rows()], [4])

    def test_the_other_routes_write_no_audit_row(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.search(query="episodic")
        self.call("GET", "/ca/episodic/sources")
        self.call("GET", "/ca/episodic/event?key=rp_bus%3Aev-kimi-0002")
        self.assertEqual(len(self.audit_rows()), 1)
        self.assertEqual(len(self.changed()), 1)


class VectorRoutesTest(EpisodicServerCase):
    """The memory worker's ``embed`` with the test-hash embedder (no model file needed)."""

    @needs_worker
    def test_fill_then_vector_and_hybrid_search(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.ingest({"kind": "git", "path": str(self.repo), "source": "rp-repo"})
        status, _h, first = self.ingest({"kind": "vectors", "max_events": 4})
        self.assertEqual((status, first), (200, {"model": "test-hash", "added": 4, "blank": 0, "more": True}))
        status, _h, rest = self.ingest({"kind": "vectors"})
        self.assertEqual((rest["added"], rest["more"]), (5, False))
        self.assertEqual(self.ingest({"kind": "vectors"})[2]["added"], 0)
        self.assertEqual(self.call("GET", "/ca/episodic/sources")[2]["vectors"], 9)
        status, hits = self.search(query="byte-identical replay", mode="vector", limit="3")
        self.assertEqual(status, 200)
        self.assertEqual(hits[0]["key"], "rp_bus:ev-claude-0003")
        self.assertTrue(all(-1.0 <= hit["score"] <= 1.0 for hit in hits))
        status, hits = self.search(query="replay", mode="hybrid", limit="3")
        self.assertEqual(hits[0]["key"], "rp_bus:ev-claude-0003")
        status, hits = self.search(query="replay", mode="vector", kind="git")
        self.assertTrue(all(hit["kind"] == "git" for hit in hits))

    @needs_worker
    def test_vectors_are_audited_but_add_no_event(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        seq = events.log().latest()
        self.assertEqual(self.ingest({"kind": "vectors"})[2]["added"], 4)
        self.assertEqual(events.log().latest(), seq)
        with open_hub() as hub:
            rows = [json.loads(row["process_json"]) for row in list_audit_events(hub.conn)
                    if row["operation"] == "episodic.ingest"]
        self.assertEqual(rows[-1], {"kind": "vectors", "source": None, "sources": 0, "added": 0, "skipped": 0,
                                    "vectors": 4, "blank": 0})

    @needs_worker
    def test_vectors_are_deterministic_across_roots(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        self.ingest({"kind": "vectors"})
        first = dump(self.home / "episodic.db")
        other = tempfile.TemporaryDirectory(prefix="ca-episodic-second-")
        self.addCleanup(other.cleanup)
        with mock.patch.dict(os.environ, {"CA_HOME": other.name}):
            self.ingest({"kind": "rp_bus", "path": str(self.bus)})
            self.ingest({"kind": "vectors", "max_events": 1})
            self.ingest({"kind": "vectors"})
            second = dump(Path(other.name) / "episodic.db")
        self.assertEqual(first, second)
        self.assertEqual(len(first["vectors"]), 4)
        self.assertEqual(len(first["vectors"][0][2]), 384 * 4)

    def test_worker_down(self) -> None:
        self.ingest({"kind": "rp_bus", "path": str(self.bus)})
        _stop_worker()
        with mock.patch.dict(os.environ, {"CA_WORKER_PYTHON": str(self.inputs / "no-such-python")}):
            status, _h, error = self.ingest({"kind": "vectors"})
            self.assertEqual(status, 503)
            self.assertIn("could not start", error["error"])
            with redirect_stderr(io.StringIO()):
                self.assertEqual(self.search(query="replay", mode="vector"), (200, []))
                status, hybrid = self.search(query="replay", mode="hybrid")
            _s, fts = self.search(query="replay")
        self.assertEqual([h["key"] for h in hybrid], [h["key"] for h in fts])
