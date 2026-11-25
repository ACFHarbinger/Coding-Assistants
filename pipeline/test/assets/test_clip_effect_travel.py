"""clip_effect_travel.py (M7): palette centroid, path lengths, ratio, CLI."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import clip_effect_travel as T  # noqa: E402


def frame_with_bar(w, h, cx, cy, bright=True):
    img = np.full((h, w, 3), 60, dtype=np.uint8)
    colour = (250, 250, 245) if bright else (120, 80, 90)
    img[cy - 4 : cy + 4, cx - 24 : cx + 24] = colour
    return img


class CentroidTests(unittest.TestCase):
    def test_finds_white_bar(self):
        img = frame_with_bar(160, 120, 100, 60)
        c = T.effect_centroid(img)
        self.assertIsNotNone(c)
        self.assertAlmostEqual(c[0], 100, delta=6)

    def test_finds_crimson_bar(self):
        img = frame_with_bar(160, 120, 40, 80, bright=False)
        img[76:84, 16:64] = (201, 54, 110)
        c = T.effect_centroid(img)
        self.assertIsNotNone(c)
        self.assertAlmostEqual(c[0], 40, delta=10)

    def test_plain_frame_has_no_effect(self):
        img = np.full((120, 160, 3), 70, dtype=np.uint8)
        self.assertIsNone(T.effect_centroid(img))


class PathTests(unittest.TestCase):
    def test_path_length_straight(self):
        pts = [(0.0, 0.0), (30.0, 40.0), (60.0, 80.0)]
        self.assertAlmostEqual(T.path_length(pts), 100.0)

    def test_ratio_flag_math(self):
        hand = [(0.0, 0.0), (1.0, 0.0)]
        fx = [(0.0, 0.0), (100.0, 0.0)]
        ratio = T.path_length(fx) / max(T.path_length(hand), T.HAND_FLOOR_PX)
        self.assertGreater(ratio, T.RATIO_MAX)


class CliTests(unittest.TestCase):
    def test_missing_args_is_an_argparse_error(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as ctx:
            T.main([])
        self.assertEqual(ctx.exception.code, 2)

    def test_json_roundtrip(self):
        report = {"ratio": round(100.0 / T.HAND_FLOOR_PX, 2)}
        self.assertEqual(json.loads(json.dumps(report))["ratio"], report["ratio"])


if __name__ == "__main__":
    unittest.main()
