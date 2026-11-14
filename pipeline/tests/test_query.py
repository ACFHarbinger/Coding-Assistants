"""§6.1.1 tag query parser, compiler, presets, and effective union."""

import tempfile
import unittest
from pathlib import Path

from rogue_play_pipeline.catalog import search as catalog_search
from rogue_play_pipeline.crawl import query
from rogue_play_pipeline.enrich import tagfilter


def small_lists() -> tagfilter.TagFilterLists:
    return tagfilter.lists_from_mapping({
        "version": "test",
        "allowlist": ["1girl", "solo"],
        "hard_deny": ["loli", "shota"],
        "review_tags": ["aged down", "young"],
    })


class ParserTests(unittest.TestCase):
    def test_legacy_string_and_metatags(self):
        q = query.parse_legacy_tags(
            "mature_female large_breasts ~blonde_hair ~yellow_hair -child rating:e")
        self.assertEqual(q.include, ("mature female", "large breasts"))
        self.assertEqual(q.include_or, (("blonde hair", "yellow hair"),))
        self.assertEqual(q.exclude, ("child",))
        self.assertEqual(q.rating, "e")

    def test_mapping_roundtrip(self):
        body = {"include": ["blue_hair"], "include_or": [["blonde_hair"]], "exclude": []}
        q = query.TagQuery.from_mapping(body)
        self.assertEqual(q.include, ("blue hair",))
        self.assertEqual(q.include_or, (("blonde hair",),))


class ValidationTests(unittest.TestCase):
    def test_deny_on_include_rejected(self):
        q = query.TagQuery(("loli",), (), ())
        with self.assertRaises(query.QueryError):
            query.validate_query(q, lists=small_lists())

    def test_bypass_flag_rejected(self):
        with self.assertRaises(query.QueryError):
            query.TagQuery.from_mapping({"include": [], "skip_filters": True})


class EffectiveUnionTests(unittest.TestCase):
    def test_locked_hard_deny_union(self):
        transient = query.TagQuery((), (), ())
        eff = query.effective_query(transient, source="danbooru", lists=small_lists())
        tags = eff.effective_exclude_tags
        self.assertIn("loli", tags)
        self.assertNotIn("aged down", tags)
        job_chip = next((c for c in eff.locked_excludes if c.tag == "loli"), None)
        self.assertIsNotNone(job_chip)
        self.assertTrue(job_chip.locked)

    def test_job_exclude_chip_not_duplicated_as_removable(self):
        transient = query.TagQuery((), (), ("loli",))
        eff = query.effective_query(transient, source="danbooru", lists=small_lists())
        removable = [c for c in eff.locked_excludes if c.tag == "loli" and c.removable]
        self.assertEqual(removable, [])


class DanbooruCompileTests(unittest.TestCase):
    def setUp(self):
        self.sources = {
            "danbooru": {"adapter": "danbooru", "tag_slots": 2},
            "gelbooru": {"adapter": "gelbooru"},
        }

    def test_overflow_to_client_side(self):
        transient = query.TagQuery(
            ("mature female", "large breasts", "blue hair"), (), ())
        eff = query.effective_query(transient, source="danbooru", lists=small_lists())
        compiled = query.compile_query(eff, source="danbooru", sources=self.sources,
                                       lists=small_lists())
        self.assertEqual(len(compiled.sent_native_parts), 2)
        self.assertTrue(compiled.count_upper_bound_only)
        self.assertGreaterEqual(len(compiled.client_side), 1)

    def test_or_group_atomic_not_split(self):
        transient = query.TagQuery(
            ("mature female",),
            (("blonde hair", "yellow hair"),),
            (),
        )
        eff = query.effective_query(transient, source="danbooru", lists=small_lists())
        compiled = query.compile_query(eff, source="danbooru", sources=self.sources,
                                       lists=small_lists())
        sent = compiled.sent
        if "blonde_hair" in sent:
            self.assertIn("~", sent)
            self.assertIn("yellow_hair", sent)
        else:
            kinds = {c.kind for c in compiled.client_side}
            self.assertIn("include_or", kinds)

    def test_review_tags_never_in_sent_excludes(self):
        transient = query.TagQuery((), (), ())
        eff = query.effective_query(transient, source="danbooru", lists=small_lists())
        compiled = query.compile_query(eff, source="danbooru", sources=self.sources,
                                       lists=small_lists())
        self.assertNotIn("-aged_down", compiled.sent)
        self.assertNotIn("-young", compiled.sent)


class CatalogSearchReexportTests(unittest.TestCase):
    def test_catalog_uses_same_module(self):
        self.assertIs(catalog_search.compile_query, query.compile_query)
        self.assertIs(catalog_search.parse_legacy_tags, query.parse_legacy_tags)


class PresetTests(unittest.TestCase):
    def test_example_presets_ship(self):
        presets = query.load_example_presets()
        self.assertIn("mature/large_breasts", presets)
        self.assertIn("blonde designs", presets)
        self.assertIn("blue hair", presets)

    def test_write_and_read_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            hot = Path(tmp)
            q = query.TagQuery(("large breasts",), (), ())
            path = query.write_preset("test/preset", q, hot)
            self.assertTrue(path.is_file())
            query.ensure_example_presets(hot)
            got = query.read_preset("mature/large_breasts", hot)
            self.assertIn("large breasts", got.include)


class MatchAndDropTests(unittest.TestCase):
    def test_transient_match(self):
        q = query.TagQuery(("1girl",), (("blonde hair", "blue hair"),), ("loli",))
        self.assertTrue(query.matches_transient(["1girl", "blue_hair"], q))
        self.assertFalse(query.matches_transient(["1girl", "loli"], q))

    def test_drop_record_shape(self):
        rec = query.drop_record("age", "loli")
        self.assertEqual(rec.rule, "age")
        self.assertEqual(rec.tag, "loli")
        self.assertTrue(rec.observed)


if __name__ == "__main__":
    unittest.main()