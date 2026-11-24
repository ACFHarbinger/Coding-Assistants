"""tr, translate, and variable-held key literals against the English CSV (#59)."""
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


check = module("check_tr_keys", "tools/i18n/check_tr_keys.py")


def write_case(tmp, source, rows):
    root = Path(tmp)
    csv_path = root / "strings.csv"
    gd_dir = root / "scripts"
    gd_dir.mkdir()
    gd_path = gd_dir / "sample.gd"
    lines = ["keys,en"]
    for key, english in rows:
        lines.append(f"{key},{english}")
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    gd_path.write_text(source, encoding="utf-8")
    return csv_path, gd_dir, gd_path


class CheckTrKeysTests(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_present_literal_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, gd_dir, _gd_path = write_case(
                tmp,
                'tr("ui.title")\n',
                [("ui.title", "Rogue Play")],
            )
            code, out, err = self.run_main(
                ["--csv", str(csv_path), "--root", str(gd_dir)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out.strip(), "1 static keys")
            self.assertEqual(err, "")

    def test_missing_literal_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, gd_dir, gd_path = write_case(
                tmp,
                'tr("missing.key")\n',
                [("ui.title", "Rogue Play")],
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--root", str(gd_dir)]
            )
            self.assertEqual(code, 1)
            self.assertIn(f"{gd_path}:1: missing missing.key", err)

    def test_concatenation_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, gd_dir, _gd_path = write_case(
                tmp,
                'tr("ui.title")\ntr("card." + card_id)\ntr(card_id)\n',
                [("ui.title", "Rogue Play")],
            )
            code, out, err = self.run_main(
                ["--csv", str(csv_path), "--root", str(gd_dir)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out.strip(), "1 static keys")
            self.assertEqual(err, "")

    def test_variable_held_key_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = 'var outcome_key := "battle.missing.key"\n'
            self.assertNotIn("tr(", source)
            csv_path, gd_dir, gd_path = write_case(
                tmp,
                source,
                [("ui.title", "Rogue Play")],
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--root", str(gd_dir)]
            )
            self.assertEqual(code, 1)
            self.assertIn(f"{gd_path}:1: missing battle.missing.key", err)

    def test_dot_prefix_alone_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, gd_dir, _gd_path = write_case(
                tmp,
                '"card.effect."\n',
                [("ui.title", "Rogue Play")],
            )
            code, out, err = self.run_main(
                ["--csv", str(csv_path), "--root", str(gd_dir)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out.strip(), "0 static keys")
            self.assertEqual(err, "")

    def test_translate_literal_is_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, gd_dir, gd_path = write_case(
                tmp,
                'translate("ui.back")\n',
                [("ui.title", "Rogue Play")],
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--root", str(gd_dir)]
            )
            self.assertEqual(code, 1)
            self.assertIn(f"{gd_path}:1: missing ui.back", err)

    def test_negative_icon_id_is_ignored(self):
        # The *_icons_smoke.gd tests probe the missing-icon fallback with
        # ids that intentionally do not exist; they are asset ids, not keys.
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, gd_dir, _gd_path = write_case(
                tmp,
                'var a := "ui.icon.does_not_exist"\n'
                'var b := "ui.icon.missing_does_not_exist"\n'
                'tr("ui.title")\n',
                [("ui.title", "Rogue Play")],
            )
            code, out, err = self.run_main(
                ["--csv", str(csv_path), "--root", str(gd_dir)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out.strip(), "1 static keys")
            self.assertEqual(err, "")

    def test_real_scripts_and_tests_exit_zero(self):
        code, out, err = self.run_main([])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertNotEqual(out.strip(), "")
        self.assertEqual(check.DEFAULT_CSV, GAME / "i18n" / "strings.csv")
        self.assertEqual(
            check.DEFAULT_ROOTS,
            (GAME / "scripts", GAME / "test"),
        )
