"""clip_ghost.py (M5): synthetic moving-block clips, geometry helpers, joints loader."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import clip_ghost  # noqa: E402

W, H, N, R = 200, 140, 16, 12
BLOCK = np.array([235, 200, 60], dtype=np.float32)


def texture(seed: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    base = rng.normal(0, 1, (H // 4 + 2, W // 4 + 2, 3)).astype(np.float32)
    big = np.kron(base, np.ones((4, 4, 1), dtype=np.float32))[:H, :W]
    return np.clip(70 + 18 * big, 0, 255)


def centre(f: int) -> float:
    """Block x centre: rest at 40, out to 150 by frame 8, back to 40 at frame 15."""
    t = 1.0 - abs(f - 7.5) / 7.5
    return 40.0 + 110.0 * max(0.0, t)


def disc(cx: float, cy: float = 70.0, r: float = R) -> np.ndarray:
    ys, xs = np.mgrid[0:H, 0:W]
    return np.hypot(xs - cx, ys - cy) <= r


def make_track(moves: bool = True) -> dict:
    def pose(x: float) -> dict[str, list[float]]:
        return {k: [x, 70.0] for k in ("sho", "elb", "wr", "tip")}

    frames = [pose(centre(f) if moves else 40.0) for f in range(N)]
    return {
        "format": "rp-arm-track@1",
        "size": [W, H],
        "rest": pose(40.0),
        "radii": {"upper": R, "fore": R, "blade": R},
        "frames": frames,
    }


def make_frames(
    moves: bool = True, leftover: float = 0.0, sweep: bool = False, noise: float = 1.0
) -> np.ndarray:
    bg = texture()
    rng = np.random.default_rng(9)
    out = []
    for f in range(N):
        img = bg + rng.normal(0, noise, bg.shape).astype(np.float32)
        if leftover and 2 <= f <= 11:
            m = disc(40.0)
            img[m] = (1 - leftover) * img[m] + leftover * BLOCK
        if sweep and f in (5, 6, 7):
            ys, xs = np.mgrid[0:H, 0:W]
            line = (np.abs(ys - (62 + 2 * f)) <= 1) & (np.abs(xs - 40) <= 30)
            img[line] = (30, 15, 50)
        img[disc(centre(f) if moves else 40.0)] = BLOCK
        out.append(np.clip(img, 0, 255).astype(np.uint8))
    return np.stack(out)


class GeometryTests(unittest.TestCase):
    def test_rgb_to_lab_white_and_black(self):
        lab = clip_ghost.rgb_to_lab(np.array([[255, 255, 255], [0, 0, 0]], dtype=np.uint8))
        self.assertAlmostEqual(float(lab[0, 0]), 100.0, delta=0.5)
        self.assertAlmostEqual(float(lab[1, 0]), 0.0, delta=0.5)

    def test_capsule_and_dilate(self):
        m = clip_ghost.capsule_mask((60, 80), [[10, 30], [50, 30]], [5.0])
        self.assertTrue(m[30, 30])
        self.assertFalse(m[45, 30])
        self.assertGreater(clip_ghost.dilate(m, 4).sum(), m.sum())

    def test_load_joints_checks_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "j.json"
            bad.write_text(json.dumps({"format": "nope"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                clip_ghost.load_joints(bad)
            good = Path(tmp) / "g.json"
            good.write_text(
                json.dumps(
                    {
                        "format": "rp-still-joints@1",
                        "joints": {"Rsho": [0.4, 0.2], "Relb": [0.4, 0.3], "Rwr": [0.3, 0.3]},
                    }
                ),
                encoding="utf-8",
            )
            self.assertIn("Rwr", clip_ghost.load_joints(good))


class SyntheticClipTests(unittest.TestCase):
    def run_clip(self, **kw) -> dict:
        moves = kw.pop("moves", True)
        return clip_ghost.evaluate_clip(
            Path("synthetic"), None, make_track(moves), frames=make_frames(moves=moves, **kw)
        )

    def test_clean_vacate_passes(self):
        r = self.run_clip()
        self.assertTrue(r["applicable"])
        self.assertEqual(r["status"], "ok", r["summary"])
        self.assertLess(r["summary"]["score_max"], clip_ghost.SCORE_CHECK)

    def test_translucent_leftover_fails(self):
        r = self.run_clip(leftover=0.4)
        self.assertEqual(r["status"], "check")
        flag = next(f for f in r["flags"] if f["reason"].startswith("ghost"))
        self.assertGreaterEqual(len(flag["frames"]), clip_ghost.SCORE_FRAMES_CHECK)
        self.assertGreater(r["summary"]["score_max"], 0.5)

    def test_faint_leftover_scores_above_clean(self):
        clean = self.run_clip()["summary"]["score_max"]
        faint = self.run_clip(leftover=0.25)["summary"]["score_max"]
        self.assertGreater(faint, clean)

    def test_thin_hair_sweep_is_not_a_ghost(self):
        r = self.run_clip(sweep=True)
        self.assertEqual(r["status"], "ok", r["summary"])

    def test_no_excursion_is_not_applicable(self):
        r = self.run_clip(moves=False)
        self.assertFalse(r["applicable"])
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["flags"], [])

    def test_result_shape_and_thresholds_recorded(self):
        r = self.run_clip()
        self.assertEqual(r["format"], "rp-clip-ghost@1")
        self.assertIn("SCORE_CHECK", r["thresholds"])
        self.assertTrue(all("frame" in row for row in r["per_frame"]))
        self.assertEqual(json.loads(json.dumps(r))["status"], "ok")


if __name__ == "__main__":
    unittest.main()
