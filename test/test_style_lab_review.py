"""Regression tests from the 2026-11-30 review of the style lab (engine and exp.py).

No GPU and no ComfyUI: the engine tests build graphs only, and the exp.py tests replace
the runner and the scorer with in-process fakes.
"""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.src.style_lab import graph  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
