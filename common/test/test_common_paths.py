"""Tests for ``common.paths``: temporary folders only; the real data root is never touched."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

from common import paths

_SCRUB = ("ROGUE_PLAY_DATA", "ROGUE_PLAY_HOT", "ROGUE_PLAY_AGENT_BUS", "ROGUE_PLAY_HOST_ROOT",
          "GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")


class PathCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        env = {k: v for k, v in os.environ.items() if k not in _SCRUB}
        env["HOME"] = str(self.tmp / "home")
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_data_root(self):
        default = self.tmp / "home" / "RoguePlay-Data"
        self.assertEqual(paths.data_root(), default)
        for blank in ("", "  "):
            os.environ["ROGUE_PLAY_DATA"] = blank
            self.assertEqual(paths.data_root(), default)
            self.assertEqual(paths.data_root(blank), default)
        os.environ["ROGUE_PLAY_DATA"] = str(self.tmp / "data")
        self.assertEqual(paths.data_root(), self.tmp / "data")
        self.assertEqual(paths.data_root(self.tmp / "other"), self.tmp / "other")
        os.environ["ROGUE_PLAY_DATA"] = "~/mine"
        self.assertEqual(paths.data_root(), self.tmp / "home" / "mine")

    def test_data_root_inside_a_repository_warns(self):
        with self.assertWarns(paths.DataRootInsideRepoWarning) as caught:
            paths.data_root(paths.repo_root() / "temp" / "data")
        self.assertEqual(Path(caught.filename).name, Path(__file__).name)
        with warnings.catch_warnings():
            warnings.simplefilter("error", paths.DataRootInsideRepoWarning)
            paths.data_root(self.tmp / "data")

    def test_hot_root(self):
        os.environ["ROGUE_PLAY_DATA"] = str(self.tmp / "data")
        for blank in (None, "", " "):
            if blank is not None:
                os.environ["ROGUE_PLAY_HOT"] = blank
            self.assertEqual(paths.hot_root(), self.tmp / "data" / "hot")
        os.environ["ROGUE_PLAY_HOT"] = str(self.tmp / "hot")
        self.assertEqual(paths.hot_root(), self.tmp / "hot")

    def test_repo_root(self):
        self.assertTrue((paths.repo_root() / "common" / "paths.py").is_file())

    def test_host_root_override_and_app_root(self):
        inferred_host = paths.repo_root()
        self.assertEqual(paths.app_root(), Path(paths.__file__).resolve().parents[1])
        os.environ["ROGUE_PLAY_HOST_ROOT"] = str(self.tmp / "host")
        self.assertEqual(paths.repo_root(), self.tmp / "host")
        self.assertEqual(paths.app_root(), Path(paths.__file__).resolve().parents[1])
        os.environ["ROGUE_PLAY_HOST_ROOT"] = " "
        self.assertEqual(paths.repo_root(), inferred_host)

    def test_repo_root_is_the_superproject_of_a_submodule(self):
        host = self.tmp / "host"
        app = host / "submodules" / "app"
        (app / "common").mkdir(parents=True)
        modules = host / ".git" / "modules" / "submodules" / "app"
        modules.mkdir(parents=True)
        (app / ".git").write_text(f"gitdir: {modules}\n", encoding="utf-8")
        self.assertEqual(paths._superproject(app), host)
        with mock.patch.object(paths, "_APP_ROOT", app):
            self.assertEqual(paths.repo_root(), host)
            self.assertEqual(paths.app_root(), app)

    def test_a_linked_worktree_or_plain_checkout_has_no_superproject(self):
        main = self.tmp / "main"
        (main / ".git" / "worktrees" / "wt").mkdir(parents=True)
        linked = self.tmp / "linked"
        linked.mkdir()
        (linked / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'wt'}\n", encoding="utf-8")
        self.assertIsNone(paths._superproject(linked))
        self.assertIsNone(paths._superproject(main))

    def test_a_submodule_of_a_linked_worktree_finds_that_worktree(self):
        main = self.tmp / "main"
        wt_git = main / ".git" / "worktrees" / "wt"
        modules = wt_git / "modules" / "app"
        modules.mkdir(parents=True)
        wt = self.tmp / "wt"
        (wt / "app").mkdir(parents=True)
        (wt_git / "gitdir").write_text(f"{wt / '.git'}\n", encoding="utf-8")
        (wt / "app" / ".git").write_text(f"gitdir: {modules}\n", encoding="utf-8")
        self.assertEqual(paths._superproject(wt / "app"), wt)

    def test_main_checkout_from_a_worktree_and_outside_git(self):
        main, linked = self.tmp / "main", self.tmp / "linked"

        def git(*args: str) -> None:
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
                           check=True, capture_output=True, timeout=60)

        git("init", "-q", str(main))
        git("-C", str(main), "commit", "-q", "--allow-empty", "-m", "one")
        git("-C", str(main), "worktree", "add", "-q", str(linked))
        self.assertEqual(paths.main_checkout(linked), main)
        nested_file = linked / "file.py"
        nested_file.touch()
        with mock.patch.dict(os.environ, {"ROGUE_PLAY_HOST_ROOT": str(self.tmp / "another")}):
            self.assertEqual(paths.main_checkout(nested_file), main)
        self.assertEqual(paths.main_checkout(main), main)
        os.environ["GIT_DIR"] = str(self.tmp / "elsewhere")  # as inside a git hook
        self.assertEqual(paths.main_checkout(linked), main)
        plain = self.tmp / "plain"
        plain.mkdir()
        os.environ["GIT_CEILING_DIRECTORIES"] = str(self.tmp)
        self.assertEqual(paths.main_checkout(plain), plain)

    def test_bus_file(self):
        self.assertEqual(paths.bus_file(),
                         paths.main_checkout() / ".agent" / "cache" / "AGENT_BUS.md")
        os.environ["ROGUE_PLAY_AGENT_BUS"] = " "
        self.assertEqual(paths.bus_file().name, "AGENT_BUS.md")
        os.environ["ROGUE_PLAY_AGENT_BUS"] = str(self.tmp / "bus.md")
        self.assertEqual(paths.bus_file(), self.tmp / "bus.md")


if __name__ == "__main__":
    unittest.main()
