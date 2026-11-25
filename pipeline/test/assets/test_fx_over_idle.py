"""fx_over_idle.py: --swing-scale scaling of the eased arm warp."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from pipeline.src.assets.effects import fx_over_idle  # noqa: E402


class SwingScaleTests(unittest.TestCase):
    def test_unit_scale_is_identity(self):
        for key in fx_over_idle.DEFAULT_ARM_WARP_KEYS.values():
            self.assertEqual(fx_over_idle.scale_swing_key(key, 1.0), key)
        self.assertEqual(fx_over_idle.swing_falloff(1.0), (18.0, 44.0))

    def test_scale_multiplies_rotation_and_translation(self):
        out = fx_over_idle.scale_swing_key((-15.5, -4.0, 9.5), 2.0)
        self.assertEqual(out, (-31.0, -8.0, 19.0))

    def test_falloff_widens_but_never_shrinks(self):
        c1, o1 = fx_over_idle.swing_falloff(1.0)
        c2, o2 = fx_over_idle.swing_falloff(2.0)
        c3, o3 = fx_over_idle.swing_falloff(2.5)
        self.assertLess(o1, o2)
        self.assertLess(o2, o3)
        self.assertLessEqual(c1, c2)
        self.assertEqual(fx_over_idle.swing_falloff(0.5), (18.0, 44.0))

    def test_bigger_scale_moves_blade_tip_further(self):
        elbow, wrist, tip = (167.0, 145.0), (132.0, 162.0), (75.0, 189.0)
        key = fx_over_idle.DEFAULT_ARM_WARP_KEYS[8]
        travel = []
        for scale in (1.0, 2.0, 2.5):
            dst = fx_over_idle._rotate_pt(tip, elbow, *fx_over_idle.scale_swing_key(key, scale))
            travel.append(math.hypot(dst[0] - tip[0], dst[1] - tip[1]))
        self.assertLess(travel[0], travel[1])
        self.assertLess(travel[1], travel[2])

    def test_warp_far_from_arm_stays_identical_at_high_scale(self):
        rng = np.random.default_rng(3)
        arr = rng.integers(0, 255, (640, 480, 4), dtype=np.uint8)
        img = Image.fromarray(arr, mode="RGBA")
        elbow, wrist, tip = (167.0, 145.0), (132.0, 162.0), (75.0, 189.0)
        rot, dx, dy = fx_over_idle.scale_swing_key(fx_over_idle.DEFAULT_ARM_WARP_KEYS[8], 2.5)
        core, outer = fx_over_idle.swing_falloff(2.5)
        out = fx_over_idle.warp_arm_frame(
            img, elbow, wrist, tip, rot, dx, dy, r_core=core, r_outer=outer
        )
        self.assertTrue(np.array_equal(np.asarray(out)[400:, :], arr[400:, :]))
        self.assertTrue(np.array_equal(np.asarray(out)[:, 300:], arr[:, 300:]))

    def test_compose_default_swing_scale_is_one(self):
        import inspect

        sig = inspect.signature(fx_over_idle.compose_attack_clip)
        self.assertEqual(sig.parameters["swing_scale"].default, 1.0)


class Warp3Tests(unittest.TestCase):
    def test_fx_timeline_default_unchanged(self):
        self.assertEqual(fx_over_idle.fx_timeline(None), fx_over_idle.DEFAULT_TIMELINE)

    def test_fx_timeline_shorter_ends_on_impact(self):
        tl = fx_over_idle.fx_timeline(2)
        self.assertEqual(sorted(tl), [6, 7, 8])
        self.assertEqual(tl[8][0], "fx_impact_flash.png")
        self.assertEqual(tl[6][0], "fx_smear_02.png")
        self.assertEqual(sorted(fx_over_idle.fx_timeline(0)), [8])

    def test_scale_fx_overlay_shrinks_about_anchor(self):
        ov = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ov.paste((255, 255, 255, 255), (100, 100, 180, 120))
        self.assertIs(fx_over_idle.scale_fx_overlay(ov, 1.0, (100, 100)), ov)
        out = fx_over_idle.scale_fx_overlay(ov, 0.5, (100, 100))
        self.assertEqual(out.size, ov.size)
        bb = out.getchannel("A").getbbox()
        self.assertAlmostEqual(bb[0], 100, delta=4)
        self.assertLess(bb[2], 150)  # 80 px long bar became ~40 px

    def test_trail_poses_oldest_first_and_newest_full_weight(self):
        keys = fx_over_idle.DEFAULT_ARM_WARP_KEYS
        poses = fx_over_idle.trail_poses(keys, 7, trail=2)
        self.assertEqual(len(poses), 3)
        self.assertEqual(poses[-1][1], 1.0)
        self.assertEqual(poses[-1][0], keys[7])
        self.assertLess(poses[0][1], poses[1][1])

    def test_rigid_layer_alpha_zero_far_from_arm(self):
        rig = fx_over_idle.STRIKE_RIG
        arr = np.zeros((848, 480, 3), dtype=np.float32)
        _, alpha = fx_over_idle.rigid_pose_layer(arr, rig, (12.0, 10.0, 15.0))
        self.assertEqual(float(alpha[600:, :].max()), 0.0)
        self.assertEqual(float(alpha[:, 440:].max()), 0.0)

    def test_trail_frame_far_pixels_identical(self):
        rng = np.random.default_rng(5)
        arr = rng.integers(0, 255, (848, 480, 3), dtype=np.uint8)
        img = Image.fromarray(arr, mode="RGB")
        poses = fx_over_idle.trail_poses(fx_over_idle.STRIKE_WARP_KEYS, 8, trail=2)
        out = np.asarray(
            fx_over_idle.warp_trail_frame(img, fx_over_idle.STRIKE_RIG, poses, vacate=1.0)
        )
        self.assertTrue(np.array_equal(out[600:], arr[600:]))

    def test_strike_hand_travels_more_than_measured_cut_x1(self):
        st = fx_over_idle.pose_travel(fx_over_idle.STRIKE_RIG, fx_over_idle.STRIKE_WARP_KEYS[8])
        self.assertGreater(st["wrist"], 40.0)

    def test_fx_arc_length_scales_with_fx_scale(self):
        ov = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        ov.paste((255, 255, 255, 255), (50, 140, 250, 150))
        full = fx_over_idle.fx_arc_length([ov])
        half = fx_over_idle.fx_arc_length([fx_over_idle.scale_fx_overlay(ov, 0.5, (50, 145))])
        self.assertAlmostEqual(half / full, 0.5, delta=0.05)


if __name__ == "__main__":
    unittest.main()
