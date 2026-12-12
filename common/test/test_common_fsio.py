"""Tests for ``common.fsio``."""

from __future__ import annotations

import hashlib
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from common import fsio


class FsioCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_writes_and_replaces_making_parents(self):
        path = self.tmp / "a" / "b" / "out.txt"
        fsio.atomic_write_text(path, "one\n")
        fsio.atomic_write_text(str(path), "two\r\né\n")
        self.assertEqual(path.read_bytes(), "two\r\né\n".encode())
        self.assertEqual(os.listdir(path.parent), ["out.txt"])

    def test_permissions(self):
        plain = self.tmp / "plain"
        plain.write_bytes(b"")
        new = self.tmp / "new"
        fsio.atomic_write_bytes(new, b"x")
        self.assertEqual(stat.S_IMODE(new.stat().st_mode), stat.S_IMODE(plain.stat().st_mode))
        os.chmod(new, 0o640)
        fsio.atomic_write_bytes(new, b"y")
        self.assertEqual(stat.S_IMODE(new.stat().st_mode), 0o640)

    def test_a_failed_write_keeps_the_old_file_and_leaves_no_temporary(self):
        path = self.tmp / "out"
        path.write_bytes(b"old")
        with mock.patch.object(fsio.os, "replace", side_effect=OSError("full")), \
                self.assertRaises(OSError):
            fsio.atomic_write_bytes(path, b"new")
        self.assertEqual(path.read_bytes(), b"old")
        self.assertEqual(os.listdir(self.tmp), ["out"])

    def test_sha256_file(self):
        path = self.tmp / "data"
        for data in (b"", b"abc" * 1000):
            path.write_bytes(data)
            expected = hashlib.sha256(data).hexdigest()
            self.assertEqual(fsio.sha256_file(path), expected)
            self.assertEqual(fsio.sha256_file(str(path), chunk_size=7), expected)


if __name__ == "__main__":
    unittest.main()
