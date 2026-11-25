"""clip_duplication.py (M3): synthetic duplication/tile seams, guards, CLI."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from typing import ClassVar

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import clip_duplication as D  # noqa: E402


def ink_blob(shape, centre, r, value=25):
    img = np.full(shape, 210.0)
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]]
    img[(xx - centre[0]) ** 2 + (yy - centre[1]) ** 2 <= r * r] = value
    return img


def with_limb(img, x0, y0):
    """Draw a simple 'arm': two ink circles + a connecting bar at (x0, y0)."""
    out = img.copy()
    patch = np.full((40, 60), 210.0)
    yy, xx = np.mgrid[0:40, 0:60]
    patch[(xx - 12) ** 2 + (yy - 20) ** 2 <= 9**2] = 25  # hand
    patch[(xx - 46) ** 2 + (yy - 20) ** 2 <= 11**2] = 25  # elbow
    patch[17:23, 12:47] = 25  # forearm bar
    out[y0 : y0 + 40, x0 : x0 + 60] = np.minimum(out[y0 : y0 + 40, x0 : x0 + 60], patch)
    return out


class AutocorrTests(unittest.TestCase):
    # The Q12 spec searches "one output image plus body mask" — real callers
    # pass a joints-derived box (as the CLI documents). The whole-frame
    # no-joints path is a best-effort fallback (weaker on lattice-dominated
    # frames; see the doc's false-positive notes).
    TWO_LIMBS_JOINTS: ClassVar[dict[str, list[float]]] = {
        "Rsho": [0.17, 0.47],
        "Relb": [0.38, 0.50],
        "Rwr": [0.56, 0.53],
        "Lsho": [0.30, 0.60],
        "Lelb": [0.55, 0.62],
        "Lwr": [0.73, 0.54],
    }
    ONE_LIMB_JOINTS: ClassVar[dict[str, list[float]]] = {
        "Rsho": [0.15, 0.44],
        "Relb": [0.45, 0.50],
        "Rwr": [0.23, 0.56],
    }

    def test_clean_frame_has_no_peaks(self):
        img = with_limb(np.full((160, 200), 210.0), 30, 60)
        res = D.analyze_frame(img, joints=self.ONE_LIMB_JOINTS, bg=np.full((160, 200), 210.0))
        self.assertEqual(res["peaks"], [])

    def test_duplicated_limb_fires(self):
        bg = np.full((160, 200), 210.0)
        img = with_limb(bg, 30, 60)
        img = with_limb(img, 30 + 70, 60 + 6)  # copy at (+70, +6), inside shift range
        res = D.analyze_frame(img, joints=self.TWO_LIMBS_JOINTS, bg=bg)
        self.assertTrue(res["peaks"], "expected a duplication peak")
        peak = res["peaks"][0]
        self.assertTrue(
            abs(abs(peak["dx"]) - 70) <= 2 and abs(abs(peak["dy"]) - 6) <= 2,
            f"peak at wrong shift: {peak}",
        )

    def test_duplicated_figure_on_textured_background_fires(self):
        """A copied figure over a non-periodic painted texture must be caught
        (the ring guard stays silent on textures that do not realign). A copy
        on an IDENTICAL lattice is a documented under-detection (doc §4)."""
        rng = np.random.default_rng(7)
        bg = np.full((160, 200), 210.0)
        bg += rng.normal(0, 6, bg.shape)
        bg = np.clip(bg, 150, 240)
        yy, xx = np.mgrid[0:160, 0:200]
        bg[(xx - 170) ** 2 + (yy - 20) ** 2 <= 14**2] = 60  # a painted moon
        img = with_limb(bg, 30, 60)
        img = with_limb(img, 30 + 70, 60 + 6)
        res = D.analyze_frame(img, joints=self.TWO_LIMBS_JOINTS, bg=bg)
        self.assertTrue(res["peaks"], "expected a duplication peak over the texture")
        peak = res["peaks"][0]
        self.assertTrue(
            abs(abs(peak["dx"]) - 70) <= 2 and abs(abs(peak["dy"]) - 6) <= 2,
            f"peak at wrong shift: {peak}",
        )

    def test_tiled_background_does_not_fire(self):
        """Periodic grid alone must be rejected (box fallback + guards)."""
        img = np.full((160, 200), 210.0)
        img[::16, :] = 25
        img[:, ::20] = 25
        res = D.analyze_frame(img)  # no background given: box fallback
        self.assertEqual(res["peaks"], [])

    def test_tiled_background_with_real_figure_does_not_fire(self):
        grid = np.full((160, 200), 210.0)
        grid[::16, :] = 25
        grid[:, ::20] = 25
        img = with_limb(grid, 34, 62)
        res = D.analyze_frame(img, joints=self.ONE_LIMB_JOINTS, bg=grid)
        self.assertEqual(res["peaks"], [])

    def test_scale_guard_excludes_small_shifts(self):
        bg = np.full((160, 200), 210.0)
        img = with_limb(bg, 60, 60)
        img = with_limb(img, 60 + 8, 60)  # 8 px: below SHIFT_MIN_PX
        res = D.analyze_frame(img, joints=self.TWO_LIMBS_JOINTS, bg=bg)
        self.assertEqual(res["peaks"], [])

    def test_search_box_limits_false_range(self):
        joints = {"Rsho": [0.2, 0.4], "Relb": [0.3, 0.45], "Rwr": [0.15, 0.5]}
        box = D.search_box(joints, (200, 160))
        self.assertLessEqual(box[0], 30)
        self.assertGreaterEqual(box[2], 60)
        self.assertLessEqual(box[1], 64)
        self.assertGreaterEqual(box[3], 80)


class CliTests(unittest.TestCase):
    def test_missing_ogv_is_an_error(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as ctx:
            D.main([])
        self.assertEqual(ctx.exception.code, 2)

    def test_json_report_roundtrip(self):
        bg = np.full((160, 200), 210.0)
        img = with_limb(bg, 30, 60)
        img = with_limb(img, 100, 66)
        res = D.analyze_frame(img, joints=AutocorrTests.TWO_LIMBS_JOINTS, bg=bg)
        encoded = json.dumps(res)
        decoded = json.loads(encoded)
        self.assertIn("peaks", decoded)


if __name__ == "__main__":
    unittest.main()
