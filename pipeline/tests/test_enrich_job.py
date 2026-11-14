"""Tests for rogue_play_pipeline.enrich.job (RP-14D / #157)."""

from __future__ import annotations

import hashlib
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from rogue_play_pipeline import config
from rogue_play_pipeline.catalog import db as catalog_db
from rogue_play_pipeline.datasets import import_folder
from rogue_play_pipeline.enrich import characters, tagfilter
from rogue_play_pipeline.enrich.job import (
    AestheticPredictorV25,
    BackendWeightsError,
    Captioner,
    CaptionResult,
    EnrichError,
    EnrichInput,
    EnrichJob,
    FlorenceCaptioner,
    JoyCaptioner,
    Scorer,
    Tagger,
    TagPrediction,
    WaifuScorerV3,
    WdEva02Tagger,
    enrich_image,
)
from rogue_play_pipeline.storage import tiers as storage_tiers


def _make_png(width: int = 8, height: int = 8, rgb: tuple[int, int, int] = (40, 80, 160)) -> bytes:
    """Minimal valid 8-bit RGB PNG using stdlib zlib."""
    row = b"\x00" + bytes(rgb) * width
    raw = row * height

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


class _FakeTagger:
    model_key = "wd-eva02-large-tagger-v3"

    def __init__(self, preds: list[TagPrediction]):
        self.preds = preds
        self.calls = 0

    def tag(self, image_path: Path, *, source_site: str | None = None):
        self.calls += 1
        return list(self.preds)


class _FakeCaptioner:
    model_key = "JoyCaption Beta One"

    def __init__(
        self,
        text: str = "1girl, solo, adult woman in a dark coat",
        *,
        language: str = "en",
        origin: str = "JoyCaption",
    ):
        self.text = text
        self.language = language
        self.origin = origin
        self.calls = 0

    def caption(self, image_path: Path, *, tags=()):
        self.calls += 1
        return CaptionResult(text=self.text, origin=self.origin, language=self.language)


class _FakeScorer:
    def __init__(self, model_key: str, value: float):
        self.model_key = model_key
        self.value = value
        self.calls = 0

    def score(self, image_path: Path) -> float:
        self.calls += 1
        return self.value


def _test_lists() -> tagfilter.TagFilterLists:
    return tagfilter.lists_from_mapping({
        "version": "enrich-test-1",
        "allowlist": ["1girl", "2girls", "solo"],
        "hard_deny": ["loli", "shota"],
        "review_tags": ["aged_down", "young"],
    })


def _test_blocks(lists: tagfilter.TagFilterLists) -> characters.CharacterBlockList:
    return characters.blocks_from_mapping({
        "version": "enrich-test-1",
        "default_wd_threshold": 0.5,
        "blocks": [
            {
                "tag": "megumin_(konosuba)",
                "state": "active",
                "reason": "minor-coded character",
            },
        ],
        "review_rules": [
            {
                "tag": "anya_(spy_x_family)",
                "state": "active",
                "reason": "dual-age character",
            },
        ],
        "requires_active": [],
    }, lists)


class EnrichTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.hot = self.root / "hot"
        self.cold = self.root / "cold"
        self.hot.mkdir()
        self.cold.mkdir()
        self.lists = _test_lists()
        self.blocks = _test_blocks(self.lists)
        self.catalog = catalog_db.Catalog(
            self.hot / "catalog.sqlite3", lists=self.lists, blocks=self.blocks
        )

    def tearDown(self) -> None:
        self.catalog.close()
        self._tmp.cleanup()

    def _write_blob(self, name: str = "sample.png", rgb: tuple[int, int, int] = (20, 40, 80)) -> Path:
        path = self.hot / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_make_png(rgb=rgb))
        return path


