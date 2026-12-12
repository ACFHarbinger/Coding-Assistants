"""Unit tests for Phase 4 of the app-backed agent bus (GPU-lock bridge & ROADMAP §13)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ci.agent import bus_log, bus_roadmap
from common import gpu_lock


class GpuLockBusBridgeTests(unittest.TestCase):
    def test_acquire_and_release_emits_claim_and_release_events(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hot = Path(td) / "hot"
            log = Path(td) / "events.jsonl"
            env_patch = {
                "ROGUE_PLAY_HOT": str(hot),
                "ROGUE_PLAY_BUS_LOG": str(log),
                "ROGUE_PLAY_BUS_GPU_CLAIMS": "1",
            }
            with mock.patch.dict(os.environ, env_patch, clear=False):
                with gpu_lock.acquire(0, purpose="phase4 unit test", holder="gemini-3"):
                    state = bus_log.analyze_log_file(log)
                    self.assertEqual(len(state["open_claims"]), 1)
                    self.assertEqual(state["open_claims"][0]["agent_label"], "gemini-3")
                    self.assertEqual(state["open_claims"][0]["agent"], "gemini3")
                    self.assertEqual(state["open_claims"][0]["gpu_slot_ids"], [0])
                    self.assertEqual(state["gpu_slots"][0]["state"], "held")

                after = bus_log.analyze_log_file(log)
                self.assertEqual(after["open_claims"], [])
                self.assertEqual(after["gpu_slots"][0]["state"], "free")
                self.assertEqual([e["type"] for e in after["events"]], ["claim", "release"])
                self.assertEqual(after["events"][1]["reply_to"], after["events"][0]["id"])

    def test_same_agent_existing_bus_claim_is_adopted_not_released_early(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hot = Path(td) / "hot"
            log = Path(td) / "events.jsonl"
            manual = bus_log.make_event(
                sender="gemini-3",
                ev_type="claim",
                title="manual GPU 1 lane",
                refs={"gpu_slot": [1]},
                body="Manual claim before running script.",
            )
            bus_log.append_event(log, manual)

            env_patch = {
                "ROGUE_PLAY_HOT": str(hot),
                "ROGUE_PLAY_BUS_LOG": str(log),
                "ROGUE_PLAY_BUS_GPU_CLAIMS": "1",
            }
            with mock.patch.dict(os.environ, env_patch, clear=False):
                with gpu_lock.acquire(1, purpose="inner render", holder="gemini-3"):
                    during = bus_log.analyze_log_file(log)
                    self.assertEqual(len(during["open_claims"]), 1)
                after = bus_log.analyze_log_file(log)
                # Manual claim stays open after the inner flock finishes.
                self.assertEqual(len(after["open_claims"]), 1)
                self.assertEqual(after["open_claims"][0]["id"], manual["id"])

    def test_other_agent_bus_claim_blocks_acquire_with_lock_held(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hot = Path(td) / "hot"
            log = Path(td) / "events.jsonl"
            other = bus_log.make_event(
                sender="codex",
                ev_type="claim",
                title="codex owns GPU 0",
                refs={"gpu_slot": [0]},
                body="Holding GPU 0.",
            )
            bus_log.append_event(log, other)

            env_patch = {
                "ROGUE_PLAY_HOT": str(hot),
                "ROGUE_PLAY_BUS_LOG": str(log),
                "ROGUE_PLAY_BUS_GPU_CLAIMS": "1",
            }
            with mock.patch.dict(os.environ, env_patch, clear=False):
                with self.assertRaises(gpu_lock.LockHeld):
                    gpu_lock.acquire(0, purpose="conflict", holder="gemini-3", wait=False)
                # Flock must not be left held after LockHeld refusal.
                self.assertFalse(gpu_lock.is_held(0))

    def test_bridge_can_be_disabled_via_env(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hot = Path(td) / "hot"
            log = Path(td) / "events.jsonl"
            env_patch = {
                "ROGUE_PLAY_HOT": str(hot),
                "ROGUE_PLAY_BUS_LOG": str(log),
                "ROGUE_PLAY_BUS_GPU_CLAIMS": "0",
            }
            with (
                mock.patch.dict(os.environ, env_patch, clear=False),
                gpu_lock.acquire(0, purpose="no bus", holder="gemini-3"),
            ):
                self.assertFalse(log.exists())


class BusRoadmapGeneratorTests(unittest.TestCase):
    def test_refuses_unmarked_roadmap(self) -> None:
        text = "## 13. Task board\n\nHandwritten future work.\n"
        with self.assertRaisesRegex(ValueError, "marker pair"):
            bus_roadmap.replace_section(text, bus_roadmap.render_section({}))

    def test_render_replace_write_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "events.jsonl"
            roadmap = Path(td) / "ROADMAP.md"
            roadmap.write_text(
                "# Roadmap\n\n## 12. Earlier\n\nKeep me.\n\n"
                "## 13. Task board\n\nHandwritten future work.\n\n"
                "<!-- bus-snapshot:start -->\nOld stale table.\n<!-- bus-snapshot:end -->\n\n"
                "Handwritten task after snapshot.\n\n## 14. Later\n\nAlso keep me.\n",
                encoding="utf-8",
            )
            bus_log.append_event(
                log,
                bus_log.make_event(
                    sender="gemini-3",
                    ev_type="claim",
                    task="T-0412",
                    title="Bus Phase 4 | bridge",
                    refs={"branch": "agent/gemini-3-bus-phase4"},
                    body="Working on Phase 4.",
                ),
            )
            bus_log.append_event(
                log,
                bus_log.make_event(
                    sender="gemini-1",
                    ev_type="result",
                    task="T-0411",
                    status="done",
                    title="Bus Phase 1+2",
                    refs={"branch": "agent/gemini-bus-redesign", "commit": "d7ee9007"},
                    body="Done.",
                ),
            )

            self.assertEqual(
                bus_roadmap.main(["--log", str(log), "--roadmap", str(roadmap), "--check"]),
                1,
            )
            self.assertEqual(
                bus_roadmap.main(["--log", str(log), "--roadmap", str(roadmap), "--write"]),
                0,
            )
            self.assertEqual(
                bus_roadmap.main(["--log", str(log), "--roadmap", str(roadmap), "--check"]),
                0,
            )
            text = roadmap.read_text(encoding="utf-8")
            self.assertIn("Handwritten future work.", text)
            self.assertIn("Handwritten task after snapshot.", text)
            self.assertNotIn("Old stale table.", text)
            self.assertIn("Keep me.", text)
            self.assertIn("Also keep me.", text)
            self.assertIn(r"T-0412: Bus Phase 4 \| bridge", text)
            self.assertIn("T-0411: Bus Phase 1+2", text)
            self.assertIn("`d7ee9007`", text)
            self.assertNotIn("Old stale table.", text)


if __name__ == "__main__":
    unittest.main()
