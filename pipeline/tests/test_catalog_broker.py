"""Offline catalog service: exact policy visibility, paging, preview and export."""

import base64
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rogue_play_pipeline.catalog.broker import CatalogService, RequestError, serve
from rogue_play_pipeline.catalog.db import Catalog
from rogue_play_pipeline.datasets.import_folder import DatasetGateError, export_snapshot
from rogue_play_pipeline.enrich import artists, characters, tagfilter

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aTWQAAAAASUVORK5CYII=")


def free_space(_path):
    return SimpleNamespace(f_frsize=4096, f_bavail=1024 ** 3, f_blocks=2 * 1024 ** 3)


class CatalogBrokerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": str(self.root / "hot"),
                                     "ROGUE_PLAY_COLD": str(self.root / "cold")})
        env.start()
        self.addCleanup(env.stop)
        lists = tagfilter.lists_from_mapping({"version": "test", "allowlist": ["1girl"],
                                             "hard_deny": ["loli"], "review_tags": ["young"]})
        blocks = characters.blocks_from_mapping({
            "version": "test", "default_wd_threshold": 0.5,
            "blocks": [{"tag": "blocked_character", "aliases": ["blocked_alias"], "state": "active", "reason": "test"}],
            "review_rules": [], "requires_active": [],
        }, lists)
        artist_block = artists.artists_from_mapping({
            "version": "test", "booru_artists": [{"tag": "blocked_artist", "state": "active"}],
            "accounts": [], "pass_rate": {"age_sfw_alarm_threshold": 0.9, "style_keep_alarm_threshold": 0.9},
        }, lists)
        self.cat = Catalog(self.root / "catalog.sqlite3", lists=lists, blocks=blocks, artist_block=artist_block)
        self.addCleanup(self.cat.close)
        self.sources = {"danbooru": {"adapter": "danbooru", "tag_slots": 2},
                        "owner": {"adapter": "owner", "style_filter": True}}
        self.service = CatalogService(self.cat, sources=self.sources, refresh=False,
                                      exporter=lambda rows, out, trigger: export_snapshot(rows, out, trigger, statvfs=free_space))
        self.add_row("good-a", ["1girl", "blue_hair"])
        self.add_row("good-b", ["1girl", "yellow_hair"])
        self.add_row("age", ["1girl", "loli", "blocked_character"])
        self.add_row("character", ["1girl", "blocked_alias"])
        self.add_row("artist", ["1girl", "blocked_artist"])

    def add_row(self, label, tags, **extra):
        blob = self.root / f"{label}.png"
        blob.write_bytes(PNG)
        row = {"id": label, "sha256": hashlib.sha256(label.encode()).hexdigest(),
               "media_type": "generated", "source_site": "owner", "source_url": "owner:" + label,
               "licence": "owner", "author": "owner", "artist": "owner", "caption": "1girl",
               "content_tier": "T1", "review_state": "kept",
               "adult_review": {"state": "passed", "by": "owner", "at": "2026-11-14"},
               "blob_path": str(blob), "bytes": len(PNG),
               "created_at": "2026-11-14T00:00:00Z", "tags": [{"tag": t, "origin": "site"} for t in tags]}
        row.update(extra)
        return self.cat.insert_image(row)

    def test_preview_shape_uses_real_counts_and_exact_current_chips(self):
        preview = self.service.dispatch("preview", {"source": "owner", "query": {}, "style_filter": False})
        self.assertEqual(preview["preview_count"], 2)
        self.assertEqual(preview["preview_scope"], "catalog")
        self.assertEqual(preview["drop_stats"], [{"reason": "age", "count": 1},
                                                 {"reason": "character", "count": 1},
                                                 {"reason": "style-artist", "count": 1}])
        chips = preview["effective"]["locked_excludes"]
        self.assertTrue(any(c["tag"] == "blocked artist" and c["locked"] for c in chips))
        self.assertNotIn("-young", preview["compiled"]["sent"])
        self.assertEqual(set(preview["compiled"]), {"source", "sent", "sent_native_parts", "client_side",
                                                     "post_download_checks", "count_upper_bound_only", "tag_slots"})
        typed = self.service.dispatch("preview", {"query": {"include": ["blue_hair"]}})
        self.assertEqual(typed["preview_count"], 1)
        legacy = self.service.dispatch("preview", {"query": "blue_hair OR yellow_hair"})
        self.assertEqual(legacy["preview_count"], 2)

    def test_images_filters_cursor_search_and_detail_never_expose_hidden_rows(self):
        first = self.service.dispatch("images", {"limit": 1})
        second = self.service.dispatch("images", {"limit": 1, "cursor": first["cursor"]})
        self.assertEqual({first["images"][0]["id"], second["images"][0]["id"]}, {"good-a", "good-b"})
        self.assertEqual(self.service.dispatch("search", {"q": "source:owner blue_hair"})["hits"][0]["id"], "good-a")
        self.assertEqual(self.service.dispatch("images", {"review_state": "inbox"})["images"], [])
        for label in ("age", "character", "artist", "missing"):
            with self.subTest(label=label), self.assertRaises(RequestError) as ctx:
                self.service.dispatch("image", {"id": label})
            self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(self.service.dispatch("image", {"id": "good-a"})["id"], "good-a")
        self.assertEqual(self.service.dispatch("search", {"q": "blue"})["hits"], [])

    def test_stats_dataset_export_and_manifest_are_real_and_immutable(self):
        record = self.service.dispatch("dataset", {"image_ids": ["good-a", "good-b"], "purpose": "identity",
                                                    "adult_confirmed": True, "trigger": "rp_charlotte"})
        out = self.root / "hot/datasets" / record["id"]
        self.assertEqual(out, Path(record["out_dir"]))
        manifest = json.loads((out / "dataset_manifest.json").read_text())
        self.assertEqual(manifest, record["manifest"])
        self.assertEqual(manifest, self.cat.get_dataset(record["id"])["manifest"])
        self.assertEqual((out / "0001.png").read_bytes(), PNG)
        self.assertTrue((out / "0001.txt").read_text().startswith("rp_charlotte"))
        self.assertEqual(self.service.dispatch("stats", {"dataset": record["id"]})["images"], 2)
        stats = self.service.dispatch("stats", {})
        self.assertEqual(stats["images"], 5)
        self.assertEqual(stats["style_artist_hits"], 1)
        self.assertEqual(stats["allowlist_as_blocker"], [])

    def test_export_rejects_unreviewed_hidden_missing_evidence_or_failed_gate(self):
        args = {"image_ids": ["good-a"], "purpose": "identity", "adult_confirmed": True}
        for change in ({"adult_confirmed": False}, {"image_ids": ["age"]}, {"image_ids": ["artist"]},
                       {"image_ids": ["good-a", "good-a"]}, {"out_dir": "/tmp/escape"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.service.dispatch("dataset", {**args, **change})
        self.add_row("pending", ["1girl"], adult_review={"state": "unreviewed"})
        with self.assertRaisesRegex(RequestError, "each T1/T2"):
            self.service.dispatch("dataset", {**args, "image_ids": ["pending"]})
        self.add_row("no-author", ["1girl"], author=None)
        with self.assertRaises(DatasetGateError):
            self.service.dispatch("dataset", {**args, "image_ids": ["no-author"]})
        self.add_row("gate-refusal", ["1girl"], caption="loli")
        with self.assertRaises(ValueError):
            self.service.dispatch("dataset", {**args, "image_ids": ["gate-refusal"]})
        self.assertFalse((self.root / "hot/datasets").exists())
        self.assertEqual(self.cat._conn.execute("SELECT COUNT(*) FROM dataset_versions").fetchone()[0], 0)

    def test_database_refusal_removes_only_the_new_export(self):
        with patch.object(self.cat, "create_dataset_version", side_effect=ValueError("database refused")), self.assertRaisesRegex(
            ValueError, "database refused"
        ):
            self.service.dispatch("dataset", {"image_ids": ["good-a"], "purpose": "identity",
                                               "adult_confirmed": True})
        self.assertEqual(list((self.root / "hot/datasets").iterdir()), [])
        self.assertTrue((self.root / "good-a.png").is_file())
        self.assertEqual(self.cat._conn.execute("SELECT COUNT(*) FROM dataset_versions").fetchone()[0], 0)

    def test_persistent_service_refreshes_policy_between_requests(self):
        self.service.refresh = True
        with patch("rogue_play_pipeline.catalog.broker.tagfilter.load_lists", return_value=self.cat.lists), patch(
            "rogue_play_pipeline.catalog.broker.characters.load_character_blocks", return_value=self.cat.blocks
        ), patch("rogue_play_pipeline.catalog.broker.artists.load_artist_block", return_value=self.cat.artist_block), patch(
            "rogue_play_pipeline.catalog.broker.config.load_sources", return_value=self.sources
        ):
            self.assertEqual(self.service.dispatch("preview", {"source": "owner"})["preview_count"], 2)
            with patch("rogue_play_pipeline.catalog.broker.tagfilter.load_lists", return_value=tagfilter.lists_from_mapping({
                "version": "new", "allowlist": ["1girl"], "hard_deny": ["loli", "blue_hair"], "review_tags": []
            })):
                preview = self.service.dispatch("preview", {"source": "owner"})
                self.assertEqual(preview["preview_count"], 1)
                self.assertTrue(any(c["tag"] == "blue hair" for c in preview["effective"]["locked_excludes"]))

    def test_vocab_is_labeled_stub_and_protocol_survives_bad_requests(self):
        vocab = self.service.dispatch("tag-vocab", {})
        self.assertTrue(vocab["stub"])
        self.assertIn("1girl", vocab["tags"])
        self.assertIn("blue eyes", vocab["tags"])
        output = io.StringIO()
        serve(self.service, io.StringIO('{"op":"bad"}\n{"op":"stats"}\n'), output)
        results = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertFalse(results[0]["ok"])
        self.assertTrue(results[1]["ok"])
        self.assertEqual(results[1]["result"]["images"], 5)

    def test_unexpected_exception_answers_500_and_keeps_serving(self):
        original = self.service.dispatch

        def flaky(operation, args):
            if operation == "boom":
                raise RuntimeError("secret detail")
            return original(operation, args)

        self.service.dispatch = flaky
        output = io.StringIO()
        serve(self.service, io.StringIO('{"op":"boom"}\n{"op":"stats"}\n'), output)
        results = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual((results[0]["ok"], results[0]["status"]), (False, 500))
        self.assertNotIn("secret", results[0]["error"])
        self.assertTrue(results[1]["ok"])


if __name__ == "__main__":
    unittest.main()
