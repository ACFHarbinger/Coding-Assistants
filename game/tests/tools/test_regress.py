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

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
sys.path.insert(0, str(TOOLS))

import regress  # noqa: E402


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
        self.assertIn("all", argv)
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
                    "render": "character-1_smile_seed23",
                    "path": "/tmp/character-1_smile_seed23.png",
                    "drift": 9.0,
                    "smeared": True,
                    "recoloured": False,
                    "over_drift": True,
                    "ok": False,
                    "retries": 2,
                },
            ]
        }
        text = regress.summarise(["character-1"], [7, 23], rows, wall_s=12.5)
        self.assertIn("## character-1", text)
        self.assertIn("| smile | 1.2 ok | 9.0 SMEARED,drift,r2 |", text)
        self.assertIn("- SMEARED: 1", text)
        self.assertIn("- renders: 2", text)
        self.assertIn("`character-1/smile/seed23`", text)
        self.assertIn("Wall time: 12.5s", text)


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
