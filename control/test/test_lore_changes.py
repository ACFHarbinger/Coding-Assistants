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
import subprocess
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.server.accounts import bootstrap_overseer
from src.server import serve
from src.dashboard.lore import changes as lore_changes
from src.dashboard.lore.changes import LoreChangesError, change_feed

from rp_host import HOST, needs_host

REPO = HOST


# Lore sources that always exist (the feed also reads briefs); used to find a lore commit.
LORE_SOURCES = ("docs/design/bibles/lore_bible.md", "game/data/world_map/world_map.json")


class ChangeFeedTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self._tmp.name})
        env.start()
        self.addCleanup(env.stop)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_per_entity_feed_shape_and_head(self):
        feed = change_feed(REPO)
        self.assertEqual(feed["head"], lore_changes.head_sha(REPO))
        self.assertGreater(len(feed["entities"]), 30)
        by_id = {e["id"]: e for e in feed["entities"]}
        self.assertEqual(by_id["charlotte"]["kind"], "character")
        self.assertIn("playable/charlotte.md", by_id["charlotte"]["source_file"])
        self.assertEqual(by_id["annex"]["kind"], "region")
        self.assertEqual(by_id["annex"]["source_file"], "game/data/world_map/world_map.json")
        self.assertIn("annex_compound", by_id)  # buildings are entities too
        self.assertEqual(by_id["annex_compound"]["kind"], "building")
        for e in feed["entities"]:
            lc = e["last_commit"]
            self.assertIsNotNone(lc, e)
            self.assertRegex(lc["sha"], r"^[0-9a-f]{40}$")

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_since_feed_lists_commits_with_entities(self):
        # Anchor the window on the last commit that touched lore data, so the
        # test does not depend on how many commits happened since (#322).
        last = subprocess.run(
            ["git", "-C", str(REPO), "log", "-1", "--format=%H", "--",
             "game/data/world_map/world_map.json", "docs/design/bibles/lore_bible.md"],
            capture_output=True, text=True, check=True).stdout.strip()
        since = f"{last}~1"
        feed = change_feed(REPO, since=since)
        self.assertEqual(feed["since"], since)
        self.assertIn("changes", feed)
        for ch in feed["changes"]:
            self.assertRegex(ch["commit"], r"^[0-9a-f]{40}$")
            self.assertIsInstance(ch["files"], list)
            self.assertIsInstance(ch["entities"], list)
        touched = {f for ch in feed["changes"] for f in ch["files"]}
        self.assertTrue(any("world_map.json" in f or "lore_bible" in f for f in touched),
                        touched)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_bad_revision_raises(self):
        with self.assertRaises(LoreChangesError):
            change_feed(REPO, since="bogusrev")

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_cache_makes_repeat_calls_instant(self):
        change_feed(REPO)  # cold: computes + writes cache
        cache_files = list((Path(self._tmp.name) / "lore").glob("changes-*.json"))
        self.assertTrue(cache_files)
        t0 = time.perf_counter()
        again = change_feed(REPO)
        dt = (time.perf_counter() - t0) * 1000
        self.assertLess(dt, 50)
        self.assertEqual(again["head"], lore_changes.head_sha(REPO))

    @needs_host("docs/design/bibles/lore_bible.md")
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

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_route_per_entity(self):
        status, body, ctype = self._get("/lore/changes")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "application/json")
        feed = json.loads(body)
        self.assertIn("head", feed)
        self.assertTrue(any(e["id"] == "charlotte" for e in feed["entities"]))

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_route_since(self):
        status, body, _ = self._get("/lore/changes?since=HEAD~30")
        self.assertEqual(status, 200)
        feed = json.loads(body)
        self.assertIn("changes", feed)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_route_bad_since_is_400(self):
        status, body, _ = self._get("/lore/changes?since=bogusrev")
        self.assertEqual(status, 400)
        self.assertIn(b"not servable", body)


# --- #316: GET /lore/changes/<sha>/diff ---------------------------------------

SYNTHETIC_DIFF = """diff --git a/docs/design/bibles/lore_bible.md b/docs/design/bibles/lore_bible.md
index 1111111..2222222 100644
--- a/docs/design/bibles/lore_bible.md
+++ b/docs/design/bibles/lore_bible.md
@@ -10,4 +10,5 @@ section
 context line ten
-removed line eleven
+added line eleven
+added line twelve
 context line thirteen
"""


