"""Glossary key and English check against the English CSV (#59)."""
import contextlib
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


check = module("check_glossary", "tools/i18n/check_glossary.py")


def glossary_text(rows):
    lines = ["| key | English | note |", "| --- | --- | --- |"]
    for key, english in rows:
        lines.append(f"| {key} | {english} | |")
    return "\n".join(lines) + "\n"


def write_pair(tmp, csv_text, rows):
    root = Path(tmp)
    csv_path = root / "strings.csv"
    glossary_path = root / "GLOSSARY.md"
    csv_path.write_text(csv_text, encoding="utf-8")
    glossary_path.write_text(glossary_text(rows), encoding="utf-8")
    return csv_path, glossary_path


class CheckGlossaryTests(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_match_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, glossary_path = write_pair(
                tmp,
                'keys,en\nui.title,Rogue Play\nui.version,"Version: %s"\n',
                [("ui.title", "Rogue Play"), ("ui.version", "Version: %s")],
            )
            code, out, err = self.run_main(
                ["--csv", str(csv_path), "--glossary", str(glossary_path)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out.strip(), "2 keys")
            self.assertEqual(err, "")

    def test_significant_spaces_match_and_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, glossary_path = write_pair(
                tmp, 'keys,en\nui.format.separator," · "\n',
                [("ui.format.separator", " · ")],
            )
            args = ["--csv", str(csv_path), "--glossary", str(glossary_path)]
            self.assertEqual(self.run_main(args)[0], 0)
            glossary_path.write_text(
                glossary_text([("ui.format.separator", "·")]), encoding="utf-8"
            )
            code, _, err = self.run_main(args)
            self.assertEqual(code, 1)
            self.assertIn("English mismatch", err)

    def test_key_missing_from_glossary_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, glossary_path = write_pair(
                tmp,
                "keys,en\nui.title,Rogue Play\nui.back,Back\n",
                [("ui.title", "Rogue Play")],
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--glossary", str(glossary_path)]
            )
            self.assertEqual(code, 1)
            self.assertIn("missing key ui.back", err)

    def test_english_drift_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, glossary_path = write_pair(
                tmp,
                "keys,en\nui.title,Rogue Play\n",
                [("ui.title", "Rogue Plays")],
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--glossary", str(glossary_path)]
            )
            self.assertEqual(code, 1)
            self.assertIn("English mismatch for ui.title", err)

    def test_extra_glossary_key_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, glossary_path = write_pair(
                tmp,
                "keys,en\nui.title,Rogue Play\n",
                [("ui.title", "Rogue Play"), ("ui.extra", "Extra")],
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--glossary", str(glossary_path)]
            )
            self.assertEqual(code, 1)
            self.assertIn("extra key ui.extra", err)

    def test_placeholder_mismatch_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, glossary_path = write_pair(
                tmp,
                'keys,en\nui.version,"Version: %s"\n',
                [("ui.version", "Version: %d")],
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--glossary", str(glossary_path)]
            )
            self.assertEqual(code, 1)
            self.assertIn("English mismatch for ui.version", err)

    def test_real_csv_and_glossary_match(self):
        code, out, err = self.run_main([])
        rows, errors = check.read_csv(check.DEFAULT_CSV)
        self.assertEqual(errors, [])
        self.assertIsNotNone(rows)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), f"{len(rows)} keys")
        self.assertEqual(err, "")
        self.assertEqual(check.DEFAULT_CSV, GAME / "i18n" / "strings.csv")
        self.assertEqual(check.DEFAULT_GLOSSARY, GAME / "i18n" / "GLOSSARY.md")
