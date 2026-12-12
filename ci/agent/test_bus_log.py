"""CPU unit tests for the structured JSONL agent bus (bus_log, bus_import, bus_cli, bus_parse)."""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bus_cli
import bus_import
import bus_log
import bus_parse


class BusLogTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.log = self.tmp / "events.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_schema_validation_accepts_valid_and_rejects_bad_events(self) -> None:
        ev = bus_log.make_event(
            sender="gemini-1",
            ev_type="question",
            to=["overseer"],
            task="T-0412",
            title="Pick ROADMAP option",
            status="open",
            options=["a:Generate from log", "b:Drop board"],
            body="Which option?",
        )
        self.assertEqual(ev["type"], "question")
        self.assertEqual(ev["options"], [{"key": "a", "label": "Generate from log"}, {"key": "b", "label": "Drop board"}])

        with self.assertRaises(bus_log.BusLogError):
            bus_log.validate_event({"id": "bad", "ts": "2026-12-09T17:00:00Z", "from": "a", "type": "note", "body": ""})
        with self.assertRaises(bus_log.BusLogError):
            bus_log.validate_event({"id": "ev-123456", "ts": "2026-12-09T17:00:00Z", "from": "a", "type": "nope", "body": ""})
        with self.assertRaises(bus_log.BusLogError):
            bus_log.validate_event(
                {"id": "ev-123456", "ts": "2026-12-09T17:00:00Z", "from": "a", "type": "note", "body": "", "extra": 1}
            )
        with self.assertRaises(bus_log.BusLogError):
            bus_log.make_event(sender="a", ev_type="claim", refs={"gpu_slot": -1}, body="bad slot")

    def test_claim_conflict_refuses_overlapping_files_and_gpu_slot_until_released(self) -> None:
        t0 = datetime(2026, 12, 9, 17, 0, tzinfo=UTC)
        c1 = bus_log.append_event(
            self.log,
            bus_log.make_event(
                sender="gemini-1",
                ev_type="claim",
                task="T-0100",
                title="Bus core",
                refs={"files": ["ci/agent/bus_log.py", "tools/**"], "gpu_slot": 0},
                body="Taking bus core and slot 0",
                now=t0,
            ),
        )

        # Overlapping exact file -> refused
        with self.assertRaises(bus_log.ClaimConflictError) as ctx_file:
            bus_log.append_event(
                self.log,
                bus_log.make_event(
                    sender="gemini-2",
                    ev_type="claim",
                    title="Dup file",
                    refs={"files": ["ci/agent/bus_log.py"]},
                    body="conflict",
                ),
            )
        self.assertEqual(ctx_file.exception.conflicts[0]["kind"], "file")

        # Overlapping glob -> refused
        with self.assertRaises(bus_log.ClaimConflictError):
            bus_log.append_event(
                self.log,
                bus_log.make_event(
                    sender="gemini-2",
                    ev_type="claim",
                    title="Under tools",
                    refs={"files": ["tools/bus.just"]},
                    body="conflict",
                ),
            )

        # Overlapping GPU slot -> refused
        with self.assertRaises(bus_log.ClaimConflictError) as ctx_gpu:
            bus_log.append_event(
                self.log,
                bus_log.make_event(
                    sender="codex",
                    ev_type="claim",
                    title="GPU 0",
                    refs={"gpu_slot": 0},
                    body="conflict",
                ),
            )
        self.assertEqual(ctx_gpu.exception.conflicts[0]["kind"], "gpu_slot")

        # Release by reply_to unblocks both file and GPU slot
        bus_log.append_event(
            self.log,
            bus_log.make_event(
                sender="gemini-1",
                ev_type="release",
                reply_to=c1["id"],
                task="T-0100",
                body="done",
            ),
        )
        c2 = bus_log.append_event(
            self.log,
            bus_log.make_event(
                sender="codex",
                ev_type="claim",
                title="GPU 0 now free",
                refs={"files": ["tools/bus.just"], "gpu_slot": 0},
                body="ok",
            ),
        )
        self.assertEqual(c2["from"], "codex")

    def test_projections_board_questions_claims_and_bus_parse_jsonl(self) -> None:
        t0 = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
        bus_log.append_event(
            self.log,
            bus_log.make_event(
                sender="rogueplay",
                ev_type="task",
                to=["gemini-1"],
                task="T-0412",
                title="App-backed bus",
                status="open",
                body="Build JSONL bus",
                now=t0,
            ),
        )
        bus_log.append_event(
            self.log,
            bus_log.make_event(
                sender="gemini-1",
                ev_type="claim",
                task="T-0412",
                title="Claim T-0412",
                refs={"gpu_slot": 1, "files": ["ci/agent/bus_log.py"]},
                body="Working",
                now=t0,
            ),
        )
        q = bus_log.append_event(
            self.log,
            bus_log.make_event(
                sender="gemini-1",
                ev_type="question",
                to=["overseer"],
                task="T-0412",
                title="ROADMAP §13?",
                options=["a:Generate", "b:Drop"],
                body="Pick one",
                now=t0,
            ),
        )
        state = bus_parse.analyze_file(self.log, now=datetime(2026, 12, 9, 13, 0, tzinfo=UTC))
        self.assertEqual(state["posts"], 3)
        self.assertEqual(len(state["open_claims"]), 1)
        self.assertEqual(len(state["stale"]), 1)
        self.assertEqual(state["board"][0]["status"], "in_progress")
        self.assertEqual(state["board"][0]["assignee"], "gemini-1")
        self.assertFalse(state["questions"][0]["answered"])

        bus_log.append_event(
            self.log,
            bus_log.make_event(
                sender="overseer",
                ev_type="answer",
                to=["gemini-1"],
                reply_to=q["id"],
                body="(a) Generate",
                now=datetime(2026, 12, 9, 13, 5, tzinfo=UTC),
            ),
        )
        after = bus_log.analyze_log_file(self.log, now=datetime(2026, 12, 9, 13, 10, tzinfo=UTC))
        self.assertTrue(after["questions"][0]["answered"])
        self.assertEqual(after["questions"][0]["answers"][0]["from"], "overseer")

    def test_archive_old_months_gzips_closed_events_and_keeps_active_ones(self) -> None:
        nov = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
        dec = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
        bus_log.append_event(self.log, bus_log.make_event(sender="claude", ev_type="note", body="old note", now=nov))
        open_q = bus_log.append_event(
            self.log, bus_log.make_event(sender="claude", ev_type="question", body="still waiting", now=nov)
        )
        bus_log.append_event(self.log, bus_log.make_event(sender="gemini-1", ev_type="note", body="current", now=dec))

        res = bus_log.archive_old_months(self.log, keep_month="2026-12")
        self.assertEqual(res["archived"], 1)
        self.assertEqual(res["kept"], 2)
        self.assertEqual(res["months"], ["2026-11"])

        gz = self.tmp / "archive" / "events-2026-11.jsonl.gz"
        self.assertTrue(gz.is_file())
        with gzip.open(gz, "rt", encoding="utf-8") as fh:
            archived_rows = [json.loads(line) for line in fh if line.strip()]
        self.assertEqual(len(archived_rows), 1)
        self.assertEqual(archived_rows[0]["body"], "old note")

        remaining_ids = {ev["id"] for ev in bus_log.read_events(self.log)}
        self.assertIn(open_q["id"], remaining_ids)

    def test_import_markdown_bus_is_idempotent(self) -> None:
        md = self.tmp / "AGENT_BUS.md"
        md.write_text(
            "### 2026-12-09 10:00 · claude · CLAIM GPU slot 0\nWorking on shader\n— Claude Cross\n\n"
            "### 2026-12-09 10:10 · gemini-1 · QUESTION → overseer: Pick mode\n(a) fast (b) thorough\n— Gemini 1 Cross\n",
            encoding="utf-8",
        )
        first = bus_import.import_markdown_bus(md, self.log)
        self.assertEqual(first["added"], 2)
        self.assertEqual(first["skipped"], 0)

        second = bus_import.import_markdown_bus(md, self.log)
        self.assertEqual(second["added"], 0)
        self.assertEqual(second["skipped"], 2)

    def test_reviewed_import_selects_only_known_candidate_ids(self) -> None:
        md = self.tmp / "AGENT_BUS.md"
        md.write_text(
            "### 2026-12-09 10:00 · codex · CLAIM GPU slot 0\nExample claim\n\n"
            "### 2026-12-09 10:10 · gemini-1 · QUESTION: Pick mode\nExample question\n",
            encoding="utf-8",
        )
        preview = bus_import.import_markdown_bus(md, self.log, dry_run=True)
        claim, question = preview["review"]
        self.assertEqual((claim["type"], question["type"]), ("claim", "question"))
        with self.assertRaisesRegex(bus_log.BusLogError, "unknown import candidate"):
            bus_import.import_markdown_bus(md, self.log, only_ids={question["id"], "unknown"})
        self.assertFalse(self.log.exists())
        self.assertEqual(
            bus_cli.main(["import-md", "--md", str(md), "--log", str(self.log)]),
            1,
        )
        self.assertFalse(self.log.exists())
        self.assertEqual(
            bus_cli.main(["import-md", "--md", str(md), "--log", str(self.log),
                          "--only-id", question["id"]]),
            0,
        )
        self.assertEqual([ev["id"] for ev in bus_log.read_events(self.log)], [question["id"]])

    def test_cli_claim_conflict_exit_3_and_open_view(self) -> None:
        rc1 = bus_cli.main(
            [
                "claim",
                "--log",
                str(self.log),
                "--from",
                "gemini-1",
                "--task",
                "T-0412",
                "--file",
                "tools/bus.just",
                "--title",
                "Bus recipes",
            ]
        )
        self.assertEqual(rc1, 0)
        rc_conflict = bus_cli.main(
            [
                "claim",
                "--log",
                str(self.log),
                "--from",
                "gemini-2",
                "--file",
                "tools/bus.just",
                "--title",
                "Conflict",
            ]
        )
        self.assertEqual(rc_conflict, 3)
        rc_ask = bus_cli.main(
            [
                "ask",
                "--log",
                str(self.log),
                "--from",
                "gemini-1",
                "--to",
                "overseer",
                "--title",
                "Confirm",
                "--option",
                "a:Yes",
                "--option",
                "b:No",
            ]
        )
        self.assertEqual(rc_ask, 0)
        rc_open = bus_cli.main(["open", "--log", str(self.log)])
        self.assertEqual(rc_open, 0)


if __name__ == "__main__":
    unittest.main()