class LockedBackendsTests(EnrichTestCase):
    def test_real_backends_match_pipeline_lock_and_raise_when_weights_absent(self):
        lock = config.load_pipeline_lock()
        entries = lock["entries"]

        backends = [
            (WdEva02Tagger(), "wd-eva02-large-tagger-v3", lambda b: b.tag(Path("x.png"))),
            (JoyCaptioner(), "JoyCaption Beta One", lambda b: b.caption(Path("x.png"))),
            (FlorenceCaptioner(), "Florence-2-large", lambda b: b.caption(Path("x.png"))),
            (WaifuScorerV3(), "Waifu Scorer V3", lambda b: b.score(Path("x.png"))),
            (AestheticPredictorV25(), "Aesthetic Predictor V2.5", lambda b: b.score(Path("x.png"))),
        ]
        self.assertIsInstance(backends[0][0], Tagger)
        self.assertIsInstance(backends[1][0], Captioner)
        self.assertIsInstance(backends[3][0], Scorer)

        for backend, expected_key, invoke in backends:
            self.assertEqual(backend.model_key, expected_key)
            self.assertIn(expected_key, entries)
            with self.assertRaises(BackendWeightsError) as ctx:
                invoke(backend)
            self.assertIn(expected_key, str(ctx.exception))

    def test_default_enrich_job_raises_when_weights_absent(self):
        blob = self._write_blob()
        with self.assertRaises(BackendWeightsError) as ctx:
            enrich_image(blob, catalog=self.catalog)
        self.assertIn("wd-eva02-large-tagger-v3", str(ctx.exception))


