"""crawl/job: query compile, paging, the pre-download chain, guard and caps."""

import dataclasses
import hashlib
import json
import tempfile
import unittest
import urllib.parse
from pathlib import Path

import crawl_helpers as helpers
from rogue_play_pipeline import config
from rogue_play_pipeline.crawl import adapters
from rogue_play_pipeline.crawl import job as crawl_job
from rogue_play_pipeline.crawl import query as query_mod
from rogue_play_pipeline.crawl.adapters.base import SecretsError
from rogue_play_pipeline.crawl.adapters.danbooru import DanbooruAdapter
from rogue_play_pipeline.storage import tiers as storage

SKIP_KEYS = {"rule", "tags", "list_version", "source", "post_ref", "stage",
             "job_id", "reason", "artists"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


class JobTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.sources = helpers.booru_sources()
        self.lists = helpers.small_lists()
        self.blocks = helpers.empty_blocks()
        self.artists = helpers.empty_artists()
        self.clock = helpers.FakeClock()
        self.transport = helpers.FixtureTransport()

    def run_job(self, payload, **kwargs):
        kwargs.setdefault("sources", self.sources)
        kwargs.setdefault("lists", self.lists)
        kwargs.setdefault("blocks", self.blocks)
        kwargs.setdefault("artist_block", self.artists)
        kwargs.setdefault("storage_cfg", helpers.storage_cfg(self.root))
        kwargs.setdefault("statvfs", helpers.statvfs_ok)
        kwargs.setdefault("transport", self.transport)
        kwargs.setdefault("data_root", self.root / "data")
        kwargs.setdefault("sleep", self.clock.sleep)
        kwargs.setdefault("monotonic", self.clock.monotonic)
        kwargs.setdefault("today", self.clock.today)
        return crawl_job.run_crawl(payload, **kwargs)

    def route_danbooru_page1(self):
        self.transport.route("danbooru.donmai.us", "/posts.json",
                             "danbooru_page1.json", marker="page=1")

    def route_danbooru_bytes(self):
        self.transport.route("cdn.donmai.us", "/original/aa/11/1001.png", "img_1001.png")
        self.transport.route("cdn.donmai.us", "/original/cc/33/1003.png", "img_1103.png")
        self.transport.route("cdn.donmai.us", "/original/dd/44/1004.png", "img_1001.png")
        self.transport.route("cdn.donmai.us", "/original/ee/55/1005.jpg", "img_2001.jpg")
        self.transport.route("cdn.donmai.us", "/original/ff/66/1006.jpg", "img_3001.jpg")

    def use_small_pages(self, page_size: int = 2):
        """Shrink the danbooru page so the paged fixtures span several pages."""
        small = DanbooruAdapter(name="danbooru", page_size=page_size,
                                auth_keys=("login", "api_key"), categorized_tags=True)
        original = adapters.ADAPTERS["danbooru"]
        adapters.ADAPTERS["danbooru"] = small
        self.addCleanup(lambda: adapters.ADAPTERS.__setitem__("danbooru", original))

    def write_secrets(self, source: str, doc, mode: int = 0o600):
        path = self.root / "data" / "secrets" / f"{source}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc), encoding="utf-8")
        path.chmod(mode)
        return path


class DryRunTests(JobTestCase):
    def test_dry_run_counts_and_samples_without_bytes(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True})
        self.assertEqual(result.posts_seen, 6)
        self.assertEqual(result.accepted, 5)
        self.assertEqual(result.skipped, 1)
        self.assertEqual(self.transport.byte_calls, 0)
        self.assertEqual(self.transport.json_calls, 1)
        self.assertIsNone(result.target)
        self.assertFalse((self.root / "cold").exists())
        self.assertEqual(len(result.sample), 5)
        self.assertEqual(result.sample[0]["post_ref"], "danbooru:1001")
        self.assertEqual(result.sample[0]["rating"], "g")
        json.dumps(dataclasses.asdict(result))  # result is JSON-serialisable

    def test_skip_log_rows_carry_reason_and_source_only(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True,
                               "job_id": "job-9"})
        (entry,) = [s for s in result.skips if s["post_ref"] == "danbooru:1002"]
        self.assertEqual(entry["rule"], "age")
        self.assertEqual(entry["tags"], ["loli"])
        self.assertEqual(entry["source"], "danbooru")
        self.assertEqual(entry["stage"], "crawl")
        self.assertEqual(entry["job_id"], "job-9")
        for skip in result.skips:
            self.assertLessEqual(set(skip), SKIP_KEYS)
            self.assertNotIn("http", json.dumps(skip))
            self.assertNotIn("cdn.donmai.us", json.dumps(skip))

    def test_on_skip_callback_receives_every_drop(self):
        self.route_danbooru_page1()
        seen = []
        self.run_job({"source": "danbooru", "dry_run": True}, on_skip=seen.append)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0]["rule"], "age")


