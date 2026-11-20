"""RP-32 B0 offline tests: sweep_batch.py driver logic and contact_sheet.py.

No server needed: sweep tests inject a FakeClient; the sheet tests use the
stdlib PNG codec on synthetic images. No subprocess calls (CI allowlist:
python3/paths only — these tests only import modules).
"""

import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

GAME = Path(__file__).resolve().parents[2]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    assert spec is not None and spec.loader is not None
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


sweep = module("sweep_batch", "tools/art/comfyui/sweep_batch.py")
sheet = module("contact_sheet", "tools/art/comfyui/contact_sheet.py")

PROMPT = {
    "asset_id": "test.sweep",
    "workflow": "test_wf",
    "seed": 2026110718,
    "width": 832,
    "height": 1344,
    "ship_width": 1248,
    "ship_height": 2016,
    "target": "build/art_samples/mistral/test/x.png",
    "positive": "1girl, solo, test",
    "steps": 32,
    "cfg": 5.0,
    "sampler": "dpmpp_2m",
    "scheduler": "karras",
}

GRID = {"params": {"cfg": [5.0, 7.0], "steps": [32]}}

# Minimal rp-comfy-segments@1 fixture: base -> sample -> decode -> ship, with
# the same pinned model names as the real lock so validation passes. Written
# to a temp dir and monkeypatched over run_batch.WORKFLOWS_DIR because the
# repo's workflows/ is being edited by other agents mid-round.
FIXTURE_WORKFLOW = {
    "format": "rp-comfy-segments@1",
    "pipeline": ["base", "sample", "decode", "ship"],
    "stage_defaults": {},
    "segments": {
        "base": {
            "required": True,
            "inputs": [],
            "outputs": {
                "model": "@ckpt.model",
                "clip": "@ckpt.clip",
                "vae": "@vae.vae",
                "positive": "@pos.conditioning",
                "negative": "@neg.conditioning",
                "empty_latent": "@latent.LATENT",
            },
            "nodes": {
                "ckpt": {
                    "class_type": "CheckpointLoaderSimple",
                    "inputs": {"ckpt_name": "Illustrious-XL-v2.0.safetensors"},
                },
                "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "sdxl_vae.safetensors"}},
                "pos": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": "${positive}", "clip": "@ckpt.clip"},
                },
                "neg": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": "${negative}", "clip": "@ckpt.clip"},
                },
                "latent": {
                    "class_type": "EmptyLatentImage",
                    "inputs": {"width": "${width}", "height": "${height}", "batch_size": 1},
                },
            },
        },
        "sample": {
            "required": True,
            "inputs": ["model", "positive", "negative", "empty_latent"],
            "outputs": {"latent": "@sample.LATENT"},
            "nodes": {
                "sample": {
                    "class_type": "KSampler",
                    "inputs": {
                        "model": "${model}",
                        "positive": "${positive}",
                        "negative": "${negative}",
                        "latent_image": "${empty_latent}",
                        "seed": "${seed}",
                        "steps": "${steps}",
                        "cfg": "${cfg}",
                        "sampler_name": "${sampler}",
                        "scheduler": "${scheduler}",
                        "denoise": 1.0,
                    },
                }
            },
        },
        "decode": {
            "required": True,
            "inputs": ["latent", "vae"],
            "outputs": {"image": "@decode.IMAGE"},
            "nodes": {
                "decode": {
                    "class_type": "VAEDecode",
                    "inputs": {"samples": "${latent}", "vae": "${vae}"},
                }
            },
        },
        "ship": {
            "required": True,
            "inputs": ["image"],
            "outputs": {},
            "nodes": {
                "scale": {
                    "class_type": "ImageScale",
                    "inputs": {
                        "upscale_method": "lanczos",
                        "image": "${image}",
                        "width": "${ship_width}",
                        "height": "${ship_height}",
                        "crop": "disabled",
                    },
                },
                "save": {
                    "class_type": "SaveImage",
                    "inputs": {"images": "@scale.IMAGE", "filename_prefix": "rp/${asset_id}"},
                },
            },
        },
    },
}


