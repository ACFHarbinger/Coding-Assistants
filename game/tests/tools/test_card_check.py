"""Draft card check: schema, string keys, player-facing text, and art (#36, #59)."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
CHECK = ROOT / "game" / "tools" / "ci" / "card_check.py"
def validator_bin():
    candidates = (
        ROOT / "game" / "build" / "linux-release" / "rp_validate_cards",
        ROOT / "game" / "build" / "rp_validate_cards",
    )
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


VALIDATOR = validator_bin()


def run_check(path, manifest=None):
    command = ["python3", str(CHECK), str(path)]
    if manifest is not None:
        command.extend(["--manifest", str(manifest)])
    env = os.environ.copy()
    env["RP_VALIDATE_CARDS"] = str(VALIDATOR)
    return subprocess.run(command, check=False, capture_output=True, text=True, env=env)


class CardCheckTest(unittest.TestCase):
    def setUp(self):
        if not VALIDATOR.is_file():
            self.fail(f"missing {VALIDATOR}")

    def test_valid_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "strike.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "strike",
                        "cost": 1,
                        "effects": [
                            {"type": "damage", "target": "single_enemy", "amount": 6}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            before = sorted(os.listdir(tmp))
            result = run_check(path)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(sorted(os.listdir(tmp)), before)

    def test_unknown_effect(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "strike",
                        "cost": 1,
                        "effects": [{"type": "not_real", "amount": 1}],
                    }
                ),
                encoding="utf-8",
            )
            result = run_check(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("unknown effect type", result.stdout)

    def test_missing_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "draft_missing_key",
                        "cost": 1,
                        "effects": [
                            {"type": "damage", "target": "single_enemy", "amount": 1}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            result = run_check(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("card.draft_missing_key: missing string key", result.stdout)

    def test_bad_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "strike",
                        "cost": "one",
                        "effects": [
                            {"type": "damage", "target": "single_enemy", "amount": 6}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            result = run_check(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("card.cost must be an integer", result.stdout)

    def test_missing_art_is_not_a_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "strike.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "strike",
                        "cost": 1,
                        "effects": [
                            {"type": "damage", "target": "single_enemy", "amount": 6}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps({"assets": []}), encoding="utf-8")
            result = run_check(path, manifest)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("art: no art yet", result.stdout)

    def test_hard_coded_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "strike.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "strike",
                        "name": "Strike",
                        "cost": 1,
                        "effects": [
                            {"type": "damage", "target": "single_enemy", "amount": 6}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            result = run_check(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("hard-coded player-facing text", result.stdout)

    def test_deck_file_is_not_a_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deck.json"
            path.write_text(json.dumps({"deck": ["strike"]}), encoding="utf-8")
            result = run_check(path)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("no card objects", result.stdout)

    def test_recipe_command_accepts_a_valid_draft(self):
        # just card-check forwards to this argv. The runner does not install just.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "strike.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "strike",
                        "cost": 1,
                        "effects": [
                            {"type": "damage", "target": "single_enemy", "amount": 6}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["RP_VALIDATE_CARDS"] = str(VALIDATOR)
            result = subprocess.run(
                ["python3", str(CHECK), str(path)],
                check=False,
                capture_output=True,
                text=True,
                cwd=ROOT,
                env=env,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
