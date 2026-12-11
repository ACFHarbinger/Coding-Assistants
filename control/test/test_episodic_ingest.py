"""The ingesters one by one: mapping, cursors, bad input, transactions and the observer seam."""

from __future__ import annotations

import io
import os
import sqlite3
from contextlib import redirect_stderr
from unittest import mock

from src.agents.episodic import ingest, seams, store
from src.agents.store import open_hub
from src.agents.store.messages import update_message_body
from src.shared.errors import JobError
from test_episodic_support import (
    HUB_ROWS, INSERTS, RP_BUS_LINES, EpisodicHome, add_commit, dump, git, make_repo, seed_hub, write_rp_bus,
)


def _event(key: str) -> dict:
    with store.opened() as conn:
        found = store.get_event(conn, key)
    assert found is not None, key
    return found


def _keys_of(message_id: str) -> list[str]:
    """The keys of every stored version of one hub message."""
    return [key for key in _keys("ca_messages") if key.startswith(f"ca_messages:{message_id}:")]


def _keys(kind: str | None = None) -> list[str]:
    with store.opened() as conn:
        sql = "SELECT key FROM events" + (" WHERE kind = ?" if kind else "") + " ORDER BY key"
        return [row[0] for row in conn.execute(sql, (kind,) if kind else ())]


