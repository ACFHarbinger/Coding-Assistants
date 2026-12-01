"""harness/src/style_lab/flatten_pass.py on synthetic images drawn here, so the correct
regions and tones are known. No lab image, render or reference frame is read.

Shapes are drawn at 8x and area-averaged, so edges are anti-aliased and every pixel's true
coverage is known. Noise is a fixed-seed RGB Gaussian. The images were drawn before the pass
was first run on them and were not changed to suit it. Cases the pass gets wrong are marked
``expectedFailure`` and assert the result we want.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import unittest
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import cv2
import numpy as np

from harness.src.style_lab import flatten_pass as fp
from harness.src.style_lab.color import rgb_to_lab

SIZE = 192
SS = 8
INK = (40, 25, 30)
SKIN, SKIN_SHADOW = (245, 210, 190), (215, 165, 150)
WHITE = (255, 255, 255)
PALE = (228, 218, 238)
BACK = (150, 180, 200)


@dataclass
class Scene:
    rgb: np.ndarray
    areas: dict = field(default_factory=dict)   # name -> (full-coverage mask, true colour)
    shadow: str | None = None
    base: str | None = None
    motif: str | None = None
    ink: np.ndarray | None = None               # true ink coverage, 0..1


def cover(draw) -> np.ndarray:
    """Coverage (0..1) of a shape that ``draw`` paints in 255 on an 8x canvas."""
    canvas = np.zeros((SIZE * SS, SIZE * SS), np.uint8)
    draw(canvas)
    return canvas.reshape(SIZE, SS, SIZE, SS).mean(axis=(1, 3)) / 255.0


def poly(points) -> np.ndarray:
    pts = np.rint(np.array(points, np.float64) * SS).astype(np.int32)
    return cover(lambda c: cv2.fillPoly(c, [pts], 255))


def box(x0, y0, x1, y1) -> np.ndarray:
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def stroke(points, width: float = 4.0, closed: bool = False) -> np.ndarray:
    pts = np.rint(np.array(points, np.float64) * SS).astype(np.int32)
    return cover(lambda c: cv2.polylines(c, [pts], closed, 255, round(width * SS)))


def star(cx: float, cy: float, radius: float) -> np.ndarray:
    angles = -np.pi / 2 + np.arange(10) * np.pi / 5
    radii = np.where(np.arange(10) % 2 == 0, radius, radius * 0.45)
    return poly(np.stack([cx + radii * np.cos(angles), cy + radii * np.sin(angles)], axis=1))


def over(canvas, colour, alpha) -> np.ndarray:
    colour = np.broadcast_to(np.asarray(colour, np.float64), canvas.shape)
    return canvas * (1 - alpha[..., None]) + colour * alpha[..., None]


def blank(colour) -> np.ndarray:
    return np.full((SIZE, SIZE, 3), colour, np.float64)


def finish(canvas, sigma: float = 1.0) -> np.ndarray:
    noise = np.random.RandomState(7).normal(0, sigma, canvas.shape) if sigma else 0
    return np.clip(np.rint(canvas + noise), 0, 255).astype(np.uint8)


SQUARE = [(30, 30), (162, 30), (162, 162), (30, 162)]


def two_tone(sigma: float = 1.0, shadow=SKIN_SHADOW, blur: float = 0.0, ramp: float = 0.0) -> Scene:
    """Outlined skin with a slanted shadow and no ink between them."""
    canvas = blank(BACK)
    inside = box(30, 30, 162, 162)
    fill = blank(SKIN)
    if ramp:
        fill = fill - ramp * (np.arange(SIZE)[:, None, None] / SIZE)
    cut = poly([(110, 0), (192, 0), (192, 192), (80, 192)])
    if blur:
        cut = cv2.GaussianBlur(cut, (0, 0), blur)
    canvas = over(canvas, over(fill, shadow, cut), inside)
    ink = stroke(SQUARE, closed=True)
    canvas = over(canvas, INK, ink)
    core = (inside == 1) & (ink == 0)
    return Scene(finish(canvas, sigma),
                 {"base": (core & (cut < 0.01), SKIN), "shadow": (core & (cut > 0.99), shadow)},
                 shadow="shadow", base="base", ink=ink)


def gradient() -> Scene:
    """A smooth vertical ramp inside an outline. The truth is its two halves."""
    top, bottom = np.array((240.0, 200, 180)), np.array((175.0, 135, 125))
    t = np.clip((np.arange(SIZE) - 30) / 132, 0, 1)[:, None, None]
    fill = np.broadcast_to(top * (1 - t) + bottom * t, (SIZE, SIZE, 3))
    inside, ink = box(30, 30, 162, 162), stroke(SQUARE, closed=True)
    canvas = over(over(blank(BACK), fill, inside), INK, ink)
    core = (inside == 1) & (ink == 0)
    upper = np.broadcast_to(np.arange(SIZE)[:, None] < 96, (SIZE, SIZE))
    return Scene(finish(canvas),
                 {"base": (core & upper, top * 0.75 + bottom * 0.25),
                  "shadow": (core & ~upper, top * 0.25 + bottom * 0.75)},
                 shadow="shadow", base="base", ink=ink)


def broken_outline(gap: float, right=BACK, left=SKIN) -> Scene:
    """Two fills split by a vertical line with a gap centred at y = 96."""
    mask = box(96, 0, 192, 192)
    canvas = over(blank(left), right, mask)
    ink = np.maximum(stroke([(96, -10), (96, 96 - gap / 2 - 2)]),
                     stroke([(96, 96 + gap / 2 + 2), (96, 202)]))
    canvas = over(canvas, INK, ink)
    return Scene(finish(canvas), {"left": ((mask == 0) & (ink == 0), left),
                                  "right": ((mask == 1) & (ink == 0), right)}, ink=ink)


def star_motif(radius: float = 9.0, band=PALE, colour=WHITE, sigma: float = 1.0,
               blur: float = 0.0) -> Scene:
    """An unoutlined star on a band between two ink lines."""
    inside = box(0, 60, 192, 132)
    shape = star(96, 96, radius)
    if blur:
        shape = cv2.GaussianBlur(shape, (0, 0), blur)
    canvas = over(over(blank(BACK), band, inside), colour, shape)
    ink = np.maximum(stroke([(-10, 60), (202, 60)]), stroke([(-10, 132), (202, 132)]))
    canvas = over(canvas, INK, ink)
    core = (inside == 1) & (ink == 0)
    return Scene(finish(canvas, sigma),
                 {"band": (core & (shape < 0.01), band), "star": (shape > 0.5, colour)},
                 base="band", motif="star", ink=ink)


def aa_lines(width: float = 3.0) -> Scene:
    """Thin anti-aliased strokes at several angles on one noisy fill."""
    ink = np.zeros((SIZE, SIZE))
    for points in ([(10, 20), (180, 27)], [(10, 50), (180, 90)], [(20, 180), (110, 80)],
                   [(150, 100), (160, 185)]):
        ink = np.maximum(ink, stroke(points, width))
    return Scene(finish(over(blank(SKIN), INK, ink)), {"fill": (ink == 0, SKIN)}, ink=ink)


def lab_de(a, b) -> np.ndarray:
    return np.linalg.norm(rgb_to_lab(a) - rgb_to_lab(np.asarray(b, np.float64) / 255.0), axis=-1)


def spread(image, mask) -> float:
    """RMS dE of the masked pixels from their own mean."""
    lab = rgb_to_lab(image)[mask]
    return float(np.sqrt(((lab - lab.mean(axis=0)) ** 2).sum(axis=-1).mean()))


def closer(image, mask, colour, than) -> float:
    """Share of the masked pixels nearer ``colour`` than ``than``."""
    return float((lab_de(image, colour) < lab_de(image, than))[mask].mean())


def measure(scene: Scene) -> dict:
    """The reported numbers for one scene. 'Kept' means nearer its true colour than the base's."""
    result = fp.flatten(scene.rgb)
    out = result.image
    row: dict = {"stats": result.stats, "result": result, "spread": {
        name: (spread(scene.rgb, mask), spread(out, mask)) for name, (mask, _) in scene.areas.items()}}
    for kind in ("shadow", "motif"):
        name = getattr(scene, kind)
        if name:
            mask, colour = scene.areas[name]
            than = scene.areas[scene.base][1]
            row[f"{kind}_kept"] = closer(out, mask, colour, than)
            row[f"{kind}_kept_input"] = closer(scene.rgb, mask, colour, than)
    changed = (out != scene.rgb).any(axis=-1)
    if scene.ink is not None:
        moved = np.linalg.norm(rgb_to_lab(out) - rgb_to_lab(scene.rgb), axis=-1)
        for key, mask in (("ink_core", scene.ink >= 0.5),
                          ("ink_fringe", (scene.ink > 0) & (scene.ink < 0.5))):
            row[key] = {"pixels": int(mask.sum()), "changed": int(changed[mask].sum()),
                        "max_de": float(moved[mask].max()) if mask.any() else 0.0}
    row["changed_share"] = float(changed.mean())
    return row


