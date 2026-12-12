"""Tests for the aging open-questions report (#299).

Synthetic-repo tests pin marker calibration and ``git log -L`` introduction
ages (including the in-place-edit case: a later edit must NOT reset the age).
Live-repo tests pin grouping (joint brief groups, region groups) and the lint
gap merge. No lore is ever written; every repo under test is tmp or the
checkout itself, and the report is read-only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.dashboard.lore import open_questions as lore_open_questions
from src.server import routes

from rp_host import HOST, needs_host

REPO = HOST


def make_repo(steps: list[tuple[str, dict[str, str]]]) -> Path:
    """Tmp git repo; each step is (message, {relpath: content}) with the
    committer/author date pinned per step so ages are knowable."""
    tmp = Path(tempfile.mkdtemp(prefix="rp_open_questions_"))
    subprocess.run(["git", "init", "-q", str(tmp)], check=True,
                   capture_output=True)
    for index, (message, files) in enumerate(steps):
        date = f"2026-01-{index + 1:02d}T12:00:00+00:00"
        for rel, content in files.items():
            path = tmp / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        subprocess.run(["git", "-C", str(tmp), "add", "-A"], check=True,
                       capture_output=True)
        subprocess.run(
            ["git", "-C", str(tmp), "-c", "user.name=Test",
             "-c", "user.email=test@example.com", "commit", "-q", "-m", message],
            check=True, capture_output=True, env=env)
    return tmp


def commit_for(repo: Path, marker: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), "log", "--format=%H", "--grep", marker],
        check=True, capture_output=True, text=True)
    return out.stdout.splitlines()[0].strip()[:8]


class MarkerCalibrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = make_repo([
            ("v1 markers", {
                "docs/design/bibles/lore_bible.md": (
                    "# Lore bible\n\n"
                    "## Still open\n"
                    "TODO(overseer): alpha question\n"
                    "Ceiling at 66% [H] until playtesting\n"
                    "The question is open\n"
                    "Open questions stay open\n"
                    "wardrobe: an open shirt and a narrow open midriff\n"
                    "anatomy: the mouth is open\n"
                    "pose: that recline is also her Open pose\n"
                ),
            }),
        ])
        self.addCleanup(shutil.rmtree, self.repo, True)

    def entries(self):
        return lore_open_questions.scan_sources(self.repo)

    def quotes(self):
        return {e["quote"] for e in self.entries()}

    def test_decided_markers_found(self):
        quotes = self.quotes()
        self.assertTrue(any("TODO(overseer): alpha" in q for q in quotes))
        self.assertTrue(any("[H] until playtesting" in q for q in quotes))
        self.assertTrue(any("The question is open" in q for q in quotes))
        self.assertTrue(any("Open questions stay open" in q for q in quotes))

    def test_wardrobe_and_anatomy_prose_excluded(self):
        quotes = self.quotes()
        self.assertFalse(any("open shirt" in q for q in quotes))
        self.assertFalse(any("open midriff" in q for q in quotes))
        self.assertFalse(any("mouth is open" in q for q in quotes))
        self.assertFalse(any("Open pose" in q for q in quotes))

    def test_marker_names_per_entry(self):
        by_quote = {e["quote"]: e for e in self.entries()}
        alpha = next(e for e in self.entries() if "alpha question" in e["quote"])
        self.assertIn("todo-overseer", alpha["markers"])
        hyp = next(e for e in self.entries() if "[H]" in e["quote"])
        self.assertIn("hypothesis", hyp["markers"])
        # #311: a heading only labels the section; it is not a question.
        self.assertFalse(any(e["quote"].startswith("## Still open") for e in self.entries()))
        for entry in self.entries():
            self.assertTrue(entry["markers"])


class MetaLineTests(unittest.TestCase):
    """#311: headings, TOC links, table headers and pointers are not questions."""

    def markers(self, line):
        return lore_open_questions._line_markers(line, is_json=False)

    def test_headings_drop_open_and_question_mark_but_keep_tags(self):
        self.assertEqual(self.markers("## 11. Open decisions, and what is not open"), [])
        self.assertEqual(self.markers("### 9.6 Still open"), [])
        self.assertEqual(self.markers("## 13. Open items"), [])
        self.assertEqual(self.markers("## Why now?"), [])
        self.assertEqual(self.markers("## 7. Co-op scaling [H]"), ["hypothesis"])
        self.assertEqual(self.markers("### Names TODO(overseer)"), ["todo-overseer"])

    def test_toc_table_header_and_pointer_lines(self):
        self.assertEqual(self.markers("- [11. Open questions](#11-open-questions)"), [])
        self.assertEqual(self.markers("| Phase | What is decided | What is open |"), [])
        self.assertEqual(self.markers(
            "> **Status**: draft. Open items are marked `TODO(overseer)`. Order follows x."), [])
        self.assertEqual(self.markers(
            "The rule, pairings and open questions are in [`gdd.md`](../gdd.md) §6."), [])

    def test_true_positives_survive(self):
        self.assertEqual(self.markers("**Still open.**"), ["open"])
        self.assertEqual(self.markers("Still open: the species' name."), ["open"])
        self.assertEqual(self.markers("Sample lines and audio remain open."), ["open"])
        self.assertEqual(self.markers("- **Lore still open**: `TODO(overseer)` - any tie."),
                         ["todo-overseer", "open"])
        self.assertEqual(self.markers("| Phase 2 | decided | still open, numbers |"), ["open"])

    def test_json_lines_are_never_meta(self):
        self.assertEqual(lore_open_questions._line_markers(
            '"notes": "Open items are marked TODO(overseer)"', is_json=True),
            ["todo-overseer", "open"])


