"""Lane 1g: tests for the shared ported module ``src.core.records``.

Covers ``open_in_bundle`` escapes, symlinks and non-regular files, and the
serialisation of every ``MetricRecord`` state (ok / unavailable / unsupported /
error), including the non-finite-value rule. CPU only, tmp dirs only.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from src.core.records import (
    DIRECTIONS,
    RECORD_KEYS,
    STATUSES,
    MetricRecord,
    MetricSpec,
    NotServable,
    error,
    ok,
    open_in_bundle,
    read_bundle_file,
    unavailable,
    unsupported,
    valid_record,
)


class BundleTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "sub").mkdir()
        (self.root / "sub" / "a.png").write_bytes(b"png-bytes")
        (self.root / "top.txt").write_bytes(b"top")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_opens_plain_file_and_nested(self) -> None:
        fd = open_in_bundle(self.root, "top.txt")
        os.close(fd)
        self.assertEqual(read_bundle_file(self.root, "sub/a.png"), b"png-bytes")

    def test_dotdot_escape_rejected(self) -> None:
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "../top.txt")
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "sub/../../top.txt")

    def test_absolute_and_empty_rejected(self) -> None:
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "/etc/passwd")
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "")
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, ".")

    def test_symlinked_file_rejected(self) -> None:
        (self.root / "link.png").symlink_to(self.root / "top.txt")
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "link.png")

    def test_symlinked_parent_dir_rejected(self) -> None:
        outside = Path(self._tmp.name + "-outside")
        outside.mkdir()
        (outside / "evil.png").write_bytes(b"evil")
        (self.root / "linkdir").symlink_to(outside)
        try:
            with self.assertRaises(NotServable):
                open_in_bundle(self.root, "linkdir/evil.png")
        finally:
            (self.root / "linkdir").unlink()
            outside.rmdir() if not any(outside.iterdir()) else None
            (outside / "evil.png").unlink(missing_ok=True)
            outside.rmdir()

    def test_directory_and_missing_rejected(self) -> None:
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "sub")
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "nope.png")

    def test_fifo_rejected(self) -> None:
        fifo = self.root / "pipe"
        os.mkfifo(fifo)
        with self.assertRaises(NotServable):
            open_in_bundle(self.root, "pipe")


SPEC = MetricSpec(
    name="spearman_rho", unit="rho", direction="higher_is_better",
    version="1", model_id="repo/bt.py", licence="MIT (in-repo method)",
)


class RecordTests(unittest.TestCase):
    def test_ok_serialises_with_value(self) -> None:
        rec = ok(SPEC, 0.5, "overall")
        row = rec.to_json()
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["value"], 0.5)
        self.assertIsNone(row["reason"])
        self.assertTrue(rec.diagnostic)
        self.assertTrue(valid_record(row))
        self.assertEqual(set(row), set(RECORD_KEYS))

    def test_non_finite_becomes_error_not_value(self) -> None:
        for bad in (float("nan"), float("inf"), -float("inf")):
            rec = ok(SPEC, bad, "overall")
            self.assertEqual(rec.status, "error")
            self.assertIsNone(rec.value)
            self.assertEqual(rec.reason, "value is not finite")
            self.assertTrue(valid_record(rec.to_json()))

    def test_each_state_serialises(self) -> None:
        cases = [
            unavailable(SPEC, "dev", "no ratings yet"),
            unsupported(SPEC, "dev", "single group"),
            error(SPEC, "dev", "solver failed"),
        ]
        self.assertEqual([r.status for r in cases], ["unavailable", "unsupported", "error"])
        for rec in cases:
            row = rec.to_json()
            self.assertIsNone(row["value"])
            self.assertIsInstance(row["reason"], str)
            self.assertTrue(valid_record(row), rec.status)
        self.assertEqual(set(STATUSES), {"ok", "unavailable", "unsupported", "error"})
        self.assertEqual(len(DIRECTIONS), 3)

    def test_valid_record_rejects_bad_rows(self) -> None:
        good = ok(SPEC, 1.0, "x").to_json()
        self.assertTrue(valid_record(good))
        missing = {k: v for k, v in good.items() if k != "reason"}
        self.assertFalse(valid_record(missing))
        bad_status = {**good, "status": "maybe"}
        self.assertFalse(valid_record(bad_status))
        nan_ok = {**good, "value": float("nan")}
        self.assertFalse(valid_record(nan_ok))
        none_ok = {**good, "value": None}
        self.assertFalse(valid_record(none_ok))
        value_unavail = {**good, "status": "unavailable", "value": 0.0}
        self.assertFalse(valid_record(value_unavail))
        not_diag = {**good, "diagnostic": False}
        self.assertFalse(valid_record(not_diag))

    def test_bad_direction_rejected(self) -> None:
        with self.assertRaises(ValueError):
            MetricSpec("m", "u", "sideways", "1", "id", "lic")

    def test_record_is_immutable(self) -> None:
        rec = ok(SPEC, 0.25, "x")
        with self.assertRaises(Exception):
            rec.value = 0.9  # type: ignore[misc]


if __name__ == "__main__":
    unittest.main()