class ParseUnifiedDiffTests(unittest.TestCase):
    def test_line_numbers_and_ops(self):
        files, truncated = lore_changes._parse_unified_diff(SYNTHETIC_DIFF)
        self.assertFalse(truncated)
        self.assertEqual(len(files), 1)
        f = files[0]
        self.assertEqual(f["path"], "docs/design/bibles/lore_bible.md")
        self.assertEqual((f["added"], f["removed"]), (2, 1))
        self.assertEqual(len(f["hunks"]), 1)
        h = f["hunks"][0]
        self.assertEqual((h["old_start"], h["old_count"]), (10, 4))
        self.assertEqual((h["new_start"], h["new_count"]), (10, 5))
        ops = [(ln["op"], ln["old_line"], ln["new_line"]) for ln in h["lines"]]
        self.assertEqual(ops, [
            ("context", 10, 10),
            ("remove", 11, None),
            ("add", None, 11),
            ("add", None, 12),
            ("context", 12, 13),
        ])
        self.assertEqual(h["lines"][1]["text"], "removed line eleven")

    def test_size_cap_marks_truncated(self):
        files, truncated = lore_changes._parse_unified_diff(SYNTHETIC_DIFF, max_bytes=80)
        self.assertTrue(truncated)
        self.assertTrue(files)  # parsed what fit

    def test_hunk_cap_marks_file_truncated(self):
        hunks = "".join(
            f"@@ -{10 + i * 10},3 +{10 + i * 10},3 @@\n ctx\n" for i in range(5))
        text = ("diff --git a/docs/design/bibles/lore_bible.md "
                "b/docs/design/bibles/lore_bible.md\n--- a/x\n+++ b/x\n" + hunks)
        files, _ = lore_changes._parse_unified_diff(text, max_hunks=2)
        self.assertEqual(len(files), 1)
        self.assertEqual(len(files[0]["hunks"]), 2)
        self.assertTrue(files[0]["truncated"])


class CommitDiffTests(unittest.TestCase):
    """#316 route logic against the LIVE repo git history."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self._tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def _shas(self, *args):
        return lore_changes._git(REPO, "log", "--format=%H", *args).split()

    def test_non_hex_sha_rejected(self):
        for bad in ("nothex!", "zzz", "", "0x123", "g" * 40):
            with self.assertRaises(lore_changes.LoreChangesError, msg=bad):
                lore_changes.commit_diff(REPO, bad)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_unknown_hex_sha_is_not_found(self):
        with self.assertRaises(lore_changes.CommitNotFoundError):
            lore_changes.commit_diff(REPO, "0" * 40)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_merge_commit_gives_empty_files(self):
        merges = self._shas("--merges", "-n1")
        self.assertTrue(merges, "repo has no merge commit to test with")
        d = lore_changes.commit_diff(REPO, merges[0])
        self.assertEqual(d["files"], [])
        self.assertRegex(d["commit"], r"^[0-9a-f]{40}$")

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_non_lore_commit_gives_empty_files(self):
        shas = self._shas("-n200")
        non_lore = [s for s in shas
                    if not lore_changes.commit_diff(REPO, s)["files"]]
        self.assertTrue(non_lore, "no non-lore commit in the last 200")
        d = lore_changes.commit_diff(REPO, non_lore[0])
        self.assertEqual(d["files"], [])
        self.assertFalse(d["truncated"])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_lore_commit_shape_and_hunk_consistency(self):
        # Path-limited, so the depth of unrelated history does not matter.
        shas = self._shas("-n20", "--", *LORE_SOURCES)
        lore = [s for s in shas if lore_changes.commit_diff(REPO, s)["files"]]
        self.assertTrue(lore, "no lore commit touching the lore sources")
        d = lore_changes.commit_diff(REPO, lore[0])
        self.assertEqual(d["commit"], lore[0])
        for key in ("date", "author", "subject"):
            self.assertIn(key, d)
        for f in d["files"]:
            self.assertTrue(
                f["path"].startswith("docs/design/")
                or f["path"] == "game/data/world_map/world_map.json",
                f["path"])
            added = removed = 0
            for h in f["hunks"]:
                old_line, new_line = h["old_start"], h["new_start"]
                for ln in h["lines"]:
                    if ln["op"] == "context":
                        self.assertEqual((ln["old_line"], ln["new_line"]),
                                         (old_line, new_line))
                        old_line += 1
                        new_line += 1
                    elif ln["op"] == "add":
                        self.assertIsNone(ln["old_line"])
                        self.assertEqual(ln["new_line"], new_line)
                        new_line += 1
                        added += 1
                    else:
                        self.assertEqual(ln["op"], "remove")
                        self.assertEqual(ln["old_line"], old_line)
                        self.assertIsNone(ln["new_line"])
                        old_line += 1
                        removed += 1
            self.assertEqual((f["added"], f["removed"]), (added, removed))


class CommitDiffRouteTests(ChangesRouteTests):
    """Same live server fixture as ChangesRouteTests, exercising the #316 route."""

    def _some_sha(self, *args):
        return lore_changes._git(REPO, "log", "--format=%H", *args).split()

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_diff_route_lore_commit_200(self):
        shas = self._some_sha("-n20", "--", *LORE_SOURCES)
        lore = next(s for s in shas
                    if lore_changes.commit_diff(REPO, s)["files"])
        status, body, ctype = self._get(f"/lore/changes/{lore}/diff")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "application/json")
        d = json.loads(body)
        self.assertEqual(d["commit"], lore)
        self.assertTrue(d["files"])
        self.assertIn("hunks", d["files"][0])

    def test_diff_route_non_hex_is_400(self):
        status, body, _ = self._get("/lore/changes/nothex/diff")
        self.assertEqual(status, 400)
        self.assertIn(b"not servable", body)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_diff_route_unknown_hex_is_404(self):
        status, body, _ = self._get("/lore/changes/" + "0" * 40 + "/diff")
        self.assertEqual(status, 404)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_diff_route_merge_commit_empty(self):
        merges = self._some_sha("--merges", "-n1")
        status, body, _ = self._get(f"/lore/changes/{merges[0]}/diff")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["files"], [])


if __name__ == "__main__":
    unittest.main()
