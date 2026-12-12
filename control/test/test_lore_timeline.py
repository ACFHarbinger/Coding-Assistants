"""Synthetic partial-order cases and read-only route coverage for #323."""

import unittest
from pathlib import Path
from unittest.mock import patch

from rp_host import HOST, needs_host
from src.dashboard.lore import index as lore_index
from src.dashboard.lore import timeline as lore_timeline
from src.server import routes
from src.shared.errors import JobError

INDEX = {"characters": [
    {"id": "thalassa", "name": "Thalassa", "aliases": ["Grand Arbiter Thalassa"]},
    {"id": "scarlett", "name": "Scarlett"},
    {"id": "rose", "name": "Rose"},
    {"id": "michiko", "name": "Michiko"},
]}

BIBLE = """# Lore

## 8. Backstory timeline

Relative order only; unplaced items at the end.

1. **Capture.** Grand Arbiter Thalassa is taken.
2. **Staying.** Thalassa chooses to stay.
3. **Thalassa’s Reward** (§6.1), after she has chosen to stay; not dated against Scarlett.
4. **Scarlett's contract.** The target is missing.

**Rose and the Arbiter post**, before item 1. Rose sought the post.
**Returning**, after Rose and the Arbiter post. Another named beat.
**Michiko.** Where this sits against the numbered events is not dated.

**Not placed:** when Scarlett received the commission; the start of [the duel](scarlett.md).

---

## 9. Recurring motifs
9. This line belongs to another section.
"""


class LoreTimelineTests(unittest.TestCase):
    def parse(self, bible=BIBLE):
        return lore_timeline.parse_timeline(bible.splitlines(), INDEX)

    def test_spine_is_document_order_without_invented_edges(self):
        result = self.parse()
        self.assertEqual([row["id"] for row in result["spine"]],
                         ["capture", "staying", "thalassa-s-reward", "scarlett-s-contract"])
        self.assertEqual([(row["before"], row["after"]) for row in result["constraints"]], [
            ("staying", "thalassa-s-reward"),
            ("rose-and-the-arbiter-post", "capture"),
            ("rose-and-the-arbiter-post", "returning"),
        ])
        first = result["spine"][0]
        self.assertEqual(first["entity_ids"], ["thalassa"])
        self.assertEqual(first["source"], {
            "file": lore_index.LORE_BIBLE_REL,
            "anchor": "#8-backstory-timeline",
            "line": 7,
            "quote": "**Capture.** Grand Arbiter Thalassa is taken.",
        })
        self.assertIn("before item 1", result["constraints"][1]["source"]["quote"])

    def test_unplaced_items_are_cited_separately(self):
        result = self.parse()
        self.assertEqual([row["id"] for row in result["constrained"]],
                         ["rose-and-the-arbiter-post", "returning"])
        self.assertEqual([row["entity_ids"] for row in result["unplaced"]],
                         [["michiko"], ["scarlett"], []])
        self.assertEqual(result["unplaced"][1]["source"]["line"],
                         result["unplaced"][2]["source"]["line"])

    def test_malformed_header_numbering_or_reference_fails_loudly(self):
        variants = (
            (BIBLE.replace("## 8. Backstory timeline", "## 8. Timeline"), "heading"),
            (BIBLE.replace("2. **Staying.", "3. **Staying."), "consecutive"),
            (BIBLE.replace("before item 1", "before item 10"), "unknown placement"),
            (BIBLE.replace("4. **Scarlett", "**Scarlett"), "unnumbered event"),
            (BIBLE.replace("before item 1", "after Returning"), "cycle"),
        )
        for text, error in variants:
            with self.subTest(error=error):
                with self.assertRaisesRegex(lore_index.LoreIndexError, error):
                    self.parse(text)

    def test_get_route_exposes_report_and_surfaces_parse_error(self):
        def get():
            return routes.handle("GET", "/lore/timeline", {}, None, b"", None)

        with patch.object(lore_index, "_read_lines", return_value=BIBLE.splitlines()), \
             patch.object(lore_index, "build_index", return_value=INDEX):
            self.assertTrue(routes.claims("GET", "/lore/timeline"))
            self.assertFalse(routes.claims("POST", "/lore/timeline"))
            status, result, kind = get()
            self.assertEqual((status, result, kind),
                             (200, self.parse(), "application/json; charset=utf-8"))
        with patch.object(lore_index, "_read_lines", return_value=[]), \
             patch.object(lore_index, "build_index", return_value=INDEX):
            with self.assertRaises(JobError) as error:
                get()
            self.assertEqual(error.exception.status, 500)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_live_timeline(self):
        repo = HOST
        result = lore_timeline.build_timeline(repo)
        self.assertTrue(result["spine"])
        self.assertTrue(result["constraints"])
        self.assertTrue(result["unplaced"])