class RpBusTest(EpisodicHome):
    def setUp(self) -> None:
        super().setUp()
        self.bus = self.inputs / "events.jsonl"

    def test_fields_and_counts(self) -> None:
        write_rp_bus(self.bus)
        result = ingest.ingest("rp_bus", path=str(self.bus))
        self.assertEqual((result["added"], result["duplicates"], result["skipped"]), (4, 1, 2))
        self.assertEqual(result["cursor"], {"offset": self.bus.stat().st_size})
        first = _event("rp_bus:ev-cross-0001")
        self.assertEqual(first["body"], "Build the **episodic** store with FTS5.")  # the first of two wins
        self.assertEqual((first["actor"], first["type"], first["task"], first["title"]),
                         ("cross", "task", "m1-episodic", "Ship the T1 store"))
        self.assertEqual(first["refs"], {"refs": {"branch": "agent/m1"}})
        self.assertEqual(first["ts"], "2026-12-09T17:15:00.000000000Z")
        claim = _event("rp_bus:ev-kimi-0002")
        self.assertEqual(claim["ts"], "2026-12-09T17:16:00.000000000Z")  # +01:00 moved to UTC
        self.assertEqual(claim["refs"], {"to": ["claude"]})
        result3 = _event("rp_bus:ev-claude-0003")
        self.assertEqual((result3["title"], result3["task"], result3["ts"]),
                         (None, None, "2026-12-09T17:20:30.500000000Z"))
        question = _event("rp_bus:ev-mistral-0004")
        self.assertEqual(question["refs"], {"options": [{"key": "y", "label": "Yes"}], "reply_to": "ev-cross-0001"})

    def test_partial_line_waits_for_its_newline(self) -> None:
        write_rp_bus(self.bus, RP_BUS_LINES[:2], partial='{"id":"ev-late-0005","ts":"2026-12-09T19:00:00Z",')
        first = ingest.ingest("rp_bus", path=str(self.bus))
        self.assertEqual(first["added"], 2)
        complete = len((RP_BUS_LINES[0] + "\n" + RP_BUS_LINES[1] + "\n").encode())
        self.assertEqual(first["cursor"], {"offset": complete})
        with open(self.bus, "ab") as handle:
            handle.write(b'"from":"cross","type":"note","body":"finished late"}\r\n')
        second = ingest.ingest("rp_bus", path=str(self.bus))
        self.assertEqual((second["scanned"], second["added"]), (1, 1))
        self.assertEqual(_event("rp_bus:ev-late-0005")["body"], "finished late")

    def test_lines_serde_json_refuses_are_skipped(self) -> None:
        bad = [b'{"id":"ev-nan-00001","ts":"t","from":"a","type":"note","body":"x","n":NaN}',
               b'{"id":"ev-sur-00001","ts":"t","from":"a","type":"note","body":"\\ud800"}',
               b'{"id":"ev-big-00001","ts":"t","from":"a","type":"note","body":"x","n":1e400}',
               b'{"id":"ev-utf-00001","ts":"t","from":"a","type":"note","body":"\xff"}',
               b'{"id":"ev-deep-0001","ts":"t","from":"a","type":"note","body":"x","n":'
               + b"[" * 200 + b"]" * 200 + b"}",
               b'["ev-array-001"]',
               b'{"id":"ev-type-0001","ts":"t","from":"a","type":"note","body":7}',
               b'{"id":"ev-titl-0001","ts":"t","from":"a","type":"note","body":"x","title":3}',
               b'{"id":"ev-good-0001","ts":"not a time","from":"a","type":"note","body":"kept"}']
        self.bus.write_bytes(b"\n".join(bad) + b"\n")
        result = ingest.ingest("rp_bus", path=str(self.bus))
        self.assertEqual((result["added"], result["skipped"]), (1, 8))
        self.assertEqual(_event("rp_bus:ev-good-0001")["ts"], "not a time")  # not RFC 3339: kept as written

    def test_a_shorter_file_is_read_again_from_the_start(self) -> None:
        write_rp_bus(self.bus)
        ingest.ingest("rp_bus", path=str(self.bus))
        write_rp_bus(self.bus, ['{"id":"ev-new-00001","ts":"2026-12-10T00:00:00Z","from":"a","type":"note",'
                                '"body":"after rotation"}'])
        result = ingest.ingest("rp_bus", path=str(self.bus))
        self.assertEqual((result["added"], result["cursor"]), (1, {"offset": self.bus.stat().st_size}))

    def test_max_events_resumes(self) -> None:
        write_rp_bus(self.bus)
        steps = []
        while True:
            result = ingest.ingest("rp_bus", path=str(self.bus), max_events=1)
            steps.append(result["added"])
            if not result["more"]:
                break
        self.assertEqual(sum(steps), 4)
        self.assertEqual(len(_keys("rp_bus")), 4)

    def test_refusals(self) -> None:
        write_rp_bus(self.bus)
        cases = [
            ({"kind": "rp_bus"}, "rp_bus needs a path"),
            ({"kind": "rp_bus", "path": "events.jsonl"}, "path must be an absolute path"),
            ({"kind": "rp_bus", "path": str(self.inputs / "missing.jsonl")}, "no such file"),
            ({"kind": "git", "path": str(self.bus)}, "no such directory"),
            ({"kind": "ca_bus", "path": str(self.bus)}, "takes no path"),
            ({"kind": "nope"}, "kind must be one of"),
            ({"kind": "rp_bus", "path": str(self.bus), "max_events": 0}, "max_events must be"),
            ({"kind": "rp_bus", "path": str(self.bus), "source": "bad name"}, "source must be"),
        ]
        for args, text in cases:
            with self.subTest(args=args), self.assertRaises(JobError) as caught:
                kind = args.pop("kind")
                ingest.ingest(kind, **args)
            self.assertEqual(caught.exception.status, 400)
            self.assertIn(text, str(caught.exception))

    def test_a_source_name_stays_bound_to_one_input(self) -> None:
        write_rp_bus(self.bus)
        other = write_rp_bus(self.inputs / "other.jsonl")
        ingest.ingest("rp_bus", path=str(self.bus), source="team-bus")
        with self.assertRaisesRegex(JobError, "already reads rp_bus at"):
            ingest.ingest("rp_bus", path=str(other), source="team-bus")
        with self.assertRaisesRegex(JobError, "already reads rp_bus"):
            ingest.ingest("ca_bus", source="team-bus")
        # Another name may read the other file; its events are new only where the keys are new.
        self.assertEqual(ingest.ingest("rp_bus", path=str(other), source="other-bus")["added"], 0)


