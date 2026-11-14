"""Regression coverage for query semantics and permanent overflow attribution."""

import unittest
from dataclasses import replace

from rogue_play_pipeline.crawl import query
from rogue_play_pipeline.enrich import artists, tagfilter


class QueryReviewTests(unittest.TestCase):
    def setUp(self):
        self.lists = tagfilter.lists_from_mapping({
            "version": "test", "allowlist": ["1girl"],
            "hard_deny": ["loli"], "review_tags": ["young"],
        })
        self.sources = {
            "danbooru": {"adapter": "danbooru", "tag_slots": 2},
            "other": {"adapter": "unknown", "tag_slots": 32},
        }

    def compile(self, text, source="danbooru", **kwargs):
        effective = query.effective_query(query.parse_legacy_tags(text), source=source,
                                          lists=self.lists, **kwargs)
        return query.compile_query(effective, source=source, sources=self.sources, lists=self.lists)

    def test_or_arms_consume_individual_slots_and_overflow_atomically(self):
        compiled = self.compile("solo ~blonde_hair ~yellow_hair")
        self.assertEqual(compiled.sent, "solo -loli")
        # The active §10.4 Megumin block (seed accepted 2026-11-14) overflows client-side.
        self.assertEqual([(c.text, c.kind) for c in compiled.client_side],
                         [("blonde hair OR yellow hair", "include_or"),
                          ("megumin (konosuba)", "exclude")])
        self.assertTrue(compiled.count_upper_bound_only)

    def test_danbooru_or_uses_native_prefixes(self):
        compiled = self.compile("~blonde_hair ~yellow_hair")
        self.assertEqual(compiled.sent, "~blonde_hair ~yellow_hair")
        self.assertFalse(any(c.kind == "include_or" for c in compiled.client_side))

    def test_unknown_adapter_keeps_or_client_side(self):
        compiled = self.compile("~blonde_hair ~yellow_hair", "other")
        self.assertEqual(compiled.sent, "-loli -megumin_(konosuba)")
        self.assertEqual(compiled.client_side[0].kind, "include_or")

    def test_separate_or_groups_do_not_merge_in_native_query(self):
        self.sources["danbooru"]["tag_slots"] = 10
        compiled = self.compile("~blonde_hair ~yellow_hair solo ~smile ~grin")
        self.assertIn("~blonde_hair ~yellow_hair", compiled.sent)
        self.assertNotIn("~smile", compiled.sent)
        self.assertIn("smile OR grin", [c.text for c in compiled.client_side])

    def test_documented_infix_or_and_independent_groups(self):
        parsed = query.parse_legacy_tags("solo blonde_hair OR yellow_hair smile OR grin -hat")
        self.assertEqual(parsed.include, ("solo",))
        self.assertEqual(parsed.include_or, (("blonde hair", "yellow hair"), ("smile", "grin")))
        self.assertTrue(query.matches_transient(["solo", "yellow_hair", "grin"], parsed))
        self.assertFalse(query.matches_transient(["solo", "yellow_hair"], parsed))
        self.assertFalse(query.matches_transient(["solo", "yellow_hair", "grin", "hat"], parsed))
        chained = query.parse_legacy_tags("red OR blue OR green")
        self.assertEqual(chained.include_or, (("red", "blue", "green"),))

    def test_malformed_or_is_rejected(self):
        for text in ("OR blonde_hair", "blonde_hair OR", "a OR OR b", "a OR -b", "a OR artist:b"):
            with self.subTest(text=text), self.assertRaises(query.QueryError):
                query.parse_legacy_tags(text)

    def test_source_and_artist_compile_or_remain_explicit_metadata_clauses(self):
        self.sources["danbooru"]["tag_slots"] = 10
        native = self.compile("source:danbooru artist:example_artist")
        self.assertIn("example_artist", native.sent.split())
        self.assertNotIn("source:danbooru", native.sent)
        self.assertIn("source:danbooru", [c.text for c in native.client_side if c.kind == "metatag"])
        fallback = self.compile("source:danbooru artist:example_artist", "other")
        self.assertTrue({"source:danbooru", "artist:example artist"}.issubset(
            {c.text for c in fallback.client_side if c.kind == "metatag"}))
        self.assertTrue(fallback.count_upper_bound_only)
        self.sources["danbooru"]["tag_slots"] = 2
        overflow = self.compile("solo blue_hair artist:example_artist")
        self.assertIn("artist:example artist", [c.text for c in overflow.client_side])

    def test_metadata_matching_requires_exact_source_and_artist(self):
        parsed = query.parse_legacy_tags("solo source:danbooru artist:example_artist")
        self.assertFalse(query.matches_transient(["solo"], parsed))
        self.assertTrue(query.matches_transient(["solo"], parsed, source="danbooru", artist="Example_Artist"))
        self.assertTrue(query.matches_transient(["solo"], parsed, source="danbooru",
                                                artist=["other", "example_artist"]))
        self.assertFalse(query.matches_transient(["solo"], parsed, source="gelbooru", artist="example_artist"))
        self.assertFalse(query.matches_transient(["solo"], parsed, source="danbooru", artist="example_artist_extra"))
        self.assertFalse(query.matches_transient(["solo"], parsed, source="danbooru"))

    def test_style_artist_overflow_preserves_permanent_chip(self):
        block = replace(artists.load_artist_block(lists=self.lists), booru_artists=(
            artists.BooruArtist("blocked artist", "active", "owner exclusion"),))
        compiled = self.compile("solo blue_hair -blocked_artist", style_filter=True, artist_block=block)
        clause, = [c for c in compiled.client_side if c.text == "blocked artist"]
        self.assertEqual((clause.badge, clause.locked, clause.kind), ("style-artist", True, "exclude"))


if __name__ == "__main__":
    unittest.main()
