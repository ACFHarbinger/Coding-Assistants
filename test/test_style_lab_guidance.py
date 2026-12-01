"""Lab engine guidance patches and the beta scheduler (harness/src/style_lab/graph.py).

No GPU and no ComfyUI. Two configs are used: the golden round-11 config (its graph must
stay byte for byte identical when the scheduler is a string) and a minimal config built
from scratch for the new blocks. The new nodes are not in the trimmed ``/object_info``
fixture, so graphs are checked with ``check_links`` plus explicit class/input asserts.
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

DEFAULTS = {"ckpt": "ckpt_a.safetensors", "loras": [], "width": 832, "height": 1216, "steps": 28,
            "cfg": 5.0, "sampler": "euler_ancestral", "scheduler": "normal", "seeds": [101]}
SHOT = {"positive": "p a", "negative": "n a", "ipadapter_ref": "ref_a.png", "ipadapter_weight": 0.45}


def defaults(**kw) -> dict:
    out = copy.deepcopy(DEFAULTS)
    out.update(kw)
    return out


def shot(**kw) -> dict:
    out = copy.deepcopy(SHOT)
    out.update(kw)
    return out


def build(d=None, s=None, seed: int = 101, **kw) -> dict:
    return graph.build_graph(d or defaults(), s or shot(), seed, f"run_s{seed}", **kw)


def classes(wf: dict) -> list[str]:
    return [n["class_type"] for n in wf.values()]


class GuidanceTestCase(unittest.TestCase):
    def assertValid(self, wf: dict) -> None:
        self.assertEqual(graph.check_links(wf), [])
        self.assertIn(graph.FINAL_SAVE, wf)

    def build_with(self, **defaults_kw) -> dict:
        d = defaults(**defaults_kw)
        wf = build(d)
        self.assertValid(wf)
        return wf


class LegacyTests(GuidanceTestCase):
    def test_golden_config_is_byte_identical(self):
        """A string scheduler and no new blocks: the round-11 graph, unchanged."""
        cfg = copy.deepcopy(GOLDEN["config"])
        for key, expected in GOLDEN["graphs"].items():
            shot_name, seed = key.rsplit("_s", 1)
            with self.subTest(key=key):
                wf = graph.build_graph(cfg["workflow_defaults"], cfg["shots"][shot_name], int(seed),
                                       f"run_{shot_name}_s{seed}")
                self.assertEqual(graph.dumps(wf), graph.dumps(expected))
                self.assertEqual(graph.build_workflow(cfg["workflow_defaults"], cfg["shots"][shot_name],
                                                      int(seed), f"run_{shot_name}_s{seed}"), expected)

    def test_any_string_scheduler_keeps_the_ksampler_path(self):
        wf = self.build_with(scheduler="karras")
        self.assertEqual(wf["33"]["class_type"], "KSampler")
        self.assertEqual(wf["33"]["inputs"]["scheduler"], "karras")
        self.assertNotIn("SamplerCustomAdvanced", classes(wf))
        self.assertNotIn("BetaSamplingScheduler", classes(wf))

    def test_sampler_stage_detail_daemon_still_uses_basic_scheduler_for_a_string(self):
        wf = self.build_with(sampler_stage={"type": "detail_daemon"}, scheduler="normal")
        self.assertEqual(wf["33"]["class_type"], "SamplerCustomAdvanced")
        self.assertEqual(wf["54"]["class_type"], "BasicScheduler")
        self.assertEqual(wf["54"]["inputs"]["scheduler"], "normal")


class GuidanceTests(GuidanceTestCase):
    def test_freeu_v2_defaults(self):
        wf = self.build_with(guidance={"type": "freeu_v2"})
        self.assertEqual(wf["60"]["class_type"], "FreeU_V2")
        self.assertEqual(wf["60"]["inputs"], {"model": ["27", 0], "b1": 1.3, "b2": 1.4,
                                              "s1": 0.9, "s2": 0.2})
        self.assertEqual(wf["33"]["inputs"]["model"], ["60", 0])

    def test_rescale_cfg_defaults_and_override(self):
        wf = self.build_with(guidance={"type": "rescale_cfg"})
        self.assertEqual(wf["60"]["class_type"], "RescaleCFG")
        self.assertEqual(wf["60"]["inputs"], {"model": ["27", 0], "multiplier": 0.7})
        wf = self.build_with(guidance={"type": "rescale_cfg", "multiplier": 0.4})
        self.assertEqual(wf["60"]["inputs"]["multiplier"], 0.4)

    def test_interval_cfg_defaults_and_override(self):
        wf = self.build_with(guidance={"type": "interval_cfg"})
        self.assertEqual(wf["60"]["class_type"], "CFGOverride")
        self.assertEqual(wf["60"]["inputs"], {"model": ["27", 0], "cfg": 1.0,
                                              "start_percent": 0.0, "end_percent": 1.0})
        wf = self.build_with(guidance={"type": "interval_cfg", "cfg": 2.5,
                                       "start_percent": 0.1, "end_percent": 0.6})
        self.assertEqual(wf["60"]["inputs"]["cfg"], 2.5)
        self.assertEqual(wf["60"]["inputs"]["start_percent"], 0.1)
        self.assertEqual(wf["60"]["inputs"]["end_percent"], 0.6)

    def test_guidance_patches_chain_in_order(self):
        wf = self.build_with(guidance=[{"type": "pag", "scale": 1.5}, {"type": "freeu_v2"},
                                       {"type": "interval_cfg"}])
        self.assertEqual([wf[str(nid)]["class_type"] for nid in (60, 61, 62)],
                         ["PerturbedAttentionGuidance", "FreeU_V2", "CFGOverride"])
        self.assertEqual(wf["60"]["inputs"]["model"], ["27", 0])
        self.assertEqual(wf["61"]["inputs"]["model"], ["60", 0])
        self.assertEqual(wf["62"]["inputs"]["model"], ["61", 0])
        self.assertEqual(wf["33"]["inputs"]["model"], ["62", 0])

    def test_new_guidance_sits_on_the_custom_sampler_path_too(self):
        wf = self.build_with(guidance={"type": "rescale_cfg"}, sampler_stage={"type": "detail_daemon"})
        self.assertEqual(wf["60"]["class_type"], "RescaleCFG")
        self.assertEqual(wf["51"]["inputs"]["model"], ["60", 0])
        self.assertEqual(wf["53"]["class_type"], "DetailDaemonSamplerNode")


class BetaSchedulerTests(GuidanceTestCase):
    def test_beta_scheduler_replaces_the_ksampler_stage(self):
        wf = self.build_with(scheduler={"type": "beta"})
        self.assertNotIn("KSampler", classes(wf))
        self.assertNotIn("BasicScheduler", classes(wf))
        self.assertEqual(wf["50"]["class_type"], "RandomNoise")
        self.assertEqual(wf["50"]["inputs"], {"noise_seed": 101})
        self.assertEqual(wf["51"]["class_type"], "CFGGuider")
        self.assertEqual(wf["51"]["inputs"], {"model": ["27", 0], "positive": ["30", 0],
                                              "negative": ["31", 0], "cfg": 5.0})
        self.assertEqual(wf["52"]["class_type"], "KSamplerSelect")
        self.assertEqual(wf["52"]["inputs"], {"sampler_name": "euler_ancestral"})
        self.assertEqual(wf["54"]["class_type"], "BetaSamplingScheduler")
        self.assertEqual(wf["54"]["inputs"], {"model": ["27", 0], "steps": 28,
                                              "alpha": 0.6, "beta": 0.6})
        self.assertEqual(wf["33"]["class_type"], "SamplerCustomAdvanced")
        self.assertEqual(wf["33"]["inputs"], {"noise": ["50", 0], "guider": ["51", 0],
                                              "sampler": ["52", 0], "sigmas": ["54", 0],
                                              "latent_image": ["32", 0]})
        self.assertEqual(wf["34"]["inputs"]["samples"], ["33", 0])
        self.assertEqual(wf[graph.FINAL_SAVE]["inputs"]["images"], ["34", 0])

    def test_beta_options_and_steps(self):
        wf = self.build_with(scheduler={"type": "beta", "alpha": 0.3, "beta": 1.2}, steps=12)
        self.assertEqual(wf["54"]["inputs"]["alpha"], 0.3)
        self.assertEqual(wf["54"]["inputs"]["beta"], 1.2)
        self.assertEqual(wf["54"]["inputs"]["steps"], 12)

    def test_beta_with_a_sampler_patch_keeps_the_patch(self):
        wf = self.build_with(scheduler={"type": "beta"}, sampler_stage={"type": "lying_sigma"})
        self.assertEqual(wf["53"]["class_type"], "LyingSigmaSampler")
        self.assertEqual(wf["33"]["inputs"]["sampler"], ["53", 0])
        self.assertEqual(wf["54"]["class_type"], "BetaSamplingScheduler")

    def test_beta_and_guidance_chain(self):
        wf = self.build_with(scheduler={"type": "beta"}, guidance={"type": "freeu_v2"})
        self.assertEqual(wf["51"]["inputs"]["model"], ["60", 0])
        self.assertEqual(wf["54"]["inputs"]["model"], ["60", 0])

    def test_scheduler_spec_helper(self):
        self.assertEqual(graph.scheduler_spec({"scheduler": "normal"}), ("legacy", "normal"))
        self.assertEqual(graph.scheduler_spec({"scheduler": {"type": "beta"}}),
                         ("beta", {"alpha": 0.6, "beta": 0.6}))
        self.assertEqual(graph.scheduler_name({"scheduler": "normal"}), "normal")
        with self.assertRaises(graph.ConfigError):
            graph.scheduler_name({"scheduler": {"type": "beta"}})

    def test_hires_without_its_own_scheduler_cannot_inherit_beta(self):
        with self.assertRaisesRegex(graph.ConfigError, "hires"):
            build(defaults(scheduler={"type": "beta"}, hires={"upscale": "none"}))

    def test_hires_with_its_own_string_scheduler_runs_under_beta(self):
        wf = build(defaults(scheduler={"type": "beta"}, hires={"upscale": "none", "denoise": 0.3,
                                                               "scheduler": "simple"}))
        self.assertValid(wf)
        self.assertEqual(wf["54"]["class_type"], "BetaSamplingScheduler")
        self.assertEqual(wf["97"]["class_type"], "KSampler")
        self.assertEqual(wf["97"]["inputs"]["scheduler"], "simple")
        self.assertEqual(wf["97"]["inputs"]["denoise"], 0.3)

    def test_sampling_post_passes_cannot_inherit_beta(self):
        for post in ({"type": "inpaint", "mask": {"source": "auto_bib"}, "denoise": 0.3},
                     {"type": "face_detailer", "positive": "alarmed face"}):
            with self.subTest(post=post["type"]):
                with self.assertRaisesRegex(graph.ConfigError, "beta scheduler"):
                    build(defaults(scheduler={"type": "beta"}, post=[post]))

    def test_non_sampling_post_pass_is_fine_under_beta(self):
        wf = build(defaults(scheduler={"type": "beta"}, post=[{"type": "color_match"}]))
        self.assertValid(wf)
        self.assertEqual(wf["101"]["class_type"], "ColorMatch")
        self.assertEqual(wf["54"]["class_type"], "BetaSamplingScheduler")

    def test_style_aligned_reference_cannot_use_beta(self):
        with self.assertRaisesRegex(graph.ConfigError, "style_aligned"):
            build(defaults(scheduler={"type": "beta"}, style_aligned={"mode": "reference"}))


class ConfigErrorTests(unittest.TestCase):
    def test_unknown_guidance_keys_are_refused(self):
        bad = [
            {"type": "freeu_v2", "b3": 1.0},
            {"type": "rescale_cfg", "mult": 0.7},
            {"type": "interval_cfg", "start": 0.1},
            {"type": "interval_cfg", "cfg": 1.0, "end": 0.5},
            {"type": "freeu"},
            {"type": "seg", "scale": 1.0, "bogus": 1},
        ]
        for block in bad:
            with self.subTest(block=block):
                with self.assertRaises(graph.ConfigError):
                    graph.guidance_list({"guidance": block})
                with self.assertRaises(graph.ConfigError):
                    build(defaults(guidance=block))

    def test_bad_scheduler_blocks_are_refused(self):
        bad = [
            {"type": "karras"},
            {"alpha": 0.6},
            {"type": "beta", "alph": 0.6},
            {"type": "beta", "alpha": -0.1},
            {"type": "beta", "beta": "x"},
            {"type": "beta", "alpha": 0.6, "beta": 0.6, "steps": 20},
        ]
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(graph.ConfigError):
                    graph.resolve(defaults(scheduler=value), shot(), 101)
                with self.assertRaises(graph.ConfigError):
                    build(defaults(scheduler=value))

    def test_scheduler_must_not_be_empty_or_a_number(self):
        for value in ("", 5, None):
            with self.subTest(value=value):
                with self.assertRaises(graph.ConfigError):
                    graph.resolve(defaults(scheduler=value), shot(), 101)

    def test_bad_hires_scheduler_block_is_refused(self):
        with self.assertRaises(graph.ConfigError):
            build(defaults(hires={"scheduler": {"type": "beta"}}))


if __name__ == "__main__":
    unittest.main()
