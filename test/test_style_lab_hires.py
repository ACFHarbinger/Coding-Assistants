"""Lab engine ``hires`` and ``controlnet`` blocks (harness/src/style_lab/graph.py).

No GPU and no ComfyUI: graphs are checked against the golden default graphs and the
trimmed ``/object_info`` fixture, like ``test_style_lab_engine.py``.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.src.style_lab import graph  # noqa: E402
from harness.src.style_lab.exp import apply_edit  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "style_lab"
GOLDEN = json.loads((FIX / "default_graphs.json").read_text())
OBJECT_INFO = json.loads((FIX / "object_info_trimmed.json").read_text())

LINEART = {"model": "lineart_anime.safetensors", "preprocessor": "anime_lineart", "strength": 0.7}
FD = {"type": "face_detailer", "positive": "alarmed face", "denoise": 0.48}
INPAINT_AUTO = {"type": "inpaint", "mask": {"source": "auto_bib"}, "prefill": "median_red",
                "positive": "solid dark red fabric", "denoise": 0.35}
SAMPLER_KEYS = ("seed", "steps", "cfg", "sampler_name", "scheduler")


def config(**defaults) -> dict:
    cfg = copy.deepcopy(GOLDEN["config"])
    cfg["workflow_defaults"].update(defaults)
    return cfg


def build(cfg: dict, shot: str = "shot_a", seed: int = 101, **kw) -> dict:
    return graph.build_graph(cfg["workflow_defaults"], cfg["shots"][shot], seed, f"run_{shot}_s{seed}", **kw)


def classes(wf: dict) -> list[str]:
    return [n["class_type"] for n in wf.values()]


class HiresTestCase(unittest.TestCase):
    def assertValid(self, wf: dict) -> None:
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(graph.check_object_info(wf, OBJECT_INFO), [])
        self.assertIn(graph.FINAL_SAVE, wf)

    def assertFirstPassUntouched(self, wf: dict, key: str = "shot_a_s101") -> None:
        """Every node of the default graph is still there, unchanged, except the final save's input."""
        for nid, node in GOLDEN["graphs"][key].items():
            if nid != graph.FINAL_SAVE:
                self.assertEqual(wf[nid], node, nid)


class NoBlockTests(HiresTestCase):
    def test_without_hires_the_graph_is_byte_identical(self):
        for extra in ({}, {"hires": None}, {"hires": {}}, {"controlnet": None}, {"hires": None, "controlnet": {}}):
            cfg = config(**extra)
            for key, expected in GOLDEN["graphs"].items():
                shot, seed = key.rsplit("_s", 1)
                with self.subTest(extra=extra, key=key):
                    self.assertEqual(graph.dumps(build(cfg, shot, int(seed))), graph.dumps(expected))

    def test_shot_can_switch_a_global_hires_off(self):
        cfg = config(hires={"denoise": 0.3})
        cfg["shots"]["shot_b"]["hires"] = None
        self.assertEqual(graph.dumps(build(cfg, "shot_b")), graph.dumps(GOLDEN["graphs"]["shot_b_s101"]))
        self.assertIn("LatentUpscale", classes(build(cfg)))


