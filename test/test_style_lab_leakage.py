"""harness/src/style_lab/leakage.py on synthetic images and injected fakes.

No model weight, network or lab image is read: the deterministic pHash embedder is used
for the real scans, and the fake/broken embedders exercise the injection, fallback and
"identical file" paths. Every image is drawn here.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.src.style_lab import leakage as lk


def save_noise(path: Path, seed: int = 0, size=(96, 72)) -> Path:
    rng = np.random.default_rng(seed)
    Image.fromarray(rng.integers(0, 256, (size[1], size[0], 3), dtype=np.uint8)).save(path)
    return path


class FakeEmbedder:
    """Constant distance; records that it was used instead of a real model."""

    name = "fake"
    threshold = 0.5

    def __init__(self, distance: float = 0.0):
        self._distance = distance

    def embed(self, image_path):
        return np.array([1.0])

    def distance(self, a, b):
        return self._distance


class BrokenEmbedder:
    """Embeds nothing, so the scan must fall back to the pHash embedder."""

    name = "broken"
    threshold = 0.5

    def embed(self, image_path):
        raise RuntimeError("model not available")

    def distance(self, a, b):
        return 1.0


class TestPHashEmbedder(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.image = save_noise(self.tmp / "noise.png", seed=0)

    def tearDown(self):
        self._tmp.cleanup()

    def test_same_image_distance_is_zero(self):
        embedder = lk.PHashEmbedder()
        vector = embedder.embed(self.image)
        self.assertEqual(embedder.distance(vector, vector), 0.0)

    def test_different_images_are_far(self):
        embedder = lk.PHashEmbedder()
        other = save_noise(self.tmp / "other.png", seed=1)
        self.assertGreater(embedder.distance(embedder.embed(self.image),
                                             embedder.embed(other)), 0.1)

    def test_flat_frames_of_different_colour_do_not_collide(self):
        # A grayscale-only pHash would give these two the same bits; the mean-sRGB term
        # must keep them apart, or every flat background would look like a leak.
        red = self.tmp / "red.png"
        blue = self.tmp / "blue.png"
        Image.fromarray(np.full((72, 96, 3), (120, 40, 50), dtype=np.uint8)).save(red)
        Image.fromarray(np.full((72, 96, 3), (30, 60, 180), dtype=np.uint8)).save(blue)
        embedder = lk.PHashEmbedder()
        self.assertGreater(embedder.distance(embedder.embed(red), embedder.embed(blue)),
                           lk.PHASH_THRESHOLD)


class TestScanLeakage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.reference = save_noise(self.tmp / "dev_frame.png", seed=0)
        self.unrelated = save_noise(self.tmp / "unrelated.png", seed=1)
        self.copy = self.tmp / "copy_of_dev.png"
        shutil.copyfile(self.reference, self.copy)

    def tearDown(self):
        self._tmp.cleanup()

    def scan(self, candidates, sets=None, **kwargs):
        kwargs.setdefault("embedder", lk.PHashEmbedder())
        sets = {"dev": [self.reference]} if sets is None else sets
        return lk.scan_leakage(candidates, sets, **kwargs)

    def test_byte_identical_copy_is_a_suspect(self):
        report = self.scan([self.copy])
        self.assertEqual(report["suspect_count"], 1)
        row = report["candidates"][0]
        self.assertEqual(row["nearest"]["set"], "dev")
        self.assertEqual(row["nearest"]["reference"], str(self.reference))
        self.assertAlmostEqual(row["nearest"]["distance"], 0.0)
        self.assertTrue(row["nearest"]["identical_file"])
        self.assertTrue(row["suspect"])
        self.assertEqual(report["embedder"], "phash64")

    def test_unrelated_image_is_not_a_suspect(self):
        report = self.scan([self.unrelated])
        row = report["candidates"][0]
        self.assertFalse(row["suspect"])
        self.assertEqual(report["suspect_count"], 0)
        self.assertGreater(row["nearest"]["distance"], report["threshold"])

    def test_threshold_is_used(self):
        # A brightened copy is not byte-identical, so the threshold decides.
        brightened = self.tmp / "brightened.png"
        with Image.open(self.reference) as im:
            Image.fromarray(np.clip(np.asarray(im, dtype=np.int16) + 8, 0, 255).astype(np.uint8)
                            ).save(brightened)
        embedder = lk.PHashEmbedder()
        distance = embedder.distance(embedder.embed(brightened),
                                     embedder.embed(self.reference))
        self.assertGreater(distance, 0.0)
        low = self.scan([brightened], threshold=distance / 2)
        high = self.scan([brightened], threshold=distance)
        self.assertFalse(low["candidates"][0]["suspect"])
        self.assertTrue(high["candidates"][0]["suspect"])
        self.assertEqual(low["threshold"], distance / 2)

    def test_blur_near_duplicate_obeys_threshold(self):
        blurred = self.tmp / "blurred.png"
        with Image.open(self.reference) as im:
            im.filter(ImageFilter.GaussianBlur(radius=0.6)).save(blurred)
        embedder = lk.PHashEmbedder()
        distance = embedder.distance(embedder.embed(blurred), embedder.embed(self.reference))
        self.assertGreater(distance, 0.0)
        self.assertLess(distance, 0.3)
        self.assertTrue(self.scan([blurred], threshold=0.3)["candidates"][0]["suspect"])
        self.assertFalse(self.scan([blurred], threshold=0.001)["candidates"][0]["suspect"])

    def test_nearest_per_set_is_reported(self):
        other = save_noise(self.tmp / "eval_frame.png", seed=2)
        report = self.scan([self.unrelated], {"dev": [self.reference], "eval": [other]})
        row = report["candidates"][0]
        self.assertEqual(set(row["by_set"]), {"dev", "eval"})
        self.assertEqual(set(report["reference_sets"]), {"dev", "eval"})
        self.assertIn(row["nearest"]["set"], {"dev", "eval"})

    def test_empty_inputs(self):
        no_candidates = self.scan([])
        self.assertEqual(no_candidates["candidates"], [])
        self.assertEqual(no_candidates["suspect_count"], 0)
        self.assertIn("no candidate images", no_candidates["warnings"])
        no_references = self.scan([self.reference], sets={})
        self.assertEqual(no_references["suspect_count"], 0)
        self.assertIn("no reference images; nothing can be flagged", no_references["warnings"])
        json.dumps(no_candidates)
        json.dumps(no_references)

    def test_missing_reference_file_is_reported_not_fatal(self):
        report = self.scan([self.reference], sets={"dev": [self.tmp / "gone.png", self.reference]})
        self.assertEqual(report["files"]["references"], 2)
        errors = report["reference_errors"]
        self.assertEqual(len(errors), 1)
        self.assertIn("does not exist", errors[0]["error"])
        self.assertTrue(report["candidates"][0]["suspect"])  # the real reference still matched

    def test_fake_embedder_is_used(self):
        report = self.scan([self.unrelated], embedder=FakeEmbedder(distance=0.0))
        self.assertEqual(report["embedder"], "fake")
        self.assertTrue(report["candidates"][0]["suspect"])
        self.assertEqual(report["threshold"], 0.5)

    def test_identical_file_beats_embedder_distance(self):
        report = self.scan([self.copy], embedder=FakeEmbedder(distance=0.9))
        row = report["candidates"][0]
        self.assertTrue(row["nearest"]["identical_file"])
        self.assertTrue(row["suspect"])

    def test_broken_embedder_falls_back_to_phash(self):
        report = lk.scan_leakage([self.copy], {"dev": [self.reference]},
                                 embedder=BrokenEmbedder())
        self.assertEqual(report["fallback_from"], "broken")
        self.assertEqual(report["embedder"], "phash64")
        self.assertTrue(report["candidates"][0]["suspect"])

    def test_directory_candidates_expand(self):
        folder = self.tmp / "batch"
        folder.mkdir()
        save_noise(folder / "a.png", seed=3)
        save_noise(folder / "b.png", seed=4)
        report = self.scan([folder])
        self.assertEqual(report["files"]["candidates"], 2)
        json.dumps(report)


class TestScanManifest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.reference = save_noise(self.tmp / "ref.png", seed=0)
        self.candidate = save_noise(self.tmp / "candidate.png", seed=1)

    def tearDown(self):
        self._tmp.cleanup()

    def test_explicit_reference_sets(self):
        report = lk.scan_manifest([self.candidate], reference_sets={"dev": [self.reference]},
                                  embedder=lk.PHashEmbedder())
        self.assertEqual(report["guard"], "form-2-reference-leakage")
        self.assertEqual(report["files"]["candidates"], 1)
        self.assertEqual(report["embedder"], "phash64")

    def test_json_manifest_path(self):
        manifest = self.tmp / "manifest.json"
        manifest.write_text(json.dumps({"paths": [str(self.candidate)]}), encoding="utf-8")
        report = lk.scan_manifest(manifest, reference_sets={"dev": [self.reference]},
                                  embedder=lk.PHashEmbedder())
        self.assertEqual(report["files"]["candidates"], 1)
        self.assertEqual(Path(report["candidates"][0]["image"]), self.candidate)

    def test_relative_paths_in_manifest_resolve_next_to_it(self):
        manifest = self.tmp / "manifest.json"
        manifest.write_text(json.dumps([self.candidate.name]), encoding="utf-8")
        report = lk.scan_manifest(manifest, reference_sets={"dev": [self.reference]},
                                  embedder=lk.PHashEmbedder())
        self.assertEqual(Path(report["candidates"][0]["image"]), self.candidate)

    def test_missing_reference_set_is_not_fatal(self):
        # A reference set that does not exist yet must not raise; it flags nothing.
        report = lk.scan_manifest([self.candidate], reference_sets={"dev": [self.tmp / "none"]},
                                  embedder=lk.PHashEmbedder())
        self.assertEqual(report["suspect_count"], 0)
        json.dumps(report)


class TestDefaultEmbedder(unittest.TestCase):
    def test_default_is_ccip_or_phash(self):
        embedder = lk.default_embedder()
        self.assertIn(embedder.name, {"imgutils-ccip", "phash64"})
        self.assertTrue(hasattr(embedder, "embed"))
        self.assertTrue(hasattr(embedder, "distance"))


if __name__ == "__main__":
    unittest.main()
