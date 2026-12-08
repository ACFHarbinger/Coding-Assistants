"""Regression tests from the 2026-11-30 review of the style lab (engine and exp.py).

No GPU and no ComfyUI: the engine tests build graphs only, and the exp.py tests replace
the runner and the scorer with in-process fakes.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.src.style_lab import graph, lab_paths  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "style_lab"
GOLDEN = json.loads((FIX / "default_graphs.json").read_text())


def config() -> dict:
    return copy.deepcopy(GOLDEN["config"])


def build(cfg: dict, shot: str = "shot_a", seed: int = 101) -> dict:
    return graph.build_graph(cfg["workflow_defaults"], cfg["shots"][shot], seed, f"run_{shot}_s{seed}")


class UnknownKeyTests(unittest.TestCase):
    """A key the engine does not read used to be dropped without a word, so a misspelt
    block rendered the default graph and the run was scored as if the stage had run."""

    def assertRefused(self, cfg: dict, needle: str, shot: str = "shot_a", seed: int = 101) -> None:
        with self.assertRaises(graph.ConfigError) as ctx:
            build(cfg, shot, seed)
        self.assertIn(needle, str(ctx.exception))

    def test_default_config_still_builds(self):
        self.assertEqual(build(config()), GOLDEN["graphs"]["shot_a_s101"])

    def test_misspelt_global_block(self):
        cfg = config()
        cfg["workflow_defaults"]["sampler_stge"] = {"type": "detail_daemon", "detail_amount": -0.3}
        self.assertRefused(cfg, "sampler_stge")

    def test_block_written_by_an_older_helper(self):
        cfg = config()
        cfg["workflow_defaults"]["graph_patch"] = {"patch": "dd", "arg": "-0.30"}
        self.assertRefused(cfg, "graph_patch")

    def test_misspelt_shot_block(self):
        cfg = config()
        cfg["shots"]["shot_a"]["pots"] = [{"type": "color_match"}]
        self.assertRefused(cfg, "pots")

    def test_shot_level_sampler_setting_is_not_silently_ignored(self):
        # The sampler reads cfg/steps from workflow_defaults only.
        cfg = config()
        cfg["shots"]["shot_a"]["cfg"] = 3.0
        self.assertRefused(cfg, "cfg")

    def test_seed_override_for_a_seed_the_config_does_not_render(self):
        cfg = config()
        cfg["shots"]["shot_a"]["seed_overrides"] = {"203": {"positive": "typo of 202"}}
        self.assertRefused(cfg, "203")
        self.assertRefused(cfg, "203", seed=202)

    def test_misspelt_key_inside_a_seed_override(self):
        cfg = config()
        cfg["shots"]["shot_a"]["seed_overrides"] = {"202": {"postive": "x"}}
        self.assertRefused(cfg, "postive", seed=101)

    def test_known_keys_at_every_level_still_build(self):
        cfg = config()
        cfg["workflow_defaults"]["guidance"] = {"type": "pag", "scale": 2.0}
        cfg["shots"]["shot_a"]["post"] = [{"type": "color_match"}]
        cfg["shots"]["shot_a"]["seed_overrides"] = {"202": {"positive": "other", "post_input": "render"}}
        self.assertEqual(build(cfg, seed=202)["30"]["inputs"]["text"], "other")
        self.assertIn("60", build(cfg))


class PostInputTests(unittest.TestCase):
    def test_post_input_base_never_reads_the_shots_prompt(self):
        # The graph starts from the uploaded base image: a prompt edit on that shot has no
        # effect, which is why exp.py refuses an inherited, unchanged second pass.
        cfg = config()
        cfg["shots"]["shot_a"].update({"post": [{"type": "color_match"}], "post_input": "base",
                                       "positive": "an edit that cannot matter"})
        wf = graph.build_graph(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101, "p", source_image="style_lab/in.png")
        self.assertEqual(wf["40"], {"class_type": "LoadImage", "inputs": {"image": "style_lab/in.png"}})
        self.assertEqual(wf["101"]["inputs"]["image_target"], ["40", 0])
        self.assertFalse({"30", "33", "34"} & set(wf))
        self.assertNotIn("an edit that cannot matter", json.dumps(wf))


class GpuPoolTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.env = {"ROGUE_PLAY_RESEARCH_RUNS": self._tmp.name, "ROGUE_PLAY_HOT": self._tmp.name + "/hot"}

    def slots(self, spec: str) -> list[dict]:
        with patch.dict(os.environ, {**self.env, "ROGUE_PLAY_GPU_POOL": spec}):
            return lab_paths.gpu_slots()

    def test_pool_spec(self):
        slots = self.slots("http://127.0.0.1:8188=0, http://127.0.0.1:8189/=1")
        self.assertEqual([(s["index"], s["url"], s["cuda"], s["device"]) for s in slots],
                         [(0, "http://127.0.0.1:8188", "0", "0"), (1, "http://127.0.0.1:8189", "1", "1")])
        self.assertEqual(self.slots("http://127.0.0.1:8188")[0]["cuda"], "0")  # the card it locks

    def test_one_comfyui_listed_twice_is_refused(self):
        # Two slots on one ComfyUI are two locks for one GPU: two jobs would render at once.
        with self.assertRaises(ValueError):
            self.slots("http://127.0.0.1:8188=0,http://127.0.0.1:8188=1")

    def test_malformed_entries_are_refused_not_turned_into_slots(self):
        # "url = 0" used to become three slots, two of them with the URLs "" and "0".
        for spec in ("http://127.0.0.1:8188 = 0", "http://127.0.0.1:8188=cpu", "127.0.0.1:8188=0"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                self.slots(spec)

    def test_two_holders_never_share_a_slot_and_a_third_waits(self):
        with patch.dict(os.environ, {**self.env, "ROGUE_PLAY_GPU_POOL": "http://a:1=0,http://b:2=1"}):
            os.environ.pop("ROGUE_PLAY_GPU_LOCK_HELD", None)
            holds: list = []

            def take(announce=lambda message: None):
                holds.append(lab_paths.acquire_slot(poll=0.02, announce=announce))

            for _ in range(2):  # a holder is a thread: the same thread would get its slot again
                holder = threading.Thread(target=take)
                holder.start()
                holder.join(5)
            self.assertEqual([slot["index"] for _, slot in holds], [0, 1])
            said: list = []
            waiter = threading.Thread(target=take, args=(said.append,))
            waiter.start()
            time.sleep(0.2)
            self.assertEqual((len(holds), said), (2, ["waiting for a free GPU (0, 1)..."]))
            holds[1][0].release()
            waiter.join(5)
            self.assertEqual(holds[-1][1]["index"], 1)
            holds[-1][0].release()
            holds[0][0].release()

    def test_slot_env_binds_the_url_and_the_device(self):
        env = lab_paths.slot_env({"url": "http://b:2", "cuda": "1"}, {"COMFYUI_URL": "http://a:1", "CUDA_VISIBLE_DEVICES": "0"})
        self.assertEqual((env["COMFYUI_URL"], env["CUDA_VISIBLE_DEVICES"]), ("http://b:2", "1"))


if __name__ == "__main__":
    unittest.main()