class HiresTests(HiresTestCase):
    def test_latent_upscale_reuses_the_first_pass(self):
        wf = build(config(hires={"denoise": 0.3}))
        self.assertValid(wf)
        self.assertFirstPassUntouched(wf)
        up, ks = wf["87"], wf["97"]
        self.assertEqual(up["class_type"], "LatentUpscale")
        self.assertEqual(up["inputs"], {"samples": ["33", 0], "upscale_method": "bislerp", "width": 1824,
                                        "height": 1032, "crop": "disabled"})
        self.assertEqual(ks["class_type"], "KSampler")
        self.assertEqual(ks["inputs"]["latent_image"], ["87", 0])
        self.assertEqual(ks["inputs"]["denoise"], 0.3)
        first = wf["33"]["inputs"]
        self.assertEqual({k: ks["inputs"][k] for k in SAMPLER_KEYS}, {k: first[k] for k in SAMPLER_KEYS})
        for name in ("model", "positive", "negative"):      # same patched model and prompts
            self.assertEqual(ks["inputs"][name], first[name])
        self.assertEqual(wf["98"]["inputs"]["samples"], ["97", 0])
        self.assertEqual(wf[graph.FINAL_SAVE]["inputs"]["images"], ["98", 0])
        self.assertNotIn("VAEEncode", classes(wf))
        self.assertNotIn("ControlNetLoader", classes(wf))

    def test_pixel_and_model_upscale(self):
        wf = build(config(hires={"upscale": "pixel", "scale": 2.0, "method": "bicubic"}))
        self.assertValid(wf)
        self.assertEqual(wf["87"]["inputs"], {"image": ["34", 0], "upscale_method": "bicubic", "width": 2432,
                                              "height": 1376, "crop": "disabled"})
        self.assertEqual(wf["88"]["inputs"]["pixels"], ["87", 0])
        self.assertEqual(wf["97"]["inputs"]["latent_image"], ["88", 0])

        wf = build(config(hires={"upscale": "model", "upscale_model": "4x-UltraSharp.pth"}))
        self.assertValid(wf)
        self.assertEqual(wf["85"]["inputs"], {"model_name": "4x-UltraSharp.pth"})
        self.assertEqual(wf["86"]["inputs"], {"upscale_model": ["85", 0], "image": ["34", 0]})
        self.assertEqual(wf["87"]["inputs"]["image"], ["86", 0])
        self.assertEqual((wf["87"]["inputs"]["width"], wf["87"]["inputs"]["height"]), (1824, 1032))
        self.assertEqual(wf["87"]["inputs"]["upscale_method"], "lanczos")

    def test_same_resolution_refine(self):
        wf = build(config(hires={"upscale": "none", "denoise": 0.25, "controlnet": LINEART}))
        self.assertValid(wf)
        self.assertEqual(wf["97"]["inputs"]["latent_image"], ["33", 0])
        self.assertNotIn("LatentUpscale", classes(wf))
        self.assertNotIn("ImageScale", classes(wf))
        self.assertEqual(wf["94"]["inputs"]["resolution"], 688)

    def test_own_sampler_prompt_and_ipadapter(self):
        wf = build(config(hires={"steps": 12, "cfg": 3.0, "sampler": "euler", "scheduler": "simple", "seed": 7,
                                 "positive": "crisp lineart", "ipadapter_weight": 0.2}))
        self.assertValid(wf)
        ks = wf["97"]["inputs"]
        self.assertEqual({k: ks[k] for k in SAMPLER_KEYS},
                         {"seed": 7, "steps": 12, "cfg": 3.0, "sampler_name": "euler", "scheduler": "simple"})
        self.assertEqual(wf["89"]["class_type"], "IPAdapterAdvanced")
        self.assertEqual(wf["89"]["inputs"]["weight"], 0.2)
        self.assertEqual(wf["89"]["inputs"]["model"], ["3", 0])
        self.assertEqual(ks["model"], ["89", 0])
        self.assertEqual(wf["90"]["inputs"]["text"], "crisp lineart")
        self.assertEqual(ks["positive"], ["90", 0])
        self.assertEqual(ks["negative"], ["31", 0])
        no_ip = build(config(hires={"ipadapter_weight": 0}))
        self.assertEqual(no_ip["97"]["inputs"]["model"], ["3", 0])

    def test_hires_keeps_guidance_patches(self):
        wf = build(config(hires={}, guidance={"type": "pag", "scale": 1.5}))
        self.assertEqual(graph.dumps(wf), graph.dumps(build(config(guidance={"type": "pag", "scale": 1.5}))))
        wf = build(config(hires={"denoise": 0.4}, guidance={"type": "pag", "scale": 1.5},
                          sampler_stage={"type": "detail_daemon"}))
        self.assertValid(wf)
        self.assertEqual(wf["97"]["inputs"]["model"], ["60", 0])
        self.assertEqual(wf["87"]["inputs"]["samples"], ["33", 0])

    def test_hires_lineart_controlnet_traces_the_first_pass(self):
        wf = build(config(hires={"denoise": 0.45, "controlnet": dict(LINEART, end_percent=0.5, save_map=True)}))
        self.assertValid(wf)
        self.assertFirstPassUntouched(wf)
        self.assertEqual(wf["92"]["inputs"], {"control_net_name": "lineart_anime.safetensors"})
        self.assertEqual(wf["94"]["class_type"], "AnimeLineArtPreprocessor")
        self.assertEqual(wf["94"]["inputs"], {"image": ["34", 0], "resolution": 1032})
        self.assertEqual(wf["95"]["inputs"], {
            "positive": ["30", 0], "negative": ["31", 0], "control_net": ["92", 0], "image": ["94", 0],
            "strength": 0.7, "start_percent": 0.0, "end_percent": 0.5, "vae": ["1", 2]})
        self.assertEqual(wf["97"]["inputs"]["positive"], ["95", 0])
        self.assertEqual(wf["97"]["inputs"]["negative"], ["95", 1])
        self.assertEqual(wf["96"]["class_type"], "SaveImage")
        self.assertEqual(wf["96"]["inputs"]["images"], ["94", 0])
        self.assertEqual(wf["33"]["inputs"]["positive"], ["30", 0])     # the first pass is not constrained

    def test_preprocessors(self):
        cases = {"anime_lineart": ("AnimeLineArtPreprocessor", {}),
                 "lineart_realistic": ("LineArtPreprocessor", {"coarse": "disable"}),
                 "lineart_coarse": ("LineArtPreprocessor", {"coarse": "enable"}),
                 "lineart_standard": ("LineartStandardPreprocessor", {"guassian_sigma": 6.0}),
                 "manga2anime": ("Manga2Anime_LineArt_Preprocessor", {})}
        for name, (class_type, extra) in cases.items():
            with self.subTest(preprocessor=name):
                wf = build(config(hires={"upscale": "pixel",
                                         "controlnet": dict(LINEART, preprocessor=name, resolution=768)}))
                self.assertValid(wf)
                node = wf["94"]
                self.assertEqual(node["class_type"], class_type)
                self.assertEqual(node["inputs"]["image"], ["87", 0])   # the upscaled pixels
                self.assertEqual(node["inputs"]["resolution"], 768)
                for key, value in extra.items():
                    self.assertEqual(node["inputs"][key], value)
        wf = build(config(hires={"controlnet": dict(LINEART, preprocessor="none", image="map.png")}))
        self.assertValid(wf)
        self.assertNotIn("94", wf)
        self.assertEqual(wf["93"]["inputs"], {"image": "map.png"})
        self.assertEqual(wf["95"]["inputs"]["image"], ["93", 0])

    def test_order_with_post_passes(self):
        cfg = config(hires={"denoise": 0.3})
        cfg["shots"]["shot_a"]["post"] = [FD]
        before = build(cfg)
        self.assertValid(before)
        self.assertEqual(before["104"]["inputs"]["image"], ["98", 0])
        self.assertEqual(before[graph.FINAL_SAVE]["inputs"]["images"], ["104", 0])
        cfg["workflow_defaults"]["hires"]["when"] = "after_post"
        after = build(cfg)
        self.assertValid(after)
        self.assertEqual(after["104"]["inputs"]["image"], ["34", 0])
        self.assertEqual(after["88"]["inputs"]["pixels"], ["104", 0])   # re-encoded after the face pass
        self.assertEqual(after["87"]["inputs"]["samples"], ["88", 0])
        self.assertEqual(after[graph.FINAL_SAVE]["inputs"]["images"], ["98", 0])

    def test_segments_run_hires_once(self):
        pixel = {"init": "style_lab/init1.png", "mask": "style_lab/mask1.png"}
        for when, in_first in (("before_post", True), ("after_post", False)):
            with self.subTest(when=when):
                cfg = config(hires={"denoise": 0.3, "when": when})
                cfg["shots"]["shot_a"]["post"] = [INPAINT_AUTO]
                first = build(cfg)
                second = build(cfg, segment=1, source_image="style_lab/in1.png", pixel_inputs=pixel)
                self.assertValid(first)
                self.assertValid(second)
                self.assertEqual("97" in first, in_first)
                self.assertEqual("97" in second, not in_first)
                if not in_first:   # no first pass in this prompt: own IPAdapter, prompts and VAEEncode
                    self.assertEqual(second["88"]["inputs"]["pixels"], ["112", 0])
                    self.assertEqual(second["97"]["inputs"]["model"], ["89", 0])
                    self.assertEqual(second["90"]["inputs"]["text"], "p a")
                    self.assertEqual(second["91"]["inputs"]["text"], "n a")

    def test_hires_on_a_base_image(self):
        cfg = config(hires={"denoise": 0.3, "controlnet": LINEART}, post_input="base")
        wf = build(cfg, source_image="style_lab/base.png")
        self.assertValid(wf)
        self.assertNotIn("EmptyLatentImage", classes(wf))
        self.assertEqual(wf["88"]["inputs"]["pixels"], ["40", 0])
        self.assertEqual(wf["94"]["inputs"]["image"], ["40", 0])
        self.assertEqual(wf["89"]["inputs"]["weight"], 0.45)
        self.assertEqual(wf["97"]["inputs"]["model"], ["89", 0])
        self.assertEqual(wf[graph.FINAL_SAVE]["inputs"]["images"], ["98", 0])


