"""Lab engine (harness/src/style_lab/graph.py): config blocks -> ComfyUI API graphs.

No GPU and no ComfyUI. ``fixtures/style_lab/default_graphs.json`` holds graphs written by
the round-11 ``build_workflow`` before the engine existed, so the default path is checked
byte for byte. ``fixtures/style_lab/object_info_trimmed.json`` is ComfyUI ``/object_info``
for just the nodes the engine uses (input names, types and closed enums; model and image
file lists stripped).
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

FD = {"type": "face_detailer", "positive": "alarmed face", "extra_negative": "calm, smile", "denoise": 0.48,
      "ipadapter_weight": 0.45, "save_mask": True}
INPAINT_AUTO = {"type": "inpaint", "mask": {"source": "auto_bib"}, "prefill": "median_red",
                "positive": "solid dark red fabric", "negative": "skin, cutout", "denoise": 0.35}
INPAINT_FILE = {"type": "inpaint", "mask": "my_mask.png", "positive": "red fabric", "denoise": 0.4}
COLOR = {"type": "color_match", "method": "mkl", "strength": 0.5}


def config() -> dict:
    return copy.deepcopy(GOLDEN["config"])


def build(cfg: dict, shot: str = "shot_a", seed: int = 101, **kw) -> dict:
    return graph.build_graph(cfg["workflow_defaults"], cfg["shots"][shot], seed, f"run_{shot}_s{seed}", **kw)


def classes(wf: dict) -> list[str]:
    return [n["class_type"] for n in wf.values()]


class EngineTestCase(unittest.TestCase):
    def assertValid(self, wf: dict) -> None:
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(graph.check_object_info(wf, OBJECT_INFO), [])
        saves = [nid for nid, n in wf.items() if n["class_type"] == "SaveImage"]
        self.assertIn(graph.FINAL_SAVE, saves)


class DefaultGraphTests(EngineTestCase):
    def test_default_config_is_byte_identical_to_round11(self):
        cfg = config()
        for key, expected in GOLDEN["graphs"].items():
            shot, seed = key.rsplit("_s", 1)
            wf = build(cfg, shot, int(seed))
            self.assertEqual(graph.dumps(wf), graph.dumps(expected), key)
            self.assertEqual(graph.build_workflow(cfg["workflow_defaults"], cfg["shots"][shot], int(seed),
                                                  f"run_{shot}_s{seed}"), expected)

    def test_explicit_defaults_are_identical_too(self):
        cfg = config()
        cfg["workflow_defaults"].update({"sampler_stage": {"type": "ksampler"}, "guidance": {"type": "cfg"},
                                         "ipadapter": {"node": "advanced"}, "post": [], "post_input": "render"})
        self.assertEqual(graph.dumps(build(cfg)), graph.dumps(GOLDEN["graphs"]["shot_a_s101"]))

    def test_default_graph_validates_against_object_info(self):
        for wf in GOLDEN["graphs"].values():
            self.assertValid(wf)

    def test_runner_reexports_build_workflow(self):
        from harness.src.style_lab import run_t1_baseline
        self.assertIs(run_t1_baseline.build_workflow, graph.build_workflow)


class BlockTests(EngineTestCase):
    def test_detail_daemon(self):
        cfg = config()
        cfg["workflow_defaults"]["sampler_stage"] = {"type": "detail_daemon", "detail_amount": -0.3}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["33"]["class_type"], "SamplerCustomAdvanced")
        self.assertEqual(wf["53"]["inputs"]["detail_amount"], -0.3)
        self.assertEqual(wf["53"]["inputs"]["start"], 0.2)
        self.assertEqual(wf["50"]["inputs"]["noise_seed"], 101)
        self.assertNotIn("KSampler", classes(wf))

    def test_lying_sigma(self):
        cfg = config()
        cfg["workflow_defaults"]["sampler_stage"] = {"type": "lying_sigma", "dishonesty_factor": 0.03}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["53"]["class_type"], "LyingSigmaSampler")
        self.assertEqual(wf["53"]["inputs"]["start_percent"], 0.1)

    def test_each_guidance_patch_sits_between_ipadapter_and_sampler(self):
        cases = {"apg": ("APG", {"eta": 0.0}), "pag": ("PerturbedAttentionGuidance", {"scale": 1.5}),
                 "seg": ("SmoothedEnergyGuidanceAdvanced", {"blur_sigma": 10.0}),
                 "nag": ("NAGuidance", {"nag_scale": 3.0})}
        for kind, (class_type, params) in cases.items():
            for stage in ("ksampler", "detail_daemon"):
                with self.subTest(kind=kind, stage=stage):
                    cfg = config()
                    cfg["workflow_defaults"]["guidance"] = {"type": kind, **params}
                    cfg["workflow_defaults"]["sampler_stage"] = {"type": stage}
                    wf = build(cfg)
                    self.assertValid(wf)
                    self.assertEqual(wf["60"]["class_type"], class_type)
                    self.assertEqual(wf["60"]["inputs"]["model"], ["27", 0])
                    sampler_model = wf["33"]["inputs"]["model"] if stage == "ksampler" else wf["51"]["inputs"]["model"]
                    self.assertEqual(sampler_model, ["60", 0])

    def test_guidance_list_chains(self):
        cfg = config()
        cfg["workflow_defaults"]["guidance"] = [{"type": "pag", "scale": 1.5}, {"type": "apg", "eta": 0.0}]
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["61"]["inputs"]["model"], ["60", 0])
        self.assertEqual(wf["33"]["inputs"]["model"], ["61", 0])

    def test_ipadapter_ms(self):
        cfg = config()
        cfg["workflow_defaults"]["ipadapter"] = {"node": "ms", "layer_weights": "6:1.0,3:0.0"}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["27"]["class_type"], "IPAdapterMS")
        self.assertEqual(wf["27"]["inputs"]["layer_weights"], "6:1.0,3:0.0")
        self.assertEqual(wf["27"]["inputs"]["weight"], 0.45)

    def test_lora_block_weights(self):
        cfg = config()
        vector = "1,1,1,1,1,1,0.3,0.3,0.3,1,1,1"
        cfg["workflow_defaults"]["lora_block_weights"] = {"0": vector}
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["2"]["class_type"], "LoraLoaderBlockWeight //Inspire")
        self.assertEqual(wf["2"]["inputs"]["block_vector"], vector)
        self.assertEqual(wf["3"]["class_type"], "LoraLoader")
        self.assertEqual(wf["3"]["inputs"]["model"], ["2", 0])

    def test_post_passes_in_one_graph(self):
        cfg = config()
        cfg["shots"]["shot_a"]["post"] = [FD, COLOR, INPAINT_FILE]
        wf = build(cfg)
        self.assertValid(wf)
        fd = wf["104"]["inputs"]
        self.assertEqual(wf["104"]["class_type"], "FaceDetailer")
        self.assertEqual(fd["image"], ["34", 0])
        self.assertEqual(fd["model"], ["100", 0])  # its own IPAdapter on the LoRA model
        self.assertEqual(wf["100"]["inputs"]["model"], ["3", 0])
        self.assertEqual(wf["102"]["inputs"]["text"], "n a, calm, smile")
        self.assertEqual(wf["121"]["inputs"]["image_target"], ["104", 0])
        self.assertEqual(wf["152"]["class_type"], "ImageCompositeMasked")
        self.assertEqual(wf["152"]["inputs"]["destination"], ["121", 0])
        self.assertEqual(wf[graph.FINAL_SAVE]["inputs"]["images"], ["152", 0])
        self.assertEqual(wf["147"]["class_type"], "DifferentialDiffusion")
        self.assertEqual(len(graph.segments(graph.resolve(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101))), 1)
        # the other shot has no post passes
        self.assertEqual(graph.dumps(build(cfg, "shot_b")), graph.dumps(GOLDEN["graphs"]["shot_b_s101"]))

    def test_face_detailer_negative_drops_close_up(self):
        cfg = config()
        cfg["shots"]["shot_a"]["negative"] = "lowres, cropped, close-up, 3d"
        cfg["shots"]["shot_a"]["post"] = [dict(FD, ipadapter_weight=0)]
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["102"]["inputs"]["text"], "lowres, 3d, calm, smile")
        self.assertEqual(wf["104"]["inputs"]["model"], ["3", 0])

    def test_pixel_prestep_splits_into_segments(self):
        cfg = config()
        cfg["shots"]["shot_a"]["post"] = [COLOR, INPAINT_AUTO, FD]
        eff = graph.resolve(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101)
        self.assertEqual(graph.segments(eff), [(0, 1), (1, 3)])
        first = build(cfg)
        self.assertValid(first)
        self.assertIn("KSampler", classes(first))
        self.assertEqual(first[graph.FINAL_SAVE]["inputs"]["images"], ["101", 0])
        second = build(cfg, segment=1, source_image="style_lab/in1.png",
                       pixel_inputs={"init": "style_lab/init1.png", "mask": "style_lab/mask1.png"})
        self.assertValid(second)
        self.assertEqual(second["40"]["inputs"]["image"], "style_lab/in1.png")
        self.assertEqual(second["121"]["inputs"]["image"], "style_lab/init1.png")
        self.assertEqual(second["132"]["inputs"]["destination"], ["40", 0])
        self.assertEqual(second["144"]["inputs"]["image"], ["132", 0])
        self.assertNotIn("EmptyLatentImage", classes(second))
        with self.assertRaises(graph.ConfigError):
            graph.build_workflow(cfg["workflow_defaults"], cfg["shots"]["shot_a"], 101, "x")

    def test_post_input_base_skips_render(self):
        cfg = config()
        cfg["shots"]["shot_a"].update({"post": [FD], "post_input": "base"})
        wf = build(cfg, source_image="style_lab/base.png")
        self.assertValid(wf)
        self.assertEqual(wf["40"]["inputs"]["image"], "style_lab/base.png")
        self.assertNotIn("KSampler", classes(wf))
        self.assertNotIn("EmptyLatentImage", classes(wf))

    def test_seed_overrides(self):
        cfg = config()
        cfg["shots"]["shot_a"]["seed_overrides"] = {"202": {"positive": "p a framed",
                                                            "sampler_stage": {"type": "lying_sigma"}}}
        s101, s202 = build(cfg, seed=101), build(cfg, seed=202)
        self.assertEqual(graph.dumps(s101), graph.dumps(GOLDEN["graphs"]["shot_a_s101"]))
        self.assertValid(s202)
        self.assertEqual(s202["30"]["inputs"]["text"], "p a framed")
        self.assertEqual(s202["53"]["class_type"], "LyingSigmaSampler")

    def test_shot_block_replaces_global(self):
        cfg = config()
        cfg["workflow_defaults"]["guidance"] = {"type": "pag", "scale": 1.5}
        cfg["shots"]["shot_b"]["guidance"] = {"type": "cfg"}
        self.assertEqual(build(cfg)["60"]["class_type"], "PerturbedAttentionGuidance")
        self.assertEqual(graph.dumps(build(cfg, "shot_b")), graph.dumps(GOLDEN["graphs"]["shot_b_s101"]))

    def test_config_errors(self):
        bad = [
            ("sampler_stage", {"type": "detail_demon"}),
            ("sampler_stage", {"type": "detail_daemon", "detail": 0.1}),
            ("guidance", {"type": "cfgpp"}),
            ("guidance", {"type": "apg", "scale": 1}),
            ("ipadapter", {"node": "faceid"}),
            ("post", [{"type": "upscale"}]),
            ("post", [{"type": "face_detailer"}]),
            ("post", [{"type": "inpaint", "mask": {"source": "file"}}]),
            ("post", [dict(INPAINT_FILE, prefill="median_red")]),
            ("post_input", "previous"),
            ("lora_block_weights", {"5": "1,1"}),
        ]
        for key, value in bad:
            with self.subTest(key=key, value=value):
                cfg = config()
                cfg["workflow_defaults"][key] = value
                with self.assertRaises(graph.ConfigError):
                    build(cfg)

    def test_object_info_check_catches_mistakes(self):
        wf = copy.deepcopy(GOLDEN["graphs"]["shot_a_s101"])
        wf["33"]["inputs"]["scheduler"] = "nope"
        wf["33"]["inputs"]["latent_image"] = ["34", 0]
        wf["27"]["inputs"]["bogus"] = 1
        del wf["32"]["inputs"]["width"]
        problems = " | ".join(graph.check_object_info(wf, OBJECT_INFO))
        for needle in ("scheduler='nope'", "expects LATENT, gets IMAGE", "unknown input bogus",
                       "missing required input width"):
            self.assertIn(needle, problems)
        wf["35"]["inputs"]["images"] = ["99", 0]
        self.assertTrue(graph.check_links(wf))


class EditAndRunnerTests(EngineTestCase):
    def test_exp_edit_sets_blocks_in_one_line(self):
        cfg = config()
        apply_edit(cfg, "w['sampler_stage']={'type':'detail_daemon','detail_amount':-0.3}; "
                        "d['shots']['shot_a']['post']=[{'type':'color_match'}]")
        wf = build(cfg)
        self.assertValid(wf)
        self.assertEqual(wf["53"]["inputs"]["detail_amount"], -0.3)
        self.assertEqual(wf["101"]["class_type"], "ColorMatch")

    def test_runner_graphs_only_writes_every_segment(self):
        cfg = config()
        cfg["shots"]["shot_a"]["post"] = [INPAINT_AUTO]
        cfg["shots"]["shot_b"].update({"post": [FD], "post_input": "base"})
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(json.dumps(cfg))
            out = Path(tmp) / "_agent_t_run"
            proc = subprocess.run([sys.executable, str(REPO / "harness" / "src" / "style_lab" / "run_t1_baseline.py"),
                                   "--config", str(cfg_path), "--out-dir", str(out), "--graphs-only"],
                                  capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            names = sorted(p.name for p in (out / "graphs").iterdir())
            self.assertEqual(names, ["shot_a_s101.json", "shot_a_s101.p1.json", "shot_a_s202.json",
                                     "shot_a_s202.p1.json", "shot_b_s101.json", "shot_b_s202.json"])
            for name in names:
                wf = json.loads((out / "graphs" / name).read_text())
                self.assertValid(wf)
            self.assertFalse((out / "images").exists())


class SlotTests(unittest.TestCase):
    def setUp(self):
        import os
        from unittest.mock import patch

        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.runs = Path(self._tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.runs),
                                      "ROGUE_PLAY_HOT": str(self.runs / "hot")})
        env.start()
        self.addCleanup(env.stop)

    def test_locks_follow_the_cuda_device(self):
        import os
        from unittest.mock import patch

        from common import gpu_lock
        from harness.src.style_lab import lab_paths

        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:8188=0,http://127.0.0.1:8189=1"}):
            self.assertEqual([s["lock"] for s in lab_paths.gpu_slots()],
                             [gpu_lock.lock_path(0), gpu_lock.lock_path(1)])
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:8189=1"}):
            (slot,) = lab_paths.gpu_slots()
            self.assertEqual((slot["index"], slot["device"]), (0, "1"))
            self.assertEqual(lab_paths.slot_tag(slot), "slot1")
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://a:1,http://b:2"}):
            self.assertEqual([s["device"] for s in lab_paths.gpu_slots()], ["0", "1"])
            self.assertEqual(lab_paths.slot_tag(lab_paths.gpu_slots()[1]), "slot1")

    def test_read_and_compare_slot_records(self):
        from harness.src.style_lab import exp, lab_paths

        run = self.runs / "r"
        run.mkdir()
        self.assertIsNone(lab_paths.read_slot(run))
        (run / "gpu_slot.txt").write_text("1 http://127.0.0.1:8189\n")
        old = lab_paths.read_slot(run)
        self.assertEqual(old, {"index": 1, "url": "http://127.0.0.1:8189", "cuda": None})
        (run / "summary.json").write_text(json.dumps({"slot": {"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0"}}))
        new = lab_paths.read_slot(run)
        self.assertEqual(new["url"], "http://127.0.0.1:8188")
        self.assertFalse(lab_paths.same_slot(old, new))
        self.assertTrue(lab_paths.same_slot(new, {"url": "http://127.0.0.1:8188/"}))
        self.assertFalse(lab_paths.same_slot(None, new))
        slot0 = {"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0"}
        self.assertFalse(exp.slot_mismatch(new, slot0))
        self.assertTrue(exp.slot_mismatch(old, slot0))
        self.assertTrue(exp.slot_mismatch(None, slot0))
        self.assertFalse(lab_paths.same_slot(dict(slot0, render_mode="static"), dict(slot0, render_mode="dynamic")))

    def test_a_thread_keeps_its_slot_and_a_cancelled_wait_gives_up(self):
        import os
        import threading
        from unittest.mock import patch

        from harness.src.style_lab import lab_paths

        pool = {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:8188=0,http://127.0.0.1:8189=1"}
        with patch.dict(os.environ, pool):
            os.environ.pop("ROGUE_PLAY_GPU_LOCK_HELD", None)
            got: list = []

            def take():
                got.append(lab_paths.acquire_slot(announce=lambda m: None))

            first, s0 = lab_paths.acquire_slot(announce=lambda m: None)
            again, same = lab_paths.acquire_slot(announce=lambda m: None)  # not a second card
            self.assertEqual((s0["index"], same["index"]), (0, 0))
            other = threading.Thread(target=take)
            other.start()
            other.join(5)
            second, s1 = got[0]
            self.assertEqual(s1["index"], 1)  # one job per slot
            polls, none = [], []
            waiter = threading.Thread(target=lambda: none.append(lab_paths.acquire_slot(
                poll=0.01, announce=lambda m: None, cancelled=lambda: polls.append(1) or len(polls) > 2)))
            waiter.start()
            waiter.join(5)
            self.assertEqual(none, [(None, None)])  # pool full: a cancelled wait gives up
            for hold in (again, first, second):
                hold.release()

    def test_rebase_plan(self):
        from harness.src.style_lab import exp

        base = self.runs / "b"
        (base / "full16").mkdir(parents=True)
        for f in ("x_s101.png", "x_s202.png"):
            (base / "full16" / f).write_bytes(b"p")
        slot = {"index": 1, "url": "http://127.0.0.1:8189", "cuda": "1"}
        cache = base / "_slot1_full16"
        self.assertEqual(exp.rebase_plan(base, cache, "sha", slot), ["x_s101.png", "x_s202.png"])
        (cache / "images").mkdir(parents=True)
        (cache / "images" / "x_s101.png").write_bytes(b"q")
        (cache / "images" / "x_s202.png").write_bytes(b"q")
        for sp in ("dev", "eval"):
            (cache / f"score_{sp}_t1.json").write_text("{}")
        (cache / "slot.json").write_text(json.dumps({"url": slot["url"], "config_sha": "sha"}))
        self.assertEqual(exp.rebase_plan(base, cache, "sha", slot), [])
        self.assertEqual(len(exp.rebase_plan(base, cache, "other", slot)), 2)  # base config changed
        self.assertEqual(len(exp.rebase_plan(base, cache, "sha", dict(slot, url="http://x"))), 2)

    def test_warmup_graph_is_a_one_step_copy_with_other_prompt_texts(self):
        from harness.src.style_lab import run_t1_baseline as runner

        real = build(config(), "shot_b")
        wf = runner.warmup_graph(real, "w")
        ks = [nid for nid, n in real.items() if n["class_type"] == "KSampler"]
        self.assertTrue(ks)
        for nid in ks:
            self.assertEqual(wf[nid]["inputs"]["steps"], 1)
            self.assertNotEqual(real[nid]["inputs"]["steps"], 1)  # the real graph is untouched
        loaders = [nid for nid, n in real.items() if n["class_type"] in ("CheckpointLoaderSimple", "LoraLoader")]
        self.assertTrue(loaders)
        for nid in loaders:
            self.assertEqual(wf[nid], real[nid])  # the same model chain, so ComfyUI loads the same patch set
        texts = [nid for nid, n in real.items() if n["class_type"] == "CLIPTextEncode"]
        self.assertTrue(texts)
        for nid in texts:  # same texts would keep the first-load conditioning cached
            self.assertEqual(wf[nid]["inputs"]["text"], runner.WARMUP_TEXT + real[nid]["inputs"]["text"])
        self.assertEqual(wf[graph.FINAL_SAVE]["inputs"]["filename_prefix"], "w")
        self.assertIsNone(runner.warmup_graph({"1": {"class_type": "LoadImage", "inputs": {"image": "x"}}}, "w"))

    def test_warmer_runs_once_per_model_chain(self):
        from harness.src.style_lab import run_t1_baseline as runner

        queued = []
        warmer = runner.Warmer(self.runs / "run", queue=lambda wf, out: queued.append(wf))
        a = build(config(), "shot_a")
        b = build(config(), "shot_b")
        self.assertEqual(runner.model_chain(a), runner.model_chain(b))
        warmer.before(a)
        warmer.before(b)
        self.assertEqual(len(queued), 1)
        other = copy.deepcopy(b)
        lora = next(n for n in other.values() if n["class_type"] == "LoraLoader")
        lora["inputs"]["strength_model"] = 0.123
        warmer.before(other)  # another LoRA mix: warm up again
        warmer.before(a)      # and again when the chain goes back
        self.assertEqual((len(queued), warmer.count), (3, 3))

        def boom(wf, out):
            raise SystemExit("ComfyUI rejected the prompt")

        failing = runner.Warmer(self.runs / "run2", queue=boom)
        failing.before(a)  # best effort: a failed warm-up never stops the run
        self.assertEqual(failing.count, 0)


class MaskTests(unittest.TestCase):
    def setUp(self):
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError:
            self.skipTest("numpy/Pillow not installed")

    def test_auto_bib_mask_and_prefill(self):
        import numpy as np
        from PIL import Image

        from harness.src.style_lab import masks

        im = np.zeros((688, 1216, 3), dtype=np.uint8)
        im[:, :] = (170, 40, 38)                      # opaque dark-red top
        im[420:450, 600:640] = (230, 190, 170)        # enclosed skin "heart"
        im[400:420, 560:680] = (120, 60, 55)          # sheer mesh above it
        step = graph.post_list({"post": [INPAINT_AUTO]})[0]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.png"
            Image.fromarray(im).save(src)
            report = masks.prepare_inpaint(step, src, Path(tmp) / "m.png", Path(tmp) / "i.png")
            mask = np.array(Image.open(Path(tmp) / "m.png").convert("L"))
            init = np.array(Image.open(Path(tmp) / "i.png").convert("RGB"))
        self.assertEqual(report["bbox"], (600, 420, 639, 449))
        self.assertEqual(report["fill"], (170, 40, 38))
        self.assertEqual(mask[435, 620], 255)
        self.assertGreater(mask[410, 600], 0)           # the mesh joined the bib mask
        self.assertEqual(mask[100, 100], 0)
        self.assertEqual(tuple(init[435, 620]), (170, 40, 38))


if __name__ == "__main__":
    unittest.main()
