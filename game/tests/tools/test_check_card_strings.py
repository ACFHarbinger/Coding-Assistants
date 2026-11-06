"""Card id, face, effect, and target keys against the English CSV (#59)."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


check = module("check_card_strings", "tools/i18n/check_card_strings.py")


def csv_text(rows):
    lines = ["keys,en"]
    for key, english in rows:
        lines.append(f"{key},{english}")
    return "\n".join(lines) + "\n"


def write_case(tmp, rows, cards):
    root = Path(tmp)
    csv_path = root / "strings.csv"
    cards_dir = root / "cards"
    cards_dir.mkdir()
    csv_path.write_text(csv_text(rows), encoding="utf-8")
    paths = {}
    for name, card in cards.items():
        path = cards_dir / name
        path.write_text(json.dumps(card), encoding="utf-8")
        paths[name] = path
    return csv_path, cards_dir, paths


STRIKE = {
    "id": "strike",
    "text": "Deal 6 damage to one enemy",
    "effects": [{"type": "damage", "target": "single_enemy", "amount": 6}],
}

STRIKE_ROWS = [
    ("card.strike", "Strike"),
    ("card.strike.text", "Deal 6 damage to one enemy"),
    ("card.effect.damage", "Damage"),
    ("card.target.single_enemy", "Single Enemy"),
]


class CheckCardStringsTests(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_present_keys_exit_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, cards_dir, _paths = write_case(
                tmp, STRIKE_ROWS, {"strike.json": STRIKE}
            )
            code, out, err = self.run_main(
                ["--csv", str(csv_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(err, "")

    def test_missing_card_id_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [row for row in STRIKE_ROWS if row[0] != "card.strike"]
            csv_path, cards_dir, paths = write_case(
                tmp, rows, {"strike.json": STRIKE}
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(
                err.strip().splitlines(),
                [f"{paths['strike.json']}: missing card.strike"],
            )

    def test_missing_abandon_face_text_exits_nonzero(self):
        card = {
            "id": "tempo",
            "text": "Composure: Draw 2. Abandon: Draw 1.",
            "faces": {
                "composure": {
                    "text": "Draw 2",
                    "effects": [{"type": "draw", "amount": 2}],
                },
                "abandon": {
                    "text": "Draw 1",
                    "effects": [{"type": "draw", "amount": 1}],
                },
            },
        }
        rows = [
            ("card.tempo", "Tempo"),
            ("card.tempo.text", "Composure: Draw 2. Abandon: Draw 1."),
            ("card.tempo_composure.text", "Draw 2"),
            ("card.effect.draw", "Draw"),
            ("card.target.self", "Self"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, cards_dir, paths = write_case(
                tmp, rows, {"tempo.json": card}
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(
                err.strip().splitlines(),
                [f"{paths['tempo.json']}: missing card.tempo_abandon.text"],
            )

    def test_missing_effect_type_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [row for row in STRIKE_ROWS if row[0] != "card.effect.damage"]
            csv_path, cards_dir, paths = write_case(
                tmp, rows, {"strike.json": STRIKE}
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(
                err.strip().splitlines(),
                [f"{paths['strike.json']}: missing card.effect.damage"],
            )

    def test_missing_target_key_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [row for row in STRIKE_ROWS if row[0] != "card.target.single_enemy"]
            csv_path, cards_dir, paths = write_case(
                tmp, rows, {"strike.json": STRIKE}
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(
                err.strip().splitlines(),
                [f"{paths['strike.json']}: missing card.target.single_enemy"],
            )

    def test_missing_target_defaults_to_self(self):
        card = {
            "id": "focus",
            "text": "Gain 1 energy",
            "effects": [{"type": "energy", "amount": 1}],
        }
        self.assertIn("card.target.self", check.required_keys(card))
        with tempfile.TemporaryDirectory() as tmp:
            rows = [
                ("card.focus", "Focus"),
                ("card.focus.text", "Gain 1 energy"),
                ("card.effect.energy", "Energy"),
            ]
            csv_path, cards_dir, paths = write_case(
                tmp, rows, {"focus.json": card}
            )
            code, _out, err = self.run_main(
                ["--csv", str(csv_path), "--cards", str(cards_dir)]
            )
            self.assertEqual(code, 1)
            self.assertEqual(
                err.strip().splitlines(),
                [f"{paths['focus.json']}: missing card.target.self"],
            )

    def test_real_pa_and_pb_exit_zero(self):
        code, out, err = self.run_main([])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        self.assertEqual(check.DEFAULT_CSV, GAME / "i18n" / "strings.csv")
        self.assertEqual(
            check.DEFAULT_CARD_DIRS,
            (
                GAME / "data" / "cards" / "p_a",
                GAME / "data" / "cards" / "p_b",
            ),
        )
        pa_files, pa_errors = check.list_card_files(check.DEFAULT_CARD_DIRS[0])
        pb_files, pb_errors = check.list_card_files(check.DEFAULT_CARD_DIRS[1])
        self.assertEqual(pa_errors, [])
        self.assertEqual(pb_errors, [])
        self.assertEqual(len(pa_files), 20)
        self.assertEqual(len(pb_files), 8)
        self.assertTrue(any(path.name == "tempo.json" for path in pb_files))
