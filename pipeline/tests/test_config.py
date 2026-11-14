"""Config loaders: sources allowlist rules, model family pin, storage and GPU invariants."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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

    def test_reddit_category_rules(self):
        sources = config.load_sources()
        # The owner filled the category on 2026-11-14 with the 62 accepted subreddits.
        names = sources["reddit"]["categories"]["ecchi_hentai_anime"]
        self.assertEqual(len(names), 62)
        self.assertEqual(len(set(names)), 62)
        self.assertIn("KonoSubaNSFW", names)
        for rejected in ("loli", "lolicon", "shota", "shotacon", "yaoi"):
            self.assertNotIn(rejected, names)
        self.assertTrue(config.startable(sources, "reddit", "ecchi_hentai_anime")[0])
        self.assertFalse(config.startable(sources, "reddit")[0])
        self.assertFalse(config.startable(sources, "reddit", "nope")[0])
        self.assertTrue(config.startable(sources, "danbooru")[0])
        self.assertFalse(config.startable(sources, "4chan")[0])
        sources["reddit"]["categories"]["ecchi_hentai_anime"] = []
        ok, reason = config.startable(sources, "reddit", "ecchi_hentai_anime")
        self.assertFalse(ok)
        self.assertIn("empty", reason)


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


class PipelineLockTests(unittest.TestCase):
    def _load_entry(self, entry):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "pipeline.lock.json"
            path.write_text(json.dumps({"entries": {"x": entry}}), encoding="utf-8")
            return config.load_pipeline_lock(path)

    def test_metadata_values_must_be_nonempty_strings(self):
        valid = {"source": "https://example.test/model", "version": "v1", "license": "MIT",
                 "sha256": "a" * 64}
        for field in ("source", "version", "license"):
            for value in (None, "", "  ", 1, False, [], {}):
                with self.subTest(field=field, value=value), self.assertRaises(config.ConfigError):
                    self._load_entry(dict(valid, **{field: value}))

    def test_hash_is_a_64_character_hex_digest(self):
        valid = {"source": "https://example.test/model", "version": "v1", "license": "MIT"}
        for digest in ("garbage", "", "a" * 63, "a" * 65, "g" * 64, 123, True):
            with self.subTest(digest=digest), self.assertRaises(config.ConfigError):
                self._load_entry(dict(valid, sha256=digest, sha256_pending=True))
        for digest in ("a" * 64, "0123456789ABCDEF" * 4):
            self.assertEqual(self._load_entry(dict(valid, sha256=digest))["entries"]["x"]["sha256"],
                             digest)

    def test_pending_hash_requires_literal_true(self):
        valid = {"source": "https://example.test/model", "version": "v1", "license": "MIT",
                 "sha256": None}
        for pending in ("false", "true", 1, False, None, []):
            with self.subTest(pending=pending), self.assertRaises(config.ConfigError):
                self._load_entry(dict(valid, sha256_pending=pending))

    def test_shipped_pipeline_lock_loads(self):
        doc = config.load_pipeline_lock()
        self.assertEqual(doc["lock_version"], 1)
        entries = doc["entries"]
        self.assertIn("gallery-dl", entries)
        self.assertIn("wd-eva02-large-tagger-v3", entries)
        self.assertIn("Florence-2-large", entries)
        self.assertIn("JoyCaption Beta One", entries)
        self.assertIn("Waifu Scorer V3", entries)
        self.assertIn("Aesthetic Predictor V2.5", entries)
        self.assertIn("SigLIP", entries)
        self.assertIn("LyCORIS", entries)
        self.assertIn("LanceDB", entries)
        self.assertIn("PySceneDetect 0.7", entries)

    def test_entry_missing_source_rejected(self):
        import json
        doc = {"entries": {"x": {"version": "1", "license": "MIT"}}}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(doc, f)
            f.flush()
            with self.assertRaises(config.ConfigError) as ctx:
                config.load_pipeline_lock(f.name)
            self.assertIn("missing required field 'source'", str(ctx.exception))

    def test_entry_missing_version_rejected(self):
        import json
        doc = {"entries": {"x": {"source": "http://x", "license": "MIT"}}}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(doc, f)
            f.flush()
            with self.assertRaises(config.ConfigError) as ctx:
                config.load_pipeline_lock(f.name)
            self.assertIn("missing required field 'version'", str(ctx.exception))

    def test_entry_missing_license_rejected(self):
        import json
        doc = {"entries": {"x": {"source": "http://x", "version": "1"}}}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(doc, f)
            f.flush()
            with self.assertRaises(config.ConfigError) as ctx:
                config.load_pipeline_lock(f.name)
            self.assertIn("missing required field 'license'", str(ctx.exception))

    def test_null_sha256_requires_sha256_pending(self):
        import json
        doc = {"entries": {"x": {"source": "http://x", "version": "1", "license": "MIT", "sha256": None}}}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(doc, f)
            f.flush()
            with self.assertRaises(config.ConfigError) as ctx:
                config.load_pipeline_lock(f.name)
            self.assertIn("sha256_pending is not true", str(ctx.exception))

    def test_sha256_pending_true_accepted(self):
        import json
        doc = {"entries": {"x": {"source": "http://x", "version": "1", "license": "MIT",
                                 "sha256": None, "sha256_pending": True}}}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(doc, f)
            f.flush()
            result = config.load_pipeline_lock(f.name)
            self.assertEqual(result["entries"]["x"]["sha256"], None)
            self.assertTrue(result["entries"]["x"]["sha256_pending"])


class CliTests(unittest.TestCase):
    def test_check_config_ok(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(["check-config"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn('"ok": true', buf.getvalue())

    def test_check_config_reports_pipeline_lock(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cli.main(["check-config"]), 0)
        report = json.loads(buf.getvalue())
        self.assertEqual(report["pipeline_lock"]["entries"], len(config.load_pipeline_lock()["entries"]))

    def test_check_config_rejects_missing_or_corrupt_lock(self):
        loader = config.load_pipeline_lock
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "pipeline.lock.json"
            for contents in (None, "{broken", json.dumps({"entries": {"x": {"source": None}}})):
                if contents is not None:
                    path.write_text(contents, encoding="utf-8")
                with self.subTest(contents=contents), patch.object(
                    config, "load_pipeline_lock", side_effect=lambda: loader(path)
                ), contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(cli.main(["check-config"]), 1)
                    report = json.loads(output.getvalue())
                    self.assertFalse(report["ok"])
                    self.assertIn(str(path), report["error"])

    def test_screen_exit_codes(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["screen", "1girl, solo"]), 0)
            self.assertEqual(cli.main(["screen", "1girl, loli"]), 1)
            self.assertEqual(cli.main(["screen", "young, 1girl", "--source", "e621"]), 1)


if __name__ == "__main__":
    unittest.main()
