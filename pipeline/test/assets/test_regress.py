"""regress.py: dry-run listing, --sheet filter, summary tables, subprocess argv."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import regress  # noqa: E402


def run_main(argv: list[str]) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = regress.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class RegressPlanTests(unittest.TestCase):
    def test_plan_jobs_skips_poses_without_skeleton(self):
        sheet = {
            "expressions": {"smile": {}, "teasing": {}},
            "poses": {"hand_on_hip": {"skeleton": "hip", "area": [0, 0, 1, 1]}},
        }
        with mock.patch.object(regress.character_sheet, "load_sheet", return_value=sheet):
            jobs = regress.plan_jobs(["ghost"], [7, 23])
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].kind, "expressions")
        self.assertEqual(jobs[0].states, ("smile", "teasing"))

        sheet_with_skel = {**sheet, "skeleton": {"scale": 1.0, "offset": [0, 0]}}
        with mock.patch.object(regress.character_sheet, "load_sheet", return_value=sheet_with_skel):
            jobs = regress.plan_jobs(["ghost"], [7])
        self.assertEqual([job.kind for job in jobs], ["expressions", "poses"])
        self.assertEqual(jobs[1].states, ("hand_on_hip",))

    def test_plan_jobs_plain_when_no_expressions_and_no_poses(self):
        sheet: dict = {"expressions": {}, "poses": {}}
        with mock.patch.object(regress.character_sheet, "load_sheet", return_value=sheet):
            jobs = regress.plan_jobs(["ember-retort-still"], [7, 23])
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].kind, "plain")
        self.assertEqual(jobs[0].states, ("none",))
        self.assertEqual(jobs[0].seeds, (7, 23))

        # Poses without a skeleton still cannot run → plain lock job.
        sheet_no_skel: dict = {
            "expressions": {},
            "poses": {"idle": {"skeleton": "attention", "area": [0, 0, 1, 1]}},
        }
        with mock.patch.object(regress.character_sheet, "load_sheet", return_value=sheet_no_skel):
            jobs = regress.plan_jobs(["clasp-rib-frame"], [7])
        self.assertEqual([job.kind for job in jobs], ["plain"])

    def test_plan_jobs_expression_filter_skips_poses(self):
        sheet: dict = {
            "expressions": {"smile": {}, "eyes_closed": {}},
            "poses": {"hand_on_hip": {"skeleton": "hip", "area": [0, 0, 1, 1]}},
            "skeleton": {"scale": 1.0, "offset": [0, 0]},
        }
        with mock.patch.object(regress.character_sheet, "load_sheet", return_value=sheet):
            jobs = regress.plan_jobs(["character-3"], [7, 23], expressions_filter=("eyes_closed",))
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].kind, "expressions")
        self.assertEqual(jobs[0].states, ("eyes_closed",))

    def test_summarise_marks_skip_seeds(self):
        sheet = {
            "expressions": {"eyes_closed": {}},
            "poses": {},
            "skip_seeds": {"eyes_closed": [7, 101]},
            "lock": "art/concepts/character-3/character_3-concept-peach.jpg",
        }
        rows = {
            "character-3": [
                {
                    "render": "character-3_eyes_closed_seed23",
                    "path": "/tmp/missing.png",
                    "drift": 2.0,
                    "smeared": False,
                    "recoloured": False,
                    "desaturated": False,
                    "over_drift": False,
                    "ok": True,
                    "retries": 0,
                }
            ]
        }
        with mock.patch.object(regress.character_sheet, "load_sheet", return_value=sheet):
            text = regress.summarise(["character-3"], [7, 23, 101], rows, wall_s=1.0)
        self.assertIn("| eyes_closed | skip | 2.0 ok | skip |", text)

    def test_parse_state_maps_plain_stem_to_none(self):
        self.assertEqual(
            regress.parse_state("ember-retort-still", "ember-retort-still_seed7"),
            "none",
        )
        self.assertEqual(
            regress.parse_state("character-1", "character-1_smile_seed7"),
            "smile",
        )

    def test_job_argv_calls_character_sheet_with_report_json_and_seeds(self):
        job = regress.Job(
            sheet="character-1",
            kind="expressions",
            seeds=(7, 23, 101),
            states=("smile",),
        )
        out = Path("/tmp/regress/character-1/expressions")
        report = out / "report.json"
        argv = regress.job_argv(job, out, report, 6.0)
        self.assertEqual(argv[0], sys.executable)
        self.assertEqual(Path(argv[1]), regress.CHARACTER_SHEET)
        self.assertIn("character-1", argv)
        self.assertIn("--report", argv)
        self.assertIn("--contact", argv)
        self.assertIn("--expression", argv)
        self.assertIn("smile", argv)
        self.assertNotIn("--pose", argv)
        self.assertEqual(argv.count("--seed"), 3)
        self.assertIn(f"--report-json={report}", argv)
        self.assertIn(f"--out={out}", argv)
        self.assertIn("--max-drift=6", argv)

        pose_job = regress.Job(
            sheet="character-3", kind="poses", seeds=(7,), states=("left_arm_raised",)
        )
        pose_argv = regress.job_argv(pose_job, out, report, 6.0)
        self.assertIn("--pose", pose_argv)
        self.assertIn("all", pose_argv)
        self.assertNotIn("--expression", pose_argv)

        plain_job = regress.Job(
            sheet="ember-retort-still", kind="plain", seeds=(7,), states=("none",)
        )
        plain_argv = regress.job_argv(plain_job, out, report, 6.0)
        self.assertIn("--expression", plain_argv)
        self.assertIn("none", plain_argv)
        self.assertNotIn("--pose", plain_argv)


class RegressDryRunTests(unittest.TestCase):
    def test_dry_run_lists_renders_without_subprocess(self):
        with mock.patch.object(regress, "run_job") as run_job:
            code, out, err = run_main(["--dry-run", "--sheet", "character-1", "--seeds", "7,23"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        run_job.assert_not_called()
        self.assertIn("character-1/expressions", out)
        self.assertIn("character-1/poses", out)
        self.assertIn("would render  character-1_smile_seed7", out)
        self.assertIn("would render  character-1_hand_on_hip_seed23", out)
        # expressions x 2 seeds + poses x 2 seeds
        sheet = regress.character_sheet.load_sheet("character-1")
        expected = (len(sheet["expressions"]) + len(sheet["poses"])) * 2
        self.assertIn(f"{expected} render(s)", out)

    def test_unknown_sheet_exits_2(self):
        code, _, err = run_main(["--dry-run", "--sheet", "no-such-sheet"])
        self.assertEqual(code, 2)
        self.assertIn("unknown sheet", err)


class RegressSummaryTests(unittest.TestCase):
    def test_summarise_builds_per_sheet_seed_table(self):
        rows = {
            "character-1": [
                {
                    "render": "character-1_smile_seed7",
                    "path": "/tmp/character-1_smile_seed7.png",
                    "drift": 1.2,
                    "smeared": False,
                    "recoloured": False,
                    "over_drift": False,
                    "ok": True,
                    "retries": 0,
                },
                {
                    "render": "character-1_smile_seed2023",
                    "path": "/tmp/character-1_smile_seed2023.png",
                    "drift": 9.0,
                    "smeared": True,
                    "recoloured": False,
                    "desaturated": False,
                    "over_drift": True,
                    "ok": False,
                    "retries": 2,
                },
            ]
        }
        text = regress.summarise(["character-1"], [7, 23], rows, wall_s=12.5)
        self.assertIn("## character-1", text)
        # Retried stem seed2023 (retries=2) still fills the seed-23 column.
        self.assertIn("| smile | 1.2 ok | 9.0 SMEARED,drift,r2 |", text)
        self.assertIn("- SMEARED: 1", text)
        self.assertIn("- renders: 2", text)
        self.assertIn("`character-1/smile/seed23`", text)
        self.assertIn("Wall time: 12.5s", text)
        self.assertIn("## Per seed", text)
        self.assertIn("| 7 | 1 | 0 | 0 |", text)
        self.assertIn("| 23 | 0 | 1 | 0 |", text)

    def test_requested_seed_undoes_retry_bump(self):
        row = {
            "render": "elite-2_smile_seed1023",
            "retries": 1,
            "ok": True,
        }
        self.assertEqual(regress.requested_seed_of_row(row, (7, 23, 101)), 23)
        self.assertEqual(regress.seed_of_row(row), 1023)

    def test_summarise_skin_rgb_table_from_render_paths(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "character-3_smile_seed7.png"
            # Solid peach fill so every skin box reads the same mean.
            Image.new("RGB", (864, 1152), (226, 169, 155)).save(path)
            rows = {
                "character-3": [
                    {
                        "render": "character-3_smile_seed7",
                        "path": str(path),
                        "drift": 1.0,
                        "smeared": False,
                        "recoloured": False,
                        "desaturated": False,
                        "over_drift": False,
                        "ok": True,
                        "retries": 0,
                    }
                ]
            }
            text = regress.summarise(["character-3"], [7], rows, wall_s=1.0, skin_rgb=True)
            self.assertIn("Skin RGB means", text)
            self.assertIn("seed 7 T/B", text)
            self.assertIn("226,169,155 / 226,169,155", text)


class RegressCompareTests(unittest.TestCase):
    def test_compare_verdicts_groups_fixed_regressed_still(self):
        old = {
            ("character-2", "flustered", 23): False,
            ("character-2", "smile", 7): True,
            ("elite-2", "smile", 23): False,
            ("character-2", "hand_on_hip", 7): False,
        }
        new = {
            ("character-2", "flustered", 23): True,
            ("character-2", "smile", 7): False,
            ("elite-2", "smile", 23): False,
            ("boss-2", "defeated", 7): False,
        }
        text = regress.compare_verdicts(old, new)
        self.assertIn("### Fixed (fail → pass) (1)", text)
        self.assertIn("`character-2/flustered/seed23`", text)
        self.assertIn("### Regressed (pass → fail) (1)", text)
        self.assertIn("`character-2/smile/seed7`", text)
        self.assertIn("### Still failing (1)", text)
        self.assertIn("`elite-2/smile/seed23`", text)
        self.assertIn("### New failures (not in old run) (1)", text)
        self.assertIn("`boss-2/defeated/seed7`", text)
        self.assertIn("### Gone (not rendered now) (1)", text)
        self.assertIn("`character-2/hand_on_hip/seed7`", text)

        # A previously-passing key that is no longer rendered also counts as gone.
        old_pass_gone = {("clasp-rib-frame", "smile", 7): True}
        text_gone = regress.compare_verdicts(old_pass_gone, {})
        self.assertIn("### Gone (not rendered now) (1)", text_gone)
        self.assertIn("`clasp-rib-frame/smile/seed7`", text_gone)

    def test_compare_verdicts_lists_retargeted_sheet_as_new(self):
        old = {
            ("character-3", "smile", 7): True,
            ("character-3", "left_arm_on_bed", 7): False,
            ("elite-2", "smile", 7): True,
        }
        new = {
            ("character-3", "smile", 7): False,
            ("character-3", "flustered", 7): True,
            ("elite-2", "smile", 7): False,
        }
        text = regress.compare_verdicts(old, new, retargeted=("character-3",))
        self.assertIn("Retargeted sheets", text)
        self.assertIn("### Regressed (pass → fail) (1)", text)
        self.assertIn("`elite-2/smile/seed7`", text)
        regressed_block = text.split("### Regressed")[1].split("###")[0]
        self.assertNotIn("`character-3/smile/seed7`", regressed_block)
        self.assertIn("### New retargeted sheet (pass) (1)", text)
        self.assertIn("`character-3/flustered/seed7`", text)
        self.assertIn("### New retargeted sheet (fail) (1)", text)
        self.assertIn("`character-3/smile/seed7`", text)
        self.assertIn("### Gone (retargeted sheet, old look) (1)", text)
        self.assertIn("`character-3/left_arm_on_bed/seed7`", text)

    def test_compare_verdicts_scopes_to_sheet_filter(self):
        old = {
            ("character-3", "smile", 7): True,
            ("elite-2", "smile", 7): False,
        }
        new = {("character-3", "smile", 7): True}
        text = regress.compare_verdicts(old, new, sheets=("character-3",))
        self.assertIn("Old keys: 1. New keys: 1.", text)
        self.assertIn("### Gone (not rendered now) (0)", text)
        self.assertNotIn("elite-2", text)

    def test_compare_only_reads_report_json_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_dir = root / "old"
            new_dir = root / "new"
            for run, rows in (
                (
                    old_dir,
                    [
                        {
                            "render": "character-1_smile_seed7",
                            "path": "x.png",
                            "drift": 1.0,
                            "smeared": False,
                            "recoloured": True,
                            "over_drift": False,
                            "ok": False,
                            "retries": 0,
                        }
                    ],
                ),
                (
                    new_dir,
                    [
                        {
                            "render": "character-1_smile_seed1007",
                            "path": "y.png",
                            "drift": 1.1,
                            "smeared": False,
                            "recoloured": False,
                            "over_drift": False,
                            "ok": True,
                            "retries": 1,
                        }
                    ],
                ),
            ):
                report = run / "character-1" / "expressions" / "report.json"
                report.parent.mkdir(parents=True)
                report.write_text(json.dumps(rows) + "\n", encoding="utf-8")

            code, out, err = run_main(
                [
                    "--compare-only",
                    "--compare",
                    str(old_dir),
                    "--out-root",
                    str(root),
                    "--date",
                    "new",
                    "--sheet",
                    "character-1",
                    "--seeds",
                    "7",
                ]
            )
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            self.assertIn("Fixed (fail → pass) (1)", out)
            self.assertIn("`character-1/smile/seed7`", out)
            self.assertTrue((new_dir / "compare.md").is_file())


class RegressRunTests(unittest.TestCase):
    def test_run_job_invokes_subprocess_and_reads_report(self):
        job = regress.Job(
            sheet="character-1",
            kind="expressions",
            seeds=(7,),
            states=("smile",),
        )
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            fake_rows = [
                {
                    "render": "character-1_smile_seed7",
                    "path": str(run_dir / "character-1_smile_seed7.png"),
                    "drift": 0.5,
                    "smeared": False,
                    "recoloured": False,
                    "over_drift": False,
                    "ok": True,
                    "retries": 0,
                }
            ]

            def fake_run(argv, cwd=None, check=False):
                report_flag = next(a for a in argv if a.startswith("--report-json="))
                report = Path(report_flag.split("=", 1)[1])
                report.parent.mkdir(parents=True, exist_ok=True)
                report.write_text(json.dumps(fake_rows) + "\n", encoding="utf-8")
                return SimpleNamespace(returncode=0)

            rows, code = regress.run_job(job, run_dir, 6.0, runner=fake_run)
            self.assertEqual(code, 0)
            self.assertEqual(rows, fake_rows)

    def test_main_writes_summary_using_stubbed_runner(self):
        fake_rows = [
            {
                "render": "character-1_smile_seed7",
                "path": "/tmp/character-1_smile_seed7.png",
                "drift": 0.4,
                "smeared": False,
                "recoloured": False,
                "over_drift": False,
                "ok": True,
                "retries": 0,
            }
        ]

        def stub_run_job(job, run_dir, max_drift, runner=None):
            return (fake_rows if job.kind == "expressions" else []), 0

        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp)
            with mock.patch.object(regress, "run_job", side_effect=stub_run_job):
                code, out, err = run_main(
                    [
                        "--sheet",
                        "character-1",
                        "--seeds",
                        "7",
                        "--out-root",
                        str(out_root),
                        "--date",
                        "2099-01-01",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            summary = out_root / "2099-01-01" / "summary.md"
            self.assertTrue(summary.is_file())
            self.assertIn("## character-1", summary.read_text(encoding="utf-8"))
            self.assertIn("wrote ", out)


if __name__ == "__main__":
    unittest.main()
