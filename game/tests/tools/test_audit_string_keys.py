"""Regression cases for the RP-26H audit's false unused/dynamic findings."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

I18N = Path(__file__).resolve().parents[2] / "tools/i18n"
sys.path.insert(0, str(I18N))
try:
    spec = importlib.util.spec_from_file_location("audit_string_keys", I18N / "audit_string_keys.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    import check_card_strings as cards_check
    from check_card_strings import required_keys
finally:
    sys.path.pop(0)


class StringAuditTests(unittest.TestCase):
    def test_card_and_variable_held_keys_and_scene_text_are_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "view.gd"
            script.write_text('tr("card.energy")\nvar key = "battle.intent.none"\n# tr("ui.fake")\n')
            scene = Path(tmp) / "view.tscn"
            scene.write_text('text = "card.format.cost_default"\n')
            used = set()
            audit.find_keys_in_gd_file(script, used)
            audit.find_keys_in_tscn_file(scene, used)
            self.assertEqual(used, {"card.energy", "battle.intent.none", "card.format.cost_default"})

    def test_dynamic_translation_calls_exclude_str_and_static_calls(self):
        source = '''str(value)
tr("ui.title")
TranslationServer.translate("ui.back")
tr("card." + card_id)
TranslationServer.translate("card.effect." + kind)
tr(key)
# tr(commented_key)
'''
        self.assertEqual(audit.dynamic_call_lines(source), [4, 5, 6])

    def test_real_required_card_energy_is_not_a_deletion_candidate(self):
        self.assertIn("card.energy", required_keys({"id": "energy", "effects": []}))
        self.assertIn("card.energy", audit.load_keys_from_csv())

    def test_every_csv_key_is_referenced_or_catalog_dynamic(self):
        """RP-27H: no orphan keys. Unreferenced keys must be catalog-built."""
        keys = set(audit.load_keys_from_csv())
        used = audit.find_used_keys_in_gd_files()
        dynamic = set()
        for directory in cards_check.DEFAULT_CARD_DIRS:
            files, errors = cards_check.list_card_files(directory)
            self.assertEqual(errors, [])
            for path in files or []:
                card, error = cards_check.load_card(path)
                self.assertIsNone(error)
                dynamic.update(required_keys(card))
        orphans = keys - used - dynamic
        self.assertEqual(orphans, set())

    def test_rp27h_orphans_were_removed(self):
        """battle.card and the base face keys have no reference and no builder."""
        keys = set(audit.load_keys_from_csv())
        used = audit.find_used_keys_in_gd_files()
        self.assertNotIn("battle.card", keys)
        self.assertNotIn("battle.card", used)
        for card_id in ("anchor", "cross", "lunge", "measured_cut", "pivot", "tempo", "weave_guard", "weave_strike"):
            for face in ("abandon", "composure"):
                self.assertNotIn(f"card.{card_id}_{face}", keys)
                self.assertIn(f"card.{card_id}_{face}.text", keys)


if __name__ == "__main__":
    unittest.main()
