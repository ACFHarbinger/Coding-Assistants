#!/usr/bin/env python3
"""Tests for roster_montage.py (synthetic lavfi clips; skip without ffmpeg)."""

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
for _p in (HERE, REPO_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from _synthetic_clips import HAVE_FFMPEG, make_clip, probe  # noqa: E402

from pipeline.src.assets.animation import roster_montage as rm  # noqa: E402


class LabelTests(unittest.TestCase):
    def test_loop_file_label(self):
        p = Path("strike_blade-guard_idle-alert_seed11_fast.loop.ogv")
        self.assertEqual(rm.label_for(p), "blade-guard_alert s11")

    def test_plain_file_label(self):
        p = Path("block_shield-guard_idle-breeze_seed7_fast.ogv")
        self.assertEqual(rm.label_for(p), "shield-guard_breeze s7")

    def test_unparseable_name_falls_back_to_stem(self):
        self.assertEqual(rm.label_for(Path("odd.ogv")), "odd")


class LayoutTests(unittest.TestCase):
    def test_positions_four_columns(self):
        pos = rm.tile_positions(8, 240, 320)
        self.assertEqual(pos[:5], [(0, 0), (240, 0), (480, 0), (720, 0), (0, 320)])
        self.assertEqual(pos[-1], (720, 320))

    def test_grid_size_matches_existing_montages(self):
        self.assertEqual(rm.grid_size(8, 240, 320), (960, 640))
        self.assertEqual(rm.grid_size(8, 240, 424), (960, 848))
        self.assertEqual(rm.grid_size(5, 240, 100), (960, 200))
        self.assertEqual(rm.grid_size(2, 240, 100), (480, 100))

    def test_tile_height_uses_tallest_and_is_even(self):
        self.assertEqual(rm.tile_height([(480, 640)]), 320)
        self.assertEqual(rm.tile_height([(480, 848)]), 424)
        self.assertEqual(rm.tile_height([(480, 640), (480, 848)]), 424)
        self.assertEqual(rm.tile_height([(100, 101)]) % 2, 0)

    def test_filter_has_one_label_per_tile_and_layout(self):
        flt = rm.build_filter(["a s1", "b s2"], 320, "/x/font.ttf")
        self.assertEqual(flt.count("drawtext="), 2)
        self.assertIn("xstack=inputs=2:layout=0_0|240_0", flt)

    def test_filter_without_font_has_no_labels(self):
        flt = rm.build_filter(["a s1"], 320, None)
        self.assertNotIn("drawtext", flt)


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not available")
class MontageTests(unittest.TestCase):
    def test_pick_clips_prefers_loop_and_falls_back(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            d = root / "strike"
            d.mkdir()
            a = make_clip(d / "strike_x-guard_idle-alert_seed1_fast.ogv")
            make_clip(d / "strike_x-guard_idle-alert_seed1_fast.loop.ogv")
            b = make_clip(d / "strike_x-guard_idle-alert_seed2_fast.ogv")
            picked = rm.pick_clips(root, "strike")
            self.assertEqual(picked[0].name, "strike_x-guard_idle-alert_seed1_fast.loop.ogv")
            self.assertEqual(picked[1], b)
            self.assertNotIn(a, picked)

    def test_montage_uniform_grid_with_mixed_sizes(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            clips = [
                make_clip(root / f"c{i}.ogv", size=(96, 128) if i % 2 else (96, 170))
                for i in range(5)
            ]
            out = rm.build_montage(clips, root / "m.ogv")
            w, h, n = probe(out)
            tile_h = rm.tile_height([(96, 128), (96, 170)])
            self.assertEqual((w, h), rm.grid_size(5, rm.TILE_WIDTH, tile_h))
            self.assertEqual(n, 8)

    def test_main_all_skips_empty_subjects(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "block").mkdir()
            make_clip(root / "block" / "block_s-guard_idle-alert_seed3_fast.ogv")
            argv = sys.argv
            sys.argv = ["roster_montage", str(root), "all"]
            try:
                self.assertEqual(rm.main(), 0)
            finally:
                sys.argv = argv
            self.assertTrue((root / "roster-block-montage.ogv").exists())
            self.assertFalse((root / "roster-strike-montage.ogv").exists())


if __name__ == "__main__":
    unittest.main()
