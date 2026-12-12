"""Synthetic Markdown and live registration coverage for #300."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rp_host import HOST, needs_host
from src.dashboard.api import lore
from src.server import routes
from src.dashboard.lore import concordance as lore_concordance


class LoreConcordanceTests(unittest.TestCase):
    def setUp(self):
        worktree = tempfile.TemporaryDirectory()
        self.addCleanup(worktree.cleanup)
        self.repo = Path(worktree.name)
        self.brief = "docs/design/characters/bosses/thalassa.md"
        self.index = {
            "characters": [
                {"id": "thalassa", "name": "Thalassa",
                 "aliases": ["Grand Arbiter Thalassa"], "brief": {"file": self.brief}},
                {"id": "charlotte", "name": "Charlotte", "aliases": ["Commander Charlotte"]},
            ],
            "regions": [
                {"id": "iron_conservatory", "title": "Iron Conservatory",
                 "aliases": ["The Iron Conservatory"],
                 "buildings": [{"id": "velvet_salon", "title": "Velvet Salon"}]},
            ],
            "factions": [{"id": "conservatory_faction", "name": "The Iron Conservatory"}],
        }

    def write(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_aliases_and_ids_with_context_and_longest_form(self):
        path = self.write(self.brief, "# The Examiner\n\n"
                          "Grand Arbiter Thalassa met thalassa. Thalassar left.\n"
                          "The Iron Conservatory contains the Velvet Salon.\n")
        report = lore_concordance.scan(self.repo, [path], self.index)
        by_id = {entity["id"]: entity for entity in report["entities"]}
        mentions = by_id["thalassa"]["occurrences"]
        self.assertEqual([row["text"] for row in mentions],
                         ["Grand Arbiter Thalassa", "thalassa"])
        self.assertEqual(mentions[0]["anchor"], "#the-examiner")
        self.assertEqual(mentions[0]["line"], 3)
        self.assertEqual(mentions[0]["file"], self.brief)
        self.assertIn("Thalassar left.", mentions[0]["context"])
        for key in ("iron_conservatory", "conservatory_faction", "velvet_salon"):
            self.assertEqual(len(by_id[key]["occurrences"]), 1)

    def test_near_miss_and_cross_link_mismatch_are_advisories(self):
        text = ("# References\nThalasa and Thalsasa.\n"
                "[Commander Charlotte](characters/bosses/thalassa.md#title)\n"
                "[Grand Arbiter Thalassa](characters/bosses/thalassa.md)\n"
                "[File](characters/thalassa.md)\n")
        path = self.write("docs/design/run_structure.md", text)
        report = lore_concordance.scan(self.repo, [path], self.index)
        self.assertEqual([(f["kind"], f["text"]) for f in report["findings"]], [
            ("near_miss", "Thalasa"), ("near_miss", "Thalsasa"),
            ("alias_mismatch", "Commander Charlotte")])
        self.assertEqual(report["findings"][-1]["entity_ids"], ["thalassa"])
        self.assertEqual(path.read_text(encoding="utf-8"), text)
        entity = next(e for e in report["entities"] if e["id"] == "thalassa")
        self.assertEqual([m["line"] for m in entity["occurrences"]], [4])

    def test_retired_names_are_retired_not_near_miss(self):
        # #305: lore_bible §1 rule 5 retires names; they are not typos.
        index = dict(self.index)
        index["characters"] = self.index["characters"] + [
            {"id": "seraphine", "name": "Seraphine", "aliases": ["Seraphine"]},
            {"id": "aster", "name": "Aster Kensington", "aliases": ["Aster"]}]
        index["retired_names"] = [
            {"name": "Lady Séraphine", "former_of": "aster"},
            {"name": "Séraphine", "former_of": "aster"},
            {"name": "Quicksilver Mirror", "former_of": "aster"}]
        path = self.write("docs/design/run_structure.md",
                          "# Names\nBoss 2 was Lady Séraphine / Quicksilver Mirror.\n"
                          "Plain Séraphine too. Seraphin is a typo.\n")
        report = lore_concordance.scan(self.repo, [path], index)
        self.assertEqual([(f["kind"], f["text"], f["entity_ids"]) for f in report["findings"]], [
            ("retired", "Lady Séraphine", ["aster"]),
            ("retired", "Quicksilver Mirror", ["aster"]),
            ("retired", "Séraphine", ["aster"]),
            ("near_miss", "Seraphin", ["seraphine"])])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_live_repo_has_no_near_miss_for_retired_names(self):
        repo = HOST
        report = lore_concordance.concordance(repo)
        near = [f for f in report["findings"] if f["kind"] == "near_miss"]
        self.assertFalse([f for f in near if "raphine" in f["text"]], near)
        self.assertTrue(any(f["kind"] == "retired" for f in report["findings"]))

    def test_repeated_headings_and_mermaid_anchor(self):
        path = self.write(self.brief, "# Summary\n## Time\n```mermaid\n# Not a heading\n"
                          "Thalassa\n```\n## Time\nCharlotte\n")
        report = lore_concordance.scan(self.repo, [path], self.index)
        by_id = {e["id"]: e["occurrences"] for e in report["entities"]}
        self.assertEqual(by_id["thalassa"][0]["anchor"], "#time")
        self.assertEqual(by_id["charlotte"][0]["anchor"], "#time-1")

    def test_cache_invalidation_and_read_only_route(self):
        self.write(lore_concordance.lore_index.WORLD_MAP_REL, "{}")
        self.write(self.brief, "# Title\nThalassa\n")
        with patch.object(lore_concordance.lore_index, "build_index",
                          return_value=self.index) as indexed:
            first = lore_concordance.concordance(self.repo, "Grand Arbiter Thalassa")
            self.assertEqual(len(first["entities"][0]["occurrences"]), 1)
            with patch.object(lore, "repo_root", return_value=self.repo):
                self.assertTrue(routes.claims("GET", "/lore/concordance"))
                self.assertFalse(routes.claims("POST", "/lore/concordance"))
                status, report, _ = routes.handle(
                    "GET", "/lore/concordance", {"term": ["THALASSA"]}, None, b"", None)
            self.assertEqual((status, report), (200, first))
            self.assertEqual(indexed.call_count, 1)
            self.write(self.brief, "# Title\nThalassa twice: Thalassa.\n")
            next_report = lore_concordance.concordance(self.repo, "thalassa")
            self.assertEqual(len(next_report["entities"][0]["occurrences"]), 2)
            self.assertEqual(indexed.call_count, 2)
