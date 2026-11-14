"""crawl/adapters: recorded-shape parsing, auth validation, registry (§6.1)."""

import json
import unittest
import urllib.parse

import crawl_helpers as helpers
from rogue_play_pipeline import config
from rogue_play_pipeline.crawl import adapters
from rogue_play_pipeline.crawl.adapters.base import AdapterError, SecretsError
from rogue_play_pipeline.crawl.adapters.danbooru import DANBOORU
from rogue_play_pipeline.crawl.adapters.gelbooru import GELBOORU

FIXTURES = helpers.FIXTURES


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class DanbooruListingTests(unittest.TestCase):
    def test_page1_posts_are_normalised(self):
        listing = DANBOORU.parse_listing(load("danbooru_page1.json"),
                                         "danbooru.donmai.us")
        self.assertIsNone(listing.site_count)
        self.assertEqual([p.post_id for p in listing.posts],
                         ["1001", "1002", "1003", "1004", "1005", "1006"])
        first = listing.posts[0]
        self.assertEqual(first.tags, ("1girl", "solo", "mature female",
                                      "large breasts", "blue hair", "looking at viewer"))
        self.assertEqual(first.artist_tags, ("artist one",))
        self.assertEqual(first.character_tags, ())
        self.assertEqual(first.score, 55)
        self.assertEqual(first.rating, "g")
        self.assertEqual(first.file_url,
                         "https://cdn.donmai.us/original/aa/11/1001.png")
        self.assertEqual(first.page_url, "https://danbooru.donmai.us/posts/1001")

    def test_character_tags_are_a_first_class_field(self):
        listing = DANBOORU.parse_listing(load("danbooru_page1.json"),
                                         "danbooru.donmai.us")
        third = listing.posts[2]
        self.assertEqual(third.character_tags, ("megumin (konosuba)",))

    def test_missing_file_url_stays_none(self):
        listing = DANBOORU.parse_listing(load("danbooru_nofile_page1.json"),
                                         "danbooru.donmai.us")
        self.assertIsNone(listing.posts[0].file_url)

    def test_non_array_payload_rejected(self):
        with self.assertRaises(AdapterError):
            DANBOORU.parse_listing({"success": False}, "danbooru.donmai.us")
        with self.assertRaises(AdapterError):
            DANBOORU.parse_listing([{"tag_string": "1girl"}], "danbooru.donmai.us")

    def test_listing_url_quotes_and_carries_auth(self):
        url = DANBOORU.listing_url("danbooru.donmai.us",
                                   "mature_female -loli", 2,
                                   {"login": "owner", "api_key": "secret"})
        parts = urllib.parse.urlsplit(url)
        self.assertEqual((parts.scheme, parts.hostname, parts.path),
                         ("https", "danbooru.donmai.us", "/posts.json"))
        query = urllib.parse.parse_qs(parts.query)
        self.assertEqual(query["tags"], ["mature_female -loli"])
        self.assertEqual(query["page"], ["2"])
        self.assertEqual(query["limit"], [str(DANBOORU.page_size)])
        self.assertEqual(query["login"], ["owner"])
        self.assertEqual(query["api_key"], ["secret"])

    def test_auth_pair_rules(self):
        self.assertEqual(DANBOORU.validate_auth(
            {"login": "a", "api_key": "b"}, source="danbooru"),
            {"login": "a", "api_key": "b"})
        self.assertEqual(DANBOORU.validate_auth({}, source="danbooru"), {})
        with self.assertRaises(SecretsError):
            DANBOORU.validate_auth({"api_key": "b"}, source="danbooru")
        with self.assertRaises(SecretsError):
            DANBOORU.validate_auth({"login": "a", "api_key": "b", "extra": "x"},
                                   source="danbooru")
        try:
            DANBOORU.validate_auth({"api_key": "topsecret"}, source="danbooru")
        except SecretsError as exc:
            self.assertNotIn("topsecret", str(exc))
        else:
            self.fail("expected SecretsError")


