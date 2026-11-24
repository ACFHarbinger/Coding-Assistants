"""fx_over_idle.py: --swing-scale scaling of the eased arm warp."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art"
sys.path.insert(0, str(TOOLS))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import fx_over_idle  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