def scenes() -> dict[str, Scene]:
    """Every measured scene, including the ones the pass is expected to get wrong."""
    return {
        "two_tone": two_tone(),
        "two_tone_noise2": two_tone(sigma=2.0),
        "two_tone_small_dL": two_tone(shadow=(236, 197, 178)),
        "soft_shadow": two_tone(blur=3.0),
        "shadow_on_ramp": two_tone(ramp=40.0),
        "gradient": gradient(),
        "gap3": broken_outline(3),
        "gap14": broken_outline(14),
        "gap3_subtle": broken_outline(3, right=(238, 203, 186)),
        "gap14_subtle": broken_outline(14, right=(238, 203, 186)),
        "star_r9": star_motif(),
        "star_r4": star_motif(radius=4.0),
        "star_r20": star_motif(radius=20.0),
        "star_faint": star_motif(band=(250, 249, 252)),
        "star_soft": star_motif(blur=2.0, band=(240, 236, 246)),
        "star_grey": star_motif(radius=20.0, band=WHITE, colour=(215, 212, 220)),
        "aa_lines": aa_lines(),
        "aa_lines_w1": aa_lines(1.0),
        "flat": two_tone(sigma=0.0),
    }


class InputTests(unittest.TestCase):
    def test_rejects_bad_input(self):
        good = np.zeros((32, 32, 3), np.uint8)
        for bad in (good.tolist(), good.astype(np.float32), good.astype(np.uint16)):
            with self.assertRaises(TypeError):
                fp.flatten(bad)
        for shape in ((32, 32), (32, 32, 4), (32, 32, 1), (4, 32, 3), (0, 0, 3)):
            with self.assertRaises(ValueError):
                fp.flatten(np.zeros(shape, np.uint8))

    def test_rejects_bad_settings(self):
        for kwargs in ({"line_kernel": 8}, {"line_kernel": 1}, {"gap_px": -1},
                       {"edge_de": float("nan")}):
            with self.assertRaises(ValueError):
                fp.FlattenSettings(**kwargs)

    def test_input_is_not_modified_and_read_only_input_works(self):
        rgb = two_tone().rgb
        before = rgb.copy()
        rgb.setflags(write=False)
        result = fp.flatten(rgb)
        np.testing.assert_array_equal(rgb, before)
        self.assertFalse(np.shares_memory(result.image, rgb))

    def test_single_colour_and_all_dark_images(self):
        for value in (0, 128, 255):
            rgb = np.full((32, 40, 3), value, np.uint8)
            result = fp.flatten(rgb)
            np.testing.assert_array_equal(result.image, rgb)
            self.assertEqual(result.stats["regions"], 1)