class FakeClient:
    def __init__(self, vram_mb=7000):
        self.base_url = "http://fake"
        self.vram_mb = vram_mb
        self.submitted = []
        self._graphs = {}

    def queue(self):
        return {"queue_running": [], "queue_pending": []}

    def system_stats(self):
        total = 24 * 2**20
        return {
            "system": {"comfyui_version": "0.43.2-test"},
            "devices": [
                {"name": "fake:0", "vram_total": total, "vram_free": total - self.vram_mb * 2**20}
            ],
        }

    def submit(self, graph):
        pid = f"pid-{len(self.submitted) + 1}"
        self.submitted.append(graph)
        self._graphs[pid] = graph
        return pid

    def history(self, pid):
        graph = self._graphs[pid]
        save_id = next(n for n, v in graph.items() if v["class_type"] == "SaveImage")
        return {
            pid: {
                "status": {"status_str": "success"},
                "outputs": {
                    save_id: {
                        "images": [{"filename": f"{pid}.png", "subfolder": "", "type": "output"}]
                    }
                },
            }
        }

    def view(self, filename, subfolder="", type_="output"):
        buf = Path(tempfile.gettempdir()) / f"sheet-test-{filename}"
        sheet.encode_png(buf, 8, 8, bytes(range(192)))
        return buf.read_bytes()

    def models(self, folder):
        return {
            "controlnet": ["diffusion_pytorch_model.fp16.safetensors"],
            "vae": ["sdxl_vae.safetensors"],
        }.get(folder, [])

    def object_info(self):
        return {"KSampler": {"input": {"required": {"seed": ["INT"], "steps": ["INT"]}}}}


class GridTests(unittest.TestCase):
    def test_expand_grid_deterministic_order_and_names(self):
        variants = sweep.expand_grid(GRID)
        self.assertEqual(len(variants), 2)
        self.assertEqual(
            [v["name"] for v in variants], ["v000_cfg-5_steps-32", "v001_cfg-7_steps-32"]
        )
        self.assertEqual(variants[0]["params"]["cfg"], 5.0)
        stage_variants = sweep.expand_grid(
            {"params": {"stages": [{"face_detail": False}, {"face_detail": True}]}}
        )
        self.assertEqual(
            [v["name"] for v in stage_variants],
            ["v000_stages-face-detail-false", "v001_stages-face-detail-true"],
        )
        with self.assertRaises(ValueError):
            sweep.expand_grid({"params": {}})

    def test_apply_params_merges_stages_and_rejects_unknown(self):
        base = dict(PROMPT, stages={"refine": True, "lora": False})
        p = sweep.apply_params(base, {"cfg": 7.0, "stages": {"face_detail": True}})
        self.assertEqual(p["cfg"], 7.0)
        self.assertTrue(p["stages"]["face_detail"])
        self.assertTrue(p["stages"]["refine"])  # pre-existing stage kept
        self.assertFalse(p["stages"]["lora"])
        self.assertEqual(p["seed"], PROMPT["seed"])
        with self.assertRaises(ValueError):
            sweep.apply_params(base, {"nope": 1})
        with self.assertRaises(ValueError):
            sweep.apply_params(base, {"stages": "not-a-dict"})

    def test_check_out_dir_guard(self):
        ok = sweep.check_out_dir(GAME / "build/art_samples/mistral/x")
        self.assertTrue(str(ok).endswith("art_samples/mistral/x"))
        for bad in (GAME / "art/concepts/x.png", GAME / "data/cards/x.json", GAME.parent / "etc/x"):
            with self.assertRaises(ValueError):
                sweep.check_out_dir(bad)
        # injectable root keeps the guard testable without touching the repo tree
        with tempfile.TemporaryDirectory() as tmp:
            ok = sweep.check_out_dir(Path(tmp) / "out", samples_root=tmp)
            self.assertEqual(ok, Path(tmp).resolve() / "out")
            with self.assertRaises(ValueError):
                sweep.check_out_dir(Path(tmp) / "../escape", samples_root=tmp)


