"""Synthetic Markdown checks and strict baseline behavior for #306."""

import json
import subprocess
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src import main
from src.dashboard.api import lore
from src.dashboard.files import docs_links
from src.server import routes
from src.shared.errors import JobError


class DocsLinkTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)

    def write(self, name, text):
        file = self.repo / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def test_local_links_and_relative_fragments(self):
        self.write("docs/source.md",
                   "# Source\n[Good](target.md#résumé--notes) [bad](absent.md)\n"
                   "[Wrong heading](target.md#other) [Here](#source)\n"
                   "[Remote](https://example.com/missing#test)\n")
        self.write("docs/target.md", "# Résumé & Notes\n")
        result = docs_links.report(self.repo)
        self.assertEqual(result["counts"]["local_links"], 4)
        self.assertEqual([(row["kind"], row["line"], row["target"])
                          for row in result["findings"]], [
            ("missing-file", 2, "absent.md"),
            ("missing-anchor", 3, "target.md#other"),
        ])

    def test_duplicate_headings_setext_and_anchors_reserve_slugs(self):
        self.write("docs/source.md", "# Repeat\n## Repeat\n"
                   "Another heading\n---------------\n"
                   "### Repeat-1\n"
                   '<a name="extra"></a>\n'
                   "[First](#repeat) [Second](#repeat-1) [Setext](#another-heading)\n"
                   "[Collision](#repeat-1-1) [Explicit](#extra) [Missing](#repeat-2)\n")
        findings = docs_links.report(self.repo)["findings"]
        self.assertEqual([row["target"] for row in findings], ["#repeat-2"])

    def test_pandoc_heading_id_resolves_sources_fragment(self):
        self.write("docs/report.md",
                   "# **Sources** {#sources}\n"
                   "See [[1]](#sources) and [[2]](#missing).\n")
        self.write("docs/checklist.md",
                   "## 6. Sources {#sources}\n"
                   "[Back](#sources)\n")
        report = docs_links.report(self.repo)
        self.assertEqual(
            [(row["source"], row["target"]) for row in report["findings"]],
            [("docs/report.md", "#missing")],
        )

    def test_reference_escaped_and_wrapped_paths_ignore_examples(self):
        self.write("docs/source.md",
                   "# Notes\n[Nearby](<target file.md#section>)\n"
                   "[Wrapped](\n target%20file.md#section)\n"
                   "[Ref][here]\n\n[here]: target%20file.md#section\n"
                   "```markdown\n[Example](missing.md)\n```\n"
                   "See `[example](missing.md)`.\n"
                   "<!-- [Example](missing.md) -->\n"
                   "![Illustration](image\\(1\\).png)\n")
        self.write("docs/target file.md", "# Section\n")
        self.write("docs/image(1).png", "")
        report = docs_links.report(self.repo)
        self.assertEqual(report["counts"]["local_links"], 4)
        self.assertEqual(report["findings"], [])

    def test_art_citations_distinguish_linked_and_inline_paths(self):
        self.write("docs/design/bibles/test.md",
                   "Owned art: `game/art/concepts/an asset.png`.\n"
                   "Missing art: game/art/concepts/lost.png.\n"
                   "[game/art/concepts/bad.png](../../../game/art/concepts/bad.png)\n"
                   "Template: `game/art/concepts/*.png`.\n")
        self.write("game/art/concepts/an asset.png", "")
        report = docs_links.report(self.repo)
        self.assertEqual(report["counts"]["art_citations"], 2)
        self.assertEqual([row["kind"] for row in report["findings"]],
                         ["missing-art", "missing-file"])

    def test_baseline_survives_moved_lines_but_counts_new_copies(self):
        path = "docs/notes.md"
        link = "[Missing](lost.md)\n"
        self.write(path, link)
        baseline = docs_links.baseline_rows(docs_links.scan(self.repo)["findings"])
        self.write(docs_links.BASELINE, json.dumps(baseline))
        self.write(path, "\n\n" + link)
        with patch("common.paths.repo_root", return_value=self.repo):
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main.main(["docs-links", "--json", "--strict"]), 0)
            self.assertEqual(json.loads(output.getvalue())["findings"][0]["line"], 3)
            self.write(path, link * 2)
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main.main(["docs-links", "--json"]), 0)
            self.assertEqual(json.loads(output.getvalue())["counts"]["new"], 1)
            with redirect_stdout(StringIO()):
                self.assertEqual(main.main(["docs-links", "--strict"]), 1)


    def test_git_index_excludes_untracked_docs_and_reads_worktree_edits(self):
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.write("docs/design/notes.md", "[Original](old.md)\n")
        self.write("docs/website/node_modules/dependency/README.md", "[Ignored](missing.md)\n")
        self.write("docs/work-in-progress.md", "[Also ignored](absent.md)\n")
        subprocess.run(["git", "-C", self.repo, "add", "--", "docs/design/notes.md"], check=True)
        self.write("docs/design/notes.md", "[Edited](new.md)\n")
        report = docs_links.report(self.repo)
        self.assertEqual(report["counts"]["documents"], 1)
        self.assertEqual([f["target"] for f in report["findings"]], ["new.md"])

    def test_exported_tree_prunes_dependency_and_build_dirs(self):
        for folder in ("node_modules/dep", ".venv/pkg", "build-debug", "dist"):
            self.write(f"docs/website/{folder}/README.md", "[Ignored](missing.md)\n")
        self.write("docs/design/notes.md", "# Only source\n")
        report = docs_links.report(self.repo)
        self.assertEqual(report["counts"]["documents"], 1)
        self.assertEqual(report["findings"], [])

    def test_route_scopes_counts_and_rejects_invalid_options(self):
        for name in ("design", "planning", "archive"):
            self.write(f"docs/{name}/notes.md", f"[{name}](missing.md)\n")
        self.write("docs/README.md", "# Overview\n")

        def get(query):
            return routes.handle("GET", "/lore/docs-links", query, None, b"", None)

        with patch.object(lore, "repo_root", return_value=self.repo):
            self.assertTrue(routes.claims("GET", "/lore/docs-links"))
            self.assertFalse(routes.claims("POST", "/lore/docs-links"))
            status, result, content_type = get({})
            self.assertEqual((status, content_type), (200, "application/json; charset=utf-8"))
            self.assertEqual(result["counts"]["documents"], 3)
            self.assertEqual(result["counts"]["broken"], 2)
            for scope in ("design", "planning"):
                _, result, _ = get({"scope": [scope], "include_archive": ["1"]})
                self.assertEqual(result["counts"]["documents"], 2)
                self.assertEqual({f["source"] for f in result["findings"]},
                                 {f"docs/{scope}/notes.md", "docs/archive/notes.md"})
            for query in ({"scope": ["typo"]}, {"include_archive": ["yes"]}):
                with self.assertRaises(JobError) as error:
                    get(query)
                self.assertEqual(error.exception.status, 400)

    def test_route_suggests_a_slug_in_the_link_target_only(self):
        self.write("docs/design/notes.md",
                   "# Combat & Tactics\n[Cross-doc](../target.md#combat-tactic)\n"
                   "[Missing](missing.md#anchor)\n[Empty](../empty.md#section)\n")
        self.write("docs/target.md", "# Combat Tactics\n## Map Navigation\n")
        self.write("docs/empty.md", "No headings here.\n")
        with patch.object(lore, "repo_root", return_value=self.repo):
            code, report, _ = routes.handle(
                "GET", "/lore/docs-links", {"scope": ["design"]}, None, b"", None)
        self.assertEqual(code, 200)
        self.assertEqual([(f["kind"], f["suggestion"]) for f in report["findings"]], [
            ("missing-anchor", "combat-tactics"),
            ("missing-file", None),
            ("missing-anchor", None),
        ])