class HappyPathAndIdempotencyTests(EnrichTestCase):
    def test_enrich_writes_catalog_row_tags_caption_and_dual_scores(self):
        blob = self._write_blob("blobs/01.png")
        tagger = _FakeTagger([
            TagPrediction("1girl", "general", 0.99),
            TagPrediction("blue_coat", "general", 0.91),
            TagPrediction("sensitive", "rating", 0.85),
        ])
        captioner = _FakeCaptioner("1girl, solo, an adult woman in a royal blue coat")
        waifu = _FakeScorer("Waifu Scorer V3", 8.4)
        v25 = _FakeScorer("Aesthetic Predictor V2.5", 6.2)

        job = EnrichJob(
            tagger=tagger,
            captioner=captioner,
            waifu_scorer=waifu,
            aesthetic_scorer=v25,
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
            job_id="job-14d-01",
        )
        res = job.process_one(
            EnrichInput(
                blob_path=blob,
                source_site="danbooru",
                source_post_id="12345",
                licence="cc-by-4.0",
            )
        )

        self.assertEqual(res.status, "enriched")
        self.assertEqual(res.review_state, "inbox")
        self.assertEqual(res.content_tier, "T1")
        self.assertIsNone(res.age_signal)
        self.assertTrue(blob.exists())

        stored = self.catalog.get_image(res.image_id)
        self.assertIsNotNone(stored)
        self.assertEqual(stored["sha256"], hashlib.sha256(blob.read_bytes()).hexdigest())
        self.assertEqual(stored["width"], 8)
        self.assertEqual(stored["height"], 8)
        self.assertEqual(stored["caption"], "1girl, solo, an adult woman in a royal blue coat")
        self.assertIn("1girl", stored["caption"])
        self.assertEqual(stored["caption_origin"], "JoyCaption")
        self.assertAlmostEqual(stored["aesthetic_waifu_v3"], 8.4)
        self.assertAlmostEqual(stored["aesthetic_v25"], 6.2)
        self.assertEqual(stored["filter_version"], self.lists.version)
        self.assertEqual(stored["ingested_by_job"], "job-14d-01")
        by_tag = {t["tag"]: t for t in stored["tags"]}
        self.assertEqual(by_tag["blue coat"]["origin"], "wd14")
        self.assertAlmostEqual(by_tag["blue coat"]["confidence"], 0.91)

    def test_idempotent_on_sha256_across_runs_and_duplicate_files(self):
        blob1 = self._write_blob("a.png", rgb=(10, 20, 30))
        blob2 = self._write_blob("b.png", rgb=(10, 20, 30))  # identical bytes -> same sha256

        tagger = _FakeTagger([TagPrediction("1girl", "general", 0.98)])
        captioner = _FakeCaptioner("1girl standing")
        waifu = _FakeScorer("Waifu Scorer V3", 7.0)
        v25 = _FakeScorer("Aesthetic Predictor V2.5", 5.5)

        job1 = EnrichJob(
            tagger=tagger,
            captioner=captioner,
            waifu_scorer=waifu,
            aesthetic_scorer=v25,
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        batch = job1.process_batch([blob1, blob2])
        self.assertEqual(batch.enriched, 1)
        self.assertEqual(batch.skipped_existing, 1)
        self.assertEqual(batch.results[0].image_id, batch.results[1].image_id)
        self.assertEqual(tagger.calls, 1)
        self.assertEqual(captioner.calls, 1)

        # New EnrichJob instance against same Catalog must also skip already-enriched sha256.
        job2 = EnrichJob(
            tagger=tagger,
            captioner=captioner,
            waifu_scorer=waifu,
            aesthetic_scorer=v25,
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        again = job2.process_one(blob1)
        self.assertEqual(again.status, "skipped_existing")
        self.assertEqual(again.image_id, batch.results[0].image_id)
        self.assertEqual(tagger.calls, 1)

    def test_unenriched_owner_import_row_is_enriched_in_place(self):
        folder = self.hot / "owner_set"
        folder.mkdir()
        img = folder / "01.png"
        img.write_bytes(_make_png(rgb=(90, 90, 90)))
        imported = import_folder.import_folder(folder, catalog=self.catalog)
        existing_id = imported.rows[0]["id"]

        res = enrich_image(
            img,
            tagger=_FakeTagger([TagPrediction("1girl", "general", 0.99)]),
            captioner=_FakeCaptioner("1girl, portrait"),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 9.0),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 7.5),
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res.status, "enriched")
        self.assertEqual(res.image_id, existing_id)
        stored = self.catalog.get_image(existing_id)
        self.assertEqual(stored["caption"], "1girl, portrait")
        self.assertAlmostEqual(stored["aesthetic_waifu_v3"], 9.0)
        self.assertAlmostEqual(stored["aesthetic_v25"], 7.5)

    def test_owner_sidecar_caption_is_not_treated_as_enriched(self):
        # Review finding (14D): an imported row with an owner sidecar caption
        # has a caption but NULL scores and no WD tags; the default path must
        # still run every backend instead of classifying it as done.
        folder = self.hot / "owner_set_captioned"
        folder.mkdir()
        img = folder / "02.png"
        img.write_bytes(_make_png(rgb=(120, 60, 30)))
        (folder / "02.txt").write_text("1girl, solo, owner note\n", encoding="utf-8")
        imported = import_folder.import_folder(folder, catalog=self.catalog)
        existing_id = imported.rows[0]["id"]
        self.assertEqual(imported.rows[0]["caption"], "1girl, solo, owner note")
        self.assertIsNone(imported.rows[0]["aesthetic_waifu_v3"])

        tagger = _FakeTagger([TagPrediction("1girl", "general", 0.99)])
        captioner = _FakeCaptioner("1girl, portrait")
        waifu = _FakeScorer("Waifu Scorer V3", 8.0)
        v25 = _FakeScorer("Aesthetic Predictor V2.5", 6.5)
        res = enrich_image(
            img,
            tagger=tagger,
            captioner=captioner,
            waifu_scorer=waifu,
            aesthetic_scorer=v25,
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res.status, "enriched")
        self.assertEqual(res.image_id, existing_id)
        self.assertEqual(tagger.calls, 1)
        self.assertEqual(captioner.calls, 1)
        stored = self.catalog.get_image(existing_id)
        self.assertEqual(stored["caption"], "1girl, portrait")
        self.assertAlmostEqual(stored["aesthetic_waifu_v3"], 8.0)
        self.assertAlmostEqual(stored["aesthetic_v25"], 6.5)
        wd_tags = [t for t in stored["tags"] if t["origin"] == "wd14"]
        self.assertTrue(wd_tags)

        # After a real enrichment pass, the same sha256 is skipped on re-runs.
        again = enrich_image(
            img,
            tagger=tagger,
            captioner=captioner,
            waifu_scorer=waifu,
            aesthetic_scorer=v25,
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(again.status, "skipped_existing")
        self.assertEqual(tagger.calls, 1)


class ScreeningAndSafetyTests(EnrichTestCase):
    def test_hard_deny_hit_deletes_blob_writes_skip_log_and_skips_downstream(self):
        blob = self._write_blob("bad.png")
        tagger = _FakeTagger([
            TagPrediction("1girl", "general", 0.99),
            TagPrediction("loli", "general", 0.88),
        ])
        captioner = _FakeCaptioner()
        waifu = _FakeScorer("Waifu Scorer V3", 7.0)
        v25 = _FakeScorer("Aesthetic Predictor V2.5", 6.0)

        res = enrich_image(
            EnrichInput(blob_path=blob, source_site="danbooru", source_post_id="999"),
            tagger=tagger,
            captioner=captioner,
            waifu_scorer=waifu,
            aesthetic_scorer=v25,
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
            storage_roots={"hot": self.hot, "cold": self.cold},
            job_id="job-drop-1",
        )

        self.assertEqual(res.status, "dropped")
        self.assertEqual(res.rule, "age")
        self.assertTrue(res.blob_deleted)
        self.assertFalse(blob.exists())
        self.assertEqual(captioner.calls, 0)
        self.assertEqual(waifu.calls, 0)
        self.assertEqual(v25.calls, 0)
        self.assertEqual(self.catalog.stats()["images"], 0)
        self.assertEqual(self.catalog.stats()["skip_log_by_rule"], {"age": 1})
        for forbidden in ("pixels", "thumbnail", "hash", "sha256", "path", "blob_path"):
            self.assertNotIn(forbidden, res.skip_log)

    def test_character_block_layer2_threshold_and_delete(self):
        # Below default_wd_threshold (0.5) -> passes
        low_blob = self._write_blob("low_conf.png", rgb=(1, 2, 3))
        res_low = enrich_image(
            EnrichInput(blob_path=low_blob, source_site="danbooru"),
            tagger=_FakeTagger([
                TagPrediction("1girl", "general", 0.99),
                TagPrediction("megumin_(konosuba)", "character", 0.49),
            ]),
            captioner=_FakeCaptioner(),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 6.0),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 5.0),
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res_low.status, "enriched")
        self.assertTrue(low_blob.exists())

        # At/above default_wd_threshold (0.5) -> drops, deletes blob, logs character_block
        high_blob = self._write_blob("high_conf.png", rgb=(4, 5, 6))
        captioner = _FakeCaptioner()
        res_high = enrich_image(
            EnrichInput(blob_path=high_blob, source_site="danbooru"),
            tagger=_FakeTagger([
                TagPrediction("1girl", "general", 0.99),
                TagPrediction("megumin_(konosuba)", "character", 0.72),
            ]),
            captioner=captioner,
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 6.0),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 5.0),
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res_high.status, "dropped")
        self.assertEqual(res_high.rule, "character_block")
        self.assertTrue(res_high.blob_deleted)
        self.assertFalse(high_blob.exists())
        self.assertEqual(captioner.calls, 0)
        self.assertEqual(self.catalog.stats()["skip_log_by_rule"], {"character_block": 1})

    def test_hard_delete_refuses_outside_storage_roots(self):
        with tempfile.TemporaryDirectory() as ext_dir:
            outside = Path(ext_dir) / "outside.png"
            outside.write_bytes(_make_png())
            with self.assertRaises(storage_tiers.StoragePathError):
                enrich_image(
                    outside,
                    tagger=_FakeTagger([TagPrediction("loli", "general", 0.95)]),
                    captioner=_FakeCaptioner(),
                    waifu_scorer=_FakeScorer("Waifu Scorer V3", 5.0),
                    aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 5.0),
                    catalog=self.catalog,
                    lists=self.lists,
                    blocks=self.blocks,
                    storage_roots={"hot": self.hot, "cold": self.cold},
                )
            self.assertTrue(outside.exists())


