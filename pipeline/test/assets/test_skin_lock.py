"""skin_lock.py: a synthetic skin patch moves to the target, the ground stays put.

Skips cleanly when numpy or Pillow is not installed, so it can sit in the
GPU-free gate.
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    import numpy as np  # pyright: ignore[reportMissingImports] (optional dependency)
    from PIL import Image

    HAVE_SKIN_LOCK_DEPS = True
except ImportError:
    HAVE_SKIN_LOCK_DEPS = False

if HAVE_SKIN_LOCK_DEPS:
    from pipeline.src.assets.images import skin_lock

SKIN = (207, 141, 124)  # the original-lock skin tone, inside the mask band
TARGET = [226.0, 169.0, 155.0]  # the peach lock's thigh colour


@unittest.skipUnless(HAVE_SKIN_LOCK_DEPS, "skin_lock needs numpy and Pillow")
class SkinLockTests(unittest.TestCase):
    def _patch_on_ground(self):
        image = Image.new("RGB", (96, 64), (30, 30, 90))  # dark blue ground
        image.paste(SKIN, (24, 16, 72, 48))
        return image

    def test_the_patch_median_lands_on_the_target_and_the_ground_stays(self):
        image = self._patch_on_ground()
        before = np.asarray(image).copy()
        out = skin_lock.recolour(image, TARGET, 0.9)
        arr = np.asarray(out).astype(np.float32)
        # the source image is not mutated
        self.assertTrue((np.asarray(image) == before).all())
        # the patch interior moved to the target (one flat colour, so shading
        # keeps every pixel at the target)
        interior = arr[24:40, 32:64].reshape(-1, 3)
        np.testing.assert_allclose(np.median(interior, axis=0), TARGET, atol=2.0)
        # the ground far from the patch did not move
        np.testing.assert_allclose(arr[0:8, 0:8], before[0:8, 0:8].astype(np.float32), atol=1.0)

    def test_no_skin_found_exits(self):
        dark = Image.new("RGB", (32, 32), (20, 20, 20))  # zero saturation: never skin
        with self.assertRaises(SystemExit):
            skin_lock.recolour(dark, TARGET, 0.9)

    def test_a_tiny_image_recolours_without_crashing(self):
        tiny = Image.new("RGB", (6, 6), SKIN)
        out = skin_lock.recolour(tiny, TARGET, 0.9)
        self.assertEqual(out.size, (6, 6))
        np.testing.assert_allclose(np.asarray(out)[3, 3].astype(np.float32), TARGET, atol=2.0)


if __name__ == "__main__":
    unittest.main()
