"""Tests for the Charlotte A/B dataset prep captions (v1 and v2)."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline/src/train/lora"))
import charlotte_ab as ca  # noqa: E402


class CaptionV2Test(unittest.TestCase):
    def test_solo_row(self) -> None:
        self.assertEqual(ca.caption_v2({"kind": "solo"}), "charlotte_rp, 1girl, solo")

    def test_multi_character_row_is_two_girls_with_both_triggers(self) -> None:
        cap = ca.caption_v2({"kind": "multiple", "description": "Charlotte and Scarlett; chest edit"})
        self.assertTrue(cap.startswith("2girls, charlotte_rp, scarlett_rp"))
        self.assertIn("blonde hair", cap)
        self.assertNotIn("1girl", cap)
        self.assertNotIn("Charlotte", cap)

    def test_v1_unchanged(self) -> None:
        self.assertEqual(ca.caption_for({"kind": "multiple", "description": ""}), "charlotte_rp, 1girl, multiple")

    def test_stage_links_images_and_captions(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "arm" / "captions").mkdir(parents=True)
            img = d / "src" / "a.png"
            img.parent.mkdir()
            img.write_bytes(b"x")
            (d / "arm" / "captions" / "a.txt").write_text("cap\n")
            (d / "arm" / "training_rows.json").write_text('[{"file": "%s"}]' % img)
            self.assertEqual(ca.stage(d / "arm", d / "out"), 1)
            self.assertTrue((d / "out" / "a.png").is_symlink())
            self.assertEqual((d / "out" / "a.txt").read_text(), "cap\n")


if __name__ == "__main__":
    unittest.main()