class ReviewAndAgeSignalTests(EnrichTestCase):
    def test_soft_age_signal_explicit_only_routes_to_needs_adult_review(self):
        # SFW (T0 / general) with soft age_signal -> NOT age-gated, age_signal stays None
        sfw_blob = self._write_blob("sfw.png", rgb=(10, 10, 10))
        res_sfw = enrich_image(
            EnrichInput(blob_path=sfw_blob, source_site="danbooru", site_rating="g"),
            tagger=_FakeTagger([
                TagPrediction("1girl", "general", 0.99),
                TagPrediction("general", "rating", 0.95),
                TagPrediction("soft_young_flag", "age_signal", 0.80),
            ]),
            captioner=_FakeCaptioner(),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 7.0),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 6.0),
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res_sfw.status, "enriched")
        self.assertEqual(res_sfw.content_tier, "T0")
        self.assertIsNone(res_sfw.age_signal)
        self.assertEqual(res_sfw.review_state, "inbox")

        # Explicit (T2) with soft age_signal -> routes to needs_adult_review, never auto-deletes
        t2_blob = self._write_blob("explicit.png", rgb=(20, 20, 20))
        res_t2 = enrich_image(
            EnrichInput(blob_path=t2_blob, source_site="danbooru", site_rating="e"),
            tagger=_FakeTagger([
                TagPrediction("1girl", "general", 0.99),
                TagPrediction("explicit", "rating", 0.97),
                TagPrediction("soft_young_flag", "age_signal", 0.80),
            ]),
            captioner=_FakeCaptioner(),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 7.0),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 6.0),
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res_t2.status, "enriched")
        self.assertEqual(res_t2.content_tier, "T2")
        self.assertIsNotNone(res_t2.age_signal)
        self.assertEqual(res_t2.review_state, "needs_adult_review")
        self.assertTrue(t2_blob.exists())

    def test_character_review_rule_routes_to_needs_adult_review(self):
        blob = self._write_blob("anya.png")
        res = enrich_image(
            blob,
            tagger=_FakeTagger([
                TagPrediction("1girl", "general", 0.99),
                TagPrediction("anya_(spy_x_family)", "character", 0.88),
            ]),
            captioner=_FakeCaptioner(),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 7.5),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 6.5),
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res.status, "enriched")
        self.assertEqual(res.review_state, "needs_adult_review")
        self.assertTrue(blob.exists())

    def test_non_english_caption_rejected(self):
        blob = self._write_blob("ja_cap.png")
        with self.assertRaises(EnrichError):
            enrich_image(
                blob,
                tagger=_FakeTagger([TagPrediction("1girl", "general", 0.99)]),
                captioner=_FakeCaptioner("少女", language="ja"),
                waifu_scorer=_FakeScorer("Waifu Scorer V3", 7.0),
                aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 6.0),
                catalog=self.catalog,
                lists=self.lists,
                blocks=self.blocks,
            )

    def test_count_tags_do_not_change_content_tier(self):
        blob = self._write_blob("count.png")
        res = enrich_image(
            EnrichInput(blob_path=blob, source_site="danbooru"),
            tagger=_FakeTagger([
                TagPrediction("2girls", "general", 0.99),
                TagPrediction("general", "rating", 0.95),
            ]),
            captioner=_FakeCaptioner("2girls standing"),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 7.0),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 6.0),
            catalog=self.catalog,
            lists=self.lists,
            blocks=self.blocks,
        )
        self.assertEqual(res.content_tier, "T0")


