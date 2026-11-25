"""regress.py and sheet_status.py behaviour around the skip_seeds sheet key.

The character-3 sheet skips eyes_closed seeds 7 and 101 (T48: the eyes never
close on those seeds). These tests pin how the regress runner and the roster
report that decision: the summary table shows `skip` cells, the dry run counts
skipped combos out of the render plan, a compare against a run made before the
skip lists the seeds under "Skipped (sheet skip_seeds)" (not Gone), and the
roster counts a row whose cells are all ok/skip as ok.
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import regress, sheet_status  # noqa: E402

EYES_CLOSED_23 = {
    "render": "character-3_eyes_closed_seed23",
    "path": "/tmp/character-3_eyes_closed_seed23.png",
    "drift": 4.0,
    "smeared": False,
    "recoloured": False,
    "desaturated": False,
    "over_drift": False,
    "ok": True,
    "retries": 0,
}


def run_main(argv: list[str]) -> tuple[int, str]:
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout):
        code = regress.main(argv)
    return code, stdout.getvalue()


class SkipSeedsRegressTests(unittest.TestCase):
    def test_summarise_marks_skipped_seeds_as_skip_cells(self):
        text = regress.summarise(
            ["character-3"], [7, 23, 101], {"character-3": [EYES_CLOSED_23]}, 1.0
        )
        self.assertIn("| eyes_closed | skip | 4.0 ok | skip |", text)

    def test_dry_run_lists_skips_outside_the_render_count(self):
        code, out = run_main(["--dry-run", "--sheet", "character-3", "--expression", "eyes_closed"])
        self.assertEqual(code, 0)
        lines = out.splitlines()
        skip_lines = [line for line in lines if line.startswith("  skip")]
        self.assertTrue(any("character-3_eyes_closed_seed7" in line for line in skip_lines))
        self.assertTrue(any("character-3_eyes_closed_seed101" in line for line in skip_lines))
        self.assertIn("would render  character-3_eyes_closed_seed23", out)
        self.assertIn("1 render(s)", out)

    def test_compare_reports_previously_rendered_skipped_seeds_as_skipped(self):
        old = {
            ("character-3", "eyes_closed", 7): True,
            ("character-3", "eyes_closed", 23): True,
            ("character-3", "eyes_closed", 101): True,
        }
        new = {("character-3", "eyes_closed", 23): True}
        skipped = {
            ("character-3", "eyes_closed", 7),
            ("character-3", "eyes_closed", 101),
        }
        text = regress.compare_verdicts(old, new, skipped=skipped)
        self.assertIn("### Skipped (sheet skip_seeds) (2)", text)
        self.assertIn("`character-3/eyes_closed/seed7`", text)
        self.assertIn("`character-3/eyes_closed/seed101`", text)
        self.assertIn("### Gone (not rendered now) (0)", text)

    def test_skip_seeds_for_tolerates_null_and_missing(self):
        self.assertEqual(regress.skip_seeds_for({}, "eyes_closed"), set())
        self.assertEqual(regress.skip_seeds_for({"skip_seeds": None}, "eyes_closed"), set())
        self.assertEqual(
            regress.skip_seeds_for({"skip_seeds": {"eyes_closed": [7]}}, "smile"), set()
        )
        self.assertEqual(
            regress.skip_seeds_for({"skip_seeds": {"eyes_closed": [7]}}, "eyes_closed"), {7}
        )

    def test_skip_verdict_keys_from_the_real_character_3_sheet(self):
        keys = regress.skip_verdict_keys(["character-3"], [7, 23, 101])
        self.assertEqual(
            keys,
            {("character-3", "eyes_closed", 7), ("character-3", "eyes_closed", 101)},
        )
        self.assertEqual(regress.skip_verdict_keys(["character-3"], [23]), set())

    def test_skip_verdict_keys_tolerates_null_and_filters_seeds(self):
        sheet = {"skip_seeds": {"smile": [7], "teasing": None}}
        with mock.patch.object(regress.character_sheet, "load_sheet", return_value=sheet):
            self.assertEqual(
                regress.skip_verdict_keys(["ghost"], [7]),
                {("ghost", "smile", 7)},
            )
            self.assertEqual(regress.skip_verdict_keys(["ghost"], None), {("ghost", "smile", 7)})
            self.assertEqual(regress.skip_verdict_keys(["ghost"], [23]), set())

    def test_skip_verdict_keys_tolerates_null_skip_seeds(self):
        with mock.patch.object(
            regress.character_sheet, "load_sheet", return_value={"skip_seeds": None}
        ):
            self.assertEqual(regress.skip_verdict_keys(["ghost"], [7]), set())

    def test_sheet_status_counts_skip_cells_as_ok(self):
        summary = (
            "# Character sheet regress — 2026-11-20\n"
            "\n"
            "## character-3\n"
            "\n"
            "| state | seed 7 | seed 23 | seed 101 |\n"
            "| --- | --- | --- | --- |\n"
            "| eyes_closed | skip | 4.0 ok | skip |\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "summary.md"
            path.write_text(summary, encoding="utf-8")
            sections = sheet_status.parse_summary(path)
        self.assertEqual(sections["character-3"], {"rows": 1, "ok": 1})


if __name__ == "__main__":
    unittest.main()
