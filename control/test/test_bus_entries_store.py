"""The shared bus-entries log (``store/bus_entries.py``).

Ported from ``crates/hub/src/store/tests/bus_entries.rs``; each test names its source.
"""

from __future__ import annotations

import json
import os
import unittest

import golden_support as g
from src.agents.store import StoreError, open_hub, sync_lock
from src.agents.store.bus_entries import FIELDS, append_bus_entry, list_bus_entries
from src.agents.store.clock import now_rfc3339


class BusEntriesTest(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub().__enter__()
        self.addCleanup(self.hub.__exit__, None, None, None)

    def test_append_defaults_blank_topic_to_log_and_round_trips(self) -> None:
        """bus_entries.rs append_defaults_blank_topic_to_log_and_round_trips."""
        record = append_bus_entry(self.hub, "muse", None, "claimed C15", "#330", None)
        self.assertEqual(tuple(record), FIELDS)  # BusEntryRecord field order
        self.assertEqual(record["topic"], "log")
        self.assertEqual(record["issue_ref"], "#330")
        self.assertIsNone(record["task_id"])
        rows = list_bus_entries(self.hub, {})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0], record)
        self.assertEqual(rows[0]["body"], "claimed C15")

    def test_empty_agent_or_body_is_rejected(self) -> None:
        """bus_entries.rs empty_agent_or_body_is_rejected, with Rust's texts."""
        with self.assertRaisesRegex(StoreError, "^invalid argument: bus entry agent is required$"):
            append_bus_entry(self.hub, "", None, "body", None, None)
        with self.assertRaisesRegex(StoreError, "^invalid argument: bus entry body must not be empty$"):
            append_bus_entry(self.hub, "muse", None, "   ", None, None)
        self.assertEqual(list_bus_entries(self.hub, {}), [])

    def test_filters_combine_and_newest_comes_first(self) -> None:
        """bus_entries.rs filters_combine_and_newest_comes_first."""
        append_bus_entry(self.hub, "muse", "rfr", "first", "#330", None)
        append_bus_entry(self.hub, "grok", "task-board", "second", None, "task-1")
        everything = list_bus_entries(self.hub, {})
        self.assertEqual(len(everything), 2)
        self.assertEqual(everything[0]["body"], "second", "newest first")
        by_agent = list_bus_entries(self.hub, {"agent": "muse"})
        self.assertEqual([r["topic"] for r in by_agent], ["rfr"])
        by_task = list_bus_entries(self.hub, {"task_id": "task-1"})
        self.assertEqual([r["agent"] for r in by_task], ["grok"])
        limited = list_bus_entries(self.hub, {"limit": 1})
        self.assertEqual([r["body"] for r in limited], ["second"])
        self.assertEqual(list_bus_entries(self.hub, {"since": "2999-01-01T00:00:00Z"}), [])

    def test_trimming_and_limit_floor(self) -> None:
        """Not a Rust test: trimmed values, blank filters ignored, ``limit`` at least 1, padded body kept."""
        record = append_bus_entry(self.hub, " muse ", "  ", " body ", "  ", " t ")
        self.assertEqual((record["agent"], record["topic"], record["body"], record["issue_ref"], record["task_id"]),
                         ("muse", "log", " body ", None, "t"))
        append_bus_entry(self.hub, "grok", None, "two", None, None)
        self.assertEqual(len(list_bus_entries(self.hub, {"agent": "  ", "limit": None})), 2)
        self.assertEqual(len(list_bus_entries(self.hub, {"limit": -5})), 1)
        self.assertEqual(len(list_bus_entries(self.hub, {"agent": " muse ", "task_id": "t"})), 1)
        self.assertEqual(list_bus_entries(self.hub, {"since": now_rfc3339()}), [])

    def test_sync_lock_refuses_an_append(self) -> None:
        """``ensure_mutable`` runs first, as in Rust."""
        lock = self.hub.data_dir / "sync" / "lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(json.dumps({"pid": os.getpid(), "started_at": now_rfc3339(), "action": "push"}))
        with self.assertRaises(StoreError) as caught:
            append_bus_entry(self.hub, "", None, "", None, None)
        self.assertEqual(caught.exception.message, sync_lock.LOCKED_MESSAGE)
        self.assertEqual(list_bus_entries(self.hub, {}), [])


if __name__ == "__main__":
    unittest.main()