class RealRunTests(JobTestCase):
    def test_real_run_archives_kept_posts_with_manifest(self):
        self.route_danbooru_page1()
        self.route_danbooru_bytes()
        result = self.run_job({"source": "danbooru", "job_id": "job-1"})
        target = self.root / "cold" / "archive/crawl/danbooru/2026-11-14/job-1"
        self.assertEqual(result.target, str(target))
        expected = {"1001.png", "1003.png", "1004.png", "1005.jpg", "1006.jpg"}
        files = {p.name for p in target.iterdir() if p.is_file()}
        self.assertLessEqual(expected, files)
        manifest = [json.loads(line) for line in
                    (target / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(manifest), 5)
        row = manifest[0]
        self.assertEqual(row["post_ref"], "danbooru:1001")
        data = (target / "1001.png").read_bytes()
        self.assertEqual(row["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(row["bytes"], len(data))
        self.assertEqual(row["file"], "1001.png")
        skips = [json.loads(line) for line in
                 (target / "skips.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([s["rule"] for s in skips], ["age"])
        self.assertEqual(result.bytes_written,
                         sum(len((target / name).read_bytes()) for name in expected))
        self.assertFalse(any((target / ".tmp").iterdir()))
        self.assertEqual(len(result.downloads), 5)
        self.assertEqual(result.accepted, 5)

    def test_hard_deny_hit_is_never_requested(self):
        self.route_danbooru_page1()
        self.route_danbooru_bytes()
        self.run_job({"source": "danbooru"})
        self.assertEqual(self.transport.byte_calls, 5)
        self.assertFalse(any("/1002." in call for call in self.transport.calls))

    def test_rerun_skips_already_archived_without_fetching(self):
        self.route_danbooru_page1()
        self.route_danbooru_bytes()
        target = self.root / "cold" / "archive/crawl/danbooru/2026-11-14/job_1"
        target.mkdir(parents=True)
        (target / "1001.png").write_bytes(b"previous run")
        result = self.run_job({"source": "danbooru", "job_id": "job 1"})
        self.assertEqual(result.target, str(target))
        self.assertEqual((target / "1001.png").read_bytes(), b"previous run")
        self.assertEqual(self.transport.byte_calls, 4)
        reasons = [s["reason"] for s in result.skips if s["post_ref"] == "danbooru:1001"]
        self.assertEqual(reasons, ["already archived"])

    def test_removed_post_without_file_url_is_a_job_skip(self):
        transport = helpers.FixtureTransport()
        transport.route("danbooru.donmai.us", "/posts.json",
                        "danbooru_nofile_page1.json", marker="page=1")
        result = self.run_job({"source": "danbooru"}, transport=transport)
        self.assertEqual(result.accepted, 0)
        self.assertEqual(result.skips[0]["reason"], "no file url")
        self.assertEqual(transport.byte_calls, 0)


class PagingTests(JobTestCase):
    def test_pages_until_empty_page_and_throttles_per_host(self):
        self.use_small_pages(page_size=1)
        self.transport.route("danbooru.donmai.us", "/posts.json",
                             "danbooru_paged_page1.json", marker="page=1")
        self.transport.route("danbooru.donmai.us", "/posts.json",
                             "danbooru_paged_page2.json", marker="page=2")
        self.transport.route("danbooru.donmai.us", "/posts.json",
                             "danbooru_paged_page3.json", marker="page=3")
        self.transport.route("cdn.donmai.us", "/original/11/01/1101.png", "img_1101.png")
        self.transport.route("cdn.donmai.us", "/original/11/03/1103.png", "img_1103.png")
        result = self.run_job({"source": "danbooru", "job_id": "paged"})
        self.assertEqual(result.posts_seen, 3)
        self.assertEqual(result.accepted, 2)
        self.assertEqual(result.skipped, 1)
        self.assertEqual(self.transport.json_calls, 3)
        pages = [urllib.parse.parse_qs(urllib.parse.urlsplit(c).query)["page"][0]
                 for c in self.transport.calls
                 if urllib.parse.urlsplit(c).hostname == "danbooru.donmai.us"]
        self.assertEqual(pages, ["1", "2", "3"])
        # one request at a time, interval_s apart, on the API host only
        self.assertEqual(self.clock.sleeps, [1.0, 1.0])

    def test_client_side_overflow_excludes_still_drop(self):
        self.use_small_pages()
        self.transport.route("danbooru.donmai.us", "/posts.json",
                             "danbooru_paged_page1.json", marker="page=1")
        self.transport.route("danbooru.donmai.us", "/posts.json",
                             "danbooru_paged_page2.json", marker="page=2")
        result = self.run_job({
            "source": "danbooru",
            "dry_run": True,
            "query": {"include": ["mature_female", "large_breasts"]},
        })
        # both tag slots are spent on the includes; §10.2 stays client-side
        self.assertEqual(result.sent, "mature_female large_breasts")
        self.assertTrue(result.count_upper_bound_only)
        self.assertNotIn("loli", result.sent)
        rules = {s["post_ref"]: s["rule"] for s in result.skips}
        self.assertEqual(rules["danbooru:1102"], "age")
        self.assertEqual(rules["danbooru:1101"], "job")
        self.assertEqual(rules["danbooru:1103"], "job")
        self.assertEqual(self.transport.byte_calls, 0)
        self.assertTrue(any("§10.2" in check for check in result.post_download_checks))

    def test_max_items_stops_the_job(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "max_items": 1, "dry_run": True})
        self.assertEqual(result.posts_seen, 1)
        self.assertEqual(self.transport.json_calls, 1)
        self.assertEqual(result.accepted, 1)


class ChainTests(JobTestCase):
    def test_character_block_drop_on_site_character_tags(self):
        self.route_danbooru_page1()
        self.blocks = helpers.megumin_blocks()
        result = self.run_job({"source": "danbooru", "dry_run": True})
        (entry,) = [s for s in result.skips if s["post_ref"] == "danbooru:1003"]
        self.assertEqual(entry["rule"], "character_block")
        self.assertEqual(entry["tags"], ["megumin (konosuba)"])
        self.assertEqual(result.accepted, 4)

    def test_style_filter_drop_when_source_enables_it(self):
        self.route_danbooru_page1()
        self.sources = helpers.booru_sources(style_filter=True)
        self.artists = helpers.blocked_artists()
        result = self.run_job({"source": "danbooru", "dry_run": True})
        (entry,) = [s for s in result.skips if s["post_ref"] == "danbooru:1004"]
        self.assertEqual(entry["rule"], "style_artist")
        self.assertEqual(entry["artists"], ["blocked artist"])
        self.assertEqual(result.accepted, 4)

    def test_transient_include_miss_drops(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True,
                               "query": {"include": ["large_breasts"]}})
        self.assertEqual(result.accepted, 1)
        reasons = {s["post_ref"]: s.get("reason") for s in result.skips}
        self.assertEqual(reasons["danbooru:1003"], "missing include: large breasts")
        self.assertIsNone(reasons["danbooru:1002"])  # §10.2 fired first, no reason field

    def test_transient_exclude_hit_drops(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True,
                               "query": {"exclude": ["blue_hair"]}})
        (entry,) = [s for s in result.skips if s["post_ref"] == "danbooru:1001"]
        self.assertEqual(entry["reason"], "excluded tag: blue hair")
        self.assertEqual(result.accepted, 4)

    def test_min_site_score_drops(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True,
                               "query": {"min_site_score": 50}})
        reasons = {s["post_ref"]: s.get("reason") for s in result.skips}
        self.assertEqual(reasons["danbooru:1005"], "site score 5 < 50")
        self.assertEqual(reasons["danbooru:1006"], "site score 30 < 50")
        self.assertEqual(result.accepted, 3)

    def test_rating_metatag_and_ratings_allowed_drop(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True,
                               "query": {"rating": "g"}})
        reasons = {s["post_ref"]: s.get("reason") for s in result.skips}
        self.assertEqual(reasons["danbooru:1006"], "rating q != requested g")
        self.assertEqual(reasons["danbooru:1003"], "rating s != requested g")
        self.assertEqual(result.accepted, 3)

        result = self.run_job({"source": "danbooru", "dry_run": True,
                               "ratings_allowed": ["g", "s"]})
        (entry,) = [s for s in result.skips if s["post_ref"] == "danbooru:1006"]
        self.assertEqual(entry["reason"], "rating q not in ratings_allowed")
        self.assertEqual(result.accepted, 4)


