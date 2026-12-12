"""Drift check: files marked 'none' in control/UPSTREAM.md equal Rogue Play's at the pin.

RP_REPO points at the Rogue Play checkout (default below). Without it, or without the pinned
commit, the test is skipped. Only ``git show <pin>:<path>`` is read; the working tree is not.
"""

from __future__ import annotations

import os
import re
import subprocess
import unittest
from pathlib import Path

CONTROL = Path(__file__).resolve().parents[1]
UPSTREAM = CONTROL / "UPSTREAM.md"
DEFAULT_RP_REPO = "/home/pkhunter/Repositories/Repo/Project-Rogue-Play"
_PIN = re.compile(r"Pinned RP commit: `([0-9a-f]{40})`")
_ROW = re.compile(r"^\| `([^`]+)` \| `([^`]+)` \| (.+?) \|$")


def manifest() -> tuple[str, list[tuple[str, str, str]]]:
    text = UPSTREAM.read_text(encoding="utf-8")
    pin = _PIN.search(text)
    if pin is None:
        raise AssertionError("UPSTREAM.md names no pinned RP commit")
    rows = [match.groups() for line in text.splitlines() if (match := _ROW.match(line))]
    return pin.group(1), rows


def git(repo: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, timeout=30)


class UpstreamTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pin, self.rows = manifest()
        self.repo = os.environ.get("RP_REPO", DEFAULT_RP_REPO)
        if not Path(self.repo).is_dir():
            self.skipTest(f"RP repo not found at {self.repo}; set RP_REPO")
        if git(self.repo, "cat-file", "-e", f"{self.pin}^{{commit}}").returncode != 0:
            self.skipTest(f"RP commit {self.pin} is not available in {self.repo}")

    def test_manifest_rows(self) -> None:
        self.assertTrue(self.rows)
        for ca_path, rp_path, changes in self.rows:
            with self.subTest(ca_path=ca_path):
                self.assertTrue((CONTROL / ca_path).is_file(), f"{ca_path} is listed but missing")
                self.assertEqual(git(self.repo, "cat-file", "-e", f"{self.pin}:{rp_path}").returncode, 0,
                                 f"{rp_path} does not exist at the pin")
                self.assertTrue(changes.strip())

    def test_unchanged_copies_match_the_pin(self) -> None:
        for ca_path, rp_path, changes in self.rows:
            if changes.strip() != "none":
                continue
            with self.subTest(ca_path=ca_path):
                upstream = git(self.repo, "show", f"{self.pin}:{rp_path}")
                self.assertEqual(upstream.returncode, 0, upstream.stderr.decode(errors="replace"))
                self.assertEqual((CONTROL / ca_path).read_bytes(), upstream.stdout,
                                 f"{ca_path} drifted from RP {rp_path} at {self.pin[:12]}; "
                                 "update the pin and the copy together, or record the change")


if __name__ == "__main__":
    unittest.main()
