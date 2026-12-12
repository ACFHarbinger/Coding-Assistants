"""Telemetry, the local ledger, network plans, and asset boards."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from src.dashboard.overseer.economy import add_entry, summary
from src.dashboard.overseer.stats import analyze, ingest_text, recorded_benchmarks
from src.dashboard.research.networks import network_plans
from src.dashboard.review.studio import accept_variant, create_board
from src.shared.errors import JobError
from rp_host import needs_host

_SAMPLE = "\n".join(
    [
        '{"schema_version":1,"event":"run_start","run_id":"r","seq":1,"fight_index":0,"turn":0,"run_seed":1,"deck_id":"p_a_full","rules_build":"0.1.0-native","started_at":"2026-10-30T12:00:00Z"}',
        '{"schema_version":1,"event":"fight_start","run_id":"r","seq":2,"fight_index":0,"turn":1,"encounter_id":"e1_sparring_partner","fight_seed":"1"}',
        '{"schema_version":1,"event":"card_played","run_id":"r","seq":3,"fight_index":0,"turn":1,"card_id":"strike","target_index":0,"energy_before":3,"energy_after":2}',
        '{"schema_version":1,"event":"meter_changed","run_id":"r","seq":4,"fight_index":0,"turn":1,"allure_before":0,"allure_after":2,"band":0}',
        '{"schema_version":1,"event":"stance_changed","run_id":"r","seq":5,"fight_index":0,"turn":2,"stance_from":0,"stance_to":1}',
        '{"schema_version":1,"event":"fight_end","run_id":"r","seq":6,"fight_index":0,"turn":2,"outcome":"win","turns":2,"player_hp":40}',
        '{"schema_version":1,"event":"run_end","run_id":"r","seq":7,"fight_index":0,"turn":2,"won":true,"fights_completed":1}',
        "not-json",
    ]
)


class OperationsTests(unittest.TestCase):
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

    @needs_host()
    def test_telemetry_and_recorded_benchmark(self) -> None:
        report = analyze(_SAMPLE)
        self.assertEqual(report["runs"], 1)
        self.assertEqual(report["wins"], 1)
        self.assertEqual(report["win_rate"], 1.0)
        self.assertEqual(report["cards"][0]["id"], "strike")
        self.assertEqual(report["bands"][0]["band"], 0)
        self.assertEqual(report["stances"][0]["to"], 1)
        self.assertEqual(report["encounters"][0]["wins"], 1)
        self.assertEqual(report["rejected_lines"], 1)
        benches = recorded_benchmarks()
        self.assertTrue(any(item["verdict"] == "pass" and item["games_per_min"] > 1000 for item in benches))
        stored = ingest_text(_SAMPLE)
        self.assertEqual(stored["source"], "ingested")

    def test_ledger_starts_empty_and_records_a_cost(self) -> None:
        self.assertEqual(summary()["gross_cents"], 0)
        self.assertIn("Steamworks", summary()["disclaimer"])
        add_entry(sku="steam_direct", kind="cost", date="2026-11-06", units=1, price_cents=10000, note="partner fee")
        report = summary()
        self.assertEqual(report["cost_cents"], 10000)
        self.assertEqual(report["net_cents"], -10000)
        self.assertEqual(report["entries"][0]["sku"], "steam_direct")
        with self.assertRaises(JobError):
            add_entry(sku="base", kind="sale", date="2026-11-06", units=1, price_cents=-1, note="")

    def test_dora_is_planned_and_not_runnable(self) -> None:
        # A fake trainer tree mirrors the pinned sd-scripts: lora/loha/lokr, no dora.
        with tempfile.TemporaryDirectory() as folder:
            for name in ("lora.py", "loha.py", "lokr.py"):
                (Path(folder) / name).write_text("")
            plans = {item["id"]: item for item in network_plans(Path(folder))["variants"]}
        self.assertTrue(plans["lora"]["available"])
        self.assertTrue(plans["loha"]["available"])
        self.assertTrue(plans["lokr"]["available"])
        self.assertFalse(plans["dora"]["available"])
        self.assertIn("dora.py", plans["dora"]["reason"])
        self.assertIn("train_lora.sh", plans["lora"]["command"])

    def test_missing_trainer_tree_marks_every_plan_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            variants = network_plans(Path(folder) / "absent")["variants"]
        self.assertFalse(any(item["available"] for item in variants))

    @needs_host("pipeline/data/comfyui/workflows")
    def test_studio_queues_only_after_accept(self) -> None:
        board = create_board(
            asset_id="card.advance.art",
            brief="forward chevrons",
            prompt="anime duelist, crimson chevrons",
            workflow="card_art",
            seed=4,
        )
        unscreened = create_board(asset_id="card.advance.art", brief="forward chevrons", prompt="nude portrait", workflow="card_art", seed=1)
        self.assertEqual(unscreened["status"], "brief")
        accepted = accept_variant(board["id"], board["variants"][0]["id"], queue=True)
        self.assertEqual(accepted["board"]["status"], "queued")
        self.assertTrue(accepted["job"]["id"])
        self.assertNotIn("game/", json.dumps(accepted))


if __name__ == "__main__":
    unittest.main()
