"""§10.4 character block list: loader invariants, layers 1–2, review rules, start gate."""

import unittest

from rogue_play_pipeline import config
from rogue_play_pipeline.enrich import characters, tagfilter


def make_lists() -> tagfilter.TagFilterLists:
    return tagfilter.lists_from_mapping({
        "version": "test",
        "allowlist": ["1girl", "solo"],
        "hard_deny": ["loli", "shota"],
        "review_tags": ["aged_down", "young"],
    })


def make_blocks(lists: tagfilter.TagFilterLists, **overrides) -> characters.CharacterBlockList:
    doc = {
        "version": "test",
        "default_wd_threshold": 0.5,
        "blocks": [
            {"tag": "megumin_(konosuba)", "state": "active", "reason": "minor",
             "scopes": [], "aliases": []},
        ],
        "review_rules": [
            {"tag": "anya_(spy_x_family)", "state": "active", "reason": "ages up"},
        ],
        "requires_active": [],
    }
    doc.update(overrides)
    return characters.blocks_from_mapping(doc, lists)


class LoaderTests(unittest.TestCase):
    def test_shipped_seed_loads(self):
        blocks = characters.load_character_blocks(lists=make_lists())
        self.assertEqual(blocks.version, "2")
        self.assertEqual(blocks.default_wd_threshold, 0.5)
        self.assertEqual([b.tag for b in blocks.blocks], ["megumin (konosuba)"])
        self.assertEqual(blocks.blocks[0].state, "active")
        self.assertEqual([r.tag for r in blocks.review_rules],
                         ["anya (spy x family)", "toujou koneko", "kamado nezuko"])
        self.assertEqual(len(blocks.requires_active), 1)
        row = blocks.requires_active[0]
        self.assertEqual((row.source, row.subreddit, row.tags),
                         ("reddit", "konosubansfw", ("megumin (konosuba)",)))

    def test_allowlisted_tag_rejected_as_entry(self):
        lists = make_lists()
        for bad in ({"tag": "1girl", "state": "active"},
                    {"tag": "megumin_(konosuba)", "state": "active", "aliases": ["solo"]}):
            with self.assertRaises(characters.CharacterBlockError):
                make_blocks(lists, blocks=[bad])
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, review_rules=[{"tag": "1girl", "state": "active"}])

    def test_unknown_keys_rejected(self):
        lists = make_lists()
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, blocks=[{"tag": "megumin_(konosuba)", "state": "active",
                                        "alias": ["megumin"]}])  # typo, not aliases
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, blocks=[{"tag": "megumin_(konosuba)", "state": "active",
                                        "scopes": [{"subreddit": "KonoSubaNSFW"}]}])

    def test_bad_state_and_threshold_rejected(self):
        lists = make_lists()
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, blocks=[{"tag": "megumin_(konosuba)", "state": "dropped"}])
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, blocks=[{"tag": "megumin_(konosuba)", "state": "active",
                                        "wd_threshold": 0}])
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, default_wd_threshold=2)

    def test_duplicate_and_colliding_tags_rejected(self):
        lists = make_lists()
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, blocks=[
                {"tag": "megumin_(konosuba)", "state": "active"},
                {"tag": "megumin_(konosuba)", "state": "needs_review"},
            ])
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, blocks=[
                {"tag": "megumin_(konosuba)", "state": "active"},
                {"tag": "chomusuke_(konosuba)", "state": "active",
                 "aliases": ["megumin_(konosuba)"]},
            ])
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, review_rules=[
                {"tag": "megumin_(konosuba)", "state": "active"}])

    def test_requires_active_must_reference_an_entry(self):
        lists = make_lists()
        with self.assertRaises(characters.CharacterBlockError):
            make_blocks(lists, requires_active=[
                {"source": "reddit", "subreddit": "KonoSubaNSFW", "tags": ["aqua_(konosuba)"]}])
        blocks = make_blocks(lists, requires_active=[
            {"source": "reddit", "subreddit": "KonoSubaNSFW", "tags": ["megumin_(konosuba)"]}])
        self.assertEqual(blocks.requires_active[0].tags, ("megumin (konosuba)",))


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.lists = make_lists()
        self.blocks = make_blocks(self.lists)

    def screen(self, site, wd=None, source="danbooru", subreddit=None, blocks=None):
        return characters.screen_characters(site, wd, source, subreddit,
                                            blocks=blocks or self.blocks, lists=self.lists)

    def test_megumin_dropped_once_active(self):
        decision = self.screen(["megumin_(konosuba)", "1girl", "solo"])
        self.assertTrue(decision.dropped)
        self.assertFalse(decision.needs_adult_review)
        self.assertEqual(len(decision.block_hits), 1)
        hit = decision.block_hits[0]
        self.assertEqual((hit.tag, hit.entry, hit.layer),
                         ("megumin (konosuba)", "megumin (konosuba)", characters.LAYER_SITE))
        self.assertIsNone(hit.confidence)
        self.assertEqual(hit.reason, "minor")

    def test_megumin_not_dropped_before_active(self):
        pending = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "needs_review", "reason": "minor"}])
        decision = self.screen(["megumin_(konosuba)", "1girl"], blocks=pending)
        self.assertTrue(decision.passed)
        self.assertFalse(decision.needs_adult_review)
        self.assertEqual(decision.block_hits, ())

    def test_shipped_seed_fires_once_active(self):
        # Owner accepted the seed on 2026-11-14 (character_block.yaml v2): it is active.
        decision = characters.screen_characters(["megumin_(konosuba)"], None, "danbooru")
        self.assertFalse(decision.passed)
        self.assertTrue(characters.screen_characters(["darkness_(konosuba)"], None, "danbooru").passed)

    def test_clean_darkness_kept(self):
        decision = self.screen(["darkness_(konosuba)", "1girl", "solo"])
        self.assertTrue(decision.passed)
        self.assertEqual(decision.block_hits, ())
        self.assertEqual(decision.review_hits, ())

    def test_review_rule_routes_to_review(self):
        decision = self.screen(["anya_(spy_x_family)", "1girl"])
        self.assertTrue(decision.passed)
        self.assertTrue(decision.needs_adult_review)
        self.assertEqual(decision.review_hits, ("anya (spy x family)",))

    def test_review_rule_inactive_does_not_fire(self):
        blocks = make_blocks(self.lists, review_rules=[
            {"tag": "anya_(spy_x_family)", "state": "needs_review", "reason": "ages up"}])
        decision = self.screen(["anya_(spy_x_family)", "1girl"], blocks=blocks)
        self.assertFalse(decision.needs_adult_review)

    def test_loli_on_review_rule_post_still_drops(self):
        decision = self.screen(["anya_(spy_x_family)", "loli", "1girl"])
        self.assertTrue(decision.dropped)
        self.assertEqual(decision.hard_deny_hits, ("loli",))
        self.assertFalse(decision.needs_adult_review)  # a hard deny wins over the review rule

    def test_wd_layer_threshold(self):
        decision = self.screen(["1girl"], {"megumin_(konosuba)": 0.9})
        self.assertTrue(decision.dropped)
        hit = decision.block_hits[0]
        self.assertEqual(hit.layer, characters.LAYER_WD)
        self.assertEqual(hit.confidence, 0.9)
        self.assertTrue(self.screen(["1girl"], {"megumin_(konosuba)": 0.4}).passed)

    def test_wd_per_entry_override(self):
        blocks = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "active", "wd_threshold": 0.3}])
        decision = self.screen(["1girl"], {"megumin_(konosuba)": 0.4}, blocks=blocks)
        self.assertTrue(decision.dropped)

    def test_scopes(self):
        blocks = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "active",
             "scopes": [{"source": "reddit", "subreddit": "KonoSubaNSFW"}]}])
        self.assertTrue(self.screen(["megumin_(konosuba)"], source="reddit",
                                    subreddit="KonoSubaNSFW", blocks=blocks).dropped)
        self.assertTrue(self.screen(["megumin_(konosuba)"], source="reddit",
                                    subreddit="awwnime", blocks=blocks).passed)
        self.assertTrue(self.screen(["megumin_(konosuba)"], source="danbooru",
                                    blocks=blocks).passed)
        unscoped = make_blocks(self.lists)
        self.assertTrue(self.screen(["megumin_(konosuba)"], source="danbooru",
                                    blocks=unscoped).dropped)

    def test_alias_fires_and_reports_canonical_entry(self):
        blocks = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "active", "aliases": ["megumin_konosuba"]}])
        decision = self.screen(["megumin_konosuba"], blocks=blocks)
        self.assertTrue(decision.dropped)
        self.assertEqual(decision.block_hits[0].entry, "megumin (konosuba)")
        self.assertEqual(decision.block_hits[0].tag, "megumin konosuba")

    def test_bad_wd_confidence_rejected(self):
        with self.assertRaises(characters.CharacterBlockError):
            self.screen(["1girl"], {"megumin_(konosuba)": "high"})