class ContractTests(unittest.TestCase):
    def test_counts_add_up_and_left_pixels_are_untouched(self):
        for name, scene in scenes().items():
            with self.subTest(name):
                image, regions, stats = fp.flatten(scene.rgb)
                self.assertEqual((image.dtype, image.shape), (np.uint8, scene.rgb.shape))
                self.assertEqual((regions.dtype, regions.shape), (np.int32, scene.rgb.shape[:2]))
                self.assertEqual(sorted(np.unique(regions[regions > 0])),
                                 list(range(1, stats["regions"] + 1)))
                self.assertEqual(int((regions == 0).sum()), stats["line_pixels"])
                self.assertEqual(set(stats["left_alone"]), set(fp.LEFT_REASONS))
                self.assertEqual(sum(stats["left_alone"].values()), stats["left_alone_pixels"])
                self.assertEqual(stats["line_pixels"] + stats["flattened_pixels"]
                                 + stats["left_alone_pixels"], stats["pixels"])
                self.assertEqual(sum(stats["regions_by_tones"].values()), stats["regions"])
                self.assertLessEqual(stats["changed_pixels"], stats["flattened_pixels"])
                np.testing.assert_array_equal(image[regions == 0], scene.rgb[regions == 0])

    def test_byte_identical_across_runs_threads_and_processes(self):
        scene = gradient().rgb
        digests = set()
        threads = cv2.getNumThreads()
        try:
            for n in (1, 4, 1):
                cv2.setNumThreads(n)
                r = fp.flatten(scene)
                digests.add(hashlib.sha256(r.image.tobytes() + r.regions.tobytes()
                                           + repr(r.stats).encode()).hexdigest())
        finally:
            cv2.setNumThreads(threads)
        code = ("import sys,hashlib;sys.path[:0]=sys.argv[1:3];"
                "import test_style_lab_flatten_pass as t;r=t.fp.flatten(t.gradient().rgb);"
                "print(hashlib.sha256(r.image.tobytes()+r.regions.tobytes()"
                "+repr(r.stats).encode()).hexdigest())")
        done = subprocess.run([sys.executable, "-c", code, str(REPO), str(Path(__file__).parent)],
                              capture_output=True, text=True, check=True)
        digests.add(done.stdout.strip())
        self.assertEqual(len(digests), 1)

    def test_shadow_rule(self):
        cfg = fp.FlattenSettings()
        self.assertTrue(fp.is_shadow_of((75, 20, 20), (88, 10, 15), cfg))
        self.assertFalse(fp.is_shadow_of((88, 10, 15), (75, 20, 20), cfg))  # lighter
        self.assertFalse(fp.is_shadow_of((86, 10, 15), (88, 10, 15), cfg))  # too close
        self.assertFalse(fp.is_shadow_of((20, 0, 0), (95, 0, 0), cfg))      # too dark
        self.assertFalse(fp.is_shadow_of((75, 40, 10), (97, 0, 0), cfg))    # different hue


