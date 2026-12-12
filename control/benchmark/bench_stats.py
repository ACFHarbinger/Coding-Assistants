"""Timing check for telemetry ingest. Run from ``control/`` with ``PYTHONPATH=.``."""

from __future__ import annotations

import time
import unittest

from src.dashboard.overseer.stats import analyze

_LINE = (
    '{"schema_version":1,"event":"card_played","run_id":"r","seq":1,"fight_index":0,'
    '"turn":1,"card_id":"strike","target_index":0,"energy_before":3,"energy_after":2}\n'
)


class StatsBenchmark(unittest.TestCase):
    def test_five_thousand_events_stay_under_a_second(self) -> None:
        text = _LINE * 5000
        started = time.perf_counter()
        report = analyze(text)
        elapsed = time.perf_counter() - started
        print(f"bench_stats: 5000 events in {elapsed:.4f}s")
        self.assertEqual(report["events"], 5000)
        self.assertLess(elapsed, 1.0)


if __name__ == "__main__":
    unittest.main()
