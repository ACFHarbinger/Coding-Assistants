"""Tests for rogue_play_pipeline.catalog (SQLite schema, search, snapshots)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from rogue_play_pipeline.catalog import db as catalog_db
from rogue_play_pipeline.catalog.embeddings import EmbeddingsNotReady, open_index
from rogue_play_pipeline.catalog.migrate import SCHEMA_VERSION, migrate
from rogue_play_pipeline.crawl import query
from rogue_play_pipeline.enrich import characters, tagfilter


def _sha(label: str) -> str:
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def small_lists() -> tagfilter.TagFilterLists:
    return tagfilter.lists_from_mapping({
        "version": "test-cat",
        "allowlist": ["1girl", "solo"],
        "hard_deny": ["loli", "shota"],
        "review_tags": ["aged down", "young"],
    })


def small_blocks(lists: tagfilter.TagFilterLists) -> characters.CharacterBlockList:
    return characters.blocks_from_mapping({
        "version": "test-cat",
        "default_wd_threshold": 0.5,
        "blocks": [{
            "tag": "megumin_(konosuba)",
            "state": "active",
            "reason": "block",
        }],
        "review_rules": [],
        "requires_active": [],
    }, lists)


def _image(label: str, tags: list[str], **extra):
    created = extra.pop("created_at", f"2026-11-14T00:00:{int(label[-2:]):02d}Z")
    row = {
        "id": f"img-{label}",
        "sha256": _sha(label),
        "media_type": "still",
        "review_state": extra.pop("review_state", "inbox"),
        "content_tier": extra.pop("content_tier", "T1"),
        "source_site": extra.pop("source_site", "danbooru"),
        "licence": extra.pop("licence", "owner"),
        "author": extra.pop("author", "owner"),
        "artist": extra.pop("artist", None),
        "caption": extra.pop("caption", "1girl, solo"),
        "width": extra.pop("width", 1024),
        "height": extra.pop("height", 1536),
        "created_at": created,
        "blob_path": extra.pop("blob_path", f"{label}.png"),
        "tags": [
            {"tag": tag, "category": "general", "confidence": 0.9, "origin": "site"}
            for tag in tags
        ],
    }
    row.update(extra)
    return row


class CatalogTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "catalog.sqlite3"
        self.lists = small_lists()
        self.blocks = small_blocks(self.lists)
        self.db = catalog_db.Catalog(self.path, lists=self.lists, blocks=self.blocks)

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()


class MigrationTests(CatalogTestCase):
    def test_wal_and_schema_version(self):
        self.assertEqual(self.db.schema_version, SCHEMA_VERSION)
        mode = self.db._conn.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(str(mode).lower(), "wal")
        tables = {
            r[0] for r in self.db._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        for name in (
            "images", "image_tags", "skip_log", "graph_edges",
            "dataset_versions", "dataset_images", "schema_migrations",
        ):
            self.assertIn(name, tables)
        again = migrate(self.db._conn)
        self.assertEqual(again, SCHEMA_VERSION)


class ImageWriteTests(CatalogTestCase):
    def test_insert_is_idempotent_on_sha256(self):
        row = _image("01", ["1girl", "solo"])
        first = catalog_db.insert_image(self.db, row)
        second = catalog_db.insert_image(self.db, dict(row, id="other", caption="1girl"))
        self.assertEqual(first, second)
        self.assertEqual(first, "img-01")
        stored = self.db.get_image(first)
        self.assertEqual(stored["sha256"], _sha("01"))
        self.assertEqual({t["tag"] for t in stored["tags"]}, {"1girl", "solo"})

    def test_failed_adult_review_is_not_an_image_row(self):
        row = _image("02", ["1girl"], adult_review={"state": "failed", "by": "owner"})
        with self.assertRaises(catalog_db.CatalogError):
            self.db.insert_image(row)

    def test_upsert_tags_normalises(self):
        image_id = self.db.insert_image(_image("03", ["1girl"]))
        catalog_db.upsert_tags(self.db, image_id, [
            {"tag": "Blue_Hair", "category": "general", "origin": "wd14", "confidence": 0.8},
        ])
        tags = {t["tag"]: t["origin"] for t in self.db.get_image(image_id)["tags"]}
        self.assertEqual(tags["blue hair"], "wd14")

    def test_skip_log_rejects_pixels_hash_path(self):
        image_id = self.db.insert_image(_image("04", ["1girl"]))
        with self.assertRaises(catalog_db.CatalogError) as ctx:
            self.db.insert_skip({
                "rule": "age", "source": "danbooru", "post_ref": "1",
                "stage": "enrich", "sha256": _sha("04"),
            })
        self.assertIn("sha256", str(ctx.exception))
        skip_id = self.db.insert_skip({
            "rule": "age", "tags": ["loli"], "list_version": "test-cat",
            "source": "danbooru", "post_ref": "posts/9", "stage": "crawl",
        })
        self.assertGreater(skip_id, 0)
        logged = self.db._conn.execute("SELECT * FROM skip_log").fetchone()
        self.assertEqual(logged["rule"], "age")
        self.assertNotIn("path", logged.keys())
        self.assertEqual(self.db.get_image(image_id)["id"], image_id)

    def test_graph_edge_roundtrip(self):
        image_id = self.db.insert_image(_image("05", ["1girl"]))
        self.db.add_edge("character", "charlotte", "appears_in", "image", image_id, weight=1.0)
        rel = self.db._conn.execute("SELECT rel FROM graph_edges").fetchone()[0]
        self.assertEqual(rel, "appears_in")


class SearchTests(CatalogTestCase):
    def test_sql_search_matches_transient_semantics(self):
        self.db.insert_image(_image("11", ["1girl", "blue_hair", "solo"]))
        self.db.insert_image(_image("12", ["1girl", "blonde_hair"]))
        self.db.insert_image(_image("13", ["1girl", "blue_hair", "hat"]))
        q = query.TagQuery(
            ("1girl",), (("blue hair", "yellow hair"),), ("hat",),
        )
        page = catalog_db.search(self.db, q, limit=10, source="danbooru")
        ids = {hit["id"] for hit in page.hits}
        self.assertEqual(ids, {"img-11"})
        for hit in page.hits:
            tags = [t["tag"] for t in hit["tags"]]
            self.assertTrue(query.matches_transient(tags, q, source=hit["source_site"]))

    def test_permanent_lists_hide_and_attribute(self):
        self.db.insert_image(_image("21", ["1girl", "solo"]))
        self.db.insert_image(_image("22", ["1girl", "loli"]))
        self.db.insert_image(_image("23", ["1girl", "megumin_(konosuba)"]))
        q = query.TagQuery(("1girl",), (), ())
        page = self.db.search(q, limit=10, source="danbooru")
        ids = {hit["id"] for hit in page.hits}
        self.assertEqual(ids, {"img-21"})
        hidden = {(row["rule"], row["tag"]): row["count"] for row in page.hidden}
        self.assertEqual(hidden[("age", "loli")], 1)
        self.assertEqual(hidden[("character", "megumin (konosuba)")], 1)
        self.assertEqual(page.hidden_count, 2)
        json.dumps(page.to_mapping())

    def test_review_tags_do_not_hide(self):
        self.db.insert_image(_image("24", ["1girl", "young"], review_state="needs_adult_review"))
        page = self.db.search(query.TagQuery(("1girl",), (), ()), limit=5, source="danbooru")
        self.assertEqual({h["id"] for h in page.hits}, {"img-24"})

    def test_cursor_pages_shown_hits(self):
        for i, label in enumerate(("31", "32", "33")):
            self.db.insert_image(_image(
                label, ["1girl"], created_at=f"2026-11-14T01:00:{i:02d}Z",
            ))
        first = self.db.search(query.TagQuery(("1girl",), (), ()), limit=2, source="danbooru")
        self.assertEqual(len(first.hits), 2)
        self.assertIsNotNone(first.cursor)
        second = self.db.search(
            query.TagQuery(("1girl",), (), ()), limit=2, cursor=first.cursor, source="danbooru",
        )
        self.assertEqual(len(second.hits), 1)
        self.assertTrue({h["id"] for h in first.hits}.isdisjoint({h["id"] for h in second.hits}))


class DatasetAndStatsTests(CatalogTestCase):
    def test_snapshot_is_immutable_with_manifest_and_gate(self):
        a = self.db.insert_image(_image("41", ["1girl", "solo"], source_url="https://example.test/a"))
        b = self.db.insert_image(_image("42", ["1girl"], source_url="https://example.test/b"))
        q = query.TagQuery(("1girl",), (), ())
        version = catalog_db.create_dataset_version(
            self.db, [a, b], "character-charlotte", q, name="c1-v1",
        )
        self.assertEqual(version["purpose"], "character-charlotte")
        self.assertEqual(version["image_ids"], [a, b])
        self.assertTrue(version["gate_result"]["ok"])
        self.assertEqual(len(version["manifest"]), 2)
        self.assertEqual(version["manifest"][0]["adult_only"], True)
        self.assertIn("file", version["manifest"][0])
        self.assertIn("licence", version["manifest"][0])
        stored = self.db.get_dataset(version["id"])
        self.assertEqual(stored["image_ids"], [a, b])
        other = self.db.create_dataset_version([a, b], "character-charlotte", q)
        self.assertNotEqual(other["id"], version["id"])

    def test_gate_fails_on_deny_tag(self):
        image_id = self.db.insert_image(_image("43", ["1girl", "loli"]))
        version = self.db.create_dataset_version([image_id], "style-lora", None)
        self.assertFalse(version["gate_result"]["ok"])
        self.assertTrue(version["gate_result"]["errors"])

    def test_stats_aggregates_and_allowlist_blocker_field(self):
        self.db.insert_image(_image("51", ["1girl", "solo"], site_rating="e"))
        self.db.insert_image(_image("52", ["1girl", "loli"], site_rating="e"))
        self.db.insert_skip({
            "rule": "age", "tags": ["loli"], "source": "danbooru",
            "post_ref": "x", "stage": "crawl",
        })
        body = catalog_db.stats(self.db)
        json.dumps(body)
        self.assertEqual(body["route"], "GET /catalog/stats")
        self.assertEqual(body["images"], 2)
        self.assertEqual(body["by_site_rating"].get("e"), 2)
        self.assertLess(body["filter_pass_rate"], 1.0)
        self.assertEqual(body["blocking_tags"][0]["tag"], "loli")
        self.assertEqual(body["allowlist_as_blocker"], [])
        self.assertEqual(body["skip_log_by_rule"]["age"], 1)
        self.assertEqual(body["missing_captions"], 0)


class EmbeddingsStubTests(unittest.TestCase):
    def test_open_index_names_the_lock(self):
        with self.assertRaises(EmbeddingsNotReady) as ctx:
            open_index()
        self.assertIn("lancedb", str(ctx.exception).lower())
        self.assertIn("pipeline.lock.json", str(ctx.exception))


class IsolatedMigrateTests(unittest.TestCase):
    def test_migrate_on_empty_connection(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "empty.sqlite3"
            conn = sqlite3.connect(path)
            conn.execute("PRAGMA foreign_keys = ON")
            version = migrate(conn)
            self.assertEqual(version, SCHEMA_VERSION)
            conn.close()


if __name__ == "__main__":
    unittest.main()
