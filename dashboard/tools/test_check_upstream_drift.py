#!/usr/bin/env python3
"""Tests for check_upstream_drift.py on scratch trees (a fake RP repo and a fake dashboard/).

Usage: python3 test_check_upstream_drift.py [-v]
"""

from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # no tools/__pycache__ in the source tree
sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_upstream_drift as drift  # noqa: E402

RP_FILES = {
    "CMakeLists.txt": "project(rp)\n",
    "src/core/verbatim.cpp": "int verbatim() { return 1; }\n",
    "src/core/adapted.cpp": "int adapted() { return 1; }\n",
}


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


class DriftCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if shutil.which("git") is None:
            raise unittest.SkipTest("git not found")
        cls._tmp = tempfile.TemporaryDirectory()
        cls.rp_repo = Path(cls._tmp.name) / "rp"
        for rel, text in RP_FILES.items():
            path = cls.rp_repo / "dashboard" / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        git(cls.rp_repo, "init", "-q")
        git(cls.rp_repo, "add", "dashboard")
        git(cls.rp_repo, "commit", "-q", "-m", "pin")
        cls.pin = git(cls.rp_repo, "rev-parse", "HEAD")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def setUp(self) -> None:
        self._case = tempfile.TemporaryDirectory()
        self.addCleanup(self._case.cleanup)
        self.root = Path(self._case.name) / "dashboard"
        self.write("CMakeLists.txt", "project(ca)\n")
        self.write("src/core/verbatim.cpp", RP_FILES["src/core/verbatim.cpp"])
        self.write("src/core/adapted.cpp", "int adapted() { return 2; }\n")
        self.write("src/core/ca_only.cpp", "int ca_only() { return 3; }\n")
        self.write_upstream(self.pin)

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def write_upstream(self, pin: str, extra_rows: str = "") -> None:
        self.write("UPSTREAM.md", (
            f"Pinned RP commit: `{pin}`\n\n"
            "| Path | Class | Notes |\n| --- | --- | --- |\n"
            "| `CMakeLists.txt` | adapted | CA project. |\n"
            "| `UPSTREAM.md` | ca-only | This list. |\n"
            "| `src/core/verbatim.cpp` | verbatim | |\n"
            "| `src/core/adapted.cpp` | adapted | Returns 2. |\n"
            "| `src/core/ca_only.cpp` | ca-only | |\n" + extra_rows))

    def run_check(self, rp_repo: Path | None = None) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = drift.check(self.root, rp_repo or self.rp_repo)
        return code, out.getvalue()

    def test_clean_tree_passes(self) -> None:
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("5 compared", out)

    def test_edited_verbatim_file_fails(self) -> None:
        self.write("src/core/verbatim.cpp", "int verbatim() { return 99; }\n")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("src/core/verbatim.cpp: verbatim but differs", out)

    def test_adapted_identical_to_rp_fails(self) -> None:
        self.write("src/core/adapted.cpp", RP_FILES["src/core/adapted.cpp"])
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("adapted but identical", out)

    def test_merged_file_must_differ_and_carry_a_note(self) -> None:
        upstream = self.root / "UPSTREAM.md"
        text = upstream.read_text().replace(
            "`src/core/adapted.cpp` | adapted | Returns 2.",
            "`src/core/adapted.cpp` | merged | Both trees changed it; returns 2.")
        upstream.write_text(text)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("1 merged", out)
        self.write("src/core/adapted.cpp", RP_FILES["src/core/adapted.cpp"])
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("merged but identical", out)
        self.write("src/core/adapted.cpp", "int adapted() { return 2; }\n")
        upstream.write_text(text.replace("Both trees changed it; returns 2.", ""))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("merged without a note", out)

    def test_ca_only_file_present_in_rp_fails(self) -> None:
        text = (self.root / "UPSTREAM.md").read_text().replace(
            "`src/core/verbatim.cpp` | verbatim", "`src/core/verbatim.cpp` | ca-only")
        (self.root / "UPSTREAM.md").write_text(text)
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("ca-only but RP has it", out)

    def test_unlisted_source_file_fails(self) -> None:
        self.write("src/core/new.cpp", "")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("src/core/new.cpp: not listed", out)

    def test_build_dir_inside_src_is_checked(self) -> None:
        self.write("src/build/generated.cpp", "")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("src/build/generated.cpp: not listed", out)

    def test_caches_and_build_trees_at_top_level_are_ignored(self) -> None:
        self.write(".cache/clangd/index/verbatim.idx", "x")
        self.write("cmake-build-debug/CMakeCache.txt", "x")
        self.write("build/debug/CMakeCache.txt", "x")
        self.write("tools/__pycache__/check.cpython-312.pyc", "x")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_unlisted_top_level_file_fails(self) -> None:
        self.write("NOTES.md", "")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("NOTES.md: not listed", out)

    def test_listed_but_missing_fails(self) -> None:
        (self.root / "src/core/ca_only.cpp").unlink()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("src/core/ca_only.cpp: listed in UPSTREAM.md but missing", out)

    def test_missing_rp_repo_skips_comparisons(self) -> None:
        self.write("src/core/verbatim.cpp", "drifted\n")
        code, out = self.run_check(Path(self._case.name) / "no-such-repo")
        self.assertEqual(code, 0, out)
        self.assertIn("skipped", out)

    def test_pin_absent_from_repo_skips_comparisons(self) -> None:
        self.write_upstream("0" * 40)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("skipped", out)

    def test_malformed_pin_fails(self) -> None:
        self.write_upstream("abc123")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("no 'Pinned RP commit", out)


if __name__ == "__main__":
    unittest.main()
