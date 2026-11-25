"""clip_identity.py (M6): identity similarity, blob counter, CLI guards."""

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

from pipeline.src.assets.videos import clip_identity as I  # noqa: E402


def figure(h, w, cx=100, cy=92, colour=(214, 160, 150)):
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[..., 0], img[..., 1], img[..., 2] = 40, 36, 52  # dark room
    yy, xx = np.mgrid[0:h, 0:w]
    body = (xx - cx) ** 2 + (yy - cy) ** 2 <= 18**2
    img[body] = colour
    head = (xx - cx) ** 2 + (yy - (cy - 26)) ** 2 <= 9**2
    img[head] = (240, 210, 190)
    return img


JOINTS = {
    "nose": [0.5, 0.35],
    "neck": [0.5, 0.45],
    "Rsho": [0.42, 0.45],
    "Relb": [0.38, 0.55],
    "Rwr": [0.36, 0.65],
    "Lsho": [0.58, 0.45],
    "Lelb": [0.62, 0.55],
    "Lwr": [0.64, 0.65],
    "Rhip": [0.45, 0.75],
    "Lhip": [0.55, 0.75],
}


class SimilarityTests(unittest.TestCase):
    def test_identical_crops_score_high(self):
        img = figure(160, 200)
        crop = img[40:120, 60:140]
        self.assertGreater(I.identity_sim(crop, crop.copy()), 0.95)

    def test_recoloured_figure_scores_low(self):
        img = figure(160, 200)
        other = figure(160, 200, colour=(90, 200, 90))
        yy, xx = np.mgrid[0:160, 0:200]
        other[(xx - 100) ** 2 + (yy - 66) ** 2 <= 9**2] = (60, 220, 90)  # recoloured head too
        # tight figure crop: the joints body box is figure-dominant in real use
        crop_a = img[70:112, 82:118]
        crop_b = other[70:112, 82:118]
        # recolour is a PALETTE event: the histogram component carries it
        self.assertLess(I.hist_intersection(crop_a, crop_b), 0.40)
        self.assertLess(I.identity_sim(crop_a, crop_b), 0.65)

    def test_moved_figure_scores_moderate(self):
        """Same figure, shifted crop content: edges overlap partially."""
        img = figure(160, 200)
        sim = I.identity_sim(img[40:120, 60:140], img[44:124, 66:146])
        self.assertGreater(sim, 0.40)

    def test_hist_intersection_bounds(self):
        a = np.zeros((10, 10, 3), dtype=np.uint8)
        b = np.full((10, 10, 3), 255, dtype=np.uint8)
        self.assertAlmostEqual(I.hist_intersection(a, b), 0.0)
        self.assertAlmostEqual(I.hist_intersection(a, a.copy()), 1.0)


class BlobTests(unittest.TestCase):
    def test_counts_person_blobs(self):
        img = figure(160, 200)
        plate = np.full((160, 200), 38.6)
        n = I.person_blob_count(img, plate, person_px=1300.0)
        self.assertEqual(n, 1)

    def test_two_figures_counted(self):
        img = figure(160, 200)
        yy, xx = np.mgrid[0:160, 0:200]
        second = (xx - 150) ** 2 + (yy - 90) ** 2 <= 18**2
        img2 = img.copy()
        img2[second] = (214, 160, 150)
        img2[(xx - 150) ** 2 + (yy - 64) ** 2 <= 9**2] = (240, 210, 190)
        plate = np.full((160, 200), 38.6)
        n = I.person_blob_count(img2, plate, person_px=1300.0)
        self.assertEqual(n, 2)

    def test_small_noise_blobs_ignored(self):
        img = figure(160, 200)
        rng = np.random.default_rng(3)
        specks = rng.random((160, 200)) < 0.002
        img[specks] = (255, 255, 255)
        plate = np.full((160, 200), 38.6)
        n = I.person_blob_count(img, plate, person_px=1300.0)
        self.assertEqual(n, 1)


class BoxTests(unittest.TestCase):
    def test_body_box_scales_with_joints(self):
        box = I.body_box(JOINTS, (200, 160))
        self.assertLess(box[0], 80)
        self.assertGreater(box[2], 120)
        self.assertLess(box[1], 60)
        self.assertGreater(box[3], 110)

    def test_json_roundtrip(self):
        img = figure(160, 200)
        crop = img[40:120, 60:140]
        report = {"sim": I.identity_sim(crop, crop.copy())}
        self.assertEqual(json.loads(json.dumps(report))["sim"], report["sim"])


class CliTests(unittest.TestCase):
    def test_missing_args_is_an_argparse_error(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as ctx:
            I.main([])
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
