"""Offline checks for the HITL art helpers under tools/art/hitl."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HITL = REPO / "tools" / "art" / "hitl"


def load(name):
    spec = importlib.util.spec_from_file_location(name, HITL / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pngutil = load("pngutil")
frame_norm = load("frame_norm")
prompt_guard = load("prompt_guard")
provenance = load("provenance")
ground_check = load("ground_check")
contact_sheet = load("contact_sheet")
round_log = load("round_log")
comfy_api_example = load("comfy_api_example")
diffusers_img2img = load("diffusers_img2img")

PROMPT = "original character, clearly adult woman in her late twenties, flat anime cel shading"


class FrameNormTests(unittest.TestCase):
    def test_pad_is_exact_five_by_eight_on_near_black(self):
        src = bytearray(pngutil.solid(10, 10, (200, 20, 20)))
        width, height, rgb = frame_norm.normalise(10, 10, bytes(src), "5:8", "pad")
        self.assertEqual(width * 8, height * 5)
        self.assertGreaterEqual(width, 10)
        self.assertGreaterEqual(height, 10)
        self.assertEqual(rgb[0:3], bytes(pngutil.GROUND))
        # The centre of the canvas still holds the source red.
        cx, cy = width // 2, height // 2
        mid = (cy * width + cx) * 3
        self.assertEqual(rgb[mid:mid + 3], b"\xc8\x14\x14")

    def test_crop_is_exact_three_by_four(self):
        src = pngutil.solid(30, 40, (1, 2, 3))
        width, height, rgb = frame_norm.normalise(30, 40, src, "3:4", "crop")
        self.assertEqual((width, height), (30, 40))
        self.assertEqual(width * 4, height * 3)
        self.assertEqual(rgb[0:3], bytes((1, 2, 3)))

    def test_long_edge_resizes_and_keeps_aspect(self):
        src = pngutil.solid(20, 20, (9, 9, 9))
        width, height, _rgb = frame_norm.normalise(20, 20, src, "3:4", "pad", long_edge=40)
        self.assertEqual((width, height), (30, 40))


class GuardAndLogTests(unittest.TestCase):
    def test_prompt_guard_accepts_the_project_phrase(self):
        self.assertEqual(prompt_guard.check_positive_prompt(PROMPT), [])

    def test_prompt_guard_rejects_minor_coded_words_and_keys(self):
        self.assertTrue(prompt_guard.check_positive_prompt("a chibi girl"))
        self.assertTrue(prompt_guard.check_positive_prompt(PROMPT + " sk-" + "a" * 20))

    def test_round_log_requires_ten_and_exact_counts(self):
        with tempfile.TemporaryDirectory() as root:
            log = Path(root) / "rounds.jsonl"
            with self.assertRaises(ValueError):
                round_log.build_record("r1", "one change", 3, 3, 0, 0, [PROMPT], [])
            with self.assertRaises(ValueError):
                round_log.build_record("r1", "one change", 10, 9, 0, 0, [PROMPT], [])
            record = round_log.build_record(
                "r1", "open the coat one step", 10, 8, 2, 0, [PROMPT], ["unknown"]
            )
            round_log.append_record(log, record)
            loaded = json.loads(log.read_text(encoding="utf-8"))
            self.assertEqual(loaded["blocked"], 2)
            self.assertIn(PROMPT, loaded["prompts"])


class ProvenanceAndSheetTests(unittest.TestCase):
    def test_verify_catches_a_rewritten_byte(self):
        with tempfile.TemporaryDirectory() as root:
            image = Path(root) / "draft.png"
            pngutil.encode_png(image, 4, 4, pngutil.solid(4, 4, (11, 11, 16)))
            log = Path(root) / "prov.jsonl"
            row = provenance.build_row(image, "krita", "paint-over", "", "n/a", "human pass")
            provenance.append_row(log, row)
            self.assertEqual(provenance.verify(image, log, row["sha256"], row["bytes"]), [])
            raw = bytearray(image.read_bytes())
            raw[-20] ^= 0x01
            image.write_bytes(raw)
            self.assertTrue(provenance.verify(image, log, row["sha256"], row["bytes"]))

    def test_ground_and_contact_sheet(self):
        with tempfile.TemporaryDirectory() as root:
            dark = Path(root) / "dark.png"
            white = Path(root) / "white.png"
            pngutil.encode_png(dark, 20, 32, pngutil.solid(20, 32, (11, 11, 16)))
            pngutil.encode_png(white, 20, 32, pngutil.solid(20, 32, (250, 250, 250)))
            width, height, rgb = pngutil.decode_png(dark)
            self.assertGreaterEqual(ground_check.border_fraction(width, height, rgb), 0.85)
            width, height, rgb = pngutil.decode_png(white)
            self.assertEqual(ground_check.border_fraction(width, height, rgb), 0.0)
            sheet = Path(root) / "sheet.png"
            mapping_path = Path(root) / "sheet.csv"
            code = contact_sheet.main([
                "--images", str(dark), str(white),
                "--out", str(sheet), "--csv", str(mapping_path),
                "--cols", "2", "--cell", "10x16",
            ])
            self.assertEqual(code, 0)
            sw, sh, _rgb = pngutil.decode_png(sheet)
            self.assertEqual((sw, sh), (20, 16))
            text = mapping_path.read_text(encoding="utf-8")
            self.assertIn("dark.png", text)
            self.assertIn("white.png", text)


class DiffusersPlanTests(unittest.TestCase):
    def test_dry_run_checks_the_prompt_and_does_not_need_the_library(self):
        self.assertEqual(
            diffusers_img2img.main([
                "--dry-run", "--init", "draft.png", "--prompt", PROMPT, "--strength", "0.4",
            ]),
            0,
        )
        self.assertEqual(
            diffusers_img2img.main(["--dry-run", "--init", "draft.png", "--prompt", "a chibi"]),
            1,
        )


class ComfyGraphTests(unittest.TestCase):
    def test_example_graph_is_api_format(self):
        self.assertEqual(comfy_api_example.validate_api_graph(comfy_api_example.EXAMPLE_GRAPH), [])
        self.assertEqual(comfy_api_example.main(["--example", "--dry-run"]), 0)

    def test_ui_format_is_rejected(self):
        problems = comfy_api_example.validate_api_graph({"nodes": [], "links": []})
        self.assertTrue(problems)
        self.assertTrue(comfy_api_example.validate_api_graph({
            "1": {"inputs": {"text": "hi"}}
        }))


if __name__ == "__main__":
    unittest.main()