class ArtistIdentityTests(JobTestCase):
    """The Gelbooru uploader account is not the artwork's artist (§10.2/§10.3)."""

    def test_artist_query_matches_the_tag_string_when_uncategorized(self):
        # rule34's listing has no tag categories; the artist token lives in the
        # tag string, which is exactly what the native search matched.
        sources = config.load_sources()
        self.write_secrets("rule34", {"api_key": "k", "user_id": "9"})
        self.transport.route("rule34.xxx", "/index.php", "rule34_page1.json",
                             marker="pid=0")
        result = self.run_job({"source": "rule34", "dry_run": True,
                               "query": {"artist": "artist_nine"}}, sources=sources)
        self.assertEqual(result.accepted, 1)

        result = self.run_job({"source": "rule34", "dry_run": True,
                               "query": {"artist": "someone_else"}}, sources=sources)
        self.assertEqual(result.accepted, 0)
        (entry,) = result.skips
        self.assertEqual(entry["reason"], "artist not: someone else")

    def test_uploader_is_not_screened_as_artist(self):
        # The uploader name is not an artist tag and must not be screened;
        # the actual artist tag still satisfies the transient query.
        self.write_secrets("gelbooru", {"api_key": "k", "user_id": "7"})
        self.transport.route("gelbooru.com", "/index.php", "gelbooru_page1.json",
                             marker="pid=0")
        self.sources = helpers.booru_sources(style_filter=True)
        self.artists = helpers.blocked_artists("uploader_only")
        result = self.run_job({"source": "gelbooru", "dry_run": True})
        self.assertEqual(result.accepted, 1)
        self.assertEqual(result.skips[0]["rule"], "age")

        result = self.run_job({"source": "gelbooru", "dry_run": True,
                               "query": {"artist": "artist_one"}})
        self.assertEqual(result.accepted, 1)


