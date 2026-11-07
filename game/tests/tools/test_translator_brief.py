"""Offline unit tests for translator brief generator (#59).

Verifies determinism, key completeness against strings.csv, placeholder
extraction, column invariants, and CLI --check behavior.
Standard library only.
"""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
STRINGS_CSV = PROJECT_ROOT / "game" / "i18n" / "strings.csv"
GENERATOR_SCRIPT = PROJECT_ROOT / "game" / "tools" / "ci" / "generate_translator_brief.py"

# Import generator functions directly for fast in-process assertions
sys.path.insert(0, str(GENERATOR_SCRIPT.parent))
from generate_translator_brief import (
    build_brief_rows,
    classify_glossary_term,
    classify_length_constraint,
    extract_placeholders,
    generate_csv_text,
    generate_markdown_text,
    load_keys_from_csv,
)


class TestTranslatorBrief(unittest.TestCase):
    def test_load_keys_from_csv_matches_source(self):
        pairs = load_keys_from_csv(STRINGS_CSV)
        self.assertGreater(len(pairs), 200)
        keys = [k for k, _ in pairs]
        self.assertEqual(len(keys), len(set(keys)), "Duplicate keys found in strings.csv")
        self.assertIn("ui.title", keys)
        self.assertIn("card.strike.text", keys)
        self.assertIn("battle.intent.attack", keys)

    def test_placeholder_extraction(self):
        self.assertEqual(extract_placeholders("Rogue Play"), "-")
        self.assertEqual(extract_placeholders("Version: %s"), "%s")
        self.assertEqual(extract_placeholders("%s (%d)"), "%s, %d")
        self.assertEqual(extract_placeholders("Cost: %d Energy"), "%d")
        self.assertEqual(extract_placeholders("%d%%"), "%d")
        self.assertEqual(extract_placeholders("Build %s · Godot %s · %s · %s · %s"), "%s, %s, %s, %s, %s")

    def test_length_constraint_classification(self):
        self.assertEqual(classify_length_constraint("ui.back", "Back"), "Button (≤20 chars)")
        self.assertEqual(classify_length_constraint("ui.title", "Rogue Play"), "Header (≤30 chars)")
        self.assertEqual(classify_length_constraint("card.strike", "Strike"), "Card Name (≤18 chars)")
        self.assertEqual(classify_length_constraint("card.strike.text", "Deal 6 damage"), "Card Body (wrap, ~80-120 chars)")
        self.assertEqual(classify_length_constraint("battle.intent.attack", "Attack"), "Chip / Badge (≤15 chars)")

    def test_glossary_classification(self):
        self.assertEqual(classify_glossary_term("ui.menu.prototype_pa"), "Allure")
        self.assertEqual(classify_glossary_term("ui.menu.prototype_pb"), "Stance")
        self.assertEqual(classify_glossary_term("card.strike"), "Shared Primitives")
        self.assertEqual(classify_glossary_term("card.hold_back"), "Hook Cards")
        self.assertEqual(classify_glossary_term("battle.intent.attack"), "Enemy Intent")
        self.assertEqual(classify_glossary_term("ui.settings.telemetry"), "Telemetry")
        self.assertEqual(classify_glossary_term("ui.tier.m"), "Content Tiers (T0 / T1 / T2)")

    def test_brief_determinism_and_invariants(self):
        rows1 = build_brief_rows(PROJECT_ROOT, STRINGS_CSV)
        rows2 = build_brief_rows(PROJECT_ROOT, STRINGS_CSV)
        self.assertEqual(rows1, rows2, "Brief generation is not deterministic")

        pairs = load_keys_from_csv(STRINGS_CSV)
        self.assertEqual(len(rows1), len(pairs))

        for row in rows1:
            self.assertTrue(row["key"], "Empty key")
            self.assertTrue(row["en"], "Empty English text")
            self.assertTrue(row["where_used"], "Empty where_used location")
            self.assertTrue(row["placeholders"], "Empty placeholders field")
            self.assertTrue(row["length_constraint"], "Empty length_constraint")
            self.assertTrue(row["glossary_term"], "Empty glossary_term")

    def test_dynamic_card_keys_list_ui_scripts(self):
        rows = {
            row["key"]: row["where_used"]
            for row in build_brief_rows(PROJECT_ROOT, STRINGS_CSV)
        }
        name = rows["card.strike"]
        body = rows["card.strike.text"]
        self.assertIn("game/data/cards/p_a/strike.json", name)
        self.assertIn("game/scripts/ui/card_frame.gd", name)
        self.assertIn("game/scripts/ui/card_browser.gd", name)
        self.assertNotIn("game/scripts/ui/card_browser.gd", body)
        self.assertIn("game/data/cards/p_a/strike.json", body)
        self.assertIn("game/scripts/ui/card_frame.gd", body)
        self.assertIn("game/scripts/ui/card_face.gd", body)
        self.assertIn("game/scripts/ui/card_catalog_view.gd", body)
        face = rows["card.weave_strike_composure.text"]
        self.assertIn("game/data/cards/p_b/weave_strike.json", face)
        self.assertIn("game/scripts/ui/card_face.gd", face)
        self.assertNotIn("game/scripts/ui/card_frame.gd", face)
        self.assertNotIn("game/scripts/ui/card_browser.gd", face)

    def test_dynamic_card_families_follow_concatenation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ui = root / "game" / "scripts" / "ui"
            ui.mkdir(parents=True)
            (ui / "card_frame.gd").write_text(
                'tr("card." + card_id)\n'
                'tr("card." + card_id + ".text")\n'
                'load_texture("card." + card_id + ".art")\n',
                encoding="utf-8",
            )
            (ui / "card_browser.gd").write_text(
                'tr("card." + _selected_id)\ntr("card.target." + mode)\n',
                encoding="utf-8",
            )
            (ui / "card_face.gd").write_text(
                'var trans_key := "card." + card_id + "_" + key + ".text"\n',
                encoding="utf-8",
            )
            strings = root / "strings.csv"
            strings.write_text(
                "keys,en\n"
                "card.strike,Strike\n"
                "card.strike.text,Deal 6\n"
                "card.weave_strike_composure.text,Deal 5\n"
                "card.effect.damage,Damage\n",
                encoding="utf-8",
            )
            rows = {row["key"]: row["where_used"] for row in build_brief_rows(root, strings)}
        self.assertEqual(
            rows["card.strike"],
            "game/scripts/ui/card_browser.gd; game/scripts/ui/card_frame.gd",
        )
        self.assertEqual(rows["card.strike.text"], "game/scripts/ui/card_frame.gd")
        self.assertEqual(
            rows["card.weave_strike_composure.text"],
            "game/scripts/ui/card_face.gd",
        )
        self.assertNotIn("card_frame.gd", rows["card.effect.damage"])

    def test_cli_check_passes(self):
        cmd = [sys.executable, str(GENERATOR_SCRIPT), "--check"]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(
            proc.returncode,
            0,
            f"generate_translator_brief.py --check failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )
        self.assertIn("PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
