"""character_sheet.py main() driven end to end with the server stubbed.

Covers the CLI paths that have no coverage in test_character_sheet.py: --list,
--dry-run, --validate refusing a bad stage, --init (and its overwrite refusal),
the empty-identity refusal, a render loop where render/face_region are replaced
and run_batch.comfy_get/run_job raise if anything reaches for ComfyUI, the
no-skeleton refusals for --fit-preview, a --fit-auto --seated run on a fresh
sheet (sized from the detected face width only), --report-json verdict keys,
a --dry-run of a pose that repaints several boxes (more_areas), skip_poses
listing, an empty --pose all run, a recoloured first render retried once, a
first render over --max-drift retried once, the face box never being asked
for when a skipped-everything sheet has nothing to render, a sheet with
face_keep_box / lock_box carrying both into the dry-run prompt and the
compiled graph nodes, a pose render handing its area boxes to the recolour
checks as the cells they may change, and the skip_expressions paths —
--expression none as the plain lock, --expression all on a faceless sheet
as one plain job, and a skipped name refused before any server call.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import character_sheet  # noqa: E402

run_batch = character_sheet.run_batch

CHARACTER_1 = "character-1"
LOCK = json.loads((character_sheet.SHEETS_DIR / f"{CHARACTER_1}.json").read_text(encoding="utf-8"))[
    "lock"
]


def run_cli(argv):
    """Run main() with a fake argv; returns (exit code, stdout, stderr)."""
    stdout, stderr = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            with mock.patch.object(sys, "argv", ["character_sheet.py", *argv]):
                character_sheet.main()
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
    return code, stdout.getvalue(), stderr.getvalue()


class CliServerGuards:
    """Patch every server entry point so a test fails if ComfyUI is contacted."""

    def __init__(self, case):
        self.case = case

    def __enter__(self):
        self.case.enterContext(
            mock.patch.object(
                run_batch, "comfy_get", side_effect=AssertionError("unexpected server call")
            )
        )
        self.case.enterContext(
            mock.patch.object(
                run_batch, "run_job", side_effect=AssertionError("unexpected server call")
            )
        )
        return self

    def __exit__(self, *exc):
        return False


class CharacterSheetCliTests(unittest.TestCase):
    def test_list_prints_expressions_and_poses(self):
        with CliServerGuards(self):
            code, out, _ = run_cli([CHARACTER_1, "--list"])
        self.assertEqual(code, 0)
        self.assertIn("expressions:", out)
        self.assertIn("teasing", out)
        self.assertIn("poses:", out)

    def test_dry_run_compiles_a_prompt_without_a_server(self):
        with CliServerGuards(self):
            code, out, _ = run_cli([CHARACTER_1, "--dry-run", "--expression", "smile"])
        self.assertEqual(code, 0)
        prompt = json.loads(out)
        self.assertEqual(prompt["asset_id"], "character-1_smile_seed2026111142")
        self.assertEqual(prompt["workflow"], "character_lock.v1")

    def test_validate_refuses_an_unknown_stage(self):
        with CliServerGuards(self):
            code, _, err = run_cli([CHARACTER_1, "--validate", "--stage", "bogus=true"])
        self.assertEqual(code, 1)
        self.assertIn("unknown stage", err)

    def test_init_writes_a_sheet_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # new_sheet reads the shared presets from SHEETS_DIR, so the stub dir
            # needs a copy of them alongside the new sheet.
            (tmp_path / "_presets.json").write_text(
                (character_sheet.SHEETS_DIR / "_presets.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            with mock.patch.object(character_sheet, "SHEETS_DIR", tmp_path):
                code, out, _ = run_cli(["cli-test-char", "--init", LOCK])
                self.assertEqual(code, 0)
                sheet = Path(out.strip())
                self.assertTrue(sheet.is_file())
                doc = json.loads(sheet.read_text(encoding="utf-8"))
                self.assertEqual(doc["format"], "rp-character-sheet@1")
                self.assertEqual(doc["id"], "cli-test-char")
                self.assertEqual(doc["lock"], LOCK)
                code, _, err = run_cli(["cli-test-char", "--init", LOCK])
                self.assertEqual(code, 1)
                self.assertIn("already exists", err)

    def test_empty_identity_refuses_before_any_server_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            sheet = Path(tmp) / "empty.json"
            sheet.write_text(
                json.dumps(
                    {
                        "format": "rp-character-sheet@1",
                        "id": "empty",
                        "lock": LOCK,
                        "tags": {},
                    }
                ),
                encoding="utf-8",
            )
            with CliServerGuards(self):
                code, _, err = run_cli([str(sheet), "--expression", "smile"])
        self.assertEqual(code, 1)
        self.assertIn("identity tags are empty", err)

    def test_render_loop_never_touches_the_server(self):
        def fake_render(prompt, out_dir, base_url):
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            dest = out_dir / f"{prompt['asset_id']}.png"
            dest.write_bytes(b"stub render")
            return dest

        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            with (
                mock.patch.object(character_sheet, "render", side_effect=fake_render),
                mock.patch.object(character_sheet, "face_region", return_value=None),
                mock.patch.object(character_sheet, "soft_cells", return_value=[]),
                mock.patch.object(character_sheet, "colour_patches", return_value=[]),
                mock.patch.object(character_sheet, "chroma_patches", return_value=[]),
            ):
                code, out, _ = run_cli([CHARACTER_1, "--expression", "smile", "--out", tmp])
            self.assertEqual(code, 0)
            rendered = Path(out.strip().splitlines()[-1].split()[0])
            self.assertEqual(rendered.parent, Path(tmp))
            self.assertTrue(rendered.is_file())

    def test_fit_preview_without_a_skeleton_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            sheet = Path(tmp) / "no-skeleton.json"
            sheet.write_text(
                json.dumps(
                    {
                        "format": "rp-character-sheet@1",
                        "id": "no-skeleton",
                        "lock": LOCK,
                        "tags": {},
                    }
                ),
                encoding="utf-8",
            )
            with CliServerGuards(self):
                code, _, err = run_cli([str(sheet), "--fit-preview"])
        self.assertEqual(code, 1)
        self.assertIn("no skeleton fit in the sheet", err)

    def test_seated_fit_auto_runs_on_a_sheet_without_a_skeleton(self):
        with tempfile.TemporaryDirectory() as tmp:
            sheet = Path(tmp) / "fresh.json"
            sheet.write_text(
                json.dumps(
                    {
                        "format": "rp-character-sheet@1",
                        "id": "fresh",
                        "lock": LOCK,
                        "tags": {},
                    }
                ),
                encoding="utf-8",
            )
            face = (100, 100, 239, 240)  # 139 px wide, like Character 1's
            with (
                CliServerGuards(self),
                mock.patch.object(character_sheet, "detect_face", return_value=face) as seen,
            ):
                code, out, _ = run_cli([str(sheet), "--fit-auto", "--seated", "--out", tmp])
            self.assertEqual(code, 0)
            seen.assert_called_once()
            fit = json.loads(out.strip().splitlines()[0].split(": ", 1)[1])
            self.assertAlmostEqual(fit["scale"], character_sheet.STANDING_SCALE, places=3)
            self.assertTrue((Path(tmp) / "_fit_auto.png").is_file())

    def test_report_json_writes_the_verdict_keys(self):
        def fake_render(prompt, out_dir, base_url):
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            dest = out_dir / f"{prompt['asset_id']}.png"
            dest.write_bytes(b"stub render")
            return dest

        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            rows_path = Path(tmp) / "rows.json"
            with (
                mock.patch.object(character_sheet, "render", side_effect=fake_render),
                mock.patch.object(character_sheet, "face_region", return_value=None),
                mock.patch.object(character_sheet, "soft_cells", return_value=[]),
                mock.patch.object(character_sheet, "colour_patches", return_value=[]),
                mock.patch.object(character_sheet, "chroma_patches", return_value=[]),
                mock.patch.object(character_sheet, "colour_drift", return_value=1.5),
                mock.patch.object(character_sheet, "colour_patches", return_value=[]),
                mock.patch.object(character_sheet, "chroma_patches", return_value=[]),
            ):
                code, out, _ = run_cli(
                    [
                        CHARACTER_1,
                        "--expression",
                        "smile",
                        "--report",
                        "--report-json",
                        str(rows_path),
                        "--out",
                        tmp,
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn("PASS", out)
            rows = json.loads(rows_path.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), 1)
            row = rows[0]
            for key in (
                "render",
                "path",
                "drift",
                "smeared",
                "recoloured",
                "over_drift",
                "ok",
                "retries",
            ):
                self.assertIn(key, row)
            self.assertEqual(row["render"], "character-1_smile_seed2026111142")
            self.assertEqual(row["drift"], 1.5)
            self.assertEqual(row["retries"], 0)
            self.assertTrue(row["ok"])

    def test_dry_run_with_a_more_areas_pose(self):
        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            code, out, _ = run_cli(
                ["character-3-v37j", "--pose", "left_hand_to_face", "--dry-run", "--out", tmp]
            )
            self.assertEqual(code, 0)
            prompt = json.loads(out)
            self.assertEqual(
                prompt["asset_id"], "character-3-v37j_left_hand_to_face_seed2026111142"
            )
            self.assertIn("pose_image", prompt)
            self.assertIn("pose_mask", prompt)
            self.assertTrue(Path(prompt["pose_image"]).is_file())
            self.assertTrue(Path(prompt["pose_mask"]).is_file())

    def test_skip_poses_lists_only_the_sheets_own_poses(self):
        with CliServerGuards(self):
            code, out, _ = run_cli(["character-2", "--list"])
        self.assertEqual(code, 0)
        poses_line = next(line for line in out.splitlines() if line.startswith("poses:"))
        self.assertIn("left_hand_to_face", poses_line)
        self.assertNotIn("left_hand_on_thigh", poses_line)
        self.assertNotIn("hand_on_hip", poses_line)
        self.assertNotIn("salute", poses_line)

    def test_pose_all_with_every_shared_pose_skipped_renders_nothing(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            CliServerGuards(self),
            mock.patch.object(character_sheet, "face_region", return_value=None),
        ):
            code, out, _ = run_cli(["elite-2", "--pose", "all", "--out", tmp])
            self.assertEqual(code, 0)
            self.assertNotIn("retry", out)

    def test_a_recoloured_first_render_is_retried_once(self):
        calls = []

        def fake_render(prompt, out_dir, base_url):
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            dest = out_dir / f"{prompt['asset_id']}.png"
            dest.write_bytes(b"stub render")
            calls.append(dest.name)
            return dest

        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            with (
                mock.patch.object(character_sheet, "render", side_effect=fake_render),
                mock.patch.object(character_sheet, "face_region", return_value=None),
                mock.patch.object(character_sheet, "soft_cells", return_value=[]),
                mock.patch.object(
                    character_sheet,
                    "colour_patches",
                    side_effect=[[(5, 5)], []],
                ),
                mock.patch.object(character_sheet, "chroma_patches", return_value=[]),
            ):
                code, out, _ = run_cli([CHARACTER_1, "--expression", "smile", "--out", tmp])
            self.assertEqual(code, 0)
            self.assertEqual(len(calls), 2)
            self.assertIn("after 1 retry", out)
            self.assertEqual(calls[1], "character-1_smile_seed2026112142.png")
            kept = Path(tmp) / calls[1]
            self.assertTrue(kept.is_file())
            self.assertTrue((Path(tmp) / "_rejected" / calls[0]).is_file())

    def test_a_render_over_the_drift_limit_is_retried_once(self):
        calls = []

        def fake_render(prompt, out_dir, base_url):
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            dest = out_dir / f"{prompt['asset_id']}.png"
            dest.write_bytes(b"stub render")
            calls.append(dest.name)
            return dest

        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            # once per attempt (7.5 fails --max-drift 6, 4.0 passes), then once
            # more for the kept render when --max-drift implies the report
            with (
                mock.patch.object(character_sheet, "render", side_effect=fake_render),
                mock.patch.object(character_sheet, "face_region", return_value=None),
                mock.patch.object(character_sheet, "soft_cells", return_value=[]),
                mock.patch.object(character_sheet, "colour_patches", return_value=[]),
                mock.patch.object(character_sheet, "chroma_patches", return_value=[]),
                mock.patch.object(
                    character_sheet,
                    "colour_drift",
                    side_effect=[7.5, 4.0, 4.0],
                ),
            ):
                code, out, _ = run_cli(
                    [CHARACTER_1, "--expression", "smile", "--max-drift", "6", "--out", tmp]
                )
            self.assertEqual(code, 0)
            self.assertEqual(len(calls), 2)
            self.assertIn("after 1 retry", out)
            self.assertIn("drifted result in", out)
            self.assertEqual(calls[1], "character-1_smile_seed2026112142.png")
            kept = Path(tmp) / calls[1]
            self.assertTrue(kept.is_file())
            self.assertTrue((Path(tmp) / "_rejected" / calls[0]).is_file())

    def test_a_sheet_with_nothing_to_render_never_asks_for_the_face_box(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            CliServerGuards(self),
            mock.patch.object(character_sheet, "face_region") as seen,
        ):
            code, out, _ = run_cli(["elite-2", "--pose", "all", "--out", tmp])
        self.assertEqual(code, 0)
        seen.assert_not_called()
        self.assertNotIn("retry", out)

    def test_a_pose_render_skips_the_pose_area_in_the_recolour_checks(self):
        calls: dict[str, list] = {"colour": [], "chroma": []}

        def fake_render(prompt, out_dir, base_url):
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            dest = out_dir / f"{prompt['asset_id']}.png"
            dest.write_bytes(b"stub render")
            return dest

        def fake_colour_patches(lock, path, threshold=15.0, ignore=None, grid=(27, 36)):
            calls["colour"].append(ignore)
            return []

        def fake_chroma_patches(lock, path, floor=30.0, ratio=0.6, ignore=None, grid=(54, 72)):
            calls["chroma"].append(ignore)
            return []

        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            with (
                mock.patch.object(character_sheet, "render", side_effect=fake_render),
                mock.patch.object(character_sheet, "face_region", return_value=None),
                mock.patch.object(character_sheet, "soft_cells", return_value=[]),
                mock.patch.object(
                    character_sheet, "colour_patches", side_effect=fake_colour_patches
                ),
                mock.patch.object(
                    character_sheet, "chroma_patches", side_effect=fake_chroma_patches
                ),
                mock.patch.object(character_sheet, "colour_drift", return_value=1.5),
            ):
                code, _, _ = run_cli(
                    ["character-3-v37j", "--pose", "left_hand_to_face", "--out", tmp]
                )
            self.assertEqual(code, 0)
        sheet = character_sheet.load_sheet("character-3-v37j")
        expected = character_sheet.area_fractions(sheet, "left_hand_to_face")
        self.assertEqual(calls["colour"], [expected])
        self.assertEqual(calls["chroma"], [expected])

    def test_a_box_sheet_dry_run_carries_the_boxes_and_the_stage(self):
        with CliServerGuards(self):
            code, out, _ = run_cli(["necromancer", "--expression", "smile", "--dry-run"])
        self.assertEqual(code, 0)
        prompt = json.loads(out)
        self.assertEqual(prompt["face_keep_box"], [550, 40, 950, 300])
        self.assertEqual(prompt["lock_box"], [1200, 400, 1920, 1080])
        self.assertTrue(prompt["stages"]["lock_paste"])

    def test_compiled_graph_places_the_keep_and_paste_boxes(self):
        sheet = character_sheet.load_sheet("necromancer")
        prompt = character_sheet.build_prompt(sheet, expression="smile")
        ctx = run_batch.Context()
        run_batch.validate_prompt(ctx, prompt)
        self.assertEqual(ctx.errors, [])
        graph = run_batch.build_graph(ctx, prompt)
        keep = graph["face_detail.keep_area"]["inputs"]
        self.assertEqual((keep["x"], keep["y"]), (550, 40))
        self.assertEqual(graph["face_detail.keep_box"]["inputs"]["width"], 400)
        self.assertEqual(graph["face_detail.keep_box"]["inputs"]["height"], 260)
        self.assertEqual(graph["face_detail.soft"]["inputs"]["mask"], ["face_detail.limit", 0])
        paste = graph["lock_paste.area"]["inputs"]
        self.assertEqual((paste["x"], paste["y"]), (1200, 400))
        self.assertEqual(graph["lock_paste.box"]["inputs"]["width"], 720)
        self.assertEqual(graph["lock_paste.box"]["inputs"]["height"], 680)
        self.assertEqual(graph["lock_paste.fit"]["inputs"]["width"], 1920)
        self.assertEqual(graph["ink.blend"]["inputs"]["image1"], ["lock_paste.pasted", 0])

    def test_expression_none_renders_the_plain_lock_once(self):
        calls = []

        def fake_render(prompt, out_dir, base_url):
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            dest = out_dir / f"{prompt['asset_id']}.png"
            dest.write_bytes(b"stub render")
            calls.append(dest.name)
            return dest

        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            with (
                mock.patch.object(character_sheet, "render", side_effect=fake_render),
                mock.patch.object(character_sheet, "face_region", return_value=None),
                mock.patch.object(character_sheet, "soft_cells", return_value=[]),
                mock.patch.object(character_sheet, "colour_patches", return_value=[]),
                mock.patch.object(character_sheet, "chroma_patches", return_value=[]),
                mock.patch.object(character_sheet, "colour_drift", return_value=1.5),
                mock.patch.object(character_sheet, "contact_sheet", return_value="contact"),
            ):
                code, out, _ = run_cli(
                    [
                        CHARACTER_1,
                        "--expression",
                        "none",
                        "--contact",
                        "--report",
                        "--max-drift",
                        "6",
                        "--out",
                        tmp,
                    ]
                )
            self.assertEqual(code, 0)
            self.assertEqual(calls, ["character-1_seed2026111142.png"])
            self.assertIn("contact", out)
            self.assertIn("PASS", out)

    def test_expression_all_on_a_skip_expressions_sheet_renders_one_plain_job(self):
        calls = []

        def fake_render(prompt, out_dir, base_url):
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            dest = out_dir / f"{prompt['asset_id']}.png"
            dest.write_bytes(b"stub render")
            calls.append(dest.name)
            return dest

        with tempfile.TemporaryDirectory() as tmp, CliServerGuards(self):
            with (
                mock.patch.object(character_sheet, "render", side_effect=fake_render),
                mock.patch.object(character_sheet, "face_region", return_value=None),
                mock.patch.object(character_sheet, "soft_cells", return_value=[]),
                mock.patch.object(character_sheet, "colour_patches", return_value=[]),
                mock.patch.object(character_sheet, "chroma_patches", return_value=[]),
                mock.patch.object(character_sheet, "colour_drift", return_value=1.5),
            ):
                code, _, _ = run_cli(["chime-heart-bell", "--expression", "all", "--out", tmp])
            self.assertEqual(code, 0)
            self.assertEqual(calls, ["chime-heart-bell_seed2026111142.png"])

    def test_skip_seeds_drops_listed_seeds_for_that_expression_only(self):
        seeds = ["--seed", "7", "--seed", "23", "--dry-run"]
        with CliServerGuards(self):
            code, out, _ = run_cli(["character-3", "--expression", "eyes_closed", *seeds])
            code2, out2, _ = run_cli(["character-3", "--expression", "smile", *seeds])
        self.assertEqual((code, code2), (0, 0))
        self.assertIn("skip eyes_closed seed 7", out)
        self.assertNotIn("character-3_eyes_closed_seed7", out)
        self.assertIn("character-3_eyes_closed_seed23", out)
        self.assertIn("character-3_smile_seed7", out2)

    def test_all_seeds_skipped_exits_zero_without_report_or_contact(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.json"
            with CliServerGuards(self):
                code, out, _ = run_cli(
                    [
                        "character-3",
                        "--expression",
                        "eyes_closed",
                        "--seed",
                        "7",
                        "--seed",
                        "101",
                        "--report",
                        "--max-drift",
                        "6",
                        "--contact",
                        f"--report-json={report}",
                        f"--out={tmp}",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn("skip eyes_closed seed 7", out)
            self.assertIn("skip eyes_closed seed 101", out)
            self.assertFalse(report.exists())
            self.assertFalse((Path(tmp) / "_contact.png").exists())

    def test_a_skipped_expression_name_fails_before_any_server_call(self):
        with CliServerGuards(self):
            code, _, err = run_cli(["chime-heart-bell", "--expression", "smile"])
        self.assertEqual(code, 1)
        self.assertIn("no expression named smile", err)


class ColourDriftIgnoreTests(unittest.TestCase):
    """`colour_drift` leaves `ignore` boxes out of the mean and survives all-ignored.

    The grid is 27x36, so a 270x360 picture aligns one flat region per cell column.
    """

    def test_ignored_cells_leave_the_mean_and_all_ignored_falls_back(self):
        from PIL import Image

        lock = Image.new("RGB", (270, 360), (50, 50, 50))
        render = lock.copy()
        render.paste((0, 0, 0), (0, 0, 135, 360))  # the left half changes
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, render_path = Path(tmp, "lock.png"), Path(tmp, "render.png")
            lock.save(lock_path)
            render.save(render_path)
            full = character_sheet.colour_drift(lock_path, render_path)
            ignored = character_sheet.colour_drift(
                lock_path, render_path, ignore=[[0.0, 0.0, 0.5, 1.0]]
            )
            fallback = character_sheet.colour_drift(
                lock_path, render_path, ignore=[[0.0, 0.0, 1.0, 1.0]]
            )
        self.assertGreater(full, 0.0)
        self.assertAlmostEqual(ignored, 0.0, places=6)
        self.assertAlmostEqual(fallback, full, places=6)


if __name__ == "__main__":
    unittest.main()