class HubTest(EpisodicHome):
    def setUp(self) -> None:
        super().setUp()
        seed_hub()

    def test_bus_entries_in_created_at_then_id_order(self) -> None:
        seen = []
        seams.add_observer(lambda batch: seen.extend(event["key"] for event in batch))
        self.addCleanup(seams.remove_observer, seams._observers[-1])
        result = ingest.ingest("ca_bus")
        self.assertEqual(seen, ["ca_bus:b-0001", "ca_bus:b-0000", "ca_bus:b-0002", "ca_bus:b-0003"])
        self.assertEqual(result["cursor"], {"created_at": "2026-12-11T09:05:00.250+00:00", "id": "b-0003"})
        entry = _event("ca_bus:b-0002")
        self.assertEqual((entry["actor"], entry["type"], entry["task"], entry["refs"]),
                         ("kimi", "status", None, {"refs": {"issue": "#42"}}))  # the RP envelope's refs.issue
        self.assertEqual(_event("ca_bus:b-0001")["refs"], {})
        self.assertEqual(entry["ts"], "2026-12-11T09:05:00.250000000Z")

    def test_message_status_and_ack_changes_add_nothing(self) -> None:
        ingest.ingest("ca_messages")
        kickoff = _event(_keys_of("m-0001")[0])
        self.assertEqual((kickoff["actor"], kickoff["type"], kickoff["title"], kickoff["task"], kickoff["refs"]),
                         ("cross", "message", "Kickoff", "m1", {"to": "claude", "workspace": "/work/ca"}))
        before = dump(self.db)
        with open_hub() as hub:
            hub.conn.execute("UPDATE messages SET status = 'acked', acked_at = '2026-12-11T10:00:00+00:00'")
        ingest.ingest("ca_messages", rescan=True)
        self.assertEqual(dump(self.db)["events"], before["events"])

    def test_an_edited_message_is_a_new_event(self) -> None:
        # Verifier repro (fix round 1): an edit used to be a duplicate of the first text's key.
        first = ingest.ingest("ca_messages")
        self.assertEqual(first["added"], 2)
        [original] = _keys_of("m-0001")
        self.assertRegex(original, r"^ca_messages:m-0001:[0-9a-f]{16}$")
        before = dump(self.db)["events"]
        with open_hub() as hub:
            update_message_body(hub, "m-0001", "Please build the T1 store, with vectors")
        resumed = ingest.ingest("ca_messages")
        self.assertEqual((resumed["scanned"], resumed["added"]), (0, 0))  # created_at did not move
        rescanned = ingest.ingest("ca_messages", rescan=True)
        self.assertEqual((rescanned["added"], rescanned["duplicates"]), (1, 1))  # m-0002 is unchanged
        versions = _keys_of("m-0001")
        self.assertEqual(len(versions), 2)
        self.assertIn(original, versions)
        self.assertEqual(_event(original)["body"], "Please build the T1 store")  # what happened stays
        [edited] = [key for key in versions if key != original]
        self.assertEqual(_event(edited)["body"], "Please build the T1 store, with vectors")
        after = dump(self.db)["events"]
        self.assertTrue(set(before) <= set(after))  # the old rows did not change
        # A fresh data root reading the edited hub stores the edited version under the same key,
        # byte for byte, and never the old one.
        edited_row = [row for row in after if row[1] == edited]
        source_hub = sqlite3.connect(self.home / "hub.db")
        other = self.use_home("other")
        copy = sqlite3.connect(other / "hub.db")
        try:
            source_hub.backup(copy)
        finally:
            copy.close()
            source_hub.close()
        ingest.ingest("ca_messages")
        self.assertEqual(_keys_of("m-0001"), [edited])
        self.assertEqual([row for row in dump(self.db)["events"] if row[1] == edited], edited_row)

    def test_captures_link_their_message(self) -> None:
        ingest.ingest("ca_captures")
        turn = _event("ca_captures:c-0001")
        self.assertEqual((turn["actor"], turn["type"], turn["refs"]),
                         ("claude", "capture", {"harness": "claude", "session_id": "s-1", "message_id": "m-0002"}))
        self.assertEqual(_event("ca_captures:c-0002")["refs"], {"harness": "codex"})

    def test_cursor_resumes_and_a_late_old_row_needs_a_rescan(self) -> None:
        ingest.ingest("ca_bus")
        with open_hub() as hub:
            hub.conn.executemany(INSERTS["bus_entries"], [
                ("b-0009", "claude", "log", "newer", "2026-12-11T10:00:00+00:00", None, None),
                ("b-0008", "sync", "log", "imported with an old time", "2026-12-01T00:00:00+00:00", None, None)])
        resumed = ingest.ingest("ca_bus")
        self.assertEqual((resumed["scanned"], resumed["added"]), (1, 1))
        self.assertNotIn("ca_bus:b-0008", _keys("ca_bus"))
        rescanned = ingest.ingest("ca_bus", rescan=True)
        self.assertEqual((rescanned["added"], rescanned["duplicates"]), (1, 5))
        self.assertIn("ca_bus:b-0008", _keys("ca_bus"))

    def test_capture_reader_is_a_seam(self) -> None:
        def fake(_hub, kind, after, limit):
            self.assertEqual(kind, "ca_captures")
            rows = [{"id": "x-1", "harness": "kimi", "agent_id": "kimi", "session_id": None, "message_id": None,
                     "body": "from the fake reader", "created_at": "2026-12-11T00:00:00+00:00"}]
            return rows[:limit] if after is None else []
        with mock.patch.object(ingest, "capture_reader", fake):
            self.assertEqual(ingest.ingest("ca_captures")["added"], 1)
        self.assertEqual(_event("ca_captures:x-1")["body"], "from the fake reader")

    def test_hub_db_is_only_read(self) -> None:
        def snapshot() -> tuple:
            conn = sqlite3.connect(self.home / "hub.db")
            try:
                schema = conn.execute("SELECT type, name, sql FROM sqlite_master ORDER BY name").fetchall()
                rows = tuple(conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in HUB_ROWS)
                return schema, rows
            finally:
                conn.close()
        before = snapshot()
        for kind in ingest.HUB_KINDS:
            ingest.ingest(kind)
        self.assertEqual(snapshot(), before)
        self.assertTrue(self.db.is_file())
        names = {row[1] for row in before[0]}
        self.assertFalse(names & {"events", "events_fts", "vectors", "sources"})