class ManifestGateTests(unittest.TestCase):
    def _row(self, variant, seed, base="aaaa", out="v.png"):
        return {
            "set_id": "s",
            "variant": variant,
            "seed": seed,
            "base_graph_sha256_16": base,
            "outputs": [out],
        }

    def test_manifest_check_pass_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.png").write_bytes(b"x")
            m = root / "manifest.jsonl"
            m.write_text(
                "\n".join(
                    json.dumps(r)
                    for r in [self._row("v000", 1, out="a.png"), self._row("v001", 1, out="a.png")]
                )
                + "\n"
            )
            summary = sweep.manifest_check(m)
            self.assertEqual(summary["rows"], 2)
            # duplicate (variant, seed)
            m.write_text(
                "\n".join(json.dumps(r) for r in [self._row("v000", 1), self._row("v000", 1)])
                + "\n"
            )
            with self.assertRaisesRegex(ValueError, "duplicate"):
                sweep.manifest_check(m)
            # mixed base graph shas refused unless allowed
            m.write_text(
                "\n".join(
                    json.dumps(r)
                    for r in [
                        self._row("v000", 1, base="aaaa", out="a.png"),
                        self._row("v001", 1, base="bbbb", out="a.png"),
                    ]
                )
                + "\n"
            )
            with self.assertRaisesRegex(ValueError, "mixed base graph"):
                sweep.manifest_check(m)
            sweep.manifest_check(m, allow_mixed=True)
            # missing output flagged
            m.write_text(json.dumps(self._row("v000", 1, out="gone.png")) + "\n")
            with self.assertRaisesRegex(ValueError, "missing output"):
                sweep.manifest_check(m)


class ServerParityTests(unittest.TestCase):
    def test_parity_detects_missing(self):
        client = FakeClient()
        missing, present = sweep.server_model_parity(
            client,
            [
                "controlnet/diffusion_pytorch_model.fp16.safetensors",
                "controlnet/not-there.safetensors",
                "vae/sdxl_vae.safetensors",
            ],
        )
        self.assertEqual(missing, ["controlnet/not-there.safetensors"])
        self.assertEqual(len(present), 2)

    def test_validate_against_server(self):
        client = FakeClient()
        good = {"1": {"class_type": "KSampler", "inputs": {"seed": 1, "steps": 32}}}
        sweep.validate_against_server(client, {"g": good})
        bad = {"1": {"class_type": "KSampler", "inputs": {"seed": 1}}}
        with self.assertRaises(ValueError):
            sweep.validate_against_server(client, {"g": bad})


