"""character_sheet.py main() driven end to end with the server stubbed.

Covers the CLI paths that have no coverage in test_character_sheet.py: --list,
--dry-run, --validate refusing a bad stage, --init (and its overwrite refusal),
the empty-identity refusal, and one render loop where render/face_region are
replaced and run_batch.comfy_get/run_job raise if anything reaches for ComfyUI.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
sys.path.insert(0, str(TOOLS))

import character_sheet  # noqa: E402  (needs TOOLS on the path)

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
            ):
                code, out, _ = run_cli([CHARACTER_1, "--expression", "smile", "--out", tmp])
            self.assertEqual(code, 0)
            rendered = Path(out.strip().splitlines()[-1].split()[0])
            self.assertEqual(rendered.parent, Path(tmp))
            self.assertTrue(rendered.is_file())


if __name__ == "__main__":
    unittest.main()
