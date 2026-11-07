"""Unsanitized rp_sim baseline for the sanitizer replay compare (#33, #38)."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "game" / "tools" / "ci" / "sanitizer_run.sh"


def run_baseline(root, log_path):
    env = os.environ.copy()
    env["RP_SANITIZER_ROOT"] = str(root)
    env["RP_SANITIZER_LOG"] = str(log_path)
    env["RP_SANITIZER_CELLS"] = str(log_path.parent / "cells")
    return subprocess.run(
        ["bash", str(SCRIPT), "--baseline-only"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


class SanitizerBaselineTest(unittest.TestCase):
    def test_missing_configure_is_a_prerequisite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log_path = root / "sanitizer.log"
            result = run_baseline(root, log_path)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("no CMakeCache.txt", result.stdout)
            self.assertIn("will not configure game/build", result.stdout)

    def test_newer_cmake_inputs_refuse_reconfigure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build = root / "game" / "build"
            build.mkdir(parents=True)
            (build / "CMakeCache.txt").write_text("cache\n", encoding="utf-8")
            makefile = build / "Makefile"
            makefile.write_text("all:\n", encoding="utf-8")
            cmake_lists = root / "game" / "CMakeLists.txt"
            cmake_lists.write_text("cmake_minimum_required(VERSION 3.16)\n", encoding="utf-8")
            os.utime(makefile, (1_000_000_000, 1_000_000_000))
            os.utime(cmake_lists, (1_700_000_000, 1_700_000_000))
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("would reconfigure game/build", result.stdout)
            self.assertIn(str(cmake_lists), result.stdout)

    def test_current_tree_builds_rp_sim_without_touching_godot_cpp(self):
        library = next(Path(ROOT, "game/build/bin").glob("libgodot-cpp*.a"))
        before = (library.stat().st_mtime, library.stat().st_size)
        with tempfile.TemporaryDirectory() as tmp:
            result = run_baseline(ROOT, Path(tmp) / "sanitizer.log")
        after = (library.stat().st_mtime, library.stat().st_size)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("built from the current sources", result.stdout)
        self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