class AgingTests(unittest.TestCase):
    def setUp(self) -> None:
        # v1: alpha TODO born. v2: lines inserted above it + a second file.
        # v3: alpha TODO edited in place + world_map.json marker born.
        self.repo = make_repo([
            ("v1 alpha", {
                "docs/design/bibles/lore_bible.md": (
                    "# Lore bible\n\nTODO(overseer): alpha\n"),
            }),
            ("v2 insert above", {
                "docs/design/bibles/lore_bible.md": (
                    "# Lore bible\n\n"
                    "A new first paragraph.\n"
                    "Another new line.\n\n"
                    "TODO(overseer): alpha\n"),
                "docs/design/characters/playable/new-card.md": (
                    "# Character 9\n\nStill open: the whole design.\n"),
            }),
            ("v3 edit and map", {
                "docs/design/bibles/lore_bible.md": (
                    "# Lore bible\n\n"
                    "A new first paragraph.\n"
                    "Another new line.\n\n"
                    "TODO(overseer): alpha, reworded\n"),
                "docs/design/characters/playable/new-card.md": (
                    "# Character 9\n\nStill open: the whole design.\n"),
                "game/data/world_map/world_map.json": (
                    '{"continent": {"regions": [\n'
                    '  {"id": "test_region", "notes": "TODO(overseer): pin?"}\n'
                    ']}}\n'),
            }),
        ])
        self.addCleanup(shutil.rmtree, self.repo, True)

    def test_introduction_ignores_later_edits(self):
        report = lore_open_questions.build_report(self.repo)
        alpha = self._find(report, "alpha, reworded")
        self.assertEqual(alpha["age"]["commit"],
                         commit_for(self.repo, "v1 alpha"))

    def test_shifted_and_later_borns(self):
        report = lore_open_questions.build_report(self.repo)
        char9 = self._find(report, "Still open: the whole design")
        self.assertEqual(char9["age"]["commit"],
                         commit_for(self.repo, "v2 insert above"))
        pin = self._find(report, "pin?")
        self.assertEqual(pin["age"]["commit"],
                         commit_for(self.repo, "v3 edit and map"))
        self.assertEqual(pin["anchor"], "test_region")

    def test_ages_have_date_and_subject(self):
        report = lore_open_questions.build_report(self.repo)
        for group in report["groups"]:
            for question in group["questions"]:
                if question["source"] == "lint":
                    continue
                age = question["age"]
                self.assertIsNotNone(age, question["quote"])
                self.assertEqual(len(age["commit"]), 8)
                self.assertIn("T", age["date"])
                self.assertTrue(age["subject"])

    def test_report_survives_unindexable_repo(self):
        # No mermaid fence / no real lore structure: the index is not
        # servable, grouping falls back to file stems, lint reports not-ok.
        report = lore_open_questions.build_report(self.repo)
        self.assertFalse(report["lint_ok"])
        self.assertIsNotNone(report["lint_error"])
        stems = {g["id"] for g in report["groups"]}
        self.assertIn("lore_bible", stems)
        self.assertIn("new-card", stems)
        self.assertIn("world_map", stems)

    def test_group_sort_oldest_first(self):
        report = lore_open_questions.build_report(self.repo)
        dated = [g["oldest"] for g in report["groups"] if g["oldest"]]
        self.assertEqual(dated, sorted(dated))
        for group in report["groups"]:
            ages = [q["age"]["date"] for q in group["questions"] if q["age"]]
            self.assertEqual(ages, sorted(ages))

    def test_json_round_trip_and_determinism(self):
        first = lore_open_questions.build_report(self.repo)
        second = lore_open_questions.build_report(self.repo)
        self.assertEqual(
            json.dumps(first, indent=2, sort_keys=True),
            json.dumps(second, indent=2, sort_keys=True))
        loaded = json.loads(json.dumps(first))
        self.assertEqual(loaded["counts"], first["counts"])

    def _find(self, report: dict, needle: str) -> dict:
        for group in report["groups"]:
            for question in group["questions"]:
                if needle in question["quote"]:
                    return question
        self.fail(f"question not found: {needle}")


class SummaryAndCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = make_repo([
            ("v1", {"docs/design/bibles/lore_bible.md":
                    "# B\n\nTODO(overseer): old thing\n"}),
            ("v2", {"docs/design/characters/playable/new-card.md":
                    "# C\n\nTODO(overseer): newer thing\n"}),
        ])
        self.addCleanup(shutil.rmtree, self.repo, True)

    def test_markdown_summary(self):
        report = lore_open_questions.build_report(self.repo)
        text = lore_open_questions.summary_markdown(report)
        self.assertIn("# Lore open questions", text)
        self.assertIn("old thing", text)
        self.assertIn("newer thing", text)
        self.assertIn("lore_bible", text)
        self.assertLess(text.index("old thing"), text.index("newer thing"))

    def test_top_limits_global_list(self):
        report = lore_open_questions.build_report(self.repo)
        text = lore_open_questions.summary_markdown(report, top=1)
        self.assertIn("1 oldest open questions", text)
        self.assertIn("old thing", text)
        self.assertNotIn("newer thing", text.split("oldest open questions", 1)[1])

    def test_cli_json_and_markdown(self):
        from io import StringIO
        import contextlib
        buf = StringIO()
        with contextlib.redirect_stdout(buf):
            rc = lore_open_questions.main(["--repo", str(self.repo), "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertGreater(parsed["counts"]["questions"], 0)
        buf = StringIO()
        with contextlib.redirect_stdout(buf):
            rc = lore_open_questions.main(["--repo", str(self.repo)])
        self.assertEqual(rc, 0)
        self.assertIn("# Lore open questions", buf.getvalue())


class LiveRepoTests(unittest.TestCase):
    """The real checkout: grouping via the index, lint gap merge, route."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.report = lore_open_questions.build_report(REPO)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_scale(self):
        counts = self.report["counts"]
        self.assertGreater(counts["questions"], 100)
        self.assertGreater(counts["aged"], 100)
        self.assertGreater(counts["lint_gaps"], 0)
        self.assertTrue(self.report["lint_ok"], self.report.get("lint_error"))

    def test_no_heading_or_toc_rows_on_live_repo(self):
        for group in self.report["groups"]:
            for q in group["questions"]:
                if q.get("source") != "doc" or "lint" in q.get("markers", []):
                    continue
                self.assertFalse(q["quote"].startswith("#") and set(q["markers"]) <= {"open", "question-mark"}, q)
                self.assertNotRegex(q["quote"], r"^\s*[-*]\s+\[[^\]]*\]\(#", q)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_circlet_guard_joint_group(self):
        joint = next(g for g in self.report["groups"]
                     if g["id"].startswith("circlet_guard+"))
        for cid in ("louise", "maelis", "kestra", "victoria"):
            self.assertIn(cid, joint["id"])
        self.assertGreaterEqual(len(joint["questions"]), 4)

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_region_group_for_world_map(self):
        world = [g for g in self.report["groups"]
                 if any(q["source"] == "json" for q in g["questions"])]
        self.assertTrue(world)
        for group in world:
            for question in group["questions"]:
                if question["source"] != "json":
                    continue
                if question["anchor"] is None:
                    # Continent-level notes sit above every region id.
                    self.assertEqual(group["id"], "world_map")
                else:
                    self.assertEqual(group["id"], question["anchor"])

    def test_every_doc_entry_aged(self):
        for group in self.report["groups"]:
            for question in group["questions"]:
                if question["source"] == "lint":
                    self.assertIsNone(question["age"])
                    continue
                self.assertIsNotNone(question["age"], question["quote"])

    @needs_host("docs/design/bibles/lore_bible.md")
    def test_route_claims_and_formats(self):
        self.assertTrue(routes.claims("GET", "/lore/open-questions"))
        self.assertFalse(routes.claims("POST", "/lore/open-questions"))
        status, body, ctype = routes.handle(
            "GET", "/lore/open-questions", {}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertIn("text/markdown", ctype)
        self.assertIn("# Lore open questions", body)
        status, body, ctype = routes.handle(
            "GET", "/lore/open-questions", {"format": ["json"]}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        self.assertIsInstance(body, dict)
        self.assertGreater(body["counts"]["questions"], 100)


if __name__ == "__main__":
    unittest.main()
