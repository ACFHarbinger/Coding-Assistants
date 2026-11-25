"""clip_sheet.py: schema, naming, deny-file screen, and GPU-free dry-run."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
GAME = REPO_ROOT / "game"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import regress  # noqa: E402
from pipeline.src.assets.videos import clip_sheet  # noqa: E402
from pipeline.src.filter import banned_tags  # noqa: E402

EXISTING_STILL = "art/concepts/character-1/neutral-locked.jpg"

# Sensitive deny-list tests read the local deny file at run time (like the
# guard test) and never run on CI or cloud runners.
_CI_VARS = (
    "CI",
    "GITHUB_ACTIONS",
    "GITEA_ACTIONS",
    "FORGEJO_ACTIONS",
    "GITLAB_CI",
    "BUILDKITE",
    "CIRCLECI",
    "JENKINS_URL",
    "TF_BUILD",
    "ROGUE_PLAY_CLOUD",
)


def _on_ci() -> bool:
    return any(
        os.environ.get(name, "").strip().lower() not in ("", "0", "false", "no")
        for name in _CI_VARS
    )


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
            "max_flicker_median": None,
            "max_flicker_p95": None,
            "smeared": None,
            "max_smear_cells": None,
            "max_frame_drift": None,
            "max_recolour_cells": None,
            "max_desat_cells": None,
        },
    }
    data.update(overrides)
    return data


def _solid_png(path: Path, rgb: tuple[int, int, int]) -> None:
    from PIL import Image

    Image.new("RGB", (64, 64), rgb).save(path)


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

    def test_flicker_gate_is_two_sided_and_old_single_key_rejected(self):
        data = _sheet(metrics={"max_flicker_median": 2.5, "max_flicker_p95": 5.0})
        self.assertEqual(clip_sheet.validate_sheet(data, game_dir=GAME), [])

        data = _sheet(metrics={"max_flicker": 5.0})
        errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(any("unexpected property" in item for item in errors), errors)

    def test_first_last_frame_route_requires_existing_end_still(self):
        data = _sheet(route="first_last_frame")
        errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(any("end_still" in item for item in errors), errors)

        data = _sheet(
            route="first_last_frame",
            source={"still": EXISTING_STILL, "end_still": EXISTING_STILL},
        )
        self.assertEqual(clip_sheet.validate_sheet(data, game_dir=GAME), [])

        data = _sheet(source={"still": EXISTING_STILL, "end_still": "art/concepts/no-such-end.jpg"})
        errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(
            any("end_still" in item and "missing file" in item for item in errors), errors
        )

    def test_accepts_ogv_import_path(self):
        data = _sheet()
        data["beats"][0]["import_path"] = "res://art/concepts/demo-clip_glance_seed7.ogv"
        self.assertEqual(clip_sheet.validate_sheet(data, game_dir=GAME), [])


@unittest.skipIf(_on_ci(), "sensitive: reads the local deny file at run time")
class DenyScreenTests(unittest.TestCase):
    def test_hit_fails_validation_and_logs_line_number_only(self):
        tag = banned_tags._lines()[0]
        data = _sheet(tags=[tag])
        with mock.patch.object(banned_tags, "log_hit") as log_hit:
            errors = clip_sheet.validate_sheet(data, game_dir=GAME)
        self.assertTrue(any("deny-file hit" in item for item in errors), errors)
        for item in errors:
            self.assertNotIn(tag, item)
        log_hit.assert_called_once_with(source="clip-sheet", item="demo-clip", line=1)

    def test_generic_tags_and_no_tags_pass(self):
        data = _sheet(tags=["1girl", "solo"])
        self.assertEqual(clip_sheet.validate_sheet(data, game_dir=GAME), [])
        self.assertEqual(clip_sheet.validate_sheet(_sheet(), game_dir=GAME), [])

    def test_dry_run_rejects_sheet_with_denied_tags(self):
        tag = banned_tags._lines()[0]
        with tempfile.TemporaryDirectory() as raw:
            sheets_dir = Path(raw) / "clips"
            sheets_dir.mkdir()
            (sheets_dir / "demo-clip.json").write_text(
                json.dumps(_sheet(tags=[tag])), encoding="utf-8"
            )
            with mock.patch.object(banned_tags, "log_hit") as log_hit:
                code = clip_sheet.dry_run(["demo-clip"], None, sheets_dir=sheets_dir, game_dir=GAME)
            self.assertEqual(code, 2)
            log_hit.assert_called_once()


class PlanAndDryRunTests(unittest.TestCase):
    def test_plan_jobs_is_beats_times_seeds(self):
        jobs = clip_sheet.plan_jobs(_sheet())
        names = [job.filename for job in jobs]
        self.assertEqual(
            names,
            ["demo-clip_glance_seed7.ogv", "demo-clip_glance_seed23.ogv"],
        )

    def test_filtered_seed_selects_its_own_engine_file(self):
        data = _sheet()
        directory = "res://art/concepts/archive_seed7/"
        data["beats"][0]["import_path"] = directory + "demo-clip_glance_seed7.ogv"
        (job,) = clip_sheet.plan_jobs(data, seeds=[23])
        self.assertEqual(job.import_path, directory + job.filename)

    def test_unnumbered_engine_file_is_only_scored_once(self):
        data = _sheet()
        data["beats"][0]["import_path"] = "res://legacy.ogv"
        first, second = clip_sheet.plan_jobs(data)
        self.assertEqual(first.import_path, "res://legacy.ogv")
        self.assertIsNone(second.import_path)
        (filtered,) = clip_sheet.plan_jobs(data, seeds=[23])
        self.assertIsNone(filtered.import_path)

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

    def test_dry_run_prints_unset_gates_when_no_thresholds(self):
        with tempfile.TemporaryDirectory() as raw:
            sheets_dir = Path(raw) / "clips"
            sheets_dir.mkdir()
            (sheets_dir / "demo-clip.json").write_text(json.dumps(_sheet()), encoding="utf-8")
            stdout = io.StringIO()
            code = clip_sheet.dry_run(
                ["demo-clip"], None, sheets_dir=sheets_dir, game_dir=GAME, out=stdout
            )
            self.assertEqual(code, 0)
            self.assertIn("gates  unset", stdout.getvalue())

    def test_dry_run_prints_gate_columns_from_sheet_metrics(self):
        data = _sheet(
            metrics={
                "max_flicker_median": 2.5,
                "max_flicker_p95": 5.0,
                "smeared": False,
                "max_smear_cells": 4,
                "max_frame_drift": 7.0,
                "max_recolour_cells": None,
                "max_desat_cells": None,
            }
        )
        with tempfile.TemporaryDirectory() as raw:
            sheets_dir = Path(raw) / "clips"
            sheets_dir.mkdir()
            (sheets_dir / "demo-clip.json").write_text(json.dumps(data), encoding="utf-8")
            stdout = io.StringIO()
            code = clip_sheet.dry_run(
                ["demo-clip"], None, sheets_dir=sheets_dir, game_dir=GAME, out=stdout
            )
            self.assertEqual(code, 0)
            text = stdout.getvalue()
            self.assertIn("flicker med<=2.5 p95<=5.0", text)
            self.assertIn("smeared=never", text)
            self.assertIn("smear_cells<=4", text)
            self.assertIn("advisory drift<=7.0 recolour<=- desat<=-", text)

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
        self.assertIn("does not generate", err)

    def test_compare_only_reports_a_missing_ogv(self):
        data = _sheet()
        data["beats"][0]["import_path"] = "res://art/concepts/no-such-take.ogv"
        with tempfile.TemporaryDirectory() as raw:
            sheets_dir = Path(raw) / "clips"
            sheets_dir.mkdir()
            (sheets_dir / "demo-clip.json").write_text(json.dumps(data), encoding="utf-8")
            stdout = io.StringIO()
            code = clip_sheet.compare_run(
                ["demo-clip"], None, sheets_dir=sheets_dir, game_dir=GAME, out=stdout
            )
        self.assertEqual(code, 0)
        text = stdout.getvalue()
        self.assertIn("missing", text)
        self.assertIn("demo-clip_glance_seed7.ogv", text)
        self.assertIn("0 gate fail(s)", text)

    def test_compare_only_scores_sampled_frames_and_a_bound_gate(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            red = root / "red.png"
            grey = root / "grey.png"
            _solid_png(red, (200, 20, 20))
            _solid_png(grey, (80, 80, 80))
            ogv = root / "take.ogv"
            ogv.write_bytes(b"not-a-video")
            data = _sheet(
                metrics={
                    "max_flicker_median": 0.0,
                    "max_flicker_p95": 0.0,
                    "smeared": False,
                    "max_smear_cells": 4,
                    "max_frame_drift": None,
                    "max_recolour_cells": None,
                    "max_desat_cells": None,
                }
            )
            data["beats"][0]["import_path"] = "res://take.ogv"
            sheets_dir = root / "clips"
            sheets_dir.mkdir()
            (sheets_dir / "demo-clip.json").write_text(json.dumps(data), encoding="utf-8")
            stdout = io.StringIO()
            with (
                mock.patch.object(clip_sheet, "resolve_import_path", return_value=ogv),
                mock.patch.object(clip_sheet, "sample_ogv", return_value=[red, grey]),
            ):
                code = clip_sheet.compare_run(
                    ["demo-clip"], [7], sheets_dir=sheets_dir, game_dir=GAME, out=stdout
                )
            text = stdout.getvalue()
            self.assertEqual(code, 1, text)
            self.assertIn("flicker med=", text)
            self.assertIn("gates FAIL", text)
            self.assertIn("flicker_median", text)
            self.assertIn("0 missing", text)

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