class RunSweepTests(unittest.TestCase):
    def _args(self, tmp, budget=12288, grid=GRID, seeds="2026110718"):
        out = Path(tmp) / "out"
        grid_path = Path(tmp) / "grid.json"
        grid_path.write_text(json.dumps(grid))
        prompt_path = Path(tmp) / "prompt.json"
        prompt_path.write_text(json.dumps(PROMPT))
        wf_dir = Path(tmp) / "workflows"
        wf_dir.mkdir(exist_ok=True)
        (wf_dir / "test_wf.json").write_text(json.dumps(FIXTURE_WORKFLOW))
        self._old_wf_dir = sweep.rb.WORKFLOWS_DIR
        sweep.rb.WORKFLOWS_DIR = wf_dir
        self.addCleanup(setattr, sweep.rb, "WORKFLOWS_DIR", self._old_wf_dir)

        class Args:
            def __init__(self) -> None:
                self.prompt = ""
                self.workflow = ""
                self.grid = ""
                self.seeds = ""
                self.run_id = ""
                self.out = ""
                self.base_url: list[str] = []
                self.vram_budget_mb = 0
                self.est_seconds = 0
                self.dry_run = False
                self.server = False

        a = Args()
        a.prompt = str(prompt_path)
        a.workflow = "test_wf"
        a.grid = str(grid_path)
        a.seeds = seeds
        a.run_id = "test"
        a.out = str(out)
        a.base_url = ["http://fake"]
        a.vram_budget_mb = budget
        a.est_seconds = 30
        a.dry_run = False
        a.server = False
        return a, out

    def test_dry_run_offline_plans_without_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, out = self._args(tmp)
            args.dry_run = True
            rc = sweep.run_sweep(args, clients=[FakeClient()], samples_root=tmp)
            self.assertEqual(rc, 0)
            self.assertFalse((out / "manifest.jsonl").exists())

    def test_workflow_flag_overrides_prompt_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, out = self._args(tmp)
            stale = dict(PROMPT, workflow="does_not_exist")
            Path(args.prompt).write_text(json.dumps(stale))
            client = FakeClient()
            rc = sweep.run_sweep(args, clients=[client], samples_root=tmp)
            self.assertEqual(rc, 0)
            rows = [json.loads(line) for line in (out / "manifest.jsonl").read_text().splitlines()]
            self.assertTrue(all(r["workflow"] == "test_wf" for r in rows))

    def test_run_writes_manifest_and_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, out = self._args(tmp, seeds="2026110718,2026110719")
            client = FakeClient()
            rc = sweep.run_sweep(args, clients=[client], samples_root=tmp)
            self.assertEqual(rc, 0)
            self.assertEqual(len(client.submitted), 4)  # 2 variants x 2 seeds
            rows = [json.loads(line) for line in (out / "manifest.jsonl").read_text().splitlines()]
            self.assertEqual(len(rows), 4)
            for row in rows:
                self.assertEqual(row["status"], "ok")
                self.assertEqual(row["vram_peak_mb"], 7000)
                self.assertGreater(row["seconds"], 0)
                self.assertTrue(row["base_graph_sha256_16"])
                for o in row["outputs"]:
                    self.assertTrue((out / o).exists())
            summary = sweep.manifest_check(out / "manifest.jsonl")
            self.assertEqual(summary["rows"], 4)

    def test_vram_budget_aborts_remaining_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, out = self._args(tmp, budget=8000, seeds="2026110718,2026110719")
            client = FakeClient(vram_mb=9000)  # above budget
            rc = sweep.run_sweep(args, clients=[client], samples_root=tmp)
            self.assertEqual(rc, 3)
            self.assertEqual(len(client.submitted), 1)  # stopped after the first breach
            row = json.loads((out / "manifest.jsonl").read_text().splitlines()[0])
            self.assertEqual(row["status"], "budget_exceeded")


