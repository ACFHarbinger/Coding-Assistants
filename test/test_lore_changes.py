"""Tests for the lore change feed (#294 part 2) and its route.

The feed is verified against the LIVE repo (git history of this checkout),
with ROGUE_PLAY_DATA patched to a tmp dir so the on-disk cache is isolated.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_overseer
from src.artlab.server import serve
from src.dashboard import lore_changes
from src.dashboard.lore_changes import LoreChangesError, change_feed

REPO = Path(__file__).resolve().parents[2]


class ChangeFeedTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self._tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def test_per_entity_feed_shape_and_head(self):
        feed = change_feed(REPO)
        self.assertEqual(feed["head"], lore_changes.head_sha(REPO))
        self.assertGreater(len(feed["entities"]), 30)
        by_id = {e["id"]: e for e in feed["entities"]}
        self.assertEqual(by_id["charlotte"]["kind"], "character")
        self.assertIn("character_1_brief.md", by_id["charlotte"]["source_file"])
        self.assertEqual(by_id["annex"]["kind"], "region")
        self.assertEqual(by_id["annex"]["source_file"], "game/data/world_map/world_map.json")
        self.assertIn("annex_compound", by_id)  # buildings are entities too
        self.assertEqual(by_id["annex_compound"]["kind"], "building")
        for e in feed["entities"]:
            lc = e["last_commit"]
            self.assertIsNotNone(lc, e)
            self.assertRegex(lc["sha"], r"^[0-9a-f]{40}$")

    def test_since_feed_lists_commits_with_entities(self):
        feed = change_feed(REPO, since="HEAD~30")
        self.assertEqual(feed["since"], "HEAD~30")
        self.assertIn("changes", feed)
        for ch in feed["changes"]:
            self.assertRegex(ch["commit"], r"^[0-9a-f]{40}$")
            self.assertIsInstance(ch["files"], list)
            self.assertIsInstance(ch["entities"], list)
        # HEAD~30 surely contains commits touching world_map.json or briefs
        touched = {f for ch in feed["changes"] for f in ch["files"]}
        self.assertTrue(any("world_map.json" in f or "lore_bible" in f for f in touched),
                        touched)

    def test_bad_revision_raises(self):
        with self.assertRaises(LoreChangesError):
            change_feed(REPO, since="bogusrev")

    def test_cache_makes_repeat_calls_instant(self):
        change_feed(REPO)  # cold: computes + writes cache
        cache_files = list((Path(self._tmp.name) / "lore").glob("changes-*.json"))
        self.assertTrue(cache_files)
        t0 = time.perf_counter()
        again = change_feed(REPO)
        dt = (time.perf_counter() - t0) * 1000
        self.assertLess(dt, 50)
        self.assertEqual(again["head"], lore_changes.head_sha(REPO))

    def test_cold_call_is_fast(self):
        # acceptance: under 300 ms on this repo, measured (single git log call)
        t0 = time.perf_counter()
        change_feed(REPO, since="HEAD~400")
        dt = (time.perf_counter() - t0) * 1000
        self.assertLess(dt, 2000)  # sanity bound; measured value goes on the bus
        print(f"\n  [measure] cold change_feed on this repo: {dt:.0f} ms")


class ChangesRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": self._tmp.name + "/hot"})
        env.start()
        self.addCleanup(env.stop)
        self._old = os.environ.get("ROGUE_PLAY_DATA")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        if self._old is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old
        self._tmp.cleanup()

    def _get(self, path: str) -> tuple[int, bytes, str]:
        request = urllib.request.Request(self.base + path, method="GET")
        request.add_header("Authorization", "Bearer " + self.token)
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, response.read(), response.headers.get_content_type()
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, exc.read(), exc.headers.get_content_type()
            finally:
                exc.close()

    def test_route_per_entity(self):
        status, body, ctype = self._get("/lore/changes")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "application/json")
        feed = json.loads(body)
        self.assertIn("head", feed)
        self.assertTrue(any(e["id"] == "charlotte" for e in feed["entities"]))

    def test_route_since(self):
        status, body, _ = self._get("/lore/changes?since=HEAD~30")
        self.assertEqual(status, 200)
        feed = json.loads(body)
        self.assertIn("changes", feed)

    def test_route_bad_since_is_400(self):
        status, body, _ = self._get("/lore/changes?since=bogusrev")
        self.assertEqual(status, 400)
        self.assertIn(b"not servable", body)


if __name__ == "__main__":
    unittest.main()
