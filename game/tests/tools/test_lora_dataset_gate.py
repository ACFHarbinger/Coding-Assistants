"""Regression coverage for the LoRA dataset gate (RP-12E, issue #65)."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]
LOCK = GAME / "tools" / "art" / "comfyui" / "models.lock.json"


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


gate = module("gate", "tools/art/lora_training/check_dataset.py")


def write_image(root, name, caption=None):
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n")  # signature only; the gate never decodes
    if caption is not None:
        path.with_suffix(".txt").write_text(caption, encoding="utf-8")
    return path


def row(name, **overrides):
    entry = {"file": name, "source": "owner-drawn", "licence": "CC0-1.0",
             "adult_only": True, "author": "owner"}
    entry.update(overrides)
    return entry


class DatasetGateTests(unittest.TestCase):
    def check(self, files, captions, rows, lock=LOCK):
        with tempfile.TemporaryDirectory() as root:
            dataset = Path(root) / "dataset"
            dataset.mkdir()
            for name in files:
                write_image(dataset, name, captions.get(name))
            manifest = Path(root) / "dataset_manifest.json"
            manifest.write_text(json.dumps(rows), encoding="utf-8")
            return gate.check_dataset(dataset, manifest, lock)

    def test_clean_dataset_passes(self):
        errors = self.check(["a.png", "sub/b.png"],
                            {"a.png": "1girl, solo, deep indigo background",
                             "sub/b.png": "paper white dress, solo"},
                            [row("a.png"), row("sub/b.png")])
        self.assertEqual(errors, [])
        # Every deny tag from the real lock normalizes against a caption tag.
        deny = gate.load_deny_tags(LOCK)
        self.assertIn("oppai loli", deny)
        # Owner decision 2026-11-13: aged down goes to review at any rating
        # and is not a hard refuse. young is a review tag, not a global
        # hard deny.
        self.assertNotIn("aged down", deny)
        self.assertNotIn("young", deny)

    def test_deny_tag_hit_fails(self):
        errors = self.check(["a.png"], {"a.png": "1girl, solo, loli"}, [row("a.png")])
        self.assertTrue(any("loli" in error and "deny_tags" in error for error in errors), errors)

    def test_deny_tag_normalization_matches_runner(self):
        # run_batch.lora_training_tags lowercases and maps underscores to
        # spaces; "oppai_loli" in a caption must hit the same way.
        errors = self.check(["a.png"], {"a.png": "1girl, oppai_loli"}, [row("a.png")])
        self.assertTrue(any("oppai loli" in error for error in errors), errors)
        # And a benign caption with an innocent tag passes.
        self.assertEqual(self.check(["a.png"], {"a.png": "1girl, older woman"}, [row("a.png")]), [])

    def test_deny_term_inside_free_text_fails(self):
        # Captions are free text: a deny term inside a longer tag or a sentence
        # hits as a whole word, but not as part of an unrelated word.
        errors = self.check(["a.png"], {"a.png": "1girl, petite loli body"}, [row("a.png")])
        self.assertTrue(any("loli" in error for error in errors), errors)
        # Owner decision 2026-11-13: aged down is not a hard refuse.
        errors = self.check(["a.png"], {"a.png": "a woman who looks aged down in a garden"},
                            [row("a.png")])
        self.assertEqual(errors, [])
        # Owner decision 2026-11-13: young is a review tag, not a global hard deny.
        self.assertEqual(self.check(["a.png"], {"a.png": "a young woman"}, [row("a.png")]), [])
        self.assertEqual(self.check(["a.png"], {"a.png": "1girl, lolita fashion dress"},
                                    [row("a.png")]), [])

    def test_missing_caption_fails(self):
        errors = self.check(["a.png"], {}, [row("a.png")])
        self.assertTrue(any("missing caption" in error for error in errors), errors)

    def test_missing_licence_row_fails(self):
        errors = self.check(["a.png"], {"a.png": "solo"}, [])
        self.assertTrue(any("no licence row" in error for error in errors), errors)

    def test_row_without_adult_confirmation_fails(self):
        errors = self.check(["a.png"], {"a.png": "solo"}, [row("a.png", adult_only=False)])
        self.assertTrue(any("adult_only" in error for error in errors), errors)
        errors = self.check(["a.png"], {"a.png": "solo"}, [row("a.png", adult_only="yes")])
        self.assertTrue(any("adult_only" in error for error in errors), errors)

    def test_row_for_missing_image_fails(self):
        errors = self.check(["a.png"], {"a.png": "solo"}, [row("a.png"), row("ghost.png")])
        self.assertTrue(any("ghost.png" in error and "no image" in error for error in errors), errors)

    def test_deny_list_comes_from_the_lock(self):
        # A lock with a different list screens differently: single source of
        # truth, no copied tag list in the gate.
        with tempfile.TemporaryDirectory() as root:
            custom = Path(root) / "lock.json"
            custom.write_text(json.dumps({"lora_policy": {"deny_tags": ["indigo"]}}))
            errors = self.check(["a.png"], {"a.png": "1girl, indigo"}, [row("a.png")],
                                lock=custom)
            self.assertTrue(any("indigo" in error for error in errors), errors)

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as root:
            dataset = Path(root) / "dataset"
            dataset.mkdir()
            write_image(dataset, "a.png", "solo")
            manifest = Path(root) / "dataset_manifest.json"
            manifest.write_text(json.dumps([row("a.png")]))
            self.assertEqual(
                gate.main(["--dataset", str(dataset), "--manifest", str(manifest),
                           "--lock", str(LOCK)]), 0)
            (dataset / "a.txt").unlink()
            self.assertEqual(
                gate.main(["--dataset", str(dataset), "--manifest", str(manifest),
                           "--lock", str(LOCK)]), 1)


if __name__ == "__main__":
    unittest.main()