class StartableTests(unittest.TestCase):
    def setUp(self):
        self.lists = make_lists()
        self.sources = config.load_sources()
        self.sources["reddit"]["categories"]["ecchi_hentai_anime"] = ["KonoSubaNSFW"]
        self.requires = [{"source": "reddit", "subreddit": "KonoSubaNSFW",
                          "tags": ["megumin_(konosuba)"]}]

    def startable(self, blocks, **kwargs):
        return characters.startable(self.sources, "reddit", "ecchi_hentai_anime",
                                    blocks=blocks, lists=self.lists, **kwargs)

    def test_requires_active_gates_until_entry_active(self):
        pending = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "needs_review"}],
            requires_active=self.requires)
        ok, reason = self.startable(pending)
        self.assertFalse(ok)
        self.assertIn("megumin (konosuba)", reason)
        self.assertIn("not active", reason)
        active = make_blocks(self.lists, requires_active=self.requires)
        self.assertEqual(self.startable(active), (True, "ok"))

    def test_other_subreddit_not_gated(self):
        pending = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "needs_review"}],
            requires_active=self.requires)
        self.assertEqual(self.startable(pending, subreddit="awwnime"), (True, "ok"))

    def test_unknown_subreddit_gated(self):
        pending = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "needs_review"}],
            requires_active=self.requires)
        sources = dict(self.sources)
        del sources["reddit"]["categories"]  # no category list to resolve
        ok, reason = characters.startable(sources, "reddit", blocks=pending,
                                          lists=self.lists)
        self.assertFalse(ok)
        self.assertIn("not active", reason)

    def test_category_list_resolves_subreddits(self):
        pending = make_blocks(self.lists, blocks=[
            {"tag": "megumin_(konosuba)", "state": "needs_review"}],
            requires_active=self.requires)
        ok, _ = self.startable(pending)  # category lists KonoSubaNSFW
        self.assertFalse(ok)
        self.sources["reddit"]["categories"]["ecchi_hentai_anime"] = ["awwnime"]
        self.assertEqual(self.startable(pending), (True, "ok"))

    def test_base_config_check_runs_first(self):
        ok, reason = characters.startable(self.sources, "4chan", blocks=make_blocks(self.lists),
                                          lists=self.lists)
        self.assertFalse(ok)
        self.assertIn("not an allowlisted source", reason)


