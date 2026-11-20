"""Guard test for the banned-tag rule.

Two invariants, checked live against the repository:

1. No file other than the module (``pipeline/src/filter/banned_tags.py``) opens
   the deny file — enforced by scanning tracked Python for the deny-file name
   (only the module may reference it).
2. No tracked file other than the deny file contains a line from it — each
   tracked text file is read line by line and compared, after the same
   normalisation the module uses, against the deny list read at run time.

This test never contains the keywords itself; it reads them from the deny
file at run time. It runs locally and in the local pre-commit hook only, and
skips itself on CI and cloud runners (see ``_CI_VARS``).
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Sensitive test: local machines and the local pre-commit hook only. It never
# runs on CI or cloud runners; the whole module skips before the deny file is
# read when any of these variables is set to a non-false value.
_CI_VARS = (
    "CI", "GITHUB_ACTIONS", "GITEA_ACTIONS", "FORGEJO_ACTIONS", "GITLAB_CI",
    "BUILDKITE", "CIRCLECI", "JENKINS_URL", "TF_BUILD",
    "ROGUE_PLAY_CLOUD",
)


def _on_ci() -> bool:
    return any(
        os.environ.get(name, "").strip().lower() not in ("", "0", "false", "no")
        for name in _CI_VARS
    )


if _on_ci():
    raise unittest.SkipTest("sensitive test: never runs on CI or cloud runners")

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.filter import banned_tags  # noqa: E402


def _tracked_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, check=True
    )
    return [REPO_ROOT / name for name in out.stdout.decode().split("\0") if name]


class NormalizeAndCheckTests(unittest.TestCase):
    def test_normalize_folds_case_separators(self) -> None:
        # Build the fixture from the deny file at run time; no literal here.
        tag = next(t for t in banned_tags._lines() if "_" in t)
        spaced = tag.replace("_", " ")
        self.assertEqual(banned_tags.normalize(f"  {spaced.replace('_', '-')} "), tag)
        self.assertEqual(banned_tags.normalize(spaced.upper()), tag)
        self.assertEqual(banned_tags.normalize(tag), tag)

    def test_check_hits_and_line_numbers(self) -> None:
        deny = banned_tags._lines()
        for number, tag in enumerate(deny, 1):
            self.assertEqual(banned_tags.check([tag]), number)
        # separator/case variants hit the same line
        variant = tag_with_variant(deny)
        if variant is not None:
            self.assertEqual(banned_tags.check([variant[0]]), variant[1])

    def test_check_whole_tag_only(self) -> None:
        deny = banned_tags._lines()
        tag = deny[0]
        self.assertIsNone(banned_tags.check([f"xx{tag}xx"]))
        if "_" in tag:
            self.assertIsNone(banned_tags.check([tag.split("_", 1)[1]]))
        self.assertIsNone(banned_tags.check(["1girl", "solo", "mature_female"]))

    def test_check_empty_iterable(self) -> None:
        self.assertIsNone(banned_tags.check([]))

    def test_missing_deny_file_refuses(self) -> None:
        original = banned_tags.DENY_FILE
        try:
            with tempfile.TemporaryDirectory() as tmp:
                banned_tags.DENY_FILE = Path(tmp) / "absent.txt"
                with self.assertRaises(banned_tags.BannedTagsError):
                    banned_tags.check(["anything"])
        finally:
            banned_tags.DENY_FILE = original

    def test_log_hit_never_writes_keyword(self) -> None:
        deny = banned_tags._lines()
        original = banned_tags.LOG_FILE
        try:
            with tempfile.TemporaryDirectory() as tmp:
                banned_tags.LOG_FILE = Path(tmp) / "banned_tags.log"
                banned_tags.log_hit(source="danbooru", item="post:1234", line=1)
                text = banned_tags.LOG_FILE.read_text(encoding="utf-8")
                self.assertEqual(len(text.splitlines()), 1)
                for tag in deny:
                    self.assertNotIn(tag, text)
                self.assertIn("danbooru", text)
                self.assertIn("post:1234", text)
                self.assertIn("line=1", text)
        finally:
            banned_tags.LOG_FILE = original


def tag_with_variant(deny: list[str]) -> tuple[str, int] | None:
    for number, tag in enumerate(deny, 1):
        if "_" in tag:
            return (tag.replace("_", " "), number)
    return None


class GuardTests(unittest.TestCase):
    def test_only_the_module_opens_the_deny_file(self) -> None:
        module_path = REPO_ROOT / "pipeline" / "src" / "filter" / "banned_tags.py"
        self.assertEqual(Path(banned_tags.__file__).resolve(), module_path.resolve())
        self.assertEqual(
            Path(banned_tags.DENY_FILE).resolve().parent, (REPO_ROOT / "config").resolve()
        )
        deny_name = Path(banned_tags.DENY_FILE).name
        offenders = []
        for path in _tracked_files():
            if path.suffix != ".py":
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if deny_name in text and path.resolve() != Path(banned_tags.__file__).resolve():
                offenders.append(str(path.relative_to(REPO_ROOT)))
        self.assertEqual(offenders, [])

    def test_no_tracked_file_contains_a_deny_line(self) -> None:
        deny = set(banned_tags._lines())
        deny_path = Path(banned_tags.DENY_FILE).resolve()
        offenders = []
        for path in _tracked_files():
            if path.resolve() == deny_path:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue  # binary content cannot contain a tag line
            for line in text.splitlines():
                if banned_tags.normalize(line) in deny:
                    offenders.append(str(path.relative_to(REPO_ROOT)))
                    break
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
