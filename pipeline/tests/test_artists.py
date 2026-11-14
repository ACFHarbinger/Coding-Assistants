"""§10.3 artist filter: loader, exact matching, pass-rate metrics."""

import unittest

from rogue_play_pipeline.enrich import artists, metrics, tagfilter


def make_lists() -> tagfilter.TagFilterLists:
    return tagfilter.lists_from_mapping({
        "version": "test",
        "allowlist": ["1girl", "solo", "girl"],
        "hard_deny": ["loli"],
        "review_tags": ["young"],
    })


def make_block(lists: tagfilter.TagFilterLists, **overrides) -> artists.ArtistBlockList:
    doc = {
        "version": "test",
        "pass_rate": {"age_sfw_alarm_threshold": 0.9, "style_keep_alarm_threshold": 0.9},
        "booru_artists": [{"tag": "shadman", "state": "active", "reason": "excluded style"}],
        "accounts": [{"site": "reddit", "id": "bad_artist", "state": "active", "reason": "id block"}],
    }
    doc.update(overrides)
    return artists.artists_from_mapping(doc, lists)


class LoaderTests(unittest.TestCase):
    def test_shipped_yaml_loads(self):
        block = artists.load_artist_block(lists=make_lists())
        self.assertEqual(block.version, "2")
        self.assertAlmostEqual(block.pass_rate.age_sfw_alarm, 0.9)
        self.assertAlmostEqual(block.pass_rate.style_keep_alarm, 0.9)
        self.assertEqual(block.booru_artists, ())
        self.assertEqual(block.accounts, ())

    def test_allowlisted_tag_rejected(self):
        lists = make_lists()
        with self.assertRaises(artists.ArtistBlockError):
            make_block(lists, booru_artists=[{"tag": "1girl", "state": "active"}])
        with self.assertRaises(artists.ArtistBlockError):
            make_block(lists, accounts=[{"site": "reddit", "id": "solo", "state": "active"}])

    def test_unknown_site_rejected(self):
        lists = make_lists()
        with self.assertRaises(artists.ArtistBlockError):
            make_block(lists, accounts=[{"site": "twitter", "id": "x", "state": "active"}])


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.lists = make_lists()
        self.block = make_block(self.lists)

    def test_disabled_is_noop(self):
        decision = artists.screen_style(
            enabled=False,
            site_artist_tags=["shadman"],
            artists=self.block,
        )
        self.assertFalse(decision.enabled)
        self.assertFalse(decision.dropped)
        self.assertEqual(decision.artist_hits, ())

    def test_booru_artist_drops_when_enabled(self):
        decision = artists.screen_style(
            enabled=True,
            site_artist_tags=["shadman", "1girl"],
            artists=self.block,
        )
        self.assertTrue(decision.dropped)
        self.assertEqual(len(decision.artist_hits), 1)
        self.assertEqual(decision.artist_hits[0].match, "shadman")

    def test_inactive_entry_does_not_fire(self):
        block = make_block(
            self.lists,
            booru_artists=[{"tag": "shadman", "state": "needs_review", "reason": "pending"}],
        )
        decision = artists.screen_style(enabled=True, site_artist_tags=["shadman"], artists=block)
        self.assertFalse(decision.dropped)

    def test_account_id_match(self):
        decision = artists.screen_style(
            enabled=True,
            account_site="reddit",
            account_id="bad_artist",
            artists=self.block,
        )
        self.assertTrue(decision.dropped)
        self.assertEqual(decision.artist_hits[0].match, "reddit/bad artist")

    def test_tagfilter_still_independent(self):
        decision = tagfilter.screen(["1girl", "loli"], self.lists)
        self.assertTrue(decision.dropped)


class ExactListOnlyTests(unittest.TestCase):
    def test_extra_settings_are_refused(self):
        # Owner decision 2026-11-14: §10.3 is an exact artist list and nothing else.
        with self.assertRaises(artists.ArtistBlockError) as ctx:
            make_block(make_lists(), extra_settings={"threshold": 0.5})
        self.assertIn("exact", str(ctx.exception))
        for name in dir(artists):
            self.assertNotIn("probe", name.lower(), name)
            self.assertNotIn("classif", name.lower(), name)


class PassRateTests(unittest.TestCase):
    def test_alarm_at_ninety_percent(self):
        report = metrics.PassRateReport.compute("age", 89, 100, 0.9)
        self.assertAlmostEqual(report.rate, 0.89)
        self.assertTrue(report.alarm)
        ok = metrics.PassRateReport.compute("age", 90, 100, 0.9)
        self.assertFalse(ok.alarm)

    def test_empty_sample_no_alarm(self):
        report = metrics.PassRateReport.compute("style", 0, 0, 0.9)
        self.assertIsNone(report.rate)
        self.assertFalse(report.alarm)

    def test_thresholds_from_shipped_file(self):
        block = artists.load_artist_block(lists=make_lists())
        self.assertAlmostEqual(block.pass_rate.age_sfw_alarm, 0.9)
        self.assertAlmostEqual(block.pass_rate.style_keep_alarm, 0.9)


class SkipLogTests(unittest.TestCase):
    def test_skip_log_shape(self):
        block = make_block(make_lists())
        decision = artists.screen_style(enabled=True, site_artist_tags=["shadman"], artists=block)
        row = artists.skip_log_entry(decision, source="danbooru", post_ref="123", stage="crawl")
        self.assertEqual(row["rule"], "style_artist")
        self.assertNotIn("path", row)
        self.assertNotIn("sha256", row)


if __name__ == "__main__":
    unittest.main()