"""harness/src/style_lab/checklist.py on synthetic images and injected fakes.

No lab image, model weight or network is read: every signal exercised here is either
deterministic (Lab palette, the collar-heart mask detector) or a fake backend / wrist
detector. The palette expectations are computed from the images drawn in the test, not
from a render.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.src.style_lab import checklist as cl

RED = (120, 40, 50)
BLUE = (30, 60, 180)
SKIN = (245, 205, 185)


def save_solid(path: Path, rgb, size=(96, 72)) -> Path:
    Image.fromarray(np.full((size[1], size[0], 3), rgb, dtype=np.uint8)).save(path)
    return path


def save_noise(path: Path, seed: int = 0, size=(96, 72)) -> Path:
    rng = np.random.default_rng(seed)
    Image.fromarray(rng.integers(0, 256, (size[1], size[0], 3), dtype=np.uint8)).save(path)
    return path


def save_collar_heart(path: Path) -> Path:
    """A red frame with one enclosed skin ellipse inside the ROI (the mask geometry)."""
    width, height = 220, 200
    image = np.full((height, width, 3), RED, dtype=np.uint8)
    ys, xs = np.mgrid[0:height, 0:width]
    blob = ((xs - 110) / 10.0) ** 2 + ((ys - 100) / 8.0) ** 2 <= 1.0
    image[blob] = SKIN
    Image.fromarray(image).save(path)
    return path


class FakeBackend:
    """A yes/no backend with fixed answers; ``source`` mirrors a VLM wrapper."""

    def __init__(self, answers: dict, source: str = "vlm"):
        self.answers = answers
        self.source = source
        self.calls: list[tuple[str, str]] = []

    def classify_item(self, image_path, item):
        self.calls.append((str(image_path), item))
        return self.answers.get(item)


class TestPalette(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.red = save_solid(self.tmp / "red.png", RED)

    def tearDown(self):
        self._tmp.cleanup()

    def test_locked_colour_passes(self):
        result = cl.palette_check(self.red, [RED])
        self.assertEqual(result["source"], "palette")
        self.assertIs(result["present"], True)
        self.assertGreater(result["confidence"], 0.95)
        self.assertLess(result["distance"], 1.0)
        self.assertIn("palette distance", result["detail"])

    def test_unrelated_colour_fails(self):
        blue = save_solid(self.tmp / "blue.png", BLUE)
        result = cl.palette_check(blue, [RED])
        self.assertIs(result["present"], False)
        self.assertGreater(result["confidence"], 0.9)
        self.assertGreater(result["distance"], result["threshold"])

    def test_reference_palette_dict_from_image(self):
        reference = cl.palette_from_image(self.red, source="test anchor")
        self.assertEqual(reference["source"], "test anchor")
        self.assertAlmostEqual(sum(reference["weights"]), 1.0)
        self.assertEqual(len(reference["rgb"]), len(reference["weights"]))
        result = cl.palette_check(self.red, reference)
        self.assertIs(result["present"], True)
        self.assertLess(result["distance"], 1.0)

    def test_palette_from_images_pools_colours(self):
        blue = save_solid(self.tmp / "blue.png", BLUE, size=(96, 72))
        reference = cl.palette_from_images([self.red, blue])
        # Two equally common flat colours -> both anchors, equal weight.
        self.assertEqual(len(reference["colors"]), 2)
        self.assertAlmostEqual(reference["weights"][0], 0.5, places=2)
        self.assertAlmostEqual(reference["weights"][1], 0.5, places=2)

    def test_roi_crops_before_quantising(self):
        # Half red, half blue; the red half alone must match the red reference.
        image = np.zeros((72, 96, 3), dtype=np.uint8)
        image[:, :48] = RED
        image[:, 48:] = BLUE
        mixed = self.tmp / "mixed.png"
        Image.fromarray(image).save(mixed)
        left = cl.palette_check(mixed, [RED], roi=(0.0, 0.0, 0.4, 1.0))
        right = cl.palette_check(mixed, [RED], roi=(0.6, 0.0, 1.0, 1.0))
        self.assertIs(left["present"], True)
        self.assertIs(right["present"], False)

    def test_weights_change_the_distance(self):
        blue = save_solid(self.tmp / "blue.png", BLUE)
        reference = {"rgb": [RED, BLUE], "weights": [1.0, 0.0], "threshold": 18.0}
        result = cl.palette_check(blue, reference)
        self.assertIs(result["present"], False)
        self.assertGreater(result["distance"], 10.0)

    def test_empty_reference_rejected(self):
        with self.assertRaises(ValueError):
            cl.normalise_reference_palette([])
        with self.assertRaises(ValueError):
            cl.palette_from_images([])


class TestCheckImage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.red = save_solid(self.tmp / "red.png", RED)

    def tearDown(self):
        self._tmp.cleanup()

    def test_shape_is_the_promised_item_set(self):
        report = cl.check_image(self.red, [RED], collar_roi=None)
        self.assertEqual(tuple(report["items"]), cl.ITEMS)
        for item, row in report["items"].items():
            self.assertEqual(set(row) >= {"present", "confidence", "source", "detail"}, True,
                             item)
            self.assertIn(row["source"], {"detector", "vlm", "palette", "unavailable"})
            self.assertIsInstance(row["detail"], str)
        self.assertEqual(report["items"]["window"]["source"], "unavailable")
        self.assertIsNone(report["items"]["window"]["present"])
        self.assertEqual(report["items"]["palette"]["source"], "palette")
        json.dumps(report)  # JSON-serialisable

    def test_palette_only_when_no_reference(self):
        report = cl.check_image(self.red, None, collar_roi=None)
        self.assertEqual(report["items"]["palette"]["source"], "unavailable")

    def test_fake_backend_present_and_absent(self):
        backend = FakeBackend({
            "window": (True, 0.9, "open window"),
            "collar": (False, 0.8, "no collar band"),
            "stripes": (True, 0.7, "three stripes"),
            "stars": (False, 0.85, "no stars"),
        })
        report = cl.check_image(self.red, [RED], backend, collar_roi=None)
        items = report["items"]
        self.assertEqual(items["window"]["present"], True)
        self.assertEqual(items["window"]["source"], "vlm")
        self.assertAlmostEqual(items["window"]["confidence"], 0.9)
        self.assertEqual(items["collar"]["present"], False)
        self.assertEqual(items["stripes"]["present"], True)
        self.assertEqual(items["stars"]["present"], False)
        self.assertEqual({item for _path, item in backend.calls},
                         {"window", "collar", "stripes", "stars", "collar_heart", "wristband"})

    def test_backend_no_answer_falls_through(self):
        backend = FakeBackend({"window": None})
        report = cl.check_image(self.red, [RED], backend, collar_roi=None)
        self.assertEqual(report["items"]["window"]["source"], "unavailable")
        self.assertIsNone(report["items"]["window"]["present"])

    def test_backend_malformed_answer_is_unavailable(self):
        class Broken:
            source = "detector"

            def classify_item(self, image_path, item):
                return ()

        report = cl.check_image(self.red, [RED], Broken(), collar_roi=None)
        self.assertEqual(report["items"]["window"]["source"], "unavailable")
        self.assertIn("malformed", report["items"]["window"]["detail"])

    def test_wrist_detector_injected(self):
        report = cl.check_image(self.red, [RED], collar_roi=None,
                                wrist_detector=lambda _path: (True, 0.75, "band at wrist"))
        item = report["items"]["wristband"]
        self.assertIs(item["present"], True)
        self.assertEqual(item["source"], "detector")
        self.assertAlmostEqual(item["confidence"], 0.75)
        without = cl.check_image(self.red, [RED], collar_roi=None)
        self.assertEqual(without["items"]["wristband"]["source"], "unavailable")

    def test_collar_heart_detector_on_synthetic_roi(self):
        heart = save_collar_heart(self.tmp / "heart.png")
        roi = (60, 160, 60, 140)  # masks.detect_collar_masks order: x_min, x_max, y_min, y_max
        present = cl.collar_heart_check(heart, roi=roi)
        self.assertIs(present["present"], True)
        self.assertEqual(present["source"], "detector")
        self.assertIsNotNone(present["bbox"])
        self.assertGreater(present["mask_px"], 0)
        absent = cl.collar_heart_check(self.red, roi=roi)
        self.assertIs(absent["present"], False)
        self.assertEqual(absent["source"], "detector")

    def test_collar_roi_reaches_check_image(self):
        heart = save_collar_heart(self.tmp / "heart.png")
        report = cl.check_image(heart, [RED], collar_roi=(60, 160, 60, 140))
        item = report["items"]["collar_heart"]
        self.assertEqual(item["source"], "detector")
        self.assertIs(item["present"], True)

    def test_backend_wins_over_detector(self):
        heart = save_collar_heart(self.tmp / "heart.png")
        backend = FakeBackend({"collar_heart": (False, 0.6, "backend says no")})
        report = cl.check_image(heart, [RED], backend, collar_roi=(60, 160, 60, 140))
        self.assertEqual(report["items"]["collar_heart"]["source"], "vlm")
        self.assertIs(report["items"]["collar_heart"]["present"], False)

    def test_missing_image_raises(self):
        with self.assertRaises(FileNotFoundError):
            cl.check_image(self.tmp / "missing.png", [RED], collar_roi=None)


class TestScoreRun(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.run_dir = self.tmp / "run"
        (self.run_dir / "full16").mkdir(parents=True)
        save_solid(self.run_dir / "full16" / "dev5_cheer_stand_s303.png", RED)
        save_solid(self.run_dir / "full16" / "dev5_cheer_stand_s404.png", BLUE)
        save_solid(self.run_dir / "full16" / "dev1_cap_s303.png", RED)

    def tearDown(self):
        self._tmp.cleanup()

    def test_per_image_rows_and_summary(self):
        report = cl.score_run(self.run_dir, [RED], collar_roi=None)
        self.assertEqual(report["image_count"], 2)  # default shots="dev5"
        self.assertEqual(report["shots"], "dev5")
        images = [row["image"] for row in report["images"]]
        self.assertEqual(images, ["full16/dev5_cheer_stand_s303.png",
                                  "full16/dev5_cheer_stand_s404.png"])
        palette = report["summary"]["palette"]
        self.assertEqual(palette["verified"], 2)
        self.assertEqual(palette["present"], 1)
        self.assertEqual(palette["absent"], 1)
        self.assertEqual(palette["unavailable"], 0)
        self.assertAlmostEqual(palette["pass_rate"], 0.5)
        self.assertAlmostEqual(palette["confidence_weighted_pass_rate"], 0.5)
        self.assertGreater(palette["confidence_weight"], 1.5)
        # A missing backend must not look like a failure.
        window = report["summary"]["window"]
        self.assertEqual(window["verified"], 0)
        self.assertEqual(window["unavailable"], 2)
        self.assertIsNone(window["pass_rate"])
        self.assertIsNone(window["confidence_weighted_pass_rate"])
        json.dumps(report)

    def test_shots_none_scores_every_image(self):
        report = cl.score_run(self.run_dir, [RED], collar_roi=None, shots=None)
        self.assertEqual(report["image_count"], 3)
        self.assertEqual(report["summary"]["palette"]["verified"], 3)

    def test_max_images(self):
        report = cl.score_run(self.run_dir, [RED], collar_roi=None, max_images=1)
        self.assertEqual(report["image_count"], 1)

    def test_empty_run(self):
        empty = self.tmp / "empty"
        (empty / "full16").mkdir(parents=True)
        report = cl.score_run(empty, [RED], collar_roi=None)
        self.assertEqual(report["image_count"], 0)
        self.assertEqual(report["images"], [])
        for item in cl.ITEMS:
            self.assertIsNone(report["summary"][item]["pass_rate"])
            self.assertEqual(report["summary"][item]["verified"], 0)
        json.dumps(report)

    def test_missing_run_raises(self):
        with self.assertRaises(FileNotFoundError):
            cl.score_run(self.tmp / "nope", [RED])


class TestIdentityColumn(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.image = save_solid(self.tmp / "image.png", RED)
        self.reference = save_solid(self.tmp / "reference.png", RED)

    def tearDown(self):
        self._tmp.cleanup()

    def test_no_references_is_unavailable(self):
        report = cl.identity_column(self.image, [])
        self.assertEqual(report["ccip"]["source"], "unavailable")
        self.assertIsNone(report["ccip"]["distance"])
        self.assertEqual(report["face_dino"]["source"], "unavailable")
        self.assertIsNone(report["face_dino"]["cosine"])
        json.dumps(report)

    def test_injected_backends_are_used(self):
        calls = {}

        def fake_ccip(image_path, references):
            calls["ccip"] = (image_path, references)
            return {"distance": 0.11, "source": "ccip", "detail": "fake ccip"}

        def fake_face(image_path, references):
            calls["face"] = (image_path, references)
            return {"cosine": 0.87, "source": "face_dino", "detail": "fake face"}

        report = cl.identity_column(self.image, [self.reference],
                                    ccip_backend=fake_ccip, face_backend=fake_face)
        self.assertEqual(report["ccip"]["distance"], 0.11)
        self.assertEqual(report["face_dino"]["cosine"], 0.87)
        self.assertEqual(calls["ccip"][1], [self.reference])
        json.dumps(report)

    def test_missing_image_raises(self):
        with self.assertRaises(FileNotFoundError):
            cl.identity_column(self.tmp / "missing.png", [self.reference])


if __name__ == "__main__":
    unittest.main()