class SiglipStubTests(unittest.TestCase):
    def test_stub_names_owner_decision(self):
        with self.assertRaises(NotImplementedError) as ctx:
            characters.screen_siglip()
        self.assertIn("§13 item 3", str(ctx.exception))


class SkipLogTests(unittest.TestCase):
    def setUp(self):
        self.lists = make_lists()
        self.blocks = make_blocks(self.lists)

    def test_block_drop_logs_entry_and_source_only(self):
        decision = characters.screen_characters(["megumin_(konosuba)"], None, "danbooru",
                                                blocks=self.blocks, lists=self.lists)
        entry = characters.skip_log_entry(decision, source="danbooru", post_ref="post 1",
                                          stage="crawl")
        self.assertEqual(entry["rule"], "character_block")
        self.assertEqual(entry["tags"], ["megumin (konosuba)"])
        self.assertEqual(entry["source"], "danbooru")
        for forbidden in ("path", "hash", "thumbnail", "pixels"):
            self.assertNotIn(forbidden, entry)

    def test_hard_drop_logs_age_rule(self):
        decision = characters.screen_characters(["loli"], None, "danbooru",
                                                blocks=self.blocks, lists=self.lists)
        entry = characters.skip_log_entry(decision, source="danbooru", post_ref="post 2",
                                          stage="enrich")
        self.assertEqual(entry["rule"], "age")
        self.assertEqual(entry["tags"], ["loli"])

    def test_not_dropped_raises(self):
        decision = characters.screen_characters(["1girl"], None, "danbooru",
                                                blocks=self.blocks, lists=self.lists)
        with self.assertRaises(ValueError):
            characters.skip_log_entry(decision, source="danbooru", post_ref="post 3",
                                      stage="crawl")


if __name__ == "__main__":
    unittest.main()