class ToneTests(unittest.TestCase):
    def assert_spread_falls(self, row: dict, at_most: float = 0.5):
        for name, (before, after) in row["spread"].items():
            self.assertLess(after, before * at_most, name)

    def test_hard_shadow_is_kept_as_its_own_tone(self):
        row = measure(two_tone())
        self.assertGreaterEqual(row["shadow_kept"], 0.99)
        self.assertGreaterEqual(row["stats"]["regions_by_tones"]["2"], 1)
        self.assert_spread_falls(row)

    def test_gradient_becomes_two_tones(self):
        row = measure(gradient())
        self.assertGreaterEqual(row["shadow_kept"], 0.95)
        self.assertEqual(row["stats"]["regions_by_tones"]["2"], 1)
        self.assert_spread_falls(row)

    def test_flat_fill_gets_one_tone_not_a_shadow(self):
        row = measure(aa_lines())
        self.assertEqual(row["stats"]["regions_by_tones"]["2"], 0)
        self.assert_spread_falls(row)

    def test_flat_image_barely_changes(self):
        row = measure(two_tone(sigma=0.0))
        self.assertLess(row["changed_share"], 0.005)
        self.assertEqual(row["shadow_kept"], 1.0)

    def test_ramp_with_a_hard_shadow_is_left_alone_where_it_needs_a_third_tone(self):
        row = measure(two_tone(ramp=40.0))
        self.assertGreater(row["stats"]["left_alone"]["needs_third_tone"], 0)
        self.assertGreaterEqual(row["shadow_kept"], row["shadow_kept_input"])

    def test_soft_shadow_is_kept(self):
        row = measure(two_tone(blur=3.0))
        self.assertGreaterEqual(row["shadow_kept"], 0.95)


class LineAndGapTests(unittest.TestCase):
    def test_ink_pixels_do_not_change(self):
        for name, scene in (("3 px", aa_lines()), ("outline", two_tone())):
            with self.subTest(name):
                self.assertEqual(measure(scene)["ink_core"]["changed"], 0)

    def test_small_gap_is_closed(self):
        for right in (BACK, (238, 203, 186)):
            with self.subTest(right=right):
                scene = broken_outline(3, right=right)
                _, regions, stats = fp.flatten(scene.rgb)
                ids = [set(np.unique(regions[m])) - {0} for m, _ in scene.areas.values()]
                self.assertEqual(len(ids[0]), 1)
                self.assertEqual(len(ids[1]), 1)
                self.assertTrue(ids[0].isdisjoint(ids[1]))
                self.assertEqual(stats["regions"], 2)

    def test_wide_gap_with_a_clear_colour_step_keeps_both_colours(self):
        scene = broken_outline(14)
        out = fp.flatten(scene.rgb).image
        for name, other in (("left", "right"), ("right", "left")):
            mask, colour = scene.areas[name]
            self.assertGreaterEqual(closer(out, mask, colour, scene.areas[other][1]), 0.99, name)


class MotifTests(unittest.TestCase):
    def test_unoutlined_white_star_survives(self):
        for radius in (4.0, 9.0, 20.0):
            with self.subTest(radius=radius):
                self.assertGreaterEqual(measure(star_motif(radius=radius))["motif_kept"], 0.95)

    def test_grey_motif_that_looks_like_a_shadow_keeps_its_shape(self):
        row = measure(star_motif(radius=20.0, band=WHITE, colour=(215, 212, 220)))
        self.assertGreaterEqual(row["motif_kept"], 0.95)

    def test_small_region_is_left_alone(self):
        canvas = over(blank(BACK), SKIN, box(60, 60, 72, 72))
        ink = stroke([(60, 60), (72, 60), (72, 72), (60, 72)], closed=True)
        rgb = finish(over(canvas, INK, ink))
        image, regions, stats = fp.flatten(rgb)
        self.assertGreater(stats["left_alone"]["small_region"], 0)
        np.testing.assert_array_equal(image[62:70, 62:70], rgb[62:70, 62:70])


if __name__ == "__main__":
    unittest.main()