class FirstPassControlNetTests(HiresTestCase):
    def test_first_pass_controlnet(self):
        wf = build(config(controlnet=dict(LINEART, image="pose_lines.png", strength=0.4, start_percent=0.1)))
        self.assertValid(wf)
        self.assertEqual(wf["81"]["inputs"], {"image": "pose_lines.png"})
        self.assertEqual(wf["82"]["inputs"], {"image": ["81", 0], "resolution": 688})
        self.assertEqual(wf["83"]["inputs"]["strength"], 0.4)
        self.assertEqual(wf["83"]["inputs"]["start_percent"], 0.1)
        self.assertEqual(wf["33"]["inputs"]["positive"], ["83", 0])
        self.assertEqual(wf["33"]["inputs"]["negative"], ["83", 1])
        expected = copy.deepcopy(GOLDEN["graphs"]["shot_a_s101"])
        for nid, node in expected.items():
            if nid != "33":
                self.assertEqual(wf[nid], node, nid)

    def test_first_pass_controlnet_with_custom_sampler_and_hires(self):
        wf = build(config(controlnet=dict(LINEART, image="pose_lines.png"), hires={"controlnet": LINEART},
                          sampler_stage={"type": "lying_sigma"}))
        self.assertValid(wf)
        self.assertEqual(wf["51"]["inputs"]["positive"], ["83", 0])
        self.assertEqual(wf["95"]["inputs"]["positive"], ["30", 0])   # hires starts from the plain prompts
        self.assertEqual(wf["97"]["inputs"]["positive"], ["95", 0])


