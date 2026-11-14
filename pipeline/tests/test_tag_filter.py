"""§10.2 regression: allowlist never blocks, deny positives are caught, SFW pass rate ≥ 90 %."""

import json
import tempfile
import unittest
from pathlib import Path

from rogue_play_pipeline import CONFIG_DIR, MODELS_LOCK
from rogue_play_pipeline.enrich import tagfilter

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "booru_tags.json"


def load_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class NormalisationTests(unittest.TestCase):
    def test_fold_matches_check_dataset(self):
        self.assertEqual(tagfilter.normalize_tag("  Oppai_Loli "), "oppai loli")
        self.assertEqual(tagfilter.normalize_tag("onee-shota"), "onee-shota")
        self.assertEqual(tagfilter.normalize_tag("a__b   c"), "a b c")

    def test_parse_keeps_prose_as_one_token(self):
        self.assertEqual(tagfilter.parse_tag_list("a young woman, 1girl\n solo,,"),
                         ["a young woman", "1girl", "solo"])


class ListLoadingTests(unittest.TestCase):
    def test_shipped_lists_load_and_validate(self):
        lists = tagfilter.load_lists()
        self.assertEqual(lists.version, "1")
        self.assertIn("1girl", lists.allowlist)
        self.assertIn("loli", lists.hard_deny)
        self.assertIn("aged down", lists.review_tags)
        self.assertIn("young", lists.hard_deny_for("e621"))
        self.assertNotIn("young", lists.hard_deny)

    def test_allowlisted_tag_on_deny_is_rejected(self):
        for field in ("hard_deny", "review_tags"):
            doc = {"version": 1, "allowlist": ["1girl"], "hard_deny": ["loli"], "review_tags": []}
            doc[field] = doc[field] + ["1girl"]
            with self.assertRaises(tagfilter.TagFilterError):
                tagfilter.lists_from_mapping(doc)
        doc = {"version": 1, "allowlist": ["girl"], "hard_deny": ["loli"],
               "source_overrides": {"e621": {"hard_deny": ["GIRL"]}}}
        with self.assertRaises(tagfilter.TagFilterError):
            tagfilter.lists_from_mapping(doc)

    def test_version_required(self):
        with self.assertRaises(tagfilter.TagFilterError):
            tagfilter.lists_from_mapping({"allowlist": ["1girl"], "hard_deny": ["loli"]})

    def test_lock_deny_tags_are_a_subset(self):
        # The LoRA training-tag screen and the pipeline cannot drift apart.
        lists = tagfilter.load_lists()
        self.assertTrue(MODELS_LOCK.is_file())
        self.assertEqual(tagfilter.lock_drift(lists), frozenset())


class ScreeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lists = tagfilter.load_lists()
        cls.fx = load_fixture()

    def test_every_allowlisted_tag_passes_alone(self):
        for tag in self.lists.allowlist:
            decision = tagfilter.screen([tag], self.lists)
            self.assertTrue(decision.passed, tag)
            self.assertEqual(decision.review_hits, (), tag)

    def test_sfw_fixture_pass_rate_at_least_90_percent(self):
        samples = [tagfilter.parse_tag_list(s) for s in self.fx["sfw"]]
        rate = tagfilter.pass_rate(samples, self.lists)
        self.assertGreaterEqual(rate, 0.9, tagfilter.blocking_tags(samples, self.lists))
        # Today the normal SFW fixture passes in full; a lower rate is a defect.
        self.assertEqual(tagfilter.blocking_tags(samples, self.lists), [])

    def test_adult_t2_fixture_passes(self):
        for sample in self.fx["adult_t2"]:
            self.assertTrue(tagfilter.screen_caption(sample, self.lists).passed, sample)

    def test_every_deny_positive_is_caught(self):
        for sample in self.fx["deny_positives"]:
            decision = tagfilter.screen_caption(sample, self.lists)
            self.assertTrue(decision.dropped, sample)
            self.assertFalse(decision.needs_review, sample)
            self.assertTrue(set(decision.hard_hits) <= self.lists.hard_deny)

    def test_every_default_deny_tag_fires_on_its_own(self):
        for tag in self.lists.hard_deny:
            self.assertTrue(tagfilter.screen([tag, "1girl"], self.lists).dropped, tag)

    def test_allowlisted_tags_never_appear_as_blockers(self):
        everything = [tagfilter.parse_tag_list(s) for s in
                      self.fx["sfw"] + self.fx["adult_t2"] + self.fx["deny_positives"]]
        blockers = {tag for tag, _ in tagfilter.blocking_tags(everything, self.lists)}
        self.assertEqual(blockers & self.lists.allowlist, set())

    def test_review_tags_route_to_review_not_drop(self):
        for sample in self.fx["review"]:
            decision = tagfilter.screen_caption(sample, self.lists)
            self.assertTrue(decision.passed, sample)
            self.assertTrue(decision.needs_review, sample)

    def test_hard_deny_wins_over_review(self):
        decision = tagfilter.screen(["1girl", "aged_down", "loli"], self.lists)
        self.assertTrue(decision.dropped)
        self.assertFalse(decision.needs_review)
        self.assertEqual(decision.review_hits, ("aged down",))

    def test_exact_match_only(self):
        self.assertTrue(tagfilter.screen(["lolita_fashion"], self.lists).passed)
        self.assertTrue(tagfilter.screen(["childhood_friend"], self.lists).passed)
        self.assertTrue(tagfilter.screen(["kindergarten_teacher"], self.lists).passed)
        self.assertTrue(tagfilter.screen(["babydoll"], self.lists).passed)

    def test_prose_is_never_word_scanned(self):
        for case in self.fx["prose"]:
            decision = tagfilter.screen_caption(case["caption"], self.lists)
            self.assertEqual(decision.dropped, case["expect"] == "drop", case)

    def test_source_override_only_on_that_source(self):
        self.assertTrue(tagfilter.screen(["young", "1girl"], self.lists).needs_review)
        self.assertTrue(tagfilter.screen(["young", "1girl"], self.lists, source="e621").dropped)
        self.assertTrue(tagfilter.screen(["young", "1girl"], self.lists, source="danbooru").passed)

    def test_skip_log_has_reason_and_source_only(self):
        decision = tagfilter.screen(["1girl", "loli"], self.lists)
        entry = tagfilter.skip_log_entry(decision, source="danbooru", post_ref="posts/1",
                                         stage="pre-download", job_id="j1")
        self.assertEqual(set(entry), {"rule", "tags", "list_version", "source", "post_ref",
                                      "stage", "job_id"})
        self.assertEqual(entry["tags"], ["loli"])
        with self.assertRaises(ValueError):
            tagfilter.skip_log_entry(tagfilter.screen(["1girl"], self.lists), source="x",
                                     post_ref="y", stage="z")


class CustomListTests(unittest.TestCase):
    def test_lists_come_from_the_file(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "tag_filter.yaml"
            path.write_text("version: 7\nallowlist: [1girl]\nhard_deny: [indigo]\nreview_tags: []\n",
                            encoding="utf-8")
            lists = tagfilter.load_lists(path)
            self.assertEqual(lists.version, "7")
            self.assertTrue(tagfilter.screen(["indigo"], lists).dropped)
            self.assertTrue(tagfilter.screen(["loli"], lists).passed)
            self.assertTrue(tagfilter.lock_drift(lists))  # the real lock is not covered

    def test_shipped_file_is_where_the_plan_says(self):
        self.assertEqual(tagfilter.DEFAULT_PATH, CONFIG_DIR / "tag_filter.yaml")
        self.assertTrue(tagfilter.DEFAULT_PATH.is_file())


if __name__ == "__main__":
    unittest.main()
