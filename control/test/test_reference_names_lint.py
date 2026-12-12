"""Tests for the hash-based reference-name lint (git/private/check_reference_names.py).

Uses placeholder needles only; the real reference names never appear in tests.
"""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

from rp_host import HOST, require_host

REPO = HOST
sys.path.insert(0, str(REPO / "git" / "private"))

require_host("git/private/check_reference_names.py")
import check_reference_names as lint  # noqa: E402


def _needle(word: str) -> tuple[int, str]:
    return (len(word), hashlib.sha256(word.encode()).hexdigest())


ZORP = (_needle("zorp"),)
TAG = (_needle("zorp_tag"),)


class ReferenceNameLintTests(unittest.TestCase):
    def test_hit_reports_line_case_insensitively(self) -> None:
        self.assertEqual(lint.find_hits("ok\nthe ZORP is here\n", ZORP, ()), [2])

    def test_clean_text_has_no_hits(self) -> None:
        self.assertEqual(lint.find_hits("ref_char_01, RefStyle\n", ZORP, ()), [])

    def test_prompt_tag_followed_by_comma_is_tolerated(self) -> None:
        self.assertEqual(lint.find_hits("1girl, zorp_tag, smile", ZORP, TAG), [])

    def test_tag_without_comma_still_flags(self) -> None:
        self.assertEqual(lint.find_hits("see zorp_tag notes", ZORP, TAG), [1])

    def test_tag_tolerance_off_flags_tag(self) -> None:
        self.assertEqual(lint.find_hits("1girl, zorp_tag, smile", ZORP, ()), [1])

    def test_lint_is_strict(self) -> None:
        self.assertFalse(lint.ALLOW_PROMPT_TAGS)

    def test_base64_payload_ignored(self) -> None:
        self.assertEqual(lint.find_hits("x <data:image/png;base64,AbzorpQ==>", ZORP, ()), [])

    def test_real_needles_are_hashes_only(self) -> None:
        for n, digest in lint.NAME_NEEDLES + lint.PROMPT_TAGS:
            self.assertIsInstance(n, int)
            self.assertEqual(len(digest), 64)

    def test_keys_excluded_bus_linted(self) -> None:
        self.assertNotIn(".agent/cache/AGENT_BUS.md", lint.EXCLUDED_PREFIXES)
        self.assertIn("generation/benchmark/keys/", lint.EXCLUDED_PREFIXES)


if __name__ == "__main__":
    unittest.main()
