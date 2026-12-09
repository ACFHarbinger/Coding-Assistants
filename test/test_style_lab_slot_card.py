"""A local slot's lock device is the card its work computes on, however the pool names it."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from common import gpu_lock  # noqa: E402
from harness.src.style_lab import gpu_slot as gs  # noqa: E402
from harness.src.style_lab import lab_paths  # noqa: E402
from harness.src.style_lab import score_extra as sx  # noqa: E402

A, B = "http://127.0.0.1:8188", "http://127.0.0.1:8189"


def torch_card(device: str | None) -> str:
    """The card torch computes on for ``device`` in this process (its default is the first)."""
    return gpu_lock.torch_card(device or "cuda")


class SlotCardBase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.main = self.tmp / "main"
        for patcher in (
            patch.dict(os.environ, {"ROGUE_PLAY_HOT": str(self.tmp / "hot"), "COMFYUI_URL": B,
                                    "ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / "runs"),
                                    "ROGUE_PLAY_AGENT_BUS": str(self.tmp / "bus.md")}),
            patch.object(lab_paths, "_main_runs", lambda: self.main),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        for name in (gpu_lock.HELD_ENV, gpu_lock.DEVICES_ENV, "ROGUE_PLAY_GPU_SLOT", "ROGUE_PLAY_GPU_POOL",
                     "ROGUE_PLAY_METRICS_DEVICE", "CUDA_VISIBLE_DEVICES"):
            os.environ.pop(name, None)

    def main_pool(self, text: str) -> None:
        (self.main / "_claude_lab").mkdir(parents=True, exist_ok=True)
        (self.main / "_claude_lab" / "gpu_pool.txt").write_text(text)

    def locked(self) -> list[str]:
        return [str(card) for card in range(3) if gpu_lock.is_held(card)] + [
            p.name.removeprefix("gpu-").removesuffix(".lock") for p in sorted(gpu_lock.lock_dir().glob("gpu-remote-*.lock"))
            if gpu_lock.is_held(p.name.removeprefix("gpu-").removesuffix(".lock"))]


class SlotCardTests(SlotCardBase):
    POOLS: ClassVar[dict[str, tuple[str, str]]] = {
        "own pool, no card": (f"{A},{B}", ""),
        "own pool, JSON, no card": (f'[{{"url":"{A}"}},{{"url":"{B}"}}]', ""),
        "own pool, named line": (f"a={A} remote=false\nb={B} remote=false", ""),
        "own pool, named line with cuda": (f"b={B} remote=false cuda=1", ""),
        "main pool only": ("", f"{A}=0\n{B}=1\n"),
        "main pool, no card": ("", f"{A}\n{B}\n"),
        "no pool at all": ("", ""),
    }

    def test_every_local_slot_computes_on_the_card_it_locks(self) -> None:
        for name, (own, main) in self.POOLS.items():
            with self.subTest(name), patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": own} if own else {}):
                self.main_pool(main)
                slots = [*lab_paths.gpu_slots(), lab_paths.server_slot(B), lab_paths.server_slot("http://127.0.0.1:1")]
                for slot in slots:
                    self.assertEqual(slot["cuda"], slot["device"], slot)
                    self.assertEqual(lab_paths.slot_env(slot)["CUDA_VISIBLE_DEVICES"], slot["device"])
                    self.assertEqual(torch_card(sx.slot_device(slot)), slot["device"])

    def test_the_cards_those_pools_mean(self) -> None:
        want = {"own pool, no card": ["0", "1"], "own pool, JSON, no card": ["0", "1"],
                "own pool, named line": ["0", "1"], "own pool, named line with cuda": ["1"],
                "main pool only": ["1"], "main pool, no card": ["1"], "no pool at all": ["0"]}
        for name, (own, main) in self.POOLS.items():
            with self.subTest(name), patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": own} if own else {}):
                self.main_pool(main)
                self.assertEqual([slot["device"] for slot in lab_paths.gpu_slots()], want[name])

    def test_a_server_the_main_pool_calls_remote_is_a_remote_slot_here(self) -> None:
        self.main_pool(f"spot={B} remote=true\n")
        (slot,) = lab_paths.gpu_slots()
        self.assertEqual((slot["index"], slot["remote"], slot["cuda"], slot["device"]),
                         (0, True, None, "remote-spot"))

    def test_a_caller_who_hid_every_card_keeps_them_hidden_unless_the_pool_names_one(self) -> None:
        hidden = {"CUDA_VISIBLE_DEVICES": ""}
        (slot,) = lab_paths.gpu_slots()
        self.assertEqual(lab_paths.slot_env(slot, dict(hidden))["CUDA_VISIBLE_DEVICES"], "")
        with patch.dict(os.environ, hidden):
            self.assertIsNone(sx.slot_device(slot))  # not a cuda device torch cannot open
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{B}=1"}):
            (named,) = lab_paths.gpu_slots()
        self.assertEqual(lab_paths.slot_env(named, dict(hidden))["CUDA_VISIBLE_DEVICES"], "1")


class ScorerHoldTests(SlotCardBase):
    """``score_extra.GpuHold`` runs torch in this process: the card locked is the one it uses."""

    def check(self, card: str) -> None:
        hold = sx.GpuHold()
        for _ in range(2):  # the first hold and a later one
            hold.ensure()
            try:
                self.assertEqual((self.locked(), torch_card(hold.device())), ([card], card))
            finally:
                hold.release()

    def test_a_checkout_without_a_pool_whose_server_is_on_card_1(self) -> None:
        self.main_pool(f"{A}=0\n{B}=1\n")
        self.check("1")

    def test_a_pool_entry_that_names_no_card(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{A},{B}", "ROGUE_PLAY_GPU_SLOT": "1"}):
            self.check("1")

    def test_the_metrics_device_decides_the_card(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{A}=0,{B}=1", "ROGUE_PLAY_METRICS_DEVICE": "cuda:1"}):
            self.check("1")
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{B}=1", "ROGUE_PLAY_METRICS_DEVICE": "cuda"}):
            self.check("0")

    def test_a_pool_with_only_a_remote_slot_still_locks_the_local_card(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{B}=remote:spot"}):
            self.check("0")

    def test_a_remote_slot_named_by_the_environment_locks_the_local_card(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{A}=1,{B}=remote:spot", "ROGUE_PLAY_GPU_SLOT": "1"}):
            self.check("0")


class LocalCardUnderARemoteSlotTests(SlotCardBase):
    def test_gpu_slot_with_a_card_locks_that_card_even_for_a_remote_slot(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{B}=remote:spot"}), \
                gs.gpu_slot(0, card="0", announce=lambda m: None):
            self.assertEqual(self.locked(), ["0"])
            self.assertNotIn("remote", gpu_lock.read_holder(0))


if __name__ == "__main__":
    unittest.main()