class UncategorisedDapiTests(JobTestCase):
    def test_array_ratings_work_with_default_and_restricted_filters(self):
        self.transport.route("safebooru.org", "/index.php", "safebooru_page1.json", marker="pid=0")
        default = self.run_job({"source": "safebooru", "dry_run": True})
        self.assertEqual(default.accepted, 2)
        self.assertIsNone(default.site_count)
        self.assertEqual([s["rating"] for s in default.sample], ["g", "q"])
        restricted = self.run_job({"source": "safebooru", "dry_run": True, "ratings_allowed": ["g"]})
        self.assertEqual(restricted.accepted, 1)
        self.assertEqual(restricted.skips[0]["reason"], "rating q not in ratings_allowed")
        exact = self.run_job({"source": "safebooru", "dry_run": True, "query": {"rating": "q"}})
        self.assertEqual(exact.accepted, 1)
        self.assertEqual(exact.sample[0]["post_ref"], "safebooru:4002")
        self.assertEqual(self.transport.byte_calls, 0)

    def test_uncategorized_artist_filter_respects_its_source_switch(self):
        self.transport.route("safebooru.org", "/index.php", "gelbooru_page1.json", marker="pid=0")
        self.blocks = helpers.megumin_blocks()
        self.artists = helpers.blocked_artists("artist_one")
        result = self.run_job({"source": "safebooru", "dry_run": True})
        self.assertEqual(result.accepted, 1)  # artist filter is off
        self.sources["safebooru"]["style_filter"] = True
        result = self.run_job({"source": "safebooru", "dry_run": True})
        self.assertEqual(result.accepted, 0)
        self.assertEqual([s["rule"] for s in result.skips], ["style_artist", "age"])
        self.assertEqual(self.transport.byte_calls, 0)

    def test_flat_permanent_exclusions_overflow_but_never_request_blocked_bytes(self):
        from rogue_play_pipeline.enrich import characters

        self.sources = helpers.booru_sources(style_filter=True)
        self.sources["safebooru"]["tag_slots"] = 2
        self.blocks = characters.blocks_from_mapping({"version": "test", "blocks": [{
            "tag": "megumin_(konosuba)", "aliases": ["red_mage"], "state": "active",
            "scopes": [{"source": "safebooru"}],
        }]}, self.lists)
        self.artists = helpers.blocked_artists()
        fixture_root = self.root / "fixtures"
        fixture_root.mkdir()
        names = ["RED_MAGE", "BLOCKED_ARTIST", "blocked_artist_suffix megumin_(konosuba)_variant",
                 "loli blocked_artist red_mage", "red_mage blocked_artist"]
        (fixture_root / "posts.json").write_text(json.dumps({"post": [
            {"id": 5001 + i, "tags": "1girl solo " + tag, "rating": "g",
             "file_url": f"https://safebooru.org/images/{5001 + i}.jpg"}
            for i, tag in enumerate(names)
        ]}))
        (fixture_root / "kept.jpg").write_bytes((helpers.FIXTURES / "img_2001.jpg").read_bytes())
        self.transport = helpers.FixtureTransport(fixture_root)
        self.transport.route("safebooru.org", "/index.php", "posts.json", marker="pid=0")
        # No byte routes exist for any blocked post: a request fails this test.
        self.transport.route("safebooru.org", "/images/5003.jpg", "kept.jpg")
        payload = {"source": "safebooru", "query": {"include": ["1girl", "solo"]}, "job_id": "overflow"}
        preview = self.run_job({**payload, "dry_run": True})
        self.assertEqual(preview.accepted, 1)
        self.assertEqual(self.transport.byte_calls, 0)
        actual = self.run_job(payload)
        self.assertEqual(actual.sent, "1girl solo")
        self.assertTrue(any(c["badge"] == "character" for c in actual.client_side))
        self.assertTrue(any(c["badge"] == "style-artist" for c in actual.client_side))
        self.assertEqual(actual.accepted, 1)
        self.assertEqual(self.transport.byte_calls, 1)
        self.assertEqual([s["rule"] for s in actual.skips],
                         ["character_block", "style_artist", "age", "character_block"])
        target = Path(actual.target)
        self.assertEqual([p.name for p in target.glob("*.jpg")], ["5003.jpg"])
        manifest = [json.loads(line) for line in (target / "manifest.jsonl").read_text().splitlines()]
        self.assertEqual([r["post_ref"] for r in manifest], ["safebooru:5003"])
        for entry in actual.skips:
            self.assertLessEqual(set(entry), SKIP_KEYS)
            self.assertNotIn("sha256", entry)
            self.assertNotIn("path", entry)


