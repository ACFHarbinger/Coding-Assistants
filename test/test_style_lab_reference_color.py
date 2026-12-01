"""Lab engine: IPAdapter reference options (tiled, crop, pad, averaged refs) and the
``color_transfer`` post pass (harness/src/style_lab/graph.py, color.py).

No GPU and no ComfyUI; same fixtures as ``test_style_lab_engine.py``.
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
CT = {"type": "color_transfer", "channels": "ab", "strength": 0.5}
FD = {"type": "face_detailer", "positive": "alarmed face", "denoise": 0.48, "ipadapter_weight": 0.45}


def config() -> dict:
    return copy.deepcopy(GOLDEN["config"])


def build(cfg: dict, shot: str = "shot_a", seed: int = 101, **kw) -> dict:
    return graph.build_graph(cfg["workflow_defaults"], cfg["shots"][shot], seed, f"run_{shot}_s{seed}", **kw)


class ReferenceCase(unittest.TestCase):
    def assertValid(self, wf: dict) -> None:
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(graph.check_object_info(wf, OBJECT_INFO), [])


class ReferenceOptionTests(ReferenceCase):
    def test_unset_options_keep_the_graph_byte_identical(self):
        for block in ({}, {"node": "advanced"}, {"node": "advanced", "ref_crop": None, "ref_prep": None, "refs": None}):
            cfg = config()
            cfg["workflow_defaults"]["ipadapter"] = block
            for key, expected in GOLDEN["graphs"].items():
                shot, seed = key.rsplit("_s", 1)
                self.assertEqual(graph.dumps(build(cfg, shot, int(seed))), graph.dumps(expected), (block, key))

    def test_tiled(self):
        cfg = config()
        cfg["workflow_defaults"]["ipadapter"] = {"node": "tiled"}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["27"]["class_type"], "IPAdapterTiled")
        self.assertEqual(wf["27"]["inputs"]["sharpening"], 0.0)
        self.assertEqual(wf["27"]["inputs"]["image"], ["22", 0])
        self.assertEqual(wf["27"]["inputs"]["weight_type"], "style transfer precise")
        self.assertEqual(wf["33"]["inputs"]["model"], ["27", 0])

    def test_crop_and_pad_sit_between_the_reference_and_the_adapter(self):
        cfg = config()
        cfg["shots"]["shot_a"]["ipadapter"] = {"ref_crop": [840, 0, 1080, 1080]}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["300"], {"class_type": "ImageCrop", "inputs": {
            "image": ["22", 0], "width": 1080, "height": 1080, "x": 840, "y": 0}})
        self.assertEqual(wf["27"]["inputs"]["image"], ["300", 0])
        self.assertEqual(wf["27"]["class_type"], "IPAdapterAdvanced")
        # the other shot is untouched
        self.assertEqual(graph.dumps(build(cfg, "shot_b")), graph.dumps(GOLDEN["graphs"]["shot_b_s101"]))

        cfg = config()
        cfg["workflow_defaults"]["ipadapter"] = {"ref_prep": "pad"}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["301"]["class_type"], "PrepImageForClipVision")
        self.assertEqual(wf["301"]["inputs"]["crop_position"], "pad")
        self.assertEqual(wf["301"]["inputs"]["image"], ["22", 0])
        self.assertEqual(wf["27"]["inputs"]["image"], ["301", 0])

        cfg["workflow_defaults"]["ipadapter"] = {"node": "ms", "layer_weights": "6:1.0", "ref_crop": [0, 0, 8, 8],
                                                 "ref_prep": "top"}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["301"]["inputs"]["image"], ["300", 0])
        self.assertEqual(wf["27"]["inputs"]["image"], ["301", 0])

    def test_averaged_refs(self):
        cfg = config()
        refs = ["a.png", {"image": "style_lab/b.png", "crop": [10, 20, 300, 300]}, {"image": "c.png", "prep": "pad"}]
        cfg["workflow_defaults"]["ipadapter"] = {"refs": refs, "start_at": 0.1}
        wf = build(cfg)
        self.assertValid(wf)
        encoders = [nid for nid, n in wf.items() if n["class_type"] == "IPAdapterEncoder"]
        self.assertEqual(encoders, ["313", "317", "321"])
        for nid in encoders:
            self.assertAlmostEqual(wf[nid]["inputs"]["weight"], 1 / 3)
        self.assertEqual(wf["310"]["inputs"]["image"], "a.png")
        self.assertEqual(wf["313"]["inputs"]["image"], ["310", 0])
        self.assertEqual(wf["315"]["class_type"], "ImageCrop")
        self.assertEqual(wf["317"]["inputs"]["image"], ["315", 0])
        self.assertEqual(wf["320"]["class_type"], "PrepImageForClipVision")
        self.assertEqual(wf["380"]["inputs"], {"embed1": ["313", 0], "method": "add",
                                               "embed2": ["317", 0], "embed3": ["321", 0]})
        ipa = wf["27"]
        self.assertEqual(ipa["class_type"], "IPAdapterEmbeds")
        self.assertEqual(ipa["inputs"]["pos_embed"], ["380", 0])
        self.assertEqual(ipa["inputs"]["weight"], 0.45)
        self.assertEqual(ipa["inputs"]["start_at"], 0.1)
        self.assertEqual(ipa["inputs"]["weight_type"], "style transfer precise")
        self.assertNotIn("image", ipa["inputs"])

    def test_one_ref_needs_no_combine_and_many_refs_chain(self):
        cfg = config()
        cfg["workflow_defaults"]["ipadapter"] = {"refs": ["a.png"]}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["313"]["inputs"]["weight"], 1.0)
        self.assertEqual(wf["27"]["inputs"]["pos_embed"], ["313", 0])
        self.assertNotIn("IPAdapterCombineEmbeds", [n["class_type"] for n in wf.values()])

        cfg["workflow_defaults"]["ipadapter"] = {"refs": [f"r{i}.png" for i in range(7)]}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(sorted(wf["380"]["inputs"]), ["embed1", "embed2", "embed3", "embed4", "embed5", "method"])
        self.assertEqual(wf["381"]["inputs"], {"embed1": ["380", 0], "method": "add",
                                               "embed2": ["333", 0], "embed3": ["337", 0]})
        self.assertEqual(wf["27"]["inputs"]["pos_embed"], ["381", 0])
        self.assertAlmostEqual(wf["337"]["inputs"]["weight"], 1 / 7)

    def test_post_pass_adapters_keep_the_plain_reference(self):
        cfg = config()
        cfg["workflow_defaults"]["ipadapter"] = {"node": "tiled", "ref_crop": [0, 0, 64, 64]}
        cfg["shots"]["shot_a"]["post"] = [FD]
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["100"]["class_type"], "IPAdapterAdvanced")
        self.assertEqual(wf["100"]["inputs"]["image"], ["22", 0])
        self.assertEqual(wf["27"]["inputs"]["image"], ["300", 0])

    def test_reference_config_errors(self):
        bad = [
            {"ref_crop": [0, 0, 100]},
            {"ref_crop": [0, 0, 0, 100]},
            {"ref_crop": [0.5, 0, 10, 10]},
            {"ref_prep": "letterbox"},
            {"refs": []},
            {"refs": "a.png"},
            {"refs": [{"file": "a.png"}]},
            {"refs": [{"image": "a.png", "prep": "squash"}]},
            {"refs": ["a.png"], "ref_crop": [0, 0, 10, 10]},
            {"refs": ["a.png"], "node": "tiled"},
            {"refs": [f"r{i}.png" for i in range(17)]},
            {"node": "advanced", "sharpening": 0.2},
            {"ref_crops": [0, 0, 10, 10]},      # misspelt keys are refused, not ignored
            {"refz": ["a.png"]},
            {"node": "tiled", "sharpen": 0.1},
        ]
        for block in bad:
            with self.subTest(block=block):
                cfg = config()
                cfg["workflow_defaults"]["ipadapter"] = block
                with self.assertRaises(graph.ConfigError):
                    build(cfg)

    def test_exp_edit_sets_reference_options(self):
        cfg = config()
        apply_edit(cfg, "for s,c in d['shots'].items(): c['ipadapter']={'ref_crop':[0,0,32,32]}")
        self.assertEqual(build(cfg, "shot_b")["300"]["class_type"], "ImageCrop")


class ColorTransferGraphTests(ReferenceCase):
    def test_color_transfer_opens_its_own_segment_and_adds_no_node(self):
        cfg = config()
        cfg["shots"]["shot_a"]["post"] = [FD, CT]
        eff = graph.resolve(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101)
        self.assertTrue(graph.needs_pixels(graph.post_list(eff)[1]))
        self.assertEqual(graph.segments(eff), [(0, 1), (1, 2)])
        self.assertEqual(graph.color_transfer_refs(graph.post_list(eff)[1], eff), [eff["ipadapter_ref"]])
        second = build(cfg, segment=1, source_image="style_lab/in1.png")
        self.assertValid(second)
        self.assertEqual(second["40"]["inputs"]["image"], "style_lab/in1.png")
        self.assertEqual(second[graph.FINAL_SAVE]["inputs"]["images"], ["40", 0])
        self.assertEqual({n["class_type"] for n in second.values()} & {"KSampler", "ColorMatch"}, set())
        with self.assertRaises(graph.ConfigError):
            graph.build_workflow(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101, "x")

    def test_refs_and_errors(self):
        step = graph.post_list({"post": [dict(CT, ref=["a.png", "b.png"])]})[0]
        self.assertEqual(graph.color_transfer_refs(step, {"ipadapter_ref": "z.png"}), ["a.png", "b.png"])
        self.assertEqual(graph.post_list({"post": [{"type": "color_transfer"}]})[0],
                         {"type": "color_transfer", "channels": "lab", "strength": 1.0, "ref": None})
        for bad in ({"channels": "l"}, {"strength": "0.5"}, {"ref": []}, {"ref": [1]}, {"method": "mkl"},
                    {"channel": "ab"}, {"strenght": 0.5}):
            with self.subTest(bad=bad), self.assertRaises(graph.ConfigError):
                graph.post_list({"post": [{"type": "color_transfer", **bad}]})

    def test_runner_graphs_only_with_color_transfer_on_a_base_image(self):
        cfg = config()
        cfg["shots"]["shot_a"].update({"post": [CT], "post_input": "base"})
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(json.dumps(cfg))
            out = Path(tmp) / "_agent_t_run"
            proc = subprocess.run([sys.executable, str(REPO / "harness" / "src" / "style_lab" / "run_sfw_baseline.py"),
                                   "--config", str(cfg_path), "--out-dir", str(out), "--graphs-only"],
                                  capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            names = sorted(p.name for p in (out / "graphs").iterdir())
            self.assertEqual(names, ["shot_a_s101.p1.json", "shot_a_s202.p1.json",
                                     "shot_b_s101.json", "shot_b_s202.json"])
            self.assertValid(json.loads((out / "graphs" / "shot_a_s101.p1.json").read_text()))


class RunConfigTests(ReferenceCase):
    """The shapes the x3 runs used load on the engine with the unknown-key check on."""

    def test_run_shaped_configs_resolve_and_a_typo_in_them_raises(self):
        cfg = config()
        cfg["shots"]["shot_a"]["ipadapter"] = {"refs": [{"image": "style_lab/a.png", "crop": [290, 0, 900, 900]},
                                                        {"image": "style_lab/b.png", "crop": [300, 130, 950, 950]}]}
        cfg["shots"]["shot_b"].update({"post": [{"type": "color_transfer", "channels": "ab", "strength": 0.5,
                                                 "ref": "style_lab/b.png"}], "post_input": "base"})
        for shot in cfg["shots"]:
            graph.resolve(cfg["workflow_defaults"], cfg["shots"][shot], 101)
        self.assertValid(build(cfg))
        typo = copy.deepcopy(cfg)
        typo["shots"]["shot_a"]["ipadapter"]["reffs"] = typo["shots"]["shot_a"]["ipadapter"].pop("refs")
        with self.assertRaises(graph.ConfigError):
            graph.resolve(typo["workflow_defaults"], typo["shots"]["shot_a"], 101)
        typo = copy.deepcopy(cfg)
        typo["shots"]["shot_b"]["post"][0]["chanels"] = "ab"
        with self.assertRaises(graph.ConfigError):
            graph.resolve(typo["workflow_defaults"], typo["shots"]["shot_b"], 101)
        typo = copy.deepcopy(cfg)
        typo["shots"]["shot_a"]["ipadapter"]["refs"][0]["crp"] = [0, 0, 1, 1]
        with self.assertRaises(graph.ConfigError):
            graph.resolve(typo["workflow_defaults"], typo["shots"]["shot_a"], 101)


class ColorMathTests(unittest.TestCase):
    def setUp(self):
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError:
            self.skipTest("numpy/Pillow not installed")

    @staticmethod
    def _images():
        import numpy as np

        rng = np.random.default_rng(7)
        src = np.clip(rng.normal((150, 120, 110), (14, 11, 9), (48, 64, 3)), 0, 255).astype(np.uint8)
        ref = np.clip(rng.normal((85, 102, 130), (9, 11, 12), (40, 40, 3)), 0, 255).astype(np.uint8)
        return src, ref

    def test_lab_round_trip_and_known_values(self):
        import numpy as np

        from harness.src.style_lab import color

        rng = np.random.default_rng(0)
        im = rng.integers(0, 256, (32, 32, 3), dtype=np.uint8)
        self.assertTrue(np.array_equal(color.lab_to_rgb(color.rgb_to_lab(im)), im))
        lab = color.rgb_to_lab(np.array([[255, 255, 255], [0, 0, 0], [255, 0, 0]], dtype=np.uint8))
        np.testing.assert_allclose(lab, [[100, 0, 0], [0, 0, 0], [53.24, 80.09, 67.20]], atol=0.02)

    def test_full_transfer_matches_reference_statistics(self):
        import numpy as np

        from harness.src.style_lab import color

        src, ref = self._images()
        ref_mean, ref_std = color.lab_stats([ref])
        out = color.reinhard(src, ref_mean, ref_std, "lab", 1.0)
        mean, std = color.lab_stats([out])
        np.testing.assert_allclose(mean, ref_mean, atol=1.0)
        np.testing.assert_allclose(std, ref_std, rtol=0.1)
        self.assertTrue(np.array_equal(color.reinhard(src, ref_mean, ref_std, "lab", 0.0), src))

    def test_chroma_only_leaves_lightness_alone(self):
        import numpy as np

        from harness.src.style_lab import color

        src, ref = self._images()
        ref_mean, ref_std = color.lab_stats([ref])
        out = color.reinhard(src, ref_mean, ref_std, "ab", 1.0)
        lab_in, lab_out = color.rgb_to_lab(src), color.rgb_to_lab(out)
        self.assertLess(float(np.abs(lab_out[..., 0] - lab_in[..., 0]).mean()), 0.5)   # 8-bit rounding only
        mean, _ = color.lab_stats([out])
        np.testing.assert_allclose(mean[1:], ref_mean[1:], atol=1.0)
        self.assertGreater(abs(float(ref_mean[0] - color.lab_stats([src])[0][0])), 5.0)  # L really differed
        half = color.lab_stats([color.reinhard(src, ref_mean, ref_std, "ab", 0.5)])[0]
        src_mean = color.lab_stats([src])[0]
        np.testing.assert_allclose(half[1:], (src_mean[1:] + ref_mean[1:]) / 2, atol=1.0)
        with self.assertRaises(ValueError):
            color.reinhard(src, ref_mean, ref_std, "rgb")

    def test_pooled_statistics_and_the_file_step(self):
        import numpy as np
        from PIL import Image

        from harness.src.style_lab import color

        src, ref = self._images()
        other = np.full((10, 10, 3), 200, dtype=np.uint8)
        pooled_mean, _ = color.lab_stats([ref, other])
        both = np.concatenate([color.rgb_to_lab(ref).reshape(-1, 3), color.rgb_to_lab(other).reshape(-1, 3)])
        np.testing.assert_allclose(pooled_mean, both.mean(axis=0))
        step = graph.post_list({"post": [{"type": "color_transfer", "channels": "lab"}]})[0]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            Image.fromarray(src).save(tmp / "in.png")
            Image.fromarray(ref).save(tmp / "ref.png")
            report = color.apply_color_transfer(step, tmp / "in.png", [tmp / "ref.png"], tmp / "stages" / "out.png")
            out = np.asarray(Image.open(tmp / "stages" / "out.png").convert("RGB"))
        self.assertEqual(out.shape, src.shape)
        self.assertEqual(report["refs"], 1)
        np.testing.assert_allclose(color.lab_stats([out])[0], report["ref_mean"], atol=1.0)


if __name__ == "__main__":
    unittest.main()