class ConfigErrorTests(HiresTestCase):
    def test_config_errors(self):
        bad = [
            ("hires", {"upscale": "esrgan"}),
            ("hires", {"scale": 9}),
            ("hires", {"denoise": 1.5}),
            ("hires", {"denoise": "0.3"}),
            ("hires", {"steps": 0}),
            ("hires", {"method": "lanczos"}),                      # not a latent method
            ("hires", {"upscale": "none", "method": "bicubic"}),
            ("hires", {"upscale": "model", "upscale_model": ""}),
            ("hires", {"when": "first"}),
            ("hires", {"strength": 0.5}),
            ("hires", {"controlnet": {"preprocessor": "anime_lineart"}}),            # no model
            ("hires", {"controlnet": dict(LINEART, preprocessor="canny")}),
            ("hires", {"controlnet": dict(LINEART, start_percent=0.8, end_percent=0.2)}),
            ("hires", {"controlnet": dict(LINEART, strength=-1)}),
            ("hires", {"controlnet": dict(LINEART, resolution=32)}),
            ("hires", {"controlnet": dict(LINEART, weight=1)}),
            ("hires", "latent"),
            ("controlnet", LINEART),                                                 # no image on the first pass
            ("controlnet", dict(LINEART, image="a.png", save_map="yes")),
        ]
        for key, value in bad:
            with self.subTest(key=key, value=value):
                cfg = config(**{key: value})
                with self.assertRaises(graph.ConfigError):
                    build(cfg)

    def test_misspelt_keys_raise(self):
        for where, cfg in (
            ("hires key", config(hires={"denoise_strength": 0.3})),
            ("hires.controlnet key", config(hires={"controlnet": dict(LINEART, strenght=0.4)})),
            ("controlnet key", config(controlnet=dict(LINEART, image="a.png", end_percentage=0.5))),
            ("block name in workflow_defaults", config(hi_res={"denoise": 0.3})),
        ):
            with self.subTest(where=where):
                with self.assertRaises(graph.ConfigError):
                    build(cfg)
        cfg = config()
        cfg["shots"]["shot_a"]["hires_pass"] = {"denoise": 0.3}        # block name in a shot
        with self.assertRaises(graph.ConfigError):
            build(cfg)
        cfg = config()
        cfg["shots"]["shot_a"]["seed_overrides"] = {"202": {"hires": {"upscale_by": 1.5}}}
        with self.assertRaises(graph.ConfigError):
            build(cfg, seed=202)
        # the right spellings are accepted at every level
        cfg = config(hires={"denoise": 0.3, "controlnet": LINEART})
        cfg["shots"]["shot_a"]["controlnet"] = dict(LINEART, image="a.png")
        cfg["shots"]["shot_a"]["seed_overrides"] = {"202": {"hires": {"upscale": "none"}}}
        self.assertValid(build(cfg))
        self.assertValid(build(cfg, seed=202))

    def test_hires_size_rounds_to_eight(self):
        d = {"width": 1216, "height": 688}
        self.assertEqual(graph.hires_size(d, {"scale": 1.5}), (1824, 1032))
        self.assertEqual(graph.hires_size(d, {"scale": 1.3}), (1584, 896))
        self.assertEqual(graph.hires_size(d, {"scale": 1.0}), (1216, 688))


