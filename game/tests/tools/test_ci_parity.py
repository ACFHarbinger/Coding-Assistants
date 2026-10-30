"""Inventory CI commands and prove one-sided removal is detected (#36, #59)."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "ci_parity", ROOT / "game/tools/ci/analyze_ci_parity.py"
)
parity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parity)


class CiParityTest(unittest.TestCase):
    def test_ci_parity(self):
        local = parity.extract_commands_from_file(parity.LOCAL_RUN_PATH)
        remote = parity.extract_commands_from_file(parity.GODOT_GAME_YML_PATH)
        allowed = parity.load_allow_list()
        self.assertTrue(local)
        self.assertEqual(parity.differences(local, remote, allowed), (set(), set()))
        self.assertFalse(allowed - (local ^ remote), "stale parity exceptions")

    def test_each_checker_removed_from_either_runner_is_detected(self):
        local = parity.LOCAL_RUN_PATH.read_text()
        remote = parity.GODOT_GAME_YML_PATH.read_text()
        for original, other in ((local, remote), (remote, local)):
            inventory = parity.extract_commands(original)
            paths = [name for name in inventory if name.endswith((".py", ".sh", ".gd"))]
            for path in paths:
                with self.subTest(path=path):
                    changed = original.replace(path, "removed-check")
                    missing, _ = parity.differences(
                        parity.extract_commands(other), parity.extract_commands(changed), set()
                    )
                    self.assertIn(path, missing)

    def test_new_checker_and_comments(self):
        source = "python3 game/tools/new/check_future.py\n"
        expected = {"game/tools/new/check_future.py"}
        self.assertEqual(parity.extract_commands(source), expected)
        self.assertEqual(parity.extract_commands("# " + source), set())
        self.assertEqual(parity.extract_commands("echo '" + source.strip() + "'"), set())
        self.assertEqual(parity.extract_commands(""), set())

    def test_every_headless_smoke_is_scheduled_in_both(self):
        smokes = {"res://tests/" + path.name for path in (ROOT / "game/tests").glob("*_smoke.gd")}
        for path in (parity.LOCAL_RUN_PATH, parity.GODOT_GAME_YML_PATH):
            self.assertFalse(smokes - parity.extract_commands_from_file(path))

    def test_exception_requires_reason_and_missing_source_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "allow.txt"
            with self.assertRaises(FileNotFoundError):
                parity.extract_commands_from_file(path)
            path.write_text("check_without_reason\n")
            with self.assertRaises(ValueError):
                parity.load_allow_list(path)
            path.write_text("only_local | Explicit fixture reason\n")
            allowed = parity.load_allow_list(path)
            self.assertEqual(parity.differences({"only_local"}, set(), allowed), (set(), set()))


if __name__ == "__main__":
    unittest.main()
