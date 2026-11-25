"""Tests for clip_limb (M4 hand-forearm coupling) on synthetic rectangle arms."""

import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import clip_limb as L  # noqa: E402

W, H, T = 200, 160, 24
CHAIN = {
    "Rsho": np.array([150.0, 80.0]),
    "Relb": np.array([115.0, 80.0]),
    "Rwr": np.array([65.0, 80.0]),
}

RAMP = {
    8: 5.0,
    9: 10.0,
    10: 14.0,
    11: 14.0,
    12: 14.0,
    13: 10.0,
    14: 5.0,
}  # hand slides off the sleeve


def _textured(x0, x1, y0, y1, seed):
    """A smoothed random-blob rectangle on mid-gray: plenty of corners and crossings."""
    rng = np.random.default_rng(seed)
    layer = np.full((H, W), 120.0)
    mask = np.zeros((H, W), float)
    blocks = rng.uniform(40, 220, size=((y1 - y0) // 4 + 1, (x1 - x0) // 4 + 1))
    tex = np.kron(blocks, np.ones((4, 4)))[: y1 - y0, : x1 - x0]
    layer[y0:y1, x0:x1] = tex
    mask[y0:y1, x0:x1] = 1.0
    return L._box(layer, 1), mask


def make_clip(detach=None, freeze_forearm_from=None):
    """Arm drifting right/down sinusoidally; optionally the hand slides off the sleeve."""
    fore, fmask = _textured(65, 150, 70, 90, 1)  # upper arm + forearm
    hand, hmask = _textured(35, 65, 66, 94, 2)
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    frames = []
    for t in range(T):
        ph = np.sin(2 * np.pi * t / T)
        sx, sy = 10.0 * ph, 5.0 * ph
        if freeze_forearm_from is not None and t >= freeze_forearm_from:
            ph0 = np.sin(2 * np.pi * freeze_forearm_from / T)
            fsx, fsy = 10.0 * ph0, 5.0 * ph0
        else:
            fsx, fsy = sx, sy
        hx = sx - (detach or {}).get(t, 0.0)
        f = np.full((H, W), 120.0)
        for layer, mask, ox, oy in ((fore, fmask, fsx, fsy), (hand, hmask, hx, sy)):
            m = L._sample(mask, xx - ox, yy - oy) > 0.5
            f[m] = L._sample(layer, xx - ox, yy - oy)[m]
        frames.append(np.stack([f, f, f], -1).astype(np.uint8))
    return frames


class ClipLimbTest(unittest.TestCase):
    def test_connected_arm_passes(self):
        res = L.analyze_frames(make_clip(), CHAIN)
        self.assertEqual(res["flags"], [], res["flags"])
        self.assertEqual(res["status"], "ok")
        self.assertLess(res["summary"]["conn_resid_max_px"], L.CONN_RESID_MAX_PX)
        self.assertLess(res["summary"]["ratio_max"], L.RATIO_MAX)
        self.assertGreaterEqual(res["points"]["seeded"]["hand"], 2)

    def test_detached_hand_fails(self):
        res = L.analyze_frames(make_clip(detach=RAMP), CHAIN)
        self.assertEqual(res["status"], "check")
        self.assertGreater(res["summary"]["conn_resid_max_px"], L.CONN_RESID_MAX_PX)
        reasons = " ".join(f["reason"] for f in res["flags"])
        self.assertIn("forearm model", reasons)
        frames = [f for fl in res["flags"] for f in fl["frames"]]
        self.assertTrue(any(7 <= f <= 14 for f in frames), frames)

    def test_frozen_forearm_flags_ratio(self):
        res = L.analyze_frames(make_clip(freeze_forearm_from=0), CHAIN)
        self.assertEqual(res["status"], "check")
        self.assertGreater(res["summary"]["ratio_max"], L.RATIO_MAX)

    def test_output_shape(self):
        res = L.analyze_frames(make_clip(), CHAIN)
        self.assertEqual(len(res["per_frame"]["ratio"]), T)
        self.assertIn(res["status"], ("ok", "check"))
        self.assertIn("RATIO_MAX", res["thresholds"])

    def test_similarity_fit_recovers_motion(self):
        src = np.array([[0.0, 0], [10, 0], [0, 10], [10, 10]])
        ang = 0.3
        rot = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
        dst = (1.1 * rot @ src.T).T + np.array([5, -3])
        sc, r, t = L.fit_similarity(src, dst)
        self.assertAlmostEqual(sc, 1.1, places=5)
        np.testing.assert_allclose((sc * r @ src.T).T + t, dst, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
