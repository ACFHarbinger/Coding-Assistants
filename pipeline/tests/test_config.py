"""Config loaders: sources allowlist rules, model family pin, storage and GPU invariants."""

import os
import tempfile
import unittest
from pathlib import Path

from rogue_play_pipeline import CONFIG_DIR, MODELS_LOCK, config
from rogue_play_pipeline import __main__ as cli


class SourcesTests(unittest.TestCase):
    def test_shipped_sources_load(self):
        sources = config.load_sources()
        self.assertEqual(set(sources) >= {"danbooru", "gelbooru", "rule34", "pixiv",
                                          "deviantart", "reddit"}, True)
        for name, block in sources.items():
            self.assertIs(block["paid_tier"], False, name)
            self.assertIs(block["style_filter"], False, name)

    def test_research_candidates_refused_anywhere(self):
        doc = {"sources": {"danbooru": {"adapter": "x", "rate": "y", "paid_tier_notes": "z",
                                        "nested": {"research_candidates": []}}}}
        with self.assertRaises(config.ConfigError):
            config.sources_from_mapping(doc)
        with self.assertRaises(config.ConfigError):
            config.sources_from_mapping({"research_candidates": [], "sources": {}})

    def test_research_file_itself_is_refused(self):
        candidates = CONFIG_DIR.parent / "docs" / "research" / "reddit_candidates_sources.yaml"
        self.assertTrue(candidates.is_file())
        with self.assertRaises(config.ConfigError):
            config.load_sources(candidates)

    def test_paid_tier_defaults_false_and_must_be_bool(self):
        base = {"adapter": "a", "rate": "r", "paid_tier_notes": "n"}
        out = config.sources_from_mapping({"sources": {"s": dict(base)}})
        self.assertIs(out["s"]["paid_tier"], False)
        with self.assertRaises(config.ConfigError):
            config.sources_from_mapping({"sources": {"s": dict(base, paid_tier="yes")}})
        with self.assertRaises(config.ConfigError):
            config.sources_from_mapping({"sources": {"s": {"adapter": "a", "rate": "r"}}})

    def test_reddit_empty_category_cannot_start(self):
        sources = config.load_sources()
        ok, reason = config.startable(sources, "reddit", "ecchi_hentai_anime")
        self.assertFalse(ok)
        self.assertIn("empty", reason)
        self.assertFalse(config.startable(sources, "reddit")[0])
        self.assertFalse(config.startable(sources, "reddit", "nope")[0])
        self.assertTrue(config.startable(sources, "danbooru")[0])
        self.assertFalse(config.startable(sources, "4chan")[0])
        sources["reddit"]["categories"]["ecchi_hentai_anime"] = ["ExampleSub"]
        self.assertTrue(config.startable(sources, "reddit", "ecchi_hentai_anime")[0])


class ModelsTests(unittest.TestCase):
    def test_primary_resolves_to_lock_checkpoint(self):
        models = config.load_models()
        self.assertEqual(models["primary"], "illustrious-xl")
        key = models["families"]["illustrious-xl"]["checkpoint_key"]
        self.assertTrue(key.startswith("checkpoints/"))

    def test_unpinned_checkpoint_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "models.yaml"
            path.write_text("version: 1\nprimary: f\nfamilies:\n  f:\n    checkpoint_key: checkpoints/nope.safetensors\n"
                            "    trainer: t\n    resolution: 1024\n    caption_style: tags\n    workflow_family: w\n",
                            encoding="utf-8")
            with self.assertRaises(config.ConfigError):
                config.load_models(path, MODELS_LOCK)


class StorageTests(unittest.TestCase):
    def test_env_override_and_defaults(self):
        storage = config.load_storage(env={"ROGUE_PLAY_HOT": "/mnt/ssd/rp-hot"})
        self.assertEqual(storage["roots"]["hot"], Path("/mnt/ssd/rp-hot"))
        self.assertEqual(storage["roots"]["cold"], Path(os.path.expanduser("~/RoguePlay-Data/cold")))
        self.assertEqual(storage["retention"]["hard_deny_hits"], "delete")

    def test_root_may_not_be_a_disk_root(self):
        with self.assertRaises(config.ConfigError):
            config.load_storage(env={"ROGUE_PLAY_HOT": "/"})


class GpuTests(unittest.TestCase):
    def test_shipped_policy(self):
        gpu = config.load_gpu()
        self.assertEqual(gpu["placement"]["ddp_default_processes"], 2)
        self.assertIs(gpu["placement"]["allow_mixed_default"], False)


class CliTests(unittest.TestCase):
    def test_check_config_ok(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(["check-config"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn('"ok": true', buf.getvalue())

    def test_screen_exit_codes(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["screen", "1girl, solo"]), 0)
            self.assertEqual(cli.main(["screen", "1girl, loli"]), 1)
            self.assertEqual(cli.main(["screen", "young, 1girl", "--source", "e621"]), 1)


if __name__ == "__main__":
    unittest.main()