class CallbackPersistenceTests(EnrichTestCase):
    def test_writes_through_callbacks_when_no_catalog(self):
        good = self._write_blob("cb_good.png", rgb=(30, 60, 90))
        bad = self._write_blob("cb_bad.png", rgb=(90, 60, 30))
        rows: list[dict] = []
        skips: list[dict] = []

        def on_row(row):
            rows.append(dict(row))
            return row["id"]

        job = EnrichJob(
            tagger=_FakeTagger([TagPrediction("1girl", "general", 0.99)]),
            captioner=_FakeCaptioner("1girl, solo"),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 7.1),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 6.3),
            on_row=on_row,
            on_skip=skips.append,
            lists=self.lists,
            blocks=self.blocks,
        )
        r1 = job.process_one(good)
        r2 = job.process_one(good)  # idempotent on sha256 via callback tracker
        self.assertEqual(r1.status, "enriched")
        self.assertEqual(r2.status, "skipped_existing")
        self.assertEqual(len(rows), 1)

        drop_job = EnrichJob(
            tagger=_FakeTagger([TagPrediction("shota", "general", 0.91)]),
            captioner=_FakeCaptioner(),
            waifu_scorer=_FakeScorer("Waifu Scorer V3", 7.1),
            aesthetic_scorer=_FakeScorer("Aesthetic Predictor V2.5", 6.3),
            on_row=on_row,
            on_skip=skips.append,
            lists=self.lists,
            blocks=self.blocks,
        )
        r3 = drop_job.process_one(bad)
        self.assertEqual(r3.status, "dropped")
        self.assertFalse(bad.exists())
        self.assertEqual(len(skips), 1)
        self.assertEqual(skips[0]["rule"], "age")


if __name__ == "__main__":
    unittest.main()
