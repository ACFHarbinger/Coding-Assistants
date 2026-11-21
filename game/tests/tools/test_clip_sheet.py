"""clip_sheet.py: schema, naming, and GPU-free dry-run via regress.py --kind clip."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
GAME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))

import clip_sheet  # noqa: E402
import regress  # noqa: E402

EXISTING_STILL = "art/concepts/character-1/neutral-locked.jpg"


def _sheet(**overrides: object) -> dict:
    data: dict = {
        "format": "rp-clip-sheet@1",
        "id": "demo-clip",
        "kind": "clip",
        "source": {"still": EXISTING_STILL},
        "route": "local_i2v",
        "seeds": [7, 23],
        "beats": [
            {
                "id": "glance",
                "fps": 24,
                "duration_s": 6,
            }
        ],
        "metrics": {
            "max_flicker": None,
            "smeared": None,
            "max_smear_cells": None,
            "max_frame_drift": None,
            "max_recolour_cells": None,
            "max_desat_cells": None,
        },
    }
    data.update(overrides)
    return data


def run_main(argv: list[str]) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = regress.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class NamingTests(unittest.TestCase):
    def test_take_filename_uses_ogv_pattern(self):
        self.assertEqual(
            clip_sheet.take_filename("demo-clip", "glance", 7),
            "demo-clip_glance_seed7.ogv",
        )


class SchemaTests(unittest.TestCase):
    def test_valid_sheet_with_existing_still_has_no_errors(self):
        errors = clip_sheet.validate_sheet(_sheet(), game_dir=GAME)
        self.assertEqual(errors, [])

    def test_rejects_missing_source_and_mp4_import_path(self):
        data = _sheet()
        data["source"]["still"] = "art/concepts/no-such-still.jpg"
        errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(any("missing file" in item for item in errors))

        data = _sheet()
        data["beats"][0]["import_path"] = "res://art/concepts/demo.mp4"
        errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(any("import_path" in item for item in errors))

    def test_rejects_unknown_route_and_tier_field(self):
        data = _sheet(route="wan-fun")
        errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(any("route" in item for item in errors))

        data = _sheet()
        data["source"]["tier"] = "T1"
        errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(any("unexpected property 'tier'" in item for item in errors))

    def test_metric_placeholders_are_allowed(self):
        data = _sheet(metrics={})
        self.assertEqual(clip_sheet.validate_sheet(data, game_dir=GAME), [])

    def test_accepts_ogv_import_path(self):
        data = _sheet()
        data["beats"][0]["import_path"] = "res://art/concepts/demo-clip_glance_seed7.ogv"
        self.assertEqual(clip_sheet.validate_sheet(data, game_dir=GAME), [])


class PlanAndDryRunTests(unittest.TestCase):
    def test_plan_jobs_is_beats_times_seeds(self):
        jobs = clip_sheet.plan_jobs(_sheet())
        names = [job.filename for job in jobs]
        self.assertEqual(
            names,
            ["demo-clip_glance_seed7.ogv", "demo-clip_glance_seed23.ogv"],
        )

    def test_dry_run_lists_takes_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as raw:
            sheets_dir = Path(raw) / "clips"
            sheets_dir.mkdir()
            (sheets_dir / "demo-clip.json").write_text(json.dumps(_sheet()), encoding="utf-8")
            scratch = Path(raw) / "out"
            scratch.mkdir()
            stdout = io.StringIO()
            code = clip_sheet.dry_run(
                ["demo-clip"],
                None,
                sheets_dir=sheets_dir,
                game_dir=GAME,
                out=stdout,
            )
            self.assertEqual(code, 0)
            text = stdout.getvalue()
            self.assertIn("demo-clip_glance_seed7.ogv", text)
            self.assertIn("demo-clip_glance_seed23.ogv", text)
            self.assertIn("1 sheet(s); 2 take(s)", text)
            self.assertEqual(list(scratch.iterdir()), [])

    def test_regress_kind_clip_dry_run_uses_fixture_dir(self):
        with tempfile.TemporaryDirectory() as raw:
            sheets_dir = Path(raw) / "clips"
            sheets_dir.mkdir()
            (sheets_dir / "demo-clip.json").write_text(json.dumps(_sheet()), encoding="utf-8")
            scratch = Path(raw) / "out"
            scratch.mkdir()
            with mock.patch.object(clip_sheet, "SHEETS_DIR", sheets_dir):
                code, out, err = run_main(["--kind", "clip", "--dry-run"])
            self.assertEqual(code, 0, err)
            self.assertIn("would plan    demo-clip_glance_seed7.ogv", out)
            self.assertEqual(list(scratch.iterdir()), [])

    def test_regress_kind_clip_without_dry_run_is_refused(self):
        code, _, err = run_main(["--kind", "clip"])
        self.assertEqual(code, 2)
        self.assertIn("only supports --dry-run", err)

    def test_regress_default_kind_is_unchanged_stills_dry_run(self):
        code, out, err = run_main(["--dry-run", "--sheet", "character-1", "--seeds", "7"])
        self.assertEqual(code, 0, err)
        self.assertIn("would render", out)

    def test_unknown_clip_sheet_exits_2(self):
        code, _, err = run_main(["--kind", "clip", "--dry-run", "--sheet", "no-such-clip"])
        self.assertEqual(code, 2)
        self.assertIn("unknown clip sheet", err)


if __name__ == "__main__":
    unittest.main()
