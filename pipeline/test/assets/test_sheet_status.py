"""sheet_status.py: the roster table over concept locks, sheets and the latest regress summary."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import sheet_status  # noqa: E402

PRESETS = {
    "format": "rp-character-presets@1",
    "tag_order": ["identity", "pose", "eyes", "expression", "head", "outfit", "scene", "style"],
    "face_slots": ["identity", "eyes", "expression", "head", "style"],
    "settings": {"workflow": "character_lock.v1", "seed": 1},
    "tags": {"style": "cel_shading"},
    "expressions": {"smile": {"tags": {"expression": "smile, closed_mouth"}}},
    "poses": {
        "hand_on_hip": {
            "tags": {"pose": "standing, hand_on_own_hip"},
            "skeleton": "hip",
            "area": [155, 268, 363, 720],
        }
    },
}


def _write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data)
    path.write_text(text, encoding="utf-8")


class SheetStatusTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.game = root / "game"
        self.concepts = self.game / "art" / "concepts"
        self.sheets = root / "sheets"
        self.regress = root / "regress"
        for name in (
            "mob-x/mob-x-combat.jpg",
            "mob-x/mob-x-draft.jpg",
            "mob-x/mob-x-concept.jpg",
            "mob-x/mob-x-concept-peach.jpg",
            "mob-x/mob-x-allure-t1.jpg",
            "elite-y/y-allure-t1.jpg",
        ):
            _write(self.concepts / name, "jpg")
        _write(self.concepts / "mob-x/notes.txt", "not a lock")
        _write(self.sheets / "_presets.json", PRESETS)
        _write(
            self.sheets / "mob-x.json",
            {
                "format": "rp-character-sheet@1",
                "id": "mob-x",
                "lock": "art/concepts/mob-x/mob-x-combat.jpg",
                "notes": "Two figures in this test scene.",
                "skeleton": {"scale": 0.9, "offset": [1, 2]},
                "settings": {"face_keep_box": [10, 20, 100, 200], "seed": 7},
                "recolour_ignore": [[0.1, 0.2, 0.3, 0.4]],
                "skip_poses": ["*"],
                "skip_expressions": ["*"],
                "skip_seeds": {"smile": [23, 101]},
                "poses": {
                    "own_pose": {
                        "tags": {"pose": "standing"},
                        "skeleton": "hip",
                        "area": [1, 2, 3, 4],
                    }
                },
                "tags": {"identity": "1girl, solo"},
            },
        )
        _write(
            self.sheets / "orphan.json",
            {
                "format": "rp-character-sheet@1",
                "id": "orphan",
                "lock": "art/concepts/orphan/neutral-locked.jpg",
                "tags": {"identity": "1girl, solo"},
            },
        )
        _write(
            self.sheets / "old-x.json",
            {
                "format": "rp-character-sheet@1",
                "id": "old-x",
                "lock": "art/concepts/mob-x/mob-x-draft.jpg",
                "tags": {"identity": "1girl, solo"},
            },
        )
        _write(
            self.sheets / "new-x.json",
            {
                "format": "rp-character-sheet@1",
                "id": "new-x",
                "lock": "art/concepts/mob-x/mob-x-concept-peach.jpg",
                "tags": {"identity": "1girl, solo"},
            },
        )
        _write(
            self.regress / "2026-01-01" / "summary.md",
            "# regress\n\n## mob-x\n\n| state | seed 7 | seed 23 |\n| --- | --- | --- |\n"
            "| smile | 1.0 ok | 2.0 ok |\n| own_pose | 3.0 drift | 1.0 ok |\n"
            "\n## old-x\n\n| state | seed 7 |\n| --- | --- |\n| smile | 1.0 ok |\n"
            "\n## Totals\n\n- x\n",
        )
        _write(
            self.regress / "2026-01-02" / "summary.md",
            "# regress\n\n## mob-x\n\n| state | seed 7 |\n| --- | --- |\n| smile | 1.0 ok |\n",
        )
        _write(
            self.regress / "2026-01-02b" / "summary.md",
            "# regress\n\n## mob-x\n\n| state | seed 7 | seed 23 |\n| --- | --- | --- |\n"
            "| smile | 1.0 ok | skip |\n| own_pose | 2.0 ok | 2.1 ok |\n"
            "\nSkin RGB means (thigh / belly):\n\n"
            "| state | seed 7 T/B | seed 23 T/B |\n| --- | --- | --- |\n"
            "| smile | 232,173,158 / 219,160,146 | 226,170,156 / 216,160,146 |\n",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _rows(self) -> tuple[list[dict[str, Any]], str | None]:
        return sheet_status.build_rows(self.concepts, self.sheets, self.regress, self.game)

    def test_find_candidates_lists_lock_patterns_only(self) -> None:
        found = sheet_status.find_candidates(self.concepts, self.game)
        self.assertEqual(
            found,
            [
                "art/concepts/elite-y/y-allure-t1.jpg",
                "art/concepts/mob-x/mob-x-allure-t1.jpg",
                "art/concepts/mob-x/mob-x-combat.jpg",
                "art/concepts/mob-x/mob-x-concept-peach.jpg",
                "art/concepts/mob-x/mob-x-concept.jpg",
                "art/concepts/mob-x/mob-x-draft.jpg",
            ],
        )

    def test_build_rows_matches_sheet_by_lock_and_counts(self) -> None:
        rows, date = self._rows()
        self.assertEqual(date, "2026-01-02")
        # mob-x-concept.jpg is hidden: it is the source of the derived -peach lock
        self.assertEqual(len(rows), 5)
        combat = next(row for row in rows if row["lock"].endswith("mob-x-combat.jpg"))
        self.assertEqual(combat["sheet"], "mob-x")
        self.assertIs(combat["skeleton"], True)
        # skip_expressions ["*"] dropped the shared one
        self.assertEqual(combat["expressions"], 0)
        # own pose only: skip_poses ["*"] dropped the shared one
        self.assertEqual(combat["poses"], 1)
        self.assertEqual(combat["pose_names"], ["own_pose"])
        self.assertEqual(combat["regress"], "2/2 rows ok")  # newest 2026-01-02* dir wins
        self.assertIn("skip_poses: *", combat["notes"])
        self.assertIn("skip_expressions: *", combat["notes"])
        self.assertIn("skip_seeds: smile=23,101", combat["notes"])
        self.assertIn("face_keep_box: [10, 20, 100, 200]", combat["notes"])
        self.assertIn("recolour_ignore: [[0.1, 0.2, 0.3, 0.4]]", combat["notes"])
        self.assertIn("seed: 7", combat["notes"])  # settings.seed override shows in the notes
        self.assertIn("multi-figure", combat["notes"])  # figure hint read from the sheet notes
        self.assertNotIn("superseded", combat["notes"])  # combat lock is not a -draft file

    def test_draft_lock_with_concept_sibling_is_marked_superseded(self) -> None:
        rows, _ = self._rows()
        draft = next(row for row in rows if row["lock"].endswith("mob-x-draft.jpg"))
        self.assertEqual(draft["sheet"], "old-x")
        self.assertIn("superseded", draft["notes"])

    def test_derived_lock_lists_its_sheet_and_hides_the_source(self) -> None:
        rows, _ = self._rows()
        self.assertFalse(any(row["lock"].endswith("mob-x-concept.jpg") for row in rows))
        peach = next(row for row in rows if row["lock"].endswith("mob-x-concept-peach.jpg"))
        self.assertEqual(peach["sheet"], "new-x")
        self.assertIn("derived from mob-x-concept.jpg", peach["notes"])

    def test_derived_lock_source_recognises_by_name_only(self) -> None:
        src = sheet_status.derived_lock_source(
            self.game, "art/concepts/mob-x/mob-x-concept-peach.jpg"
        )
        self.assertEqual(src, "art/concepts/mob-x/mob-x-concept.jpg")
        # no source file next to it -> not derived
        self.assertIsNone(
            sheet_status.derived_lock_source(self.game, "art/concepts/mob-x/mob-x-combat.jpg")
        )
        self.assertIsNone(
            sheet_status.derived_lock_source(self.game, "art/concepts/elite-y/y-allure-t1.jpg")
        )
        # a source with no derived sibling is not a derived lock either
        self.assertIsNone(
            sheet_status.derived_lock_source(self.game, "art/concepts/mob-x/mob-x-concept.jpg")
        )

    def test_unmatched_candidate_has_no_sheet(self) -> None:
        rows, _ = self._rows()
        allure = next(row for row in rows if row["lock"].endswith("y-allure-t1.jpg"))
        self.assertEqual(allure["sheet"], "")
        self.assertIs(allure["skeleton"], False)
        self.assertEqual(allure["notes"], "")
        self.assertEqual(allure["regress"], "unsheeted")
        self.assertEqual(allure["suggest"], "")  # no sheet in the elite-y concept dir

    def test_unsheeted_locks_get_a_nearest_suggested_sheet(self) -> None:
        rows, _ = self._rows()
        mob_allure = next(row for row in rows if row["lock"].endswith("mob-x-allure-t1.jpg"))
        self.assertEqual(mob_allure["sheet"], "")
        self.assertEqual(mob_allure["suggest"], "mob-x")  # sheets live in the same dir
        sheeted = next(row for row in rows if row["lock"].endswith("mob-x-combat.jpg"))
        self.assertEqual(sheeted["suggest"], "")  # only unsheeted locks get a suggestion

    def test_parse_summary_ignores_skin_table_and_counts_skip_as_ok(self) -> None:
        # 2026-01-02b has a Skin RGB means table under ## mob-x and a "skip" cell:
        # only the two state rows count, and smile (ok, skip) is ok
        counts = sheet_status.parse_summary(self.regress / "2026-01-02b" / "summary.md")
        self.assertEqual(counts, {"mob-x": {"rows": 2, "ok": 2}})

    def test_parse_summary_counts_rows_and_ok(self) -> None:
        counts = sheet_status.parse_summary(self.regress / "2026-01-01" / "summary.md")
        self.assertEqual(counts, {"mob-x": {"rows": 2, "ok": 1}, "old-x": {"rows": 1, "ok": 1}})

    def test_regress_cell_splits_latest_older_not_rendered_unsheeted(self) -> None:
        rows, _ = self._rows()
        by_sheet = {row["sheet"]: row for row in rows if row["sheet"]}
        # in the latest run (2026-01-02*): plain count
        self.assertEqual(by_sheet["mob-x"]["regress"], "2/2 rows ok")
        # only in an older run: count plus that run's date
        self.assertEqual(by_sheet["old-x"]["regress"], "1/1 rows ok (2026-01-01)")
        # sheeted but in no run at all
        self.assertEqual(by_sheet["new-x"]["regress"], "not rendered")
        # no sheet
        self.assertEqual(
            next(r for r in rows if r["lock"].endswith("y-allure-t1.jpg"))["regress"],
            "unsheeted",
        )

    def test_summary_index_keeps_newest_run_per_sheet(self) -> None:
        index = sheet_status.summary_index(self.regress)
        self.assertEqual(index["mob-x"], ("2026-01-02", {"rows": 2, "ok": 2}))
        self.assertEqual(index["old-x"], ("2026-01-01", {"rows": 1, "ok": 1}))

    def test_latest_summary_merges_same_date_dirs(self) -> None:
        latest = sheet_status.latest_summary(self.regress)
        assert latest is not None
        date, sections = latest
        self.assertEqual(date, "2026-01-02")
        self.assertEqual(sections["mob-x"], {"rows": 2, "ok": 2})

    def test_latest_summary_none_without_runs(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(sheet_status.latest_summary(Path(empty)))

    def test_markdown_and_json_output(self) -> None:
        rows, date = self._rows()
        table = sheet_status.render_markdown(rows, date)
        self.assertIn("| concept | lock | sheet |", table)
        self.assertIn("| notes |", table)
        self.assertIn("mob-x-combat.jpg", table)
        self.assertIn("2/2 rows ok", table)
        self.assertIn("face_keep_box: [10, 20, 100, 200]", table)
        self.assertIn("## Unsheeted locks (2)", table)
        self.assertIn("| `art/concepts/mob-x/mob-x-allure-t1.jpg` | mob-x |", table)
        with (
            mock.patch.object(sheet_status, "CONCEPTS_DIR", self.concepts),
            mock.patch.object(sheet_status, "SHEETS_DIR", self.sheets),
            mock.patch.object(sheet_status, "REGRESS_ROOT", self.regress),
            mock.patch.object(sheet_status, "GAME_DIR", self.game),
        ):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(sheet_status.main([]), 0)
            self.assertIn("# Roster status", out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(sheet_status.main(["--json"]), 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["regress_latest"], "2026-01-02")
            self.assertEqual(len(payload["rows"]), 5)


if __name__ == "__main__":
    unittest.main()