class CredentialTests(JobTestCase):
    def test_gelbooru_requires_credentials(self):
        self.transport.route("gelbooru.com", "/index.php", "gelbooru_page1.json",
                             marker="pid=0")
        self.transport.route("img3.gelbooru.com", "/images/20/01/2001.jpg",
                             "img_2001.jpg")
        with self.assertRaises(SecretsError):
            self.run_job({"source": "gelbooru"})

        self.write_secrets("gelbooru", {"api_key": "k", "user_id": "7"}, mode=0o644)
        with self.assertRaises(SecretsError):
            self.run_job({"source": "gelbooru"})

        self.write_secrets("gelbooru", {"api_key": "k", "user_id": "7"})
        result = self.run_job({"source": "gelbooru", "job_id": "gb"})
        self.assertEqual(result.accepted, 1)
        self.assertEqual(result.skips[0]["rule"], "age")
        (listing,) = [c for c in self.transport.calls
                      if urllib.parse.urlsplit(c).hostname == "gelbooru.com"]
        self.assertIn("api_key=k", listing)
        # credentials travel in the listing URL only; never in job outputs
        blob = json.dumps(dataclasses.asdict(result))
        self.assertNotIn("api_key", blob)
        self.assertNotIn("user_id", blob)

    def test_unknown_secret_keys_refused(self):
        self.write_secrets("gelbooru", {"api_key": "k", "user_id": "7", "oops": "x"})
        with self.assertRaises(SecretsError):
            self.run_job({"source": "gelbooru"})

    def test_danbooru_secrets_optional_but_must_be_a_pair(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True})
        self.assertEqual(result.posts_seen, 6)  # no secrets file: anonymous
        (listing,) = self.transport.calls
        self.assertNotIn("api_key", listing)
        self.assertNotIn("login=", listing)

        self.write_secrets("danbooru", {"login": "owner"})
        with self.assertRaises(SecretsError):
            self.run_job({"source": "danbooru"})

    def test_rule34_runs_through_the_gelbooru_family(self):
        sources = config.load_sources()
        self.write_secrets("rule34", {"api_key": "k", "user_id": "9"})
        self.transport.route("rule34.xxx", "/index.php", "rule34_page1.json",
                             marker="pid=0")
        self.transport.route("wimg.rule34.xxx", "/images/30/01/3001.jpg", "img_3001.jpg")
        result = self.run_job({"source": "rule34", "job_id": "r34"}, sources=sources)
        self.assertEqual(result.accepted, 1)
        self.assertEqual(Path(result.target),
                         self.root / "cold/archive/crawl/rule34/2026-11-14/r34")
        manifest = [json.loads(line) for line in
                    (Path(result.target) / "manifest.jsonl").read_text().splitlines()]
        self.assertEqual(manifest[0]["file"], "3001.jpg")


