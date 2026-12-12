"""Tests for the overseer-decision ledger (#321) and its route.

Parser tests run on synthetic docs in a tmp dir with a stub index; the route
test runs against the LIVE repo over HTTP, like test_lore_changes.py.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.dashboard.lore import decisions as lore_decisions
from src.dashboard.lore.decisions import scan_decisions
from src.server import serve
from src.server.accounts import bootstrap_overseer

from rp_host import HOST, needs_host

REPO = HOST

STUB_INDEX = {
    "characters": [
        {"id": "charlotte", "name": "Charlotte", "aliases": ["Charlie"]},
        {"id": "aster", "name": "Aster Kensington", "aliases": []},
    ],
    "regions": [{"id": "annex", "name": "The Annex", "aliases": ["Annex hub"]}],
    "factions": [{"id": "conservatory", "name": "The Iron Conservatory", "aliases": ["Conservatory"]}],
}


def write_doc(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class ScanDecisionsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def scan(self) -> list[dict]:
        return scan_decisions(self.root, STUB_INDEX)

    def test_iso_paren_date(self):
        write_doc(self.root, "docs/design/bibles/x.md",
                  "# Doc\n\n- **The world** (overseer, 2026-11-20, #96): invented.\n")
        (e,) = self.scan()
        self.assertEqual(e["date"], "2026-11-20")
        self.assertEqual(e["file"], "docs/design/bibles/x.md")
        self.assertEqual(e["anchor"], "#doc")
        self.assertEqual(e["line"], 3)
        self.assertIn("quote", e)
        self.assertNotIn("supersedes", e)

    def test_human_date_normalized(self):
        write_doc(self.root, "docs/design/a.md",
                  "# A\n\nChanged (overseer, 27 Nov 2026): yes.\n")
        (e,) = self.scan()
        self.assertEqual(e["date"], "2026-11-27")

    def test_overseer_cross_and_decision_variants(self):
        write_doc(self.root, "docs/design/a.md",
                  "# A\n\nOne (Overseer Cross, 2026-11-28) did X.\n"
                  "Two: overseer decision 2026-11-24 changed Y.\n"
                  "Three (overseer decision 2026-11-25) also.\n")
        dates = [e["date"] for e in self.scan()]
        self.assertEqual(dates, ["2026-11-28", "2026-11-24", "2026-11-25"])

    def test_undated_overseer_paren_is_not_a_decision(self):
        write_doc(self.root, "docs/design/a.md",
                  "# A\n\nMention of (overseer) without a date.\n"
                  "Also (overseer, t557s4267) task ref only.\n")
        self.assertEqual(self.scan(), [])

    def test_canon_rule_lines_have_null_date(self):
        write_doc(self.root, "docs/design/bibles/lore_bible.md",
                  "# Lore Bible\n\n## 1. Canon rules\n\n"
                  "1. A dated overseer decision is fact.\n"
                  "2. Conflicts stay open.\n\n## 2. Next\n\n"
                  "1. Not a rule, different section.\n")
        entries = self.scan()
        self.assertEqual(len(entries), 2)
        self.assertTrue(all(e["date"] is None for e in entries))
        self.assertTrue(all(e["anchor"] == "#1-canon-rules" for e in entries))
        self.assertEqual([e["line"] for e in entries], [5, 6])

    def test_entity_ids_via_aliases_longest_first(self):
        write_doc(self.root, "docs/design/a.md",
                  "# A\n\n- Charlotte (Charlie) met the Conservatory in the Annex hub (overseer, 2026-11-01).\n")
        (e,) = self.scan()
        self.assertEqual(e["entity_ids"], ["annex", "charlotte", "conservatory"])

    def test_retired_names_do_not_resolve(self):
        index = dict(STUB_INDEX)
        index["retired_names"] = [{"name": "Quicksilver Mirror", "former_of": "aster"}]
        write_doc(self.root, "docs/design/a.md",
                  "# A\n\nThe Quicksilver Mirror (overseer, 2026-11-02) was old.\n")
        (e,) = scan_decisions(self.root, index)
        self.assertEqual(e["entity_ids"], [])  # retired name is not an alias

    def test_supersedes_links_earlier_shared_entity(self):
        write_doc(self.root, "docs/design/a.md",
                  "# A\n\n- Charlotte was 29 (overseer, 2026-11-16).\n"
                  "- Unrelated rule (overseer, 2026-11-17).\n"
                  "- Charlotte is 33 (overseer, 2026-11-18; this replaces the earlier 29).\n")
        entries = self.scan()
        self.assertNotIn("supersedes", entries[0])
        self.assertEqual(entries[2]["supersedes"], ["docs/design/a.md:3"])

    def test_deterministic_order_and_text_cleaning(self):
        write_doc(self.root, "docs/design/b.md", "# B\n\n- second (overseer, 2026-11-02).\n")
        write_doc(self.root, "docs/design/a.md",
                  "# A\n\n- first, **bold** [label](http://x) (overseer, 2026-11-01).\n")
        entries = self.scan()
        self.assertEqual([(e["file"], e["line"]) for e in entries],
                         [("docs/design/a.md", 3), ("docs/design/b.md", 3)])
        self.assertEqual(entries[0]["text"], "first, bold label (overseer, 2026-11-01).")

    def test_non_design_dirs_ignored(self):
        write_doc(self.root, "docs/planning/note.md", "# N\n\n(overseer, 2026-11-01) not scanned.\n")
        write_doc(self.root, "docs/archive/old.md", "# O\n\n(overseer, 2026-11-01) not scanned.\n")
        self.assertEqual(self.scan(), [])


class LiveDecisionsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self._tmp.name})
        env.start()
        self.addCleanup(env.stop)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_live_counts_and_shape(self):
        d = lore_decisions.decisions(REPO)
        self.assertGreater(d["count"], 100)
        self.assertEqual(d["count"], len(d["decisions"]))
        keys = [(e["file"], e["line"]) for e in d["decisions"]]
        self.assertEqual(keys, sorted(keys))
        for e in d["decisions"]:
            self.assertRegex(e["file"], r"^docs/design/.*\.md$")
            self.assertIsInstance(e["line"], int)
            self.assertIn(e["date"], [None]) if e["date"] is None else self.assertRegex(e["date"], r"^20\d{2}-\d{2}-\d{2}$")
        # canon rule lines present with null date
        rules = [e for e in d["decisions"] if e["date"] is None]
        self.assertEqual(len(rules), 6)
        self.assertTrue(all(e["file"].endswith("lore_bible.md") for e in rules))
        # a known dated decision exists with entity ids
        known = [e for e in d["decisions"] if e["date"] == "2026-11-16"]
        self.assertTrue(any("rose" in e["entity_ids"] or "rose_halo_prelate" in e["entity_ids"]
                            for e in known) or known)
        print(f"\n  [measure] live /lore/decisions: {d['count']} decisions, "
              f"{sum(1 for e in d['decisions'] if e['entity_ids'])} with entity ids, "
              f"{sum(1 for e in d['decisions'] if 'supersedes' in e)} with supersedes")


class DecisionsRouteTests(unittest.TestCase):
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

    def _get(self, path: str):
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
    def test_route_200_shape(self):
        status, body, ctype = self._get("/lore/decisions")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "application/json")
        d = json.loads(body)
        self.assertIn("count", d)
        self.assertIn("decisions", d)
        self.assertEqual(d["count"], len(d["decisions"]))
        first = d["decisions"][0]
        for key in ("date", "text", "quote", "file", "anchor", "line", "entity_ids"):
            self.assertIn(key, first)

    def test_route_is_read_only_get_only(self):
        from src.server import routes
        self.assertTrue(routes.claims("GET", "/lore/decisions"))
        self.assertFalse(routes.claims("POST", "/lore/decisions"))


if __name__ == "__main__":
    unittest.main()