class GitTest(EpisodicHome):
    def setUp(self) -> None:
        super().setUp()
        self.repo = make_repo(self.inputs / "repo")

    def test_commits_parents_first(self) -> None:
        head = ingest.git_head(str(self.repo))
        listing = ingest.git_log(str(self.repo), head)
        self.assertEqual(len(listing), 5)
        order = {commit["sha"]: index for index, commit in enumerate(listing)}
        for commit in listing:
            for parent in commit["parents"]:
                self.assertLess(order[parent], order[commit["sha"]])
        result = ingest.ingest("git", path=str(self.repo))
        self.assertEqual((result["source"], result["added"], result["cursor"]),
                         ("git-repo", 5, {"head": head, "done": 5}))
        first = _event(f"git:{listing[0]['sha']}")
        self.assertEqual((first["actor"], first["type"], first["title"], first["body"], first["ts"]),
                         ("Ada Tester", "commit", "Add a", "Add a\n\nThe first commit.",
                          "2026-12-01T08:00:00.000000000Z"))
        self.assertEqual(first["refs"], {"author_email": "ada@example.invalid", "committer": "Cy Committer",
                                         "committer_email": "cy@example.invalid",
                                         "committed": "2026-12-01T10:00:00+02:00", "parents": []})
        merge = _event(f"git:{head}")
        self.assertEqual(len(merge["refs"]["parents"]), 2)
        side = [c for c in listing if c["message"].startswith("Side work")][0]
        self.assertEqual(_event(f"git:{side['sha']}")["body"], "Side work on c\n\nWith ünïcode.")

    def test_a_new_commit_is_the_only_addition(self) -> None:
        ingest.ingest("git", path=str(self.repo))
        add_commit(self.repo, "e.txt", "Add e", "2026-12-02T09:00:00+00:00")
        result = ingest.ingest("git", path=str(self.repo))
        self.assertEqual((result["added"], result["duplicates"]), (1, 5))
        self.assertEqual(result["cursor"]["done"], 6)
        again = ingest.ingest("git", path=str(self.repo))
        self.assertEqual((again["scanned"], again["added"]), (0, 0))

    def test_empty_repo_and_not_a_repo(self) -> None:
        empty = self.inputs / "empty"
        empty.mkdir()
        git(empty, "init", "-q")
        result = ingest.ingest("git", path=str(empty))
        self.assertEqual((result["added"], result["cursor"]), (0, {"head": None, "done": 0}))
        plain = self.inputs / "plain"
        plain.mkdir()
        with self.assertRaisesRegex(JobError, "not a git repository"):
            ingest.ingest("git", path=str(plain))

    def test_a_folder_inside_a_repo_is_not_that_repo(self) -> None:
        inner = self.repo / "inner"
        inner.mkdir()
        with self.assertRaisesRegex(JobError, "not a git repository"):
            ingest.ingest("git", path=str(inner))
        self.assertEqual(_keys("git"), [])

    def test_server_git_variables_do_not_leak_in(self) -> None:
        other = [("main", "z.txt", "z\n", "Other repo", "2026-12-03T00:00:00+00:00")]
        elsewhere = make_repo(self.inputs / "elsewhere", commits=other, merge=False)
        with mock.patch.dict(os.environ, {"GIT_DIR": str(elsewhere / ".git"), "GIT_WORK_TREE": str(elsewhere)}):
            result = ingest.ingest("git", path=str(self.repo))
        self.assertEqual(result["added"], 5)
        self.assertNotIn("Other repo", [_event(k)["title"] for k in _keys("git")])

    def test_git_runs_with_fixed_arguments_and_no_shell(self) -> None:
        calls = []
        real = ingest.subprocess.run

        def spy(command, **options):
            calls.append((command, options))
            return real(command, **options)

        with mock.patch.object(ingest.subprocess, "run", spy):
            ingest.ingest("git", path=str(self.repo))
        self.assertTrue(calls)
        for command, options in calls:
            self.assertIsInstance(command, list)
            self.assertNotIn("shell", options)
            self.assertEqual(command[:2], ["git", "--no-pager"])
            self.assertEqual(options["env"]["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(options["env"]["GIT_CONFIG_NOSYSTEM"], "1")
            self.assertEqual(options["env"]["GIT_CEILING_DIRECTORIES"], str(self.inputs))
            self.assertIn("timeout", options)
        log = [command for command, _o in calls if "log" in command][0]
        for flag in ("--reverse", "--topo-order", "-z", "--no-mailmap", "--no-show-signature", "--"):
            self.assertIn(flag, log)

    def test_git_missing_is_503(self) -> None:
        with mock.patch.object(ingest.subprocess, "run", side_effect=FileNotFoundError("git")):
            with self.assertRaises(JobError) as caught:
                ingest.ingest("git", path=str(self.repo))
        self.assertEqual(caught.exception.status, 503)


class TransactionTest(EpisodicHome):
    def test_a_failure_mid_batch_keeps_nothing(self) -> None:
        bus = write_rp_bus(self.inputs / "events.jsonl")
        ingest.ingest("rp_bus", path=str(bus), max_events=1)
        before = dump(self.db)
        real = store.insert_event
        calls = []

        def flaky(conn, **fields):
            calls.append(fields["key"])
            if len(calls) == 2:
                raise JobError("disk full", 500)
            return real(conn, **fields)

        with mock.patch.object(store, "insert_event", flaky), self.assertRaisesRegex(JobError, "disk full"):
            ingest.ingest("rp_bus", path=str(bus))
        self.assertEqual(dump(self.db), before)
        self.assertEqual(ingest.ingest("rp_bus", path=str(bus))["added"], 3)

    def test_a_new_source_is_not_kept_when_its_first_run_fails(self) -> None:
        bus = write_rp_bus(self.inputs / "events.jsonl")
        with mock.patch.object(store, "insert_event", side_effect=JobError("boom", 500)):
            with self.assertRaises(JobError):
                ingest.ingest("rp_bus", path=str(bus))
        self.assertEqual(dump(self.db)["sources"], [])


class SeamTest(EpisodicHome):
    def test_observers_get_each_committed_batch(self) -> None:
        bus = write_rp_bus(self.inputs / "events.jsonl")
        batches: list[list[str]] = []

        def watcher(batch: list[dict]) -> None:
            with store.opened() as conn:  # the batch is committed before observers run
                self.assertIsNotNone(store.get_event(conn, batch[0]["key"]))
            batches.append([event["key"] for event in batch])

        def broken(_batch: list[dict]) -> None:
            raise RuntimeError("salience net offline")

        seams.add_observer(watcher)
        seams.add_observer(broken)
        self.addCleanup(seams.remove_observer, watcher)
        self.addCleanup(seams.remove_observer, broken)
        with redirect_stderr(io.StringIO()) as err:
            result = ingest.ingest("rp_bus", path=str(bus))
            ingest.ingest("rp_bus", path=str(bus))  # nothing new: observers are not called
        self.assertEqual(result["added"], 4)
        self.assertEqual(batches, [["rp_bus:ev-cross-0001", "rp_bus:ev-kimi-0002", "rp_bus:ev-claude-0003",
                                    "rp_bus:ev-mistral-0004"]])
        self.assertIn("salience net offline", err.getvalue())

    def test_consolidation_is_not_built(self) -> None:
        with self.assertRaises(JobError) as caught:
            seams.consolidate()
        self.assertEqual(caught.exception.status, 501)
        self.assertIn("not ported yet", str(caught.exception))