class GateAndCapTests(JobTestCase):
    def test_untagged_source_refused(self):
        sources = helpers.booru_sources(tags_before_download=False)
        with self.assertRaises(crawl_job.CrawlJobError) as ctx:
            self.run_job({"source": "danbooru"}, sources=sources)
        self.assertIn("tags", str(ctx.exception))

    def test_unknown_source_refused(self):
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "fakenews"})

    def test_unimplemented_adapter_refused(self):
        with self.assertRaises(adapters.UnimplementedAdapterError):
            self.run_job({"source": "pixiv"})

    def test_missing_interval_s_refused(self):
        sources = helpers.booru_sources()
        del sources["danbooru"]["interval_s"]
        with self.assertRaises(crawl_job.CrawlJobError) as ctx:
            self.run_job({"source": "danbooru"}, sources=sources)
        self.assertIn("interval_s", str(ctx.exception))

    def test_requires_active_gate_refuses(self):
        from rogue_play_pipeline.enrich import characters as characters_mod
        self.blocks = characters_mod.blocks_from_mapping({
            "version": "test",
            "blocks": [{
                "tag": "megumin_(konosuba)",
                "state": "needs_review",
                "reason": "owner has not reviewed the seed",
                "scopes": [{"source": "danbooru"}],
            }],
            "requires_active": [{"source": "danbooru", "tags": ["megumin_(konosuba)"]}],
        }, self.lists)
        with self.assertRaises(crawl_job.CrawlJobError) as ctx:
            self.run_job({"source": "danbooru"})
        self.assertIn("not active", str(ctx.exception))
        self.assertEqual(self.transport.json_calls, 0)

    def test_storage_guard_trips_before_any_write(self):
        self.route_danbooru_page1()
        self.route_danbooru_bytes()
        with self.assertRaises(storage.StorageGuardError):
            self.run_job({"source": "danbooru", "job_id": "guarded"},
                         statvfs=helpers.statvfs_full)
        self.assertEqual(self.transport.byte_calls, 0)
        written = [p for p in (self.root / "cold").rglob("*")
                   if p.suffix in IMAGE_SUFFIXES]
        self.assertEqual(written, [])

    def test_temp_byte_cap_fails_the_job_and_cleans_temp(self):
        self.route_danbooru_page1()
        self.route_danbooru_bytes()
        with self.assertRaises(crawl_job.CrawlJobError) as ctx:
            self.run_job({"source": "danbooru", "job_id": "capped",
                          "temp_byte_cap": 10})
        self.assertIn("download failed", str(ctx.exception))
        target = self.root / "cold/archive/crawl/danbooru/2026-11-14/capped"
        self.assertFalse(any((target / ".tmp").iterdir()))
        self.assertEqual(self.transport.byte_calls, 1)

    def test_guard_reserves_only_the_upcoming_download(self):
        self.route_danbooru_page1()
        self.route_danbooru_bytes()
        # Static tight disk: exactly temp_cap plus a few bytes free. The bytes
        # written by earlier downloads are already on disk (statvfs sees them);
        # reserving them again on every recheck would trip the guard early.
        statvfs = helpers.statvfs_with_free(2**30 + 10)
        result = self.run_job({"source": "danbooru", "job_id": "guard2",
                               "temp_byte_cap": 2**30},
                              statvfs=statvfs,
                              storage_cfg=helpers.storage_cfg(self.root, min_free_gb=1e-9))
        self.assertEqual(result.accepted, 5)