class EditAndRunnerTests(HiresTestCase):
    def test_exp_edit_sets_hires_in_one_line(self):
        cfg = config()
        apply_edit(cfg, "w['hires']={'scale':1.5,'denoise':0.3,'controlnet':{'model':'m.safetensors','strength':0.4}}")
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["95"]["inputs"]["strength"], 0.4)

    def test_runner_queues_hires_on_a_base_image_without_post(self):
        cfg = config(hires={"denoise": 0.3, "controlnet": LINEART}, post_input="base")
        cfg["shots"]["shot_b"]["hires"] = None          # nothing to do for this shot: no graph
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(json.dumps(cfg))
            out = Path(tmp) / "_agent_t_run"
            proc = subprocess.run([sys.executable, str(REPO / "harness" / "src" / "style_lab" / "run_sfw_baseline.py"),
                                   "--config", str(cfg_path), "--out-dir", str(out), "--graphs-only"],
                                  capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            names = sorted(p.name for p in (out / "graphs").iterdir())
            self.assertEqual(names, ["shot_a_s101.json", "shot_a_s202.json"])
            wf = json.loads((out / "graphs" / "shot_a_s101.json").read_text())
            self.assertValid(wf)
            self.assertEqual(wf["40"]["inputs"]["image"], "style_lab/_agent_t_run_shot_a_s101_in0.png")
            self.assertIn("ControlNetApplyAdvanced", classes(wf))


class ScaledMaskTests(unittest.TestCase):
    def setUp(self):
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError:
            self.skipTest("numpy/Pillow not installed")

    def test_auto_mask_on_a_hires_image_scales_with_it(self):
        import numpy as np
        from PIL import Image

        from harness.src.style_lab import masks

        im = np.zeros((688, 1216, 3), dtype=np.uint8)
        im[:, :] = (170, 40, 38)
        im[420:450, 600:640] = (230, 190, 170)
        step = graph.post_list({"post": [INPAINT_AUTO]})[0]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            Image.fromarray(im).save(tmp / "base.png")
            Image.fromarray(im).resize((1824, 1032), Image.NEAREST).save(tmp / "hires.png")
            same = masks.prepare_inpaint(step, tmp / "base.png", tmp / "m0.png", tmp / "i0.png",
                                         base_size=(1216, 688))
            plain = masks.prepare_inpaint(step, tmp / "base.png", tmp / "m1.png", tmp / "i1.png")
            self.assertEqual((tmp / "m0.png").read_bytes(), (tmp / "m1.png").read_bytes())
            self.assertEqual(same, plain)
            big = masks.prepare_inpaint(step, tmp / "hires.png", tmp / "m2.png", tmp / "i2.png",
                                        base_size=(1216, 688))
            mask = np.array(Image.open(tmp / "m2.png").convert("L"))
            init = np.array(Image.open(tmp / "i2.png").convert("RGB"))
        self.assertEqual(mask.shape, (1032, 1824))
        self.assertEqual(mask[652, 930], 255)            # the heart centre, scaled by 1.5
        self.assertEqual(mask[150, 150], 0)
        self.assertEqual(tuple(init[652, 930]), big["fill"])
        self.assertAlmostEqual(big["mask_pct"], plain["mask_pct"], delta=0.05)


if __name__ == "__main__":
    unittest.main()
