"""Pseudo-localization overflow check over the English CSV (#59)."""
import contextlib
import csv
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


pseudo = module("pseudo_loc", "tools/i18n/pseudo_loc.py")


class PseudoLocTests(unittest.TestCase):
    def test_key_set_placeholders_and_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pseudo.csv"
            code = pseudo.main(["--csv", str(pseudo.DEFAULT_CSV), "--out", str(out)])
            self.assertEqual(code, 0)
            source = pseudo.read_rows(pseudo.DEFAULT_CSV)
            written = pseudo.read_rows(out)
            self.assertEqual([key for key, _ in source], [key for key, _ in written])
            self.assertEqual(len(written), len({key for key, _ in written}))
            for (key, english), (_, value) in zip(source, written):
                self.assertEqual(pseudo.placeholders(english), pseudo.placeholders(value))
                self.assertGreater(len(value), len(english))
                self.assertGreaterEqual(len(value), len(english) * 1.3)
                self.assertEqual(value, "[" + english + "]" + ("~" * pseudo.pad_count(len(english))))
                self.assertEqual(pseudo.unwrap(value, english), english)
                self.assertNotIn(key, value)
            # A percent that is not a conversion stays prose, and two
            # conversions stay in order.
            fight = dict(source)["battle.fight_index"]
            weak = dict(source)["card.weak.text"]
            self.assertEqual(pseudo.placeholders(fight), ["%d", "%d"])
            self.assertEqual(pseudo.placeholders(weak), [])
            with out.open(newline="", encoding="utf-8") as handle:
                header = next(csv.reader(handle))
            self.assertEqual(header, ["keys", "en"])

    def test_dropped_placeholder_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "strings.csv"
            out = Path(tmp) / "pseudo.csv"
            src.write_text(
                'keys,en\nui.one,"Version: %s"\nui.two,"Fight %d / %d"\n',
                encoding="utf-8",
            )
            original = pseudo.transform_value

            def drop(text):
                return original(text).replace("%s", "").replace("%d", "")

            pseudo.transform_value = drop
            err = io.StringIO()
            try:
                with contextlib.redirect_stderr(err):
                    code = pseudo.main(["--csv", str(src), "--out", str(out)])
            finally:
                pseudo.transform_value = original
            self.assertEqual(code, 1)
            self.assertIn("placeholder dropped or reordered", err.getvalue())
            self.assertFalse(out.exists())
            rows = [("ui.swap", "Fight %d / %s")]
            bad = [("ui.swap", original("Fight %s / %d"))]
            self.assertIn(
                "placeholder dropped or reordered",
                pseudo.check_rows(rows, bad)[0],
            )
