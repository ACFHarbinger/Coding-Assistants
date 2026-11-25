"""Card stub scaffold. The stub fails card-check only on TODO fields (#36, #59)."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
NEW = ROOT / "game" / "tools" / "ci" / "card_new.py"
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
CATALOG = ROOT / "game" / "data" / "cards"


def run_new(card_id, family, out=None):
    command = ["python3", str(NEW), card_id, family]
    if out is not None:
        command.extend(["--out", str(out)])
    return subprocess.run(command, check=False, capture_output=True, text=True)


def stub_from_output(text):
    marker = "\n# card\n"
    self = text.split(marker, 1)
    if len(self) != 2:
        raise AssertionError(text)
    return json.loads(self[1])


class CardNewTest(unittest.TestCase):
    def setUp(self):
        if not VALIDATOR.is_file():
            self.fail(f"missing {VALIDATOR}")

    def test_primitive_prints_rows_and_does_not_write_the_catalog(self):
        before = sorted(path.name for path in CATALOG.rglob("*.json"))
        result = run_new("draft_probe", "primitive")
        after = sorted(path.name for path in CATALOG.rglob("*.json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, after)
        self.assertIn("card.draft_probe,TODO", result.stdout)
        self.assertIn("card.draft_probe.text,TODO", result.stdout)
        card = stub_from_output(result.stdout)
        self.assertEqual(card["id"], "draft_probe")
        self.assertEqual(card["name"], "TODO")
        self.assertEqual(card["text"], "TODO")
        self.assertEqual(card["effects"][0]["type"], "damage")

    def test_stub_fails_card_check_only_on_todo_fields(self):
        for family in ("primitive", "allure", "stance"):
            with self.subTest(family=family):
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "draft.json"
                    created = run_new(f"draft_{family}", family, path)
                    self.assertEqual(created.returncode, 0, created.stderr)
                    self.assertTrue(path.is_file())
                    env = os.environ.copy()
                    env["RP_VALIDATE_CARDS"] = str(VALIDATOR)
                    checked = subprocess.run(
                        ["python3", str(CHECK), str(path)],
                        check=False,
                        capture_output=True,
                        text=True,
                        env=env,
                    )
                    self.assertEqual(checked.returncode, 1, checked.stdout)
                    problems = [
                        line
                        for line in checked.stdout.splitlines()
                        if "no art yet" not in line
                    ]
                    self.assertTrue(problems)
                    for line in problems:
                        self.assertIn("TODO", line, checked.stdout)
                    self.assertNotIn("unknown effect", checked.stdout)
                    self.assertNotIn("hard-coded player-facing text", checked.stdout)

    def test_out_writes_only_the_given_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.json"
            result = run_new("draft_probe", "allure", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(written["effects"][0]["type"], "allure")
            self.assertEqual(list(Path(tmp).iterdir()), [path])

    def test_refuses_catalog_and_bad_id(self):
        target = CATALOG / "p_a" / "draft_probe.json"
        self.assertFalse(target.exists())
        refused = run_new("draft_probe", "primitive", target)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("refusing to write", refused.stderr)
        self.assertFalse(target.exists())
        prompt_target = ROOT / "pipeline" / "data" / "comfyui" / "prompts" / "draft_probe.json"
        self.assertFalse(prompt_target.exists())
        refused_prompt = run_new("draft_probe", "primitive", prompt_target)
        self.assertEqual(refused_prompt.returncode, 1)
        self.assertIn("refusing to write", refused_prompt.stderr)
        self.assertFalse(prompt_target.exists())
        bad = run_new("../draft_probe", "primitive")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("not a card id", bad.stderr)

    def test_stance_stub_prints_both_faces(self):
        # just card-new forwards to python3 card_new.py. The runner does not install just.
        result = run_new("draft_probe", "stance")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("card.draft_probe_composure.text,TODO", result.stdout)
        card = stub_from_output(result.stdout)
        self.assertIn("composure", card["faces"])
        self.assertIn("abandon", card["faces"])


if __name__ == "__main__":
    unittest.main()
