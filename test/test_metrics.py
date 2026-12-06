"""Weekly metrics report over local telemetry and the ledger."""

from __future__ import annotations

import os
import tempfile
import unittest

from src.dashboard.overseer.economy import add_entry
from src.metrics.report import weekly_report


class MetricsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("ROGUE_PLAY_DATA")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old
        self._tmp.cleanup()

    def test_empty_report_then_a_recorded_cost(self) -> None:
        report = weekly_report()
        self.assertEqual(report["ledger"]["gross_cents"], 0)
        self.assertEqual(report["telemetry"]["runs"], 0)
        self.assertIn("Steamworks", report["disclaimer"])
        self.assertIn("Telemetry", report["markdown"])
        add_entry(
            sku="steam_direct",
            kind="cost",
            date="2026-11-06",
            units=1,
            price_cents=10000,
            note="partner fee",
        )
        report = weekly_report()
        self.assertEqual(report["ledger"]["cost_cents"], 10000)
        self.assertEqual(report["ledger"]["net_cents"], -10000)


if __name__ == "__main__":
    unittest.main()