class SheetTests(unittest.TestCase):
    def _png(self, path, w, h, seed_byte):
        rgb = bytes(
            ((x * 3 + y * 7 + seed_byte) % 256)
            for y in range(h)
            for x in range(w)
            for _ in range(3)
        )
        sheet.encode_png(path, w, h, rgb)
        return rgb

    def test_sheet_layout_mapping_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = []
            for i, (w, h) in enumerate([(64, 64), (32, 48), (100, 100)]):
                p = root / f"img{i}.png"
                self._png(p, w, h, i * 40)
                paths.append(p)
            out = root / "sheet.png"
            mapping = root / "map.csv"
            summary = sheet.build_sheet(paths, out, mapping, 64, 64, 2)
            self.assertEqual(summary["sheet"], [128, 128])
            self.assertEqual(summary["rows"], 2)
            w, h, bpp, px = sheet.decode_png(out)
            self.assertEqual((w, h, bpp), (128, 128, 3))
            # letterbox ground where a smaller image does not fill its cell:
            # img1 (32x48) scales to 43x64 inside cell 1, so x=127 is ground
            self.assertEqual(tuple(px[(0 * 128 + 127) * 3 :][:3]), sheet.BG)
            self.assertEqual(tuple(px[(127 * 128 + 127) * 3 :][:3]), sheet.BG)
            with mapping.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 3)
            ids = [r["id"] for r in rows]
            self.assertEqual(len(set(ids)), 3)
            for rid in ids:
                self.assertRegex(rid, r"^[0-9a-f]{8}$")
            for r, p in zip(rows, sorted(paths, key=lambda x: x.name), strict=True):
                self.assertEqual(r["source"], str(p))
            # sheet carries no text: every non-BG pixel belongs to a scaled image;
            # here just assert the mapping has no label column drawn into cells
            self.assertNotIn("label", rows[0])

    def test_native_crop_inset_is_pixel_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "a.png"
            rgb = self._png(src, 64, 64, 7)
            out = root / "sheet.png"
            mapping = root / "map.csv"
            box = [10, 5, 20, 20]
            orig_choice = sheet.secrets.choice
            sheet.secrets.choice = lambda seq: "right"
            try:
                sheet.build_sheet([src], out, mapping, 64, 64, 1, crops={"a.png": {"face": box}})
            finally:
                sheet.secrets.choice = orig_choice
            _, _, _, px = sheet.decode_png(out)
            # face crop pasted at top-right: cx = 64-20-4 = 40, cy = 4; the 2 px
            # accent border overwrites the crop edge, so compare the interior
            cx, cy, t = 40, 4, 2
            for y in range(t, 20 - t):
                for x in range(t, 20 - t):
                    got = px[((cy + y) * 64 + cx + x) * 3 :][:3]
                    want = rgb[((5 + y) * 64 + 10 + x) * 3 :][:3]
                    self.assertEqual(tuple(got), tuple(want), (x, y))
            # border pixels are the accent colour, not image data
            self.assertEqual(tuple(px[(cy * 64 + cx) * 3 :][:3]), sheet.CROP_BORDER)
            with mapping.open() as fh:
                row = next(iter(csv.DictReader(fh)))
            rendered = json.loads(row["face_crop"])
            self.assertEqual(rendered[0][:4], box)
            self.assertEqual(rendered[0][4], 1)  # native 1:1
            self.assertIn(rendered[0][5], ("left", "right"))  # random side recorded

    def test_png_roundtrip_and_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.png"
            rgb = self._png(p, 10, 6, 3)
            w, h, bpp, px = sheet.decode_png(p)
            self.assertEqual((w, h, bpp), (10, 6, 3))
            self.assertEqual(px, rgb)
            bad = Path(tmp) / "y.png"
            bad.write_bytes(b"not a png")
            with self.assertRaises(ValueError):
                sheet.decode_png(bad)

    def test_random_crop_side(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "a.png"
            self._png(src, 64, 64, 7)
            box = [10, 5, 20, 20]
            orig_choice = sheet.secrets.choice
            try:
                for side, expect_x in (("left", 4), ("right", 64 - 20 - 4)):
                    sheet.secrets.choice = lambda seq, s=side: s
                    out = root / f"sheet-{side}.png"
                    mapping = root / f"map-{side}.csv"
                    sheet.build_sheet(
                        [src], out, mapping, 64, 64, 1, crops={"a.png": {"face": box}}
                    )
                    _, _, _, px = sheet.decode_png(out)
                    # the 2px accent border starts exactly at the inset origin
                    got = tuple(px[(4 * 64 + expect_x) * 3 :][:3])
                    self.assertEqual(got, sheet.CROP_BORDER, side)
                    with mapping.open() as fh:
                        row = next(iter(csv.DictReader(fh)))
                    self.assertEqual(json.loads(row["face_crop"])[0][5], side)
            finally:
                sheet.secrets.choice = orig_choice


class PackTests(unittest.TestCase):
    def _png(self, path, w, h, seed_byte):
        rgb = bytes(
            ((x * 3 + y * 7 + seed_byte) % 256)
            for y in range(h)
            for x in range(w)
            for _ in range(3)
        )
        sheet.encode_png(path, w, h, rgb)
        return rgb

    def test_pack_labels_native_panels_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            imgs = []
            for i, (w, h) in enumerate([(64, 64), (48, 80), (64, 64), (32, 32)]):
                p = root / f"img{i}.png"
                self._png(p, w, h, i * 50)
                imgs.append(p)
            face_box = [8, 4, 24, 24]
            hand_boxes = [[5, 30, 10, 12], [40, 30, 10, 12]]  # both hands
            crops = {"img0.png": {"face": face_box}, "img2.png": {"hand": hand_boxes}}
            out_dir = root / "owner-pack"
            summary = sheet.build_pack(
                [[imgs[0], imgs[1]], [imgs[2], imgs[3]]], out_dir, 64, 64, crops
            )
            # layout
            public_sheet = out_dir / "public" / "sheet.png"
            public_meta = out_dir / "public" / "pack.json"
            mapping = out_dir / "PRIVATE" / "mapping.csv"
            self.assertTrue(public_sheet.exists() and public_meta.exists() and mapping.exists())
            self.assertEqual(oct(mapping.stat().st_mode & 0o777), "0o600")
            # privacy: public meta must not name sources
            meta_text = public_meta.read_text(encoding="utf-8")
            for p in imgs:
                self.assertNotIn(p.name, meta_text)
            # mapping: 4 rows, random ids, pair labels, L/R cells
            with mapping.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 4)
            ids = [r["id"] for r in rows]
            self.assertEqual(len(set(ids)), 4)
            self.assertEqual({r["pair"] for r in rows}, {"Pair 01", "Pair 02"})
            self.assertEqual([r["cell"] for r in rows], ["L", "R", "L", "R"])
            # sheet geometry: 2 cols, 2 pair-rows, second pair has native panels
            w, h, _bpp, px = sheet.decode_png(public_sheet)
            self.assertEqual(w, 128)
            label_h = 7 + 4
            strip = max(24, 12) + label_h + 6
            self.assertEqual(h, 2 * (64 + strip))  # both rows sized with strip budget

            # pair label chips: identical within a pair, different across pairs
            def chip_region(ox, oy):
                cw = sheet.text_width("Pair 01") + 4
                chh = label_h
                return [
                    px[((oy + 4 + y) * w + ox + 4 + x) * 3 :][:3]
                    for y in range(chh)
                    for x in range(cw)
                ]

            pair0_left = chip_region(0, 0)
            pair0_right = chip_region(64, 0)
            pair1_left = chip_region(0, 64 + strip)
            self.assertEqual(pair0_left, pair0_right)
            self.assertNotEqual(pair0_left, pair1_left)
            # native panels are pixel-exact crops at native size (interior,
            # skipping the 2 px accent border drawn at the panel origin)
            self.assertEqual(len(summary["panels"]), 3)  # 1 face + 2 hands
            d0 = sheet.decode_png(imgs[0])
            rgb0 = sheet.to_rgb(d0[0], d0[1], d0[2], d0[3])
            d2 = sheet.decode_png(imgs[2])
            rgb2 = sheet.to_rgb(d2[0], d2[1], d2[2], d2[3])
            hand_iter = iter(hand_boxes)  # hand panels appear in sidecar order
            for panel in summary["panels"]:
                x, y, pw, ph = panel["rect"]
                self.assertEqual((pw, ph), (24, 24) if panel["kind"] == "face" else (10, 12))
                t = 2
                if panel["kind"] == "face":
                    box = face_box
                    src_rgb, src_w = rgb0, 64
                else:
                    box = next(hand_iter)
                    src_rgb, src_w = rgb2, 64
                bx, by, _, _ = box
                for yy in range(t, ph - t):
                    got = px[((y + yy) * w + x + t) * 3 :][: (pw - 2 * t) * 3]
                    want = src_rgb[((by + yy) * src_w + bx + t) * 3 :][: (pw - 2 * t) * 3]
                    self.assertEqual(tuple(got), tuple(want), panel)

    def test_pack_side_placement_is_random_not_argument_order(self):
        # audit P1: the first image of a pair must not always land on the left
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a.png", root / "b.png"
            self._png(a, 16, 16, 0)
            self._png(b, 16, 16, 90)
            first_cells = set()
            for n in range(40):
                out = root / f"o{n}"
                sheet.build_pack([[a, b]], out, 16, 16)
                with (out / "PRIVATE" / "mapping.csv").open() as fh:
                    rows = list(csv.DictReader(fh))
                first_cells.add(next(r["cell"] for r in rows if r["source"].endswith("a.png")))
            self.assertEqual(first_cells, {"L", "R"})

    def test_pack_rejects_bad_pairs(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            sheet.build_pack([["a.png"]], tmp, 64, 64)

    def test_font_and_label(self):
        with tempfile.TemporaryDirectory():
            canvas = bytearray(40 * 12 * 3)
            sheet.draw_text(canvas, 40, 2, 2, "PAIR 01")
            lit = sum(1 for i in range(0, len(canvas), 3) if canvas[i : i + 3] != b"\x00\x00\x00")
            self.assertGreater(lit, 20)
            self.assertEqual(sheet.text_width("PAIR 01"), 6 * 7 - 1)


if __name__ == "__main__":
    unittest.main()
