"""Lab engine blocks ``regional`` and ``style_aligned`` (harness/src/style_lab/graph_attn.py).

No GPU and no ComfyUI. ``fixtures/style_lab/object_info_attn.json`` is ComfyUI ``/object_info``
trimmed to the nodes these blocks add, in the same shape as ``object_info_trimmed.json``.
One entry is edited by hand: ``AttentionCouplePPM`` grows its ``cond_N`` / ``mask_N`` inputs
in the UI and ``/object_info`` lists only the base ones, so the fixture adds them as optional.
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

from harness.src.style_lab import graph, graph_attn  # noqa: E402
from harness.src.style_lab.exp import apply_edit  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "style_lab"
GOLDEN = json.loads((FIX / "default_graphs.json").read_text())
OBJECT_INFO = {**json.loads((FIX / "object_info_trimmed.json").read_text()),
               **json.loads((FIX / "object_info_attn.json").read_text())}

BOX = {"mask": [0.25, 0.5, 0.5, 0.25], "prompt": "face tags", "strength": 2.0}
FEATHERED = {"mask": {"source": "box", "box": [0.0, 0.0, 1.0, 0.5], "feather": 32, "blur": 8.0}, "prompt": "hair tags"}
DETECTOR = {"mask": {"source": "detector", "dilation": 24, "grow": 8}, "prompt": "eye tags"}
FILE = {"mask": {"source": "file", "file": "my_region.png"}, "prompt": "outfit tags"}
AUTO = {"mask": {"source": "auto_bib"}, "prompt": "stripes"}
AUX = {"first_pass": "style_lab/fp.png", "region_masks": {"1": "style_lab/rmask1.png"}, "style_ref": "style_lab/ref.png"}


def config() -> dict:
    return copy.deepcopy(GOLDEN["config"])


def build(cfg: dict, shot: str = "shot_a", seed: int = 101, **kw) -> dict:
    return graph.build_graph(cfg["workflow_defaults"], cfg["shots"][shot], seed, f"run_{shot}_s{seed}", **kw)


def classes(wf: dict) -> list[str]:
    return [n["class_type"] for n in wf.values()]


class AttnTestCase(unittest.TestCase):
    def assertValid(self, wf: dict) -> None:
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(graph.check_object_info(wf, OBJECT_INFO), [])
        self.assertIn(graph.FINAL_SAVE, wf)


class DefaultPathTests(AttnTestCase):
    def test_without_the_blocks_the_graph_is_byte_identical(self):
        cfg = config()
        for key, expected in GOLDEN["graphs"].items():
            shot, seed = key.rsplit("_s", 1)
            self.assertEqual(graph.dumps(build(cfg, shot, int(seed))), graph.dumps(expected), key)
            # the runner's uploads do not change a graph that has neither block
            self.assertEqual(graph.dumps(build(cfg, shot, int(seed), aux_inputs=AUX)), graph.dumps(expected), key)

    def test_empty_or_null_blocks_are_identical_too(self):
        for value in (None, {}):
            cfg = config()
            cfg["workflow_defaults"].update({"regional": value, "style_aligned": value})
            self.assertEqual(graph.dumps(build(cfg)), graph.dumps(GOLDEN["graphs"]["shot_a_s101"]))

    def test_other_shots_and_seeds_stay_identical(self):
        cfg = config()
        cfg["shots"]["shot_a"]["seed_overrides"] = {"202": {"regional": {"regions": [BOX]},
                                                            "style_aligned": {"mode": "batch"}}}
        self.assertEqual(graph.dumps(build(cfg, "shot_a", 101)), graph.dumps(GOLDEN["graphs"]["shot_a_s101"]))
        self.assertEqual(graph.dumps(build(cfg, "shot_b", 202)), graph.dumps(GOLDEN["graphs"]["shot_b_s202"]))
        self.assertIn("ConditioningSetMask", classes(build(cfg, "shot_a", 202)))

    def test_block_keys_resolve_from_workflow_defaults(self):
        for key in graph_attn.BLOCK_KEYS:
            self.assertIn(key, graph.BLOCK_KEYS)

    def test_ipadapter_none_drops_only_the_ipadapter_nodes(self):
        cfg = config()
        cfg["workflow_defaults"]["ipadapter"] = {"node": "none"}
        wf = build(cfg)
        self.assertValid(wf)
        expected = {k: v for k, v in GOLDEN["graphs"]["shot_a_s101"].items() if k not in ("20", "21", "22", "27")}
        expected = json.loads(json.dumps(expected).replace('["27", 0]', '["3", 0]'))
        self.assertEqual(wf, expected)


class RegionalTests(AttnTestCase):
    def test_cond_mask_box_region_keeps_ipadapter_and_loras(self):
        cfg = config()
        cfg["shots"]["shot_a"]["regional"] = {"regions": [BOX]}
        wf = build(cfg)
        self.assertValid(wf)
        # the model chain is untouched: checkpoint -> LoRAs -> IPAdapter -> KSampler
        self.assertEqual(wf["27"]["inputs"]["model"], ["3", 0])
        self.assertEqual(wf["33"]["inputs"]["model"], ["27", 0])
        self.assertEqual(wf["33"]["inputs"]["negative"], ["31", 0])
        self.assertEqual(wf["310"], {"class_type": "SolidMask", "inputs": {"value": 1.0, "width": 608, "height": 172}})
        self.assertEqual(wf["312"]["inputs"], {"destination": ["300", 0], "source": ["310", 0], "x": 304, "y": 344,
                                               "operation": "add"})
        self.assertEqual(wf["316"]["inputs"], {"text": "face tags", "clip": ["3", 1]})
        self.assertEqual(wf["317"]["inputs"], {"conditioning": ["316", 0], "mask": ["312", 0], "strength": 2.0,
                                               "set_cond_area": "default"})
        # base prompt unmasked (full, strength 1): node 30 goes straight into the combine
        self.assertEqual(wf["318"]["inputs"], {"conditioning_1": ["30", 0], "conditioning_2": ["317", 0]})
        self.assertEqual(wf["33"]["inputs"]["positive"], ["318", 0])
        self.assertEqual(wf["30"]["inputs"]["text"], "p a")
        self.assertNotIn("AttentionCouplePPM", classes(wf))

    def test_cond_mask_composes_with_guidance_and_custom_sampler(self):
        cfg = config()
        cfg["workflow_defaults"].update({"guidance": {"type": "pag", "scale": 1.5},
                                         "sampler_stage": {"type": "detail_daemon"},
                                         "regional": {"regions": [BOX, FEATHERED]}})
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["51"]["inputs"]["model"], ["60", 0])
        self.assertEqual(wf["51"]["inputs"]["positive"], ["328", 0])
        self.assertEqual(wf["328"]["inputs"]["conditioning_1"], ["318", 0])
        self.assertEqual(wf["321"]["class_type"], "FeatherMask")
        self.assertEqual(wf["323"]["class_type"], "GrowMaskWithBlur")
        self.assertEqual(wf["323"]["inputs"]["blur_radius"], 8.0)
        self.assertEqual(wf["327"]["inputs"]["mask"], ["323", 0])

    def test_base_prompt_strength_and_rest_mask(self):
        cfg = config()
        cfg["shots"]["shot_a"]["regional"] = {"base_prompt": "base only", "base_strength": 0.5, "base_mask": "rest",
                                              "regions": [BOX, FILE]}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["30"]["inputs"]["text"], "base only")
        self.assertEqual(wf["319"]["inputs"], {"destination": ["302", 0], "source": ["312", 0], "x": 0, "y": 0,
                                               "operation": "subtract"})
        self.assertEqual(wf["329"]["inputs"]["destination"], ["319", 0])
        self.assertEqual(wf["329"]["inputs"]["source"], ["321", 0])
        self.assertEqual(wf["303"]["inputs"], {"conditioning": ["30", 0], "mask": ["329", 0], "strength": 0.5,
                                               "set_cond_area": "default"})
        self.assertEqual(wf["318"]["inputs"]["conditioning_1"], ["303", 0])
        self.assertEqual(wf["320"]["inputs"]["image"], "my_region.png")
        self.assertEqual(wf["321"]["class_type"], "ImageToMask")

    def test_first_pass_masks_need_the_runner(self):
        cfg = config()
        cfg["shots"]["shot_a"]["regional"] = {"regions": [DETECTOR, AUTO]}
        with self.assertRaises(graph.ConfigError):
            build(cfg)
        with self.assertRaises(graph.ConfigError):
            build(cfg, aux_inputs={"first_pass": "style_lab/fp.png"})   # the auto_bib mask is missing
        wf = build(cfg, aux_inputs=AUX)
        self.assertValid(wf)
        self.assertEqual(wf["301"]["inputs"]["image"], "style_lab/fp.png")
        self.assertEqual(wf["311"]["class_type"], "BboxDetectorCombined_v2")
        self.assertEqual(wf["311"]["inputs"]["image"], ["301", 0])
        self.assertEqual(wf["311"]["inputs"]["dilation"], 24)
        self.assertEqual(wf["313"]["inputs"]["expand"], 8)
        self.assertEqual(wf["320"]["inputs"]["image"], "style_lab/rmask1.png")
        eff = graph.resolve(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101)
        self.assertTrue(graph_attn.needs_first_pass(eff))
        self.assertFalse(graph_attn.needs_free(eff))

    def test_attention_couple_is_the_last_model_patch(self):
        cfg = config()
        cfg["workflow_defaults"].update({"ipadapter": {"node": "none"}, "guidance": {"type": "pag", "scale": 1.5}})
        cfg["shots"]["shot_a"]["regional"] = {"method": "attention_couple", "base_strength": 0.5,
                                              "regions": [BOX, FEATHERED]}
        wf = build(cfg)
        self.assertValid(wf)
        couple = wf["304"]["inputs"]
        self.assertEqual(wf["304"]["class_type"], "AttentionCouplePPM")
        self.assertEqual(wf["60"]["inputs"]["model"], ["3", 0])       # LoRAs -> guidance
        self.assertEqual(couple["model"], ["60", 0])                  # -> couple
        self.assertEqual(wf["33"]["inputs"]["model"], ["304", 0])     # -> sampler
        self.assertEqual(wf["33"]["inputs"]["positive"], ["30", 0])   # one positive; the regions live in the patch
        self.assertEqual(couple["base_cond"], ["30", 0])
        self.assertEqual(sorted(couple), ["base_cond", "base_mask", "cond_1", "cond_2", "mask_1", "mask_2", "model"])
        # mask values carry the weights, divided by the largest one (2.0): base 0.25, box 1.0, feathered 0.5
        self.assertEqual(wf["302"]["inputs"]["value"], 0.25)
        self.assertEqual(couple["base_mask"], ["302", 0])
        self.assertEqual(couple["mask_1"], ["312", 0])
        self.assertEqual(wf["324"]["inputs"]["value"], 0.5)
        self.assertEqual(wf["325"]["inputs"], {"destination": ["323", 0], "source": ["324", 0], "x": 0, "y": 0,
                                               "operation": "multiply"})
        self.assertEqual(couple["mask_2"], ["325", 0])
        self.assertNotIn("ConditioningSetMask", classes(wf))
        self.assertNotIn("IPAdapterAdvanced", classes(wf))

    def test_attention_couple_rest_mask_is_scaled(self):
        cfg = config()
        cfg["workflow_defaults"]["ipadapter"] = {"node": "none"}
        cfg["shots"]["shot_a"]["regional"] = {"method": "attention_couple", "base_mask": "rest", "regions": [BOX]}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["305"]["inputs"]["value"], 0.5)
        self.assertEqual(wf["306"]["inputs"]["destination"], ["319", 0])
        self.assertEqual(wf["304"]["inputs"]["base_mask"], ["306", 0])

    def test_attention_couple_refuses_ipadapter(self):
        cfg = config()
        cfg["shots"]["shot_a"]["regional"] = {"method": "attention_couple", "regions": [BOX]}
        with self.assertRaisesRegex(graph.ConfigError, "IPAdapter"):
            build(cfg)

    def test_post_passes_are_unchanged_by_regional(self):
        cfg = config()
        post = [{"type": "face_detailer", "positive": "alarmed face", "ipadapter_weight": 0.45}]
        cfg["shots"]["shot_a"]["post"] = post
        plain = build(cfg)
        cfg["shots"]["shot_a"]["regional"] = {"base_prompt": "base only", "regions": [BOX]}
        wf = build(cfg)
        self.assertValid(wf)
        for nid in ("100", "101", "102", "103", "104"):
            self.assertEqual(wf[nid], plain[nid])

    def test_regional_and_style_aligned_build_with_a_hires_pass(self):
        hires = {"upscale": "latent", "scale": 1.5, "denoise": 0.3}
        cfg = config()
        cfg["workflow_defaults"].update({"hires": hires, "regional": {"regions": [BOX]}})
        wf = build(cfg)
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(wf["33"]["inputs"]["positive"], ["318", 0])
        second = [n for nid, n in wf.items() if n["class_type"] == "KSampler" and nid != "33"]
        self.assertEqual(len(second), 1)
        self.assertEqual(second[0]["inputs"]["positive"], ["30", 0])   # the hires pass keeps the base prompt
        cfg = config()
        cfg["workflow_defaults"].update({"hires": hires, "style_aligned": {"ref": "my_ref.png"}})
        wf = build(cfg)
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(wf["33"]["class_type"], "StyleAlignedReferenceSampler")

    def test_config_errors(self):
        bad = [
            {"regions": []},
            {"regions": [BOX] * 9},
            {"regions": [{"mask": [0, 0, 1, 1]}]},                                   # no prompt
            {"regions": [dict(BOX, strength=0)]},
            {"regions": [dict(BOX, mask=[0.5, 0.5, 0.6, 0.2])]},                     # leaves the image
            {"regions": [dict(BOX, mask=[0.5, 0.5, 0.0, 0.2])]},
            {"regions": [dict(BOX, mask={"source": "sam"})]},
            {"regions": [dict(BOX, mask={"source": "file"})]},
            {"regions": [dict(BOX, mask={"source": "box", "box": [0, 0, 1, 1], "radius": 3})]},
            {"regions": [dict(BOX, weight=2)]},
            {"regions": [BOX], "method": "latent_couple"},
            {"regions": [BOX], "base_mask": "inverse"},
            {"regions": [BOX], "base_strength": 0},
            {"regions": [BOX], "base_prompt": " "},
            {"region": [BOX]},
        ]
        for value in bad:
            with self.subTest(value=value):
                cfg = config()
                cfg["workflow_defaults"]["regional"] = value
                with self.assertRaises(graph.ConfigError):
                    build(cfg)


class StyleAlignedTests(AttnTestCase):
    def test_reference_mode_replaces_the_sampler_and_keeps_ipadapter(self):
        cfg = config()
        cfg["workflow_defaults"]["style_aligned"] = {"ref": "og", "scale": 0.5}
        with self.assertRaisesRegex(graph.ConfigError, "runner"):
            build(cfg)                                              # "og" is resolved by the runner
        wf = build(cfg, aux_inputs=AUX)
        self.assertValid(wf)
        sampler = wf["33"]
        self.assertEqual(sampler["class_type"], "StyleAlignedReferenceSampler")
        self.assertNotIn("KSampler", classes(wf))
        self.assertEqual(sampler["inputs"]["model"], ["27", 0])     # LoRAs -> IPAdapter -> StyleAligned sampler
        self.assertEqual(wf["27"]["inputs"]["model"], ["3", 0])
        self.assertEqual((sampler["inputs"]["scale"], sampler["inputs"]["batch_size"]), (0.5, 1))
        self.assertEqual((sampler["inputs"]["share_norm"], sampler["inputs"]["share_attn"]), ("both", "q+k"))
        self.assertEqual((sampler["inputs"]["noise_seed"], sampler["inputs"]["cfg"]), (101, 5.0))
        self.assertEqual(sampler["inputs"]["ref_positive"], ["30", 0])   # default: the shot's own positive
        self.assertEqual(wf["400"]["inputs"]["image"], "style_lab/ref.png")
        self.assertEqual(wf["401"]["inputs"], {"image": ["400", 0], "upscale_method": "lanczos", "width": 1216,
                                               "height": 688, "crop": "center"})
        inversion = wf["406"]["inputs"]
        self.assertEqual(inversion["model"], ["3", 0])              # inversion runs on the LoRA model
        self.assertEqual((inversion["cfg"], inversion["latent_image"]), (1.0, ["402", 0]))
        self.assertEqual(wf["405"]["inputs"]["sampler_name"], "euler")
        self.assertEqual(wf["407"]["inputs"]["sampler_name"], "euler_ancestral")
        self.assertEqual(sampler["inputs"]["sigmas"], inversion["sigmas"])
        self.assertEqual(wf["34"]["inputs"]["samples"], ["33", 0])
        self.assertTrue(graph_attn.needs_free(graph.resolve(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101)))

    def test_reference_mode_without_ipadapter_and_with_a_comfy_input_ref(self):
        cfg = config()
        cfg["workflow_defaults"].update({"ipadapter": {"node": "none"},
                                         "style_aligned": {"ref": "my_ref.png", "ref_prompt": "a frame",
                                                           "share_norm": "disabled", "share_attn": "q+k+v"}})
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["400"]["inputs"]["image"], "my_ref.png")
        self.assertEqual(wf["33"]["inputs"]["model"], ["3", 0])
        self.assertEqual(wf["403"]["inputs"]["text"], "a frame")
        self.assertEqual(wf["33"]["inputs"]["ref_positive"], ["403", 0])
        self.assertEqual(wf["406"]["inputs"]["positive"], ["403", 0])
        self.assertNotIn("IPAdapterAdvanced", classes(wf))
        self.assertFalse(graph_attn.needs_free(graph.resolve(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101)))

    def test_reference_mode_wraps_the_sampler_stage_and_follows_guidance(self):
        cfg = config()
        cfg["workflow_defaults"].update({"sampler_stage": {"type": "detail_daemon", "detail_amount": -0.3},
                                         "guidance": {"type": "pag", "scale": 1.5},
                                         "style_aligned": {"ref": "my_ref.png"}})
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["408"]["class_type"], "DetailDaemonSamplerNode")
        self.assertEqual(wf["408"]["inputs"]["detail_amount"], -0.3)
        self.assertEqual(wf["33"]["inputs"]["sampler"], ["408", 0])
        self.assertEqual(wf["33"]["inputs"]["model"], ["60", 0])
        self.assertNotIn("SamplerCustomAdvanced", classes(wf))

    def test_batch_mode_patches_the_model_last_and_picks_one_image(self):
        cfg = config()
        cfg["workflow_defaults"].update({"guidance": {"type": "pag", "scale": 1.5},
                                         "style_aligned": {"mode": "batch", "batch_size": 3, "pick": 2, "scale": 0.8}})
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["400"]["class_type"], "StyleAlignedBatchAlign")
        self.assertEqual(wf["400"]["inputs"]["model"], ["60", 0])
        self.assertEqual(wf["33"]["inputs"]["model"], ["400", 0])
        self.assertEqual(wf["32"]["inputs"]["batch_size"], 3)
        self.assertEqual(wf["401"]["inputs"], {"image": ["34", 0], "batch_index": 2, "length": 1})
        self.assertEqual(wf[graph.FINAL_SAVE]["inputs"]["images"], ["401", 0])

    def test_attention_couple_then_style_aligned_batch(self):
        cfg = config()
        cfg["workflow_defaults"].update({"ipadapter": {"node": "none"},
                                         "regional": {"method": "attention_couple", "regions": [BOX]},
                                         "style_aligned": {"mode": "batch"}})
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["400"]["inputs"]["model"], ["304", 0])   # couple (attn2), then StyleAligned (attn1)
        self.assertEqual(wf["33"]["inputs"]["model"], ["400", 0])

    def test_config_errors(self):
        bad = [
            {"mode": "inversion"},
            {"share_norm": "all"},
            {"share_attn": "k"},
            {"scale": 2.5},
            {"mode": "batch", "scale": 1.5},
            {"mode": "batch", "batch_size": 1},
            {"mode": "batch", "batch_size": 2, "pick": 2},
            {"ref": ""},
            {"ref_prompt": ""},
            {"inversion_cfg": -1},
            {"strength": 1.0},
        ]
        for value in bad:
            with self.subTest(value=value):
                cfg = config()
                cfg["workflow_defaults"]["style_aligned"] = value
                with self.assertRaises(graph.ConfigError):
                    build(cfg, aux_inputs=AUX)

    def test_reference_mode_refuses_cond_mask_regions(self):
        cfg = config()
        cfg["workflow_defaults"].update({"regional": {"regions": [BOX]}, "style_aligned": {"ref": "my_ref.png"}})
        with self.assertRaisesRegex(graph.ConfigError, "cond_mask"):
            build(cfg)


class RunnerSideTests(AttnTestCase):
    def test_exp_edit_sets_blocks_in_one_line(self):
        cfg = config()
        apply_edit(cfg, "w['style_aligned']={'mode':'reference','ref':'my_ref.png','scale':0.5}; "
                        "d['shots']['shot_b']['style_aligned']=None; "
                        "d['shots']['shot_b']['regional']={'regions':[{'mask':[0,0,1,0.5],'prompt':'hair'}]}")
        self.assertEqual(build(cfg)["33"]["inputs"]["scale"], 0.5)
        wf = build(cfg, "shot_b")
        self.assertValid(wf)
        self.assertEqual(wf["33"]["class_type"], "KSampler")
        self.assertEqual(wf["317"]["class_type"], "ConditioningSetMask")

    def test_warmup_graph_is_one_step_on_the_lora_model_with_its_own_texts(self):
        cfg = config()
        wf = graph_attn.warmup_graph(cfg["workflow_defaults"])
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(graph.check_object_info(wf, OBJECT_INFO), [])
        self.assertEqual((wf["33"]["inputs"]["steps"], wf["33"]["inputs"]["model"]), (1, ["3", 0]))
        texts = {wf["30"]["inputs"]["text"], wf["31"]["inputs"]["text"]}
        self.assertFalse(texts & {s[k] for s in cfg["shots"].values() for k in ("positive", "negative")})
        self.assertNotIn("SaveImage", classes(wf))
        self.assertNotIn("IPAdapterAdvanced", classes(wf))

    def test_misspelt_keys_inside_the_blocks_raise(self):
        cases = [("regional", {"regions": [BOX], "base_promt": "x"}),
                 ("regional", {"regions": [dict(BOX, strenght=2.0)]}),
                 ("regional", {"regions": [dict(BOX, mask={"source": "detector", "dilate": 8})]}),
                 ("style_aligned", {"ref": "my_ref.png", "share_norms": "both"}),
                 ("style_aligned", {"mode": "batch", "batchsize": 2})]
        for key, value in cases:
            for where in ("defaults", "shot", "seed"):
                with self.subTest(key=key, value=value, where=where):
                    cfg = config()
                    if where == "defaults":
                        cfg["workflow_defaults"][key] = value
                    elif where == "shot":
                        cfg["shots"]["shot_a"][key] = value
                    else:
                        cfg["shots"]["shot_a"]["seed_overrides"] = {"101": {key: value}}
                    with self.assertRaises(graph.ConfigError):
                        build(cfg)
        cfg = config()
        cfg["workflow_defaults"]["regionals"] = {"regions": [BOX]}     # a misspelt block name
        with self.assertRaises(graph.ConfigError):
            build(cfg)

    def test_resolve_style_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dev" / "sfw").mkdir(parents=True)
            for name in ("b.png", "a.png", "c.png"):
                (root / "dev" / "sfw" / name).write_bytes(b"")
            self.assertEqual(graph_attn.resolve_style_ref("og", "dev2_bucket", root).name, "b.png")
            self.assertEqual(graph_attn.resolve_style_ref("dev/sfw/c.png", "dev2_bucket", root).name, "c.png")
            self.assertIsNone(graph_attn.resolve_style_ref("comfy_input.png", "dev2_bucket", root))
            with self.assertRaisesRegex(graph.ConfigError, "eval"):
                graph_attn.resolve_style_ref("eval/sfw/a.png", "dev2_bucket", root)
            for shot in ("dev4_behind", "shot_a"):
                with self.assertRaises(graph.ConfigError):
                    graph_attn.resolve_style_ref("og", shot, root)

    def test_prepare_aux_uploads_first_pass_masks_and_reference(self):
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            self.skipTest("numpy/Pillow not installed")
        cfg = config()
        cfg["shots"]["shot_a"].update({"regional": {"regions": [DETECTOR, AUTO]}})
        eff = graph.resolve(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101)
        uploads = []

        def upload(path: Path, name: str) -> str:
            uploads.append((path.name, name))
            return f"style_lab/{name}"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base").mkdir()
            im = np.zeros((688, 1216, 3), dtype=np.uint8)
            im[:, :] = (170, 40, 38)
            im[420:450, 600:640] = (230, 190, 170)      # the enclosed skin "heart" masks.py looks for
            Image.fromarray(im).save(root / "base" / "shot_a_s101.png")
            aux = graph_attn.prepare_aux(eff, "shot_a", "shot_a_s101", "run_shot_a_s101", root / "out", root / "base",
                                         root, upload, "style_lab", False)
            mask = np.array(Image.open(root / "out" / "masks" / "shot_a_s101_region1_mask.png").convert("L"))
            self.assertEqual(mask[435, 620], 255)
            self.assertEqual(mask[100, 100], 0)
            with self.assertRaises(SystemExit):         # no base image for the other seed
                graph_attn.prepare_aux(eff, "shot_a", "shot_a_s202", "t", root / "out", root / "base", root, upload,
                                       "style_lab", False)
        self.assertEqual(aux, {"first_pass": "style_lab/run_shot_a_s101_fp.png",
                               "region_masks": {"1": "style_lab/run_shot_a_s101_rmask1.png"}})
        self.assertEqual(uploads, [("shot_a_s101.png", "run_shot_a_s101_fp.png"),
                                   ("shot_a_s101_region1_mask.png", "run_shot_a_s101_rmask1.png")])
        self.assertValid(build(cfg, aux_inputs=aux))

    def test_runner_graphs_only_writes_valid_graphs_for_both_blocks(self):
        cfg = config()
        cfg["shots"]["shot_a"]["regional"] = {"regions": [DETECTOR, AUTO, BOX]}
        cfg["shots"]["shot_b"]["style_aligned"] = {"ref": "og"}
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(json.dumps(cfg))
            out = Path(tmp) / "_agent_t_run"
            proc = subprocess.run([sys.executable, str(REPO / "harness" / "src" / "style_lab" / "run_sfw_baseline.py"),
                                   "--config", str(cfg_path), "--out-dir", str(out), "--graphs-only"],
                                  capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            graphs = {p.name: json.loads(p.read_text()) for p in (out / "graphs").iterdir()}
        self.assertEqual(sorted(graphs), ["shot_a_s101.json", "shot_a_s202.json", "shot_b_s101.json",
                                          "shot_b_s202.json"])
        for wf in graphs.values():
            self.assertValid(wf)
        self.assertEqual(graphs["shot_a_s202.json"]["301"]["inputs"]["image"], "style_lab/_agent_t_run_shot_a_s202_fp.png")
        self.assertEqual(graphs["shot_b_s101.json"]["400"]["inputs"]["image"],
                         "style_lab/_agent_t_run_shot_b_s101_saref.png")


if __name__ == "__main__":
    unittest.main()
