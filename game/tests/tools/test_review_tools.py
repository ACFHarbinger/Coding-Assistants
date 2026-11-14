"""Regression coverage for offline art assembly, EXP analysis and CI failure reporting."""
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


art = module("art", "tools/art/comfyui/run_batch.py")
exp = module("exp", "tools/experiments/analyze_exp001.py")
bench = module("bench", "tools/bench/run_p_b_bench.py")


class ReviewTests(unittest.TestCase):
    def test_stance_requires_core_observations(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "decisions.jsonl"
            row = {"game": 0, "fight_index": 0, "turn": 0,
                   "action_kind": "play_card", "card_id": "weave_strike"}
            path.write_text(json.dumps(row) + "\n")
            with self.assertRaisesRegex(ValueError, "authoritative stance_after"):
                bench.parse_decisions_stance_share(path)
            # Observed stance wins over what a card-name map would infer;
            # multiple actions count once, and a terminal turn is retained.
            rows = [dict(row, stance_after="abandon"),
                    dict(row, stance_after="composure"),
                    dict(row, turn=1, stance_after="abandon")]
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            self.assertEqual(bench.parse_decisions_stance_share(path), (1, 1, 50.0, 50.0))

    def test_benchmark_summary_uses_measured_results(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "report.md"
            row = dict(name="Example", prototype="P-B", policy="greedy", is_run=True,
                       games_per_min=20, win_rate=12.3, mean_turns=4.56, mean_hp=7.89,
                       timeouts=2, comp_pct=25, aband_pct=75, md5="abc",
                       flips_n=3, flips_per_fight=0.42)
            pa = dict(row, name="Example P-A", prototype="P-A", win_rate=45.6, mean_hp=1.23)
            bench.generate_markdown_report([row, pa], path)
            report = path.read_text()
            self.assertIn("P-B greedy: 12.3% wins, 7.89 mean final HP, 4.56 mean turns", report)
            self.assertIn("2 configurations", report)
            # The reading is generated from the rows, not from an earlier run.
            reading = report.split("## Reading", 1)[1]
            self.assertIn("P-B wins 12.3% (7.89 mean final HP) against 45.6% (1.23) on P-A", reading)
            self.assertIn("is not easier", reading)
            self.assertIn("75.0% to 75.0% of its P-B turns end in Abandon", reading)
            self.assertIn("Example 0.42", reading)
            for stale in ("38.9%", "29.15", "87.9%", "1.15", "capitalize", "weave_strike"):
                self.assertNotIn(stale, reading)

    def test_paired_losses_and_matching_seeds(self):
        blind = [{"seed": 1, "outcome": "loss"}, {"seed": 2, "outcome": "win"}]
        aware = [{"seed": 1, "outcome": "loss"}, {"seed": 2, "outcome": "loss"}]
        result = exp.paired_stats(blind, aware, exp.fight_won)
        self.assertEqual(result["p_blind"], 0.5)
        self.assertEqual(result["p_meter"], 0)
        for bad in [[], aware[:1], [aware[0], aware[0]]]:
            with self.assertRaises(ValueError):
                exp.paired_stats(blind, bad, exp.fight_won)

    def test_graph_links_and_conditioning(self):
        ctx = art.Context()
        for path in art.prompt_files():
            prompt = json.loads(path.read_text())
            art.validate_prompt(ctx, prompt)
            graph = art.build_graph(ctx, prompt)
            workflow = ctx.workflow(prompt["workflow"])
            stages = {**workflow.get("stage_defaults", {}), **prompt.get("stages", {})}
            for node in graph.values():
                for value in node["inputs"].values():
                    if isinstance(value, list):
                        self.assertIn(value[0], graph)
                        self.assertIs(type(value[1]), int)
            self.assertEqual(graph["base.pos"]["inputs"]["clip"], ["base.ckpt", 1])
            self.assertNotIn("lora.lora", graph)
            # ControlNet (when on) owns sample/refine conditioning; otherwise base.pos.
            expected_pos = (
                ["controlnet.pos_apply", 0] if stages.get("controlnet") else ["base.pos", 0]
            )
            self.assertEqual(graph["sample.sample"]["inputs"]["positive"], expected_pos)
            self.assertEqual(graph["sample.sample"]["inputs"]["latent_image"], ["base.latent", 0])
            if stages.get("ipadapter"):
                self.assertEqual(graph["sample.sample"]["inputs"]["model"], ["ipadapter.apply", 0])
            if "refine.resample" in graph:
                self.assertEqual(graph["refine.resample"]["inputs"]["positive"], expected_pos)
                self.assertEqual(graph["refine.resample"]["inputs"]["latent_image"][0], "refine.encode")
            self.assertIn("upscale_method", graph["ship.scale"]["inputs"])
            self.assertEqual(graph["ship.save"]["inputs"]["filename_prefix"],
                             f"rp/{prompt['asset_id']}")
        self.assertEqual(ctx.errors, [])

    def test_no_latent_upscale_in_any_workflow(self):
        # cel_shade.v1 and the example-reproduction graphs sample at denoise 1.0
        # and ship with ImageScale. They have no hires refine pass. Every other
        # graph keeps that pass, in pixel space (no LatentUpscaleBy).
        def no_hires(name):
            return name == "cel_shade.v1.json" or name.startswith("cel_repro_")

        for path in sorted(art.WORKFLOWS_DIR.glob("*.json")):
            workflow = json.loads(path.read_text())
            blob = json.dumps(workflow)
            self.assertNotIn("LatentUpscaleBy", blob, path.name)
            if no_hires(path.name):
                self.assertNotIn("refine", workflow["segments"], path.name)
                self.assertNotIn("refine", workflow.get("pipeline", []), path.name)
                self.assertNotIn("ImageUpscaleWithModel", blob, path.name)
                self.assertNotIn("ImageScaleBy", blob, path.name)
                scale = workflow["segments"]["ship"]["nodes"]["scale"]
                self.assertEqual(scale["class_type"], "ImageScale", path.name)
                self.assertEqual(scale["inputs"]["upscale_method"], "lanczos", path.name)
                self.assertEqual(scale["inputs"]["width"], "${ship_width}", path.name)
                self.assertEqual(scale["inputs"]["height"], "${ship_height}", path.name)
                continue
            self.assertIn("refine", workflow["segments"], path.name)
            refine = workflow["segments"]["refine"]
            self.assertEqual(refine["nodes"]["decode"]["class_type"], "VAEDecode")
            if path.name.startswith("character_clean."):
                # RP-36 clean workflow: anime ESRGAN 4x, then lanczos down to 1.5x, then resample at 0.4.
                self.assertEqual(refine["nodes"]["up4"]["class_type"], "ImageUpscaleWithModel")
                self.assertEqual(refine["nodes"]["down"]["inputs"]["scale_by"], 0.375)
                self.assertEqual(refine["nodes"]["resample"]["inputs"]["denoise"], 0.4)
                self.assertEqual(refine["nodes"]["resample"]["inputs"]["latent_image"], "@encode.LATENT")
                continue
            self.assertEqual(refine["nodes"]["up"]["class_type"], "ImageScaleBy")
            self.assertEqual(refine["nodes"]["up"]["inputs"]["upscale_method"], "lanczos")
            self.assertEqual(refine["nodes"]["up"]["inputs"]["scale_by"], 1.5)
            self.assertEqual(refine["nodes"]["encode"]["class_type"], "VAEEncode")
            self.assertEqual(refine["nodes"]["resample"]["inputs"]["latent_image"], "@encode.LATENT")
            # character_cel v2 keeps the v11 hires denoise. Other workflows stay at 0.4.
            expected_denoise = 0.35 if path.name.startswith(("character_cel.v2", "character_cel.v3", "character_cel.v4", "character_cel.v5")) else 0.4
            self.assertEqual(refine["nodes"]["resample"]["inputs"]["denoise"], expected_denoise,
                             path.name)
            self.assertIn("vae", refine["inputs"])

    def test_filename_prefix_substitutes_asset_id(self):
        ctx = art.Context()
        prompt = json.loads((art.PROMPTS_DIR / "enemy.e1_sparring_partner.sprite.json").read_text())
        art.validate_prompt(ctx, prompt)
        graph = art.build_graph(ctx, prompt)
        self.assertEqual(ctx.errors, [])
        self.assertEqual(graph["ship.save"]["inputs"]["filename_prefix"],
                         "rp/enemy.e1_sparring_partner.sprite")

    def test_graph_refuses_unresolved_tokens(self):
        ctx = art.Context()
        prompt = json.loads((art.PROMPTS_DIR / "card.strike.art.json").read_text())
        art.validate_prompt(ctx, prompt)
        workflow = ctx.workflow(prompt["workflow"])
        workflow["segments"]["ship"]["nodes"]["save"]["inputs"]["filename_prefix"] = "rp/${bogus}"
        art.build_graph(ctx, prompt)
        self.assertTrue(any("unresolved token" in x for x in ctx.errors))

    def test_sprite_workflow_pins_a_single_figure(self):
        workflow = json.loads((art.WORKFLOWS_DIR / "enemy_sprite.json").read_text())
        self.assertEqual(workflow["positive_block"], "solo, single character, one figure")
        self.assertIn("multiple views, sprite sheet", workflow["negative_block"])
        ctx = art.Context()
        for asset_id in ["enemy.e1_sparring_partner.sprite", "enemy.e2_street_duelist.sprite"]:
            prompt = json.loads((art.PROMPTS_DIR / f"{asset_id}.json").read_text())
            graph = art.build_graph(ctx, prompt)
            self.assertIn("solo, single character, one figure", graph["base.pos"]["inputs"]["text"])
            self.assertIn("sprite sheet", graph["base.neg"]["inputs"]["text"])
        card = json.loads((art.PROMPTS_DIR / "card.strike.art.json").read_text())
        graph = art.build_graph(ctx, card)
        self.assertNotIn("one figure", graph["base.pos"]["inputs"]["text"])
        self.assertEqual(ctx.errors, [])

    def test_lora_stage_needs_a_pinned_lora(self):
        prompt = json.loads(art.prompt_files()[0].read_text())
        prompt["stages"] = {"lora": True}
        ctx = art.Context()
        art.validate_prompt(ctx, prompt)
        self.assertTrue(any("unpinned" in x for x in ctx.errors))
        prompt["lora"] = {"name": "not_in_lock.safetensors"}
        ctx = art.Context()
        art.validate_prompt(ctx, prompt)
        self.assertTrue(any("missing from models.lock.json" in x for x in ctx.errors))
        ctx = art.Context()
        ctx.models_lock["models"]["loras/ok.safetensors"] = {"sha256": "0"}
        prompt["lora"] = {"name": "ok.safetensors", "trigger": "trig", "strength_model": 0.6}
        art.validate_prompt(ctx, prompt)
        graph = art.build_graph(ctx, prompt)
        self.assertEqual(ctx.errors, [])
        self.assertEqual(graph["lora.lora"]["inputs"]["model"], ["base.ckpt", 0])
        self.assertEqual(graph["lora.lora"]["inputs"]["strength_model"], 0.6)
        self.assertEqual(graph["lora.pos"]["inputs"]["clip"], ["lora.lora", 1])
        self.assertTrue(graph["lora.pos"]["inputs"]["text"].startswith("trig, "))
        self.assertEqual(graph["sample.sample"]["inputs"]["model"], ["lora.lora", 0])
        self.assertEqual(graph["sample.sample"]["inputs"]["positive"], ["lora.pos", 0])
        self.assertIn("loras/ok.safetensors", art.used_model_keys(graph))

    def write_lora(self, root, tags):
        metadata = {} if tags is None else {"ss_tag_frequency": json.dumps({"set": tags})}
        header = json.dumps({"__metadata__": metadata}).encode()
        path = Path(root) / "loras" / "x.safetensors"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(struct.pack("<Q", len(header)) + header)
        return path

    def test_lora_training_screen(self):
        with tempfile.TemporaryDirectory() as root:
            for tags, refused in [({"1girl": 9, "nude": 4}, False), ({"1girl": 9, "Shota": 1}, True),
                                  ({"oppai_loli": 1}, True), (None, True)]:
                ctx = art.Context(root)
                ctx.models_lock["models"]["loras/x.safetensors"] = {"sha256": "0"}
                art.screen_lora(ctx, "loras/x.safetensors", self.write_lora(root, tags))
                self.assertEqual(bool(ctx.errors), refused, tags)
            ctx = art.Context(root)
            ctx.models_lock["models"]["loras/x.safetensors"] = {"sha256": "0", "training_screen_waiver": "owner"}
            art.screen_lora(ctx, "loras/x.safetensors", self.write_lora(root, None))
            self.assertEqual(ctx.errors, [])

    def test_sprite_alpha_chain(self):
        ctx = art.Context()
        prompt = json.loads((art.PROMPTS_DIR / "enemy.e1_sparring_partner.sprite.json").read_text())
        art.validate_prompt(ctx, prompt)
        graph = art.build_graph(ctx, prompt)
        self.assertEqual(ctx.errors, [])
        self.assertEqual(graph["remove_background.mask"]["inputs"]["bg_removal_model"],
                         ["remove_background.bg_model", 0])
        self.assertEqual(graph["remove_background.join"]["inputs"]["alpha"], ["remove_background.invert", 0])
        self.assertEqual(graph["ship.scale"]["inputs"]["image"], ["remove_background.join", 0])
        self.assertIn("background_removal/birefnet.safetensors", art.used_model_keys(graph))

    def test_missing_models_and_sibling_escape_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            ctx = art.Context(root)
            art.verify_local_models(ctx, {"checkpoints/Illustrious-XL-v2.0.safetensors"})
            self.assertTrue(ctx.errors)
        ctx = art.Context()
        prompt = json.loads(art.prompt_files()[0].read_text())
        prompt["target"] = "../game-outside/image.png"
        art.validate_prompt(ctx, prompt)
        self.assertTrue(any("escapes" in x for x in ctx.errors))

    def test_server_missing_node_rejected(self):
        with self.assertRaises(ValueError):
            art.validate_server_graph({"x": {"class_type": "Missing", "inputs": {}}}, {})

    def test_ci_does_not_mask_early_failures(self):
        script = (GAME / "tools/ci/local_run.sh").read_text()
        for name, stubs in [
            ("lint_gd", "gdlint() { return 7; }; gdformat() { return 0; }"),
            ("syntax_gd", 'GODOT=stub; stub() { [[ "$*" != *first.gd* ]]; }'),
        ]:
            start = script.index(name + "() {")
            end = script.index("\n}", start) + 2
            body = script[start:end]
            command = 'find() { printf "game/first.gd\\ngame/last.gd\\n"; };\n' + stubs
            result = subprocess.run(["bash", "-c", command + "\n" + body + "\n" + name], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_t2_prompt_may_target_base_assets(self):
        prompt = json.loads((art.PROMPTS_DIR / "character1" / "character1.portrait.t2.json").read_text())
        self.assertEqual(prompt["tier"], "T2")
        prompt["target"] = "assets/characters/charlotte.png"
        ctx = art.Context()
        art.validate_prompt(ctx, prompt)
        self.assertEqual(ctx.errors, [])
        prompt["target"] = "../outside.png"
        ctx = art.Context()
        art.validate_prompt(ctx, prompt)
        self.assertTrue(any("escapes the game directory" in x for x in ctx.errors))


if __name__ == "__main__":
    unittest.main()
