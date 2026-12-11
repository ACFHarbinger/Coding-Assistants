"""The whole stack over HTTP: a server on 127.0.0.1 port 0 over a temp ``CA_HOME``.

Writes two memories, a message, a journal line, a wake and a workflow task, reads each back,
and checks that an audit-writing route (a tagged send) leaves a verifiable chain. Then:

* vectors: only when ``<CA_HOME>/models/fastembed`` exists. A temp home never has the model
  and nothing here copies one in, so without it the semantic search must refuse (503), never
  find a model somewhere else (``CA_MEMORY_MODEL_DIR`` is removed for these tests).
* the Rust CLI: only when ``CA_RUST_CA_BIN`` names an executable. ``ca --home <CA_HOME>`` must
  list the rows Python wrote and verify the same audit chain. ``meta.embedding_model`` is set
  first so Rust's open does not rebuild vectors (fastembed would fetch the model).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from unittest import mock

from support import ServerCase
from test_memory_support import worker_ready

from src.agents import workers
from src.agents.store import open_hub
from src.agents.store.audit import verify_audit_chain
from src.server import accounts

_MODEL_UNAVAILABLE = "local MiniLM embedding unavailable: model files not found"
RUST_EMBEDDING_MODEL = "minilm-l6-v2"  # store/models/embeddings.rs LOCAL_EMBEDDING_MODEL


class StackTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in ("CA_MEMORY_MODEL_DIR", "CA_MEMORY_EMBEDDER"):
            os.environ.pop(name, None)
        self.addCleanup(workers.stop_all)
        self.home = Path(os.environ["CA_HOME"])
        self.token = accounts.bootstrap_overseer("cross")
        self.start()
        self.rows = self.write_rows()

    def ok(self, method: str, path: str, body: object = None) -> object:
        status, _, payload = self.call(method, path, body, token=self.token)
        self.assertEqual(status, 200, (method, path, payload))
        return payload

    def write_rows(self) -> dict:
        memories = [
            self.ok("POST", "/ca/memory", {"tier": "short_term", "scope": "global", "title": "Checkout",
                                           "body": "Retry the checkout payment call three times.", "tags": ["checkout"]}),
            self.ok("POST", "/ca/memory", {"tier": "episodic", "scope": "global",
                                           "body": "Release notes ship on Fridays.", "agent": "gemini"}),
        ]
        self.ok("PATCH", "/ca/team", {"id": "claude", "enrolled": True})
        message = self.ok("POST", "/ca/messages", {"from": "human", "to": "claude", "subject": "channel:general",
                                                   "body": "Stack check."})
        journal = self.ok("POST", "/ca/journal", {"agent": "claude", "entry": "Stack journal line."})
        wake = self.ok("POST", "/ca/wakes", {"target": "claude", "reason": "stack check"})
        task = self.ok("POST", "/ca/tasks", {"args": {
            "title": "Stack task", "workspace": None, "require_human_approval": False,
            "steps": [{"agent": "claude", "instruction": "Check the stack."}]}})
        tagged = self.ok("POST", "/ca/messages/tagged", {"from": "human", "to": ["claude"], "is_task": True,
                                                         "is_wake": False, "body": "ship it"})
        return {"memories": memories, "message": message, "journal": journal, "wake": wake, "task": task,
                "tagged": tagged}

    def test_rows_read_back_over_http(self) -> None:
        listed = {m["id"] for m in self.ok("GET", "/ca/memory")}
        self.assertLessEqual({m["id"] for m in self.rows["memories"]}, listed)
        found = self.ok("GET", "/ca/memory/search?query=checkout")
        self.assertEqual([m["id"] for m in found], [self.rows["memories"][0]["id"]])
        inbox = {m["id"] for m in self.ok("GET", "/ca/messages?to=claude")}
        self.assertIn(self.rows["message"]["id"], inbox)
        journal = Path(self.rows["journal"])
        self.assertTrue(journal.resolve().is_relative_to(self.home.resolve()), journal)
        self.assertIn("Stack journal line.", journal.read_text(encoding="utf-8"))
        wakes = {w["id"] for w in self.ok("GET", "/ca/wakes?target=claude")}
        self.assertIn(self.rows["wake"]["id"], wakes)
        task = self.ok("GET", f"/ca/tasks/{self.rows['task']['id']}")
        self.assertEqual((task["id"], task["title"]), (self.rows["task"]["id"], "Stack task"))

    def test_a_tagged_send_leaves_a_verifiable_audit_chain(self) -> None:
        subject = self.rows["tagged"][0]["subject"]
        events = self.ok("GET", "/ca/audit")
        sends = [e for e in events if e["operation"] == "tagged.send" and json.loads(e["process_json"])["subject"] == subject]
        self.assertEqual(len(sends), 1, events)
        with open_hub() as hub:
            self.assertGreaterEqual(verify_audit_chain(hub.conn), 1)
            self.assertEqual(verify_audit_chain(hub.conn), len(events))

    def test_vectors_need_the_model_in_this_home(self) -> None:
        if not (self.home / "models" / "fastembed").is_dir():
            # No model here, and none is looked for elsewhere: reindexing is refused and a
            # semantic search (which degrades, as Rust's does) finds nothing.
            status, _, answer = self.call("POST", "/ca/memory/reindex", token=self.token)
            self.assertEqual(status, 503, answer)
            if worker_ready() is None:  # a worker that runs says why: no model files in this home
                self.assertTrue(answer["error"].startswith(_MODEL_UNAVAILABLE), answer)
            self.assertEqual(self.ok("GET", "/ca/memory/search/semantic?query=checkout"), [])
            self.skipTest("no <CA_HOME>/models/fastembed: vector assertions skipped")
        self.ok("POST", "/ca/memory/reindex")
        hits = self.ok("GET", "/ca/memory/search/semantic?query=checkout%20payment%20retries")
        self.assertEqual(hits[0]["id"], self.rows["memories"][0]["id"])

    def test_the_rust_cli_reads_what_python_wrote(self) -> None:
        binary = os.environ.get("CA_RUST_CA_BIN", "").strip()
        if not binary or not os.access(binary, os.X_OK):
            self.skipTest("set CA_RUST_CA_BIN to the Rust `ca` binary to compare")

        # A Python hub.db has no embedding_model marker, so Rust's open would rebuild vectors and
        # fastembed would download the model. Mark the space Rust uses; this test reads rows only.
        with open_hub() as hub:
            hub.conn.execute("INSERT INTO meta(key, value) VALUES ('embedding_model', ?)"
                             " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (RUST_EMBEDDING_MODEL,))
        # HOME too, so nothing the binary resolves under ``~`` can reach the real data.
        sandbox = self.home / "rust-home"
        sandbox.mkdir()
        env = {**os.environ, "CA_HOME": str(self.home), "HOME": str(sandbox), "HF_HUB_OFFLINE": "1"}

        def ca(*args: str) -> str:
            done = subprocess.run([binary, "--home", str(self.home), *args], capture_output=True, text=True,
                                  timeout=120, env=env)
            self.assertEqual(done.returncode, 0, (args, done.stderr))
            return done.stdout

        memory_ids = {m["id"] for m in json.loads(ca("memory", "list"))}
        self.assertLessEqual({m["id"] for m in self.rows["memories"]}, memory_ids)
        self.assertIn(self.rows["message"]["id"], {m["id"] for m in json.loads(ca("msg", "list"))})
        self.assertIn(self.rows["task"]["id"], {t["id"] for t in json.loads(ca("task", "list"))})
        with open_hub() as hub:
            count = verify_audit_chain(hub.conn)
        self.assertEqual(ca("audit", "verify").strip(), f"verified {count} audit events")
