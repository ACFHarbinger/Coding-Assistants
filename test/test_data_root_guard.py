# Ported from Project-Dark-Star control/src/controllers/paths.py at 7d720ab; adapted for Rogue Play.
"""Tests for the warning-only ROGUE_PLAY_DATA-inside-repo guard."""

from __future__ import annotations

import os
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

import src  # noqa: F401  (puts the repo root on sys.path, for common)
from common import paths
from src import REPO_ROOT
from src.artlab import settings
from src.shared.paths import data_root


class DataRootGuardTests(unittest.TestCase):
    def test_outside_repo_emits_no_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "rp-data"
            with (
                patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(outside)}),
                warnings.catch_warnings(record=True) as caught,
            ):
                    warnings.simplefilter("always", paths.DataRootInsideRepoWarning)
                    got_control = data_root()
                    got_settings = settings._settings_dir()
            self.assertEqual(got_control, outside.resolve())
            self.assertEqual(got_settings, outside.resolve() / "settings")
            self.assertEqual(caught, [])

    def test_inside_repo_subdir_warns_without_raising(self) -> None:
        inside = REPO_ROOT / "temp" / "unit-test-data-root"
        with (
            patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(inside)}),
            warnings.catch_warnings(record=True) as caught,
        ):
                warnings.simplefilter("always", paths.DataRootInsideRepoWarning)
                got_control = data_root()
                got_settings = settings._settings_dir()
        self.assertEqual(got_control, inside.resolve())
        self.assertEqual(got_settings, inside.resolve() / "settings")
        self.assertEqual(len(caught), 2)
        for rec in caught:
            self.assertIs(rec.category, paths.DataRootInsideRepoWarning)
            self.assertIn("ROGUE_PLAY_DATA resolves inside the git repository", str(rec.message))

    def test_repo_root_itself_warns(self) -> None:
        repo = REPO_ROOT
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", paths.DataRootInsideRepoWarning)
            got = paths.data_root(repo)
        self.assertEqual(got, repo.resolve())
        self.assertEqual(len(caught), 1)
        self.assertIs(caught[0].category, paths.DataRootInsideRepoWarning)

    def test_symlink_into_repo_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "link-into-repo"
            link.symlink_to(REPO_ROOT / "temp")
            with (
                patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(link)}),
                warnings.catch_warnings(record=True) as caught,
            ):
                    warnings.simplefilter("always", paths.DataRootInsideRepoWarning)
                    got = data_root()
            self.assertEqual(got, (REPO_ROOT / "temp").resolve())
            self.assertEqual(len(caught), 1)
            self.assertIs(caught[0].category, paths.DataRootInsideRepoWarning)

    def test_worktree_git_file_detected_as_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_wt = Path(tmp) / "wt"
            fake_wt.mkdir()
            (fake_wt / ".git").write_text("gitdir: /nowhere\n", encoding="utf-8")
            nested = fake_wt / "sub" / "data"
            roots = paths.git_roots(extra_starts=(fake_wt,))
            self.assertIn(fake_wt.resolve(), roots)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", paths.DataRootInsideRepoWarning)
                found = paths.warn_if_inside_repo(nested, roots=roots)
            self.assertEqual(found, fake_wt.resolve())
            self.assertEqual(len(caught), 1)


if __name__ == "__main__":
    unittest.main()