class PayloadValidationTests(JobTestCase):
    def test_bypass_flags_rejected(self):
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "skip_filters": True})

    def test_hard_deny_include_rejected(self):
        with self.assertRaises(query_mod.QueryError):
            self.run_job({"source": "danbooru",
                          "query": {"include": ["loli"]}})

    def test_max_items_validation(self):
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "max_items": 0})
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "max_items": "many"})

    def test_ratings_allowed_validation(self):
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "ratings_allowed": ["x"]})
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "ratings_allowed": []})

    def test_url_modes_not_implemented(self):
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "mode": "one"})
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru",
                          "url": "https://danbooru.donmai.us/posts/1001"})

    def test_preset_resolution_not_implemented(self):
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "preset": "mature/large_breasts"})

    def test_query_and_tags_are_mutually_exclusive(self):
        with self.assertRaises(crawl_job.CrawlJobError):
            self.run_job({"source": "danbooru", "tags": "1girl",
                          "query": {"include": ["1girl"]}})

    def test_legacy_tags_string_parsed(self):
        self.route_danbooru_page1()
        result = self.run_job({"source": "danbooru", "dry_run": True,
                               "tags": "1girl solo"})
        self.assertEqual(result.accepted, 5)
        (entry,) = [s for s in result.skips if s["post_ref"] == "danbooru:1002"]
        self.assertEqual(entry["rule"], "age")


if __name__ == "__main__":
    unittest.main()