class GelbooruListingTests(unittest.TestCase):
    def test_page1_posts_and_site_count(self):
        listing = GELBOORU.parse_listing(load("gelbooru_page1.json"), "gelbooru.com")
        self.assertEqual(listing.site_count, 9)
        self.assertEqual([p.post_id for p in listing.posts], ["2001", "2002"])
        first = listing.posts[0]
        self.assertEqual(first.tags, ("1girl", "solo", "mature female", "smile",
                                      "looking at viewer", "highres", "artist one"))
        self.assertEqual(first.character_tags, ())  # DAPI JSON has no categories
        self.assertEqual(first.artist_tags, ())  # owner is the uploader, not the artist
        self.assertEqual(first.score, 40)
        self.assertEqual(first.rating, "g")
        self.assertEqual(first.file_url, "https://img3.gelbooru.com/images/20/01/2001.jpg")
        self.assertEqual(first.page_url,
                         "https://gelbooru.com/index.php?page=post&s=view&id=2001")

    def test_empty_result_variants(self):
        for doc in (load("gelbooru_empty.json"),
                    {"@attributes": {"count": 0}},
                    {"@attributes": {"count": 0}, "post": []}):
            listing = GELBOORU.parse_listing(doc, "gelbooru.com")
            self.assertEqual(listing.posts, ())
            self.assertEqual(listing.site_count, 0)

    def test_single_post_object_wrapped(self):
        doc = load("rule34_page1.json")
        single = {"@attributes": {"count": 1}, "post": doc[0]}
        listing = GELBOORU.parse_listing(single, "rule34.xxx")
        self.assertEqual([p.post_id for p in listing.posts], ["3001"])
        self.assertEqual(listing.posts[0].rating, "e")

    def test_array_sources_and_empty_array_have_no_invented_site_total(self):
        for filename, host, ratings in (("rule34_page1.json", "rule34.xxx", ["e"]),
                                        ("safebooru_page1.json", "safebooru.org", ["g", "q"])):
            with self.subTest(source=host):
                listing = GELBOORU.parse_listing(load(filename), host)
                self.assertIsNone(listing.site_count)
                self.assertEqual([p.rating for p in listing.posts], ratings)
        empty = GELBOORU.parse_listing([], "safebooru.org")
        self.assertEqual(empty.posts, ())
        self.assertIsNone(empty.site_count)

    def test_full_rating_vocabulary_and_unknown_ratings(self):
        for raw, expected in (("general", "g"), ("safe", "s"), ("sensitive", "s"),
                              ("questionable", "q"), (" Explicit ", "e"),
                              ("g", "g"), ("s", "s"), ("q", "q"), ("e", "e"),
                              (None, ""), ("unrated", "unrated")):
            with self.subTest(rating=raw):
                listing = GELBOORU.parse_listing({"post": [{"id": 1, "rating": raw}]}, "gelbooru.com")
                self.assertEqual(listing.posts[0].rating, expected)

    def test_invalid_payload_or_array_entries_rejected(self):
        for doc in (None, "error", 1, [None], ["bad post"]):
            with self.subTest(doc=doc), self.assertRaises(AdapterError):
                GELBOORU.parse_listing(doc, "gelbooru.com")

    def test_listing_url_dapi_shape(self):
        url = GELBOORU.listing_url("gelbooru.com", "1girl solo", 3,
                                   {"api_key": "k", "user_id": "7"})
        parts = urllib.parse.urlsplit(url)
        self.assertEqual((parts.scheme, parts.hostname, parts.path),
                         ("https", "gelbooru.com", "/index.php"))
        query = urllib.parse.parse_qs(parts.query)
        self.assertEqual(query["page"], ["dapi"])
        self.assertEqual(query["s"], ["post"])
        self.assertEqual(query["q"], ["index"])
        self.assertEqual(query["json"], ["1"])
        self.assertEqual(query["tags"], ["1girl solo"])
        self.assertEqual(query["pid"], ["2"])  # page is 1-based, pid 0-based
        self.assertEqual(query["api_key"], ["k"])
        self.assertEqual(query["user_id"], ["7"])

    def test_auth_rules(self):
        self.assertEqual(GELBOORU.validate_auth({"api_key": "k", "user_id": "7"},
                                                source="rule34"),
                         {"api_key": "k", "user_id": "7"})
        self.assertEqual(GELBOORU.validate_auth({"api_key": "k", "user_name": "n"},
                                                source="gelbooru"),
                         {"api_key": "k", "user_name": "n"})
        self.assertEqual(GELBOORU.validate_auth({}, source="safebooru"), {})
        with self.assertRaises(SecretsError):
            GELBOORU.validate_auth({"api_key": "k"}, source="gelbooru")
        with self.assertRaises(SecretsError):
            GELBOORU.validate_auth({"user_id": "7"}, source="gelbooru")


class RegistryTests(unittest.TestCase):
    def test_family_resolution_from_real_sources_yaml(self):
        sources = config.load_sources()
        self.assertIs(adapters.adapter_for("danbooru", sources), DANBOORU)
        self.assertIs(adapters.adapter_for("gelbooru", sources), GELBOORU)
        self.assertIs(adapters.adapter_for("safebooru", sources), GELBOORU)
        self.assertIs(adapters.adapter_for("rule34", sources), GELBOORU)

    def test_unknown_and_unimplemented_sources(self):
        sources = helpers.booru_sources()
        with self.assertRaises(adapters.UnimplementedAdapterError):
            adapters.adapter_for("notasite", sources)
        with self.assertRaises(adapters.UnimplementedAdapterError) as ctx:
            adapters.adapter_for("pixiv", sources)
        self.assertIn("not implemented", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
