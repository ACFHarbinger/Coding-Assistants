"""Ingest-replay determinism, the lane's main test: the same inputs always give the same rows.

Run against every ingester at once (captures, CA bus, messages, RP JSONL, git):

* twice into one store: the second run adds nothing and changes no byte of the file;
* one run vs a run cut into one-event steps that resume from the cursor;
* one run vs the same sources ingested in another order;
* two runs in two fresh data roots: every row, and the whole ``iterdump`` with the FTS5
  shadow tables, is identical.
"""

from __future__ import annotations

from src.agents.episodic import ingest
from test_episodic_support import EpisodicHome, dump, full_dump, make_repo, seed_hub, write_rp_bus


class DeterminismTest(EpisodicHome):
    def setUp(self) -> None:
        super().setUp()
        self.bus = write_rp_bus(self.inputs / "events.jsonl", partial='{"id":"ev-still-writing"')
        self.repo = make_repo(self.inputs / "repo")

    def run_in(self, home: str, **options) -> dict:
        self.use_home(home)
        seed_hub()
        self.ingest_all(self.bus, self.repo, **options)
        return dump(self.db)

    def test_expected_events_land(self) -> None:
        rows = self.run_in("one")
        keys = sorted(row[1] for row in rows["events"])
        self.assertEqual(len([k for k in keys if k.startswith("rp_bus:")]), 4)
        self.assertEqual(len([k for k in keys if k.startswith("git:")]), 5)  # four commits and the merge
        self.assertEqual(len([k for k in keys if k.startswith("ca_bus:")]), 4)
        self.assertEqual(len([k for k in keys if k.startswith("ca_messages:")]), 2)
        self.assertEqual(len([k for k in keys if k.startswith("ca_captures:")]), 2)

    def test_second_run_adds_nothing_and_changes_no_byte(self) -> None:
        self.run_in("one")
        before_rows, before_dump = dump(self.db), full_dump(self.db)
        for kind, path in (("ca_captures", None), ("ca_bus", None), ("ca_messages", None),
                           ("rp_bus", str(self.bus)), ("git", str(self.repo))):
            result = ingest.ingest(kind, path=path, source="git-repo" if kind == "git" else None)
            self.assertEqual(result["added"], 0, kind)
        self.assertEqual(dump(self.db), before_rows)
        self.assertEqual(full_dump(self.db), before_dump)

    def test_rescan_adds_nothing(self) -> None:
        self.run_in("one")
        before = full_dump(self.db)
        for kind, path in (("ca_bus", None), ("rp_bus", str(self.bus)), ("git", str(self.repo))):
            result = ingest.ingest(kind, path=path, source="git-repo" if kind == "git" else None, rescan=True)
            self.assertEqual(result["added"], 0, kind)
            self.assertGreater(result["duplicates"], 0, kind)
        self.assertEqual(full_dump(self.db), before)

    def test_one_run_equals_resumed_steps(self) -> None:
        self.assertEqual(self.run_in("one"), self.run_in("steps", max_events=1))

    def test_one_run_equals_another_source_order(self) -> None:
        reverse = ("git", "rp_bus", "ca_messages", "ca_bus", "ca_captures")
        self.assertEqual(self.run_in("one"), self.run_in("reversed", order=reverse))

    def test_two_fresh_roots_give_identical_files(self) -> None:
        first = self.run_in("one")
        first_dump = full_dump(self.db)
        second = self.run_in("two")
        self.assertEqual(first, second)
        self.assertEqual(first_dump, full_dump(self.db))

    def test_steps_of_two_then_one_shot_rest(self) -> None:
        one = self.run_in("one")
        self.use_home("mixed")
        seed_hub()
        for kind, path, name in (("rp_bus", str(self.bus), None), ("git", str(self.repo), "git-repo"),
                                 ("ca_bus", None, None)):
            first = ingest.ingest(kind, path=path, source=name, max_events=2)
            self.assertEqual(first["added"], 2, kind)
            self.assertTrue(first["more"], kind)
        self.ingest_all(self.bus, self.repo)
        self.assertEqual(dump(self.db), one)
