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


class ReviewTests(unittest.TestCase):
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
            for node in graph.values():
                for value in node["inputs"].values():
                    if isinstance(value, list):
                        self.assertIn(value[0], graph)
                        self.assertIs(type(value[1]), int)
            self.assertEqual(graph["base.pos"]["inputs"]["clip"], ["base.ckpt", 1])
            self.assertNotIn("lora.lora", graph)
            self.assertEqual(graph["sample.sample"]["inputs"]["positive"], ["base.pos", 0])
            self.assertEqual(graph["sample.sample"]["inputs"]["latent_image"], ["base.latent", 0])
            if "refine.resample" in graph:
                self.assertEqual(graph["refine.resample"]["inputs"]["positive"], ["base.pos", 0])
                self.assertEqual(graph["refine.resample"]["inputs"]["latent_image"][0], "refine.up")
            self.assertIn("upscale_method", graph["ship.scale"]["inputs"])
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


if __name__ == "__main__":
    unittest.main()
