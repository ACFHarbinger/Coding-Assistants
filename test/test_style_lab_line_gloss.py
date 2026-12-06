"""Tests for ``harness/src/style_lab/line_gloss.py`` (the E7a line/gloss stage).

Synthetic images only (drawn here, 8x supersampled where anti-aliasing matters). No lab
image, render or reference frame is read. CPU only.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import cv2
import numpy as np

from harness.src.style_lab import flatten_pass as fp
from harness.src.style_lab import line_gloss as lg

SIZE = 96
SS = 8
BG = (128, 128, 128)
INK = (10, 10, 10)


def canvas(size: int = SIZE, colour=BG) -> np.ndarray:
    return np.full((size, size, 3), colour, np.uint8)


def aa_line(width_px: float = 1.5, y: float = 40.0, colour=INK, background=BG,
            size: int = SIZE) -> np.ndarray:
    """One horizontal anti-aliased line on a flat background."""
    canvas_hi = np.zeros((size * SS, size * SS), np.uint8)
    cv2.line(canvas_hi, (0, round(y * SS)), (size * SS, round(y * SS)), 255,
             max(1, round(width_px * SS)))
    cover = canvas_hi.reshape(size, SS, size, SS).mean(axis=(1, 3)) / 255.0
    base = np.full((size, size, 3), background, np.float64)
    out = base * (1.0 - cover[..., None]) + np.asarray(colour) * cover[..., None]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def with_patch(rgb: np.ndarray, value: int = 255, y0: int = 10, y1: int = 30,
               x0: int = 10, x1: int = 30) -> np.ndarray:
    out = rgb.copy()
    out[y0:y1, x0:x1, :] = value
    return out


class InputTests(unittest.TestCase):
    def test_rejects_bad_input(self):
        good = np.zeros((32, 32, 3), np.uint8)
        for bad in (good.tolist(), good.astype(np.float32), good.astype(np.uint16)):
            with self.assertRaises(TypeError):
                lg.line_gloss(bad)
        for shape in ((32, 32), (32, 32, 4), (32, 32, 1), (4, 32, 3)):
            with self.assertRaises(ValueError):
                lg.line_gloss(np.zeros(shape, np.uint8))

    def test_rejects_bad_settings(self):
        for kwargs in (
            {"line_kernel": 8},
            {"line_kernel": 1},
            {"width_scale": 0.1},
            {"width_scale": 9.0},
            {"contrast_scale": 0.0},
            {"gloss_scale": -0.1},
            {"highlight_level": 0.2},
            {"line_threshold": 0.0},
            {"gloss_scale": float("nan")},
        ):
            with self.assertRaises(ValueError):
                lg.LineGlossSettings(**kwargs)

    def test_identity_is_byte_identical_and_input_is_not_modified(self):
        rgb = with_patch(aa_line(2.0))
        before = rgb.copy()
        result = lg.line_gloss(rgb, lg.LineGlossSettings())
        np.testing.assert_array_equal(result.image, rgb)
        np.testing.assert_array_equal(rgb, before)
        self.assertEqual(result.stats["changed_pixels"], 0)
        self.assertEqual(result.stats["before"], result.stats["after"])

    def test_read_only_input_works(self):
        rgb = aa_line(2.0)
        rgb.setflags(write=False)
        result = lg.line_gloss(rgb, lg.LineGlossSettings(width_scale=1.5))
        self.assertEqual(result.image.shape, rgb.shape)
        self.assertFalse(np.shares_memory(result.image, rgb))


class MeasureTests(unittest.TestCase):
    def test_flat_image_has_no_ink(self):
        stats = lg.measure(canvas())
        self.assertEqual(stats["width"], 0.0)
        self.assertEqual(stats["line_density"], 0.0)
        self.assertEqual(stats["line_contrast"], 0.0)
        self.assertEqual(stats["specular_ratio"], 0.0)
        self.assertEqual(stats["gloss_energy"], 0.0)

    def test_thicker_line_measures_wider(self):
        thin = lg.measure(aa_line(1.0))["width"]
        thick = lg.measure(aa_line(5.0))["width"]
        self.assertGreater(thick, thin)

    def test_ink_contrast_is_positive(self):
        stats = lg.measure(aa_line(3.0))
        self.assertGreater(stats["line_contrast"], 0.0)
        self.assertLess(stats["ink_L"], 50.0)

    def test_specular_patch_is_measured(self):
        stats = lg.measure(with_patch(canvas(), value=255))
        self.assertGreater(stats["specular_ratio"], 0.0)
        self.assertGreater(stats["gloss_energy"], 0.0)

    def test_acutance_falls_with_blur(self):
        sharp = aa_line(3.0)
        soft = cv2.GaussianBlur(sharp, (0, 0), 2.0)
        self.assertLess(lg.measure(soft)["acutance"], lg.measure(sharp)["acutance"])

    def test_fill_texture_rises_with_noise(self):
        rng = np.random.default_rng(7)
        noisy = np.clip(canvas().astype(np.int16) + rng.normal(0, 12, (SIZE, SIZE, 3)),
                        0, 255).astype(np.uint8)
        self.assertGreater(lg.measure(noisy)["fill_texture"], lg.measure(canvas())["fill_texture"])


class LineGlossTests(unittest.TestCase):
    def test_width_scale_changes_measured_width(self):
        base = aa_line(1.5)
        self.assertGreater(lg.line_gloss(base, lg.LineGlossSettings(width_scale=2.0))
                           .stats["after"]["width"], lg.measure(base)["width"])
        self.assertLess(lg.line_gloss(base, lg.LineGlossSettings(width_scale=0.5))
                        .stats["after"]["width"], lg.measure(base)["width"])

    def test_width_is_monotone_for_one_to_four_pixel_strokes(self):
        scales = (0.5, 0.7, 0.85, 0.95, 1.0, 1.05, 1.25, 1.5, 2.0)
        for width in range(1, 5):
            hard = canvas()
            hard[38:38 + width] = INK
            for kind, base in (("hard", hard), ("anti-aliased", aa_line(width))):
                with self.subTest(width=width, kind=kind):
                    results = [lg.line_gloss(base, lg.LineGlossSettings(width_scale=scale))
                               for scale in scales]
                    widths = [result.stats["after"]["width"] for result in results]
                    self.assertTrue(all(a < b for a, b in zip(widths, widths[1:])), widths)
                    np.testing.assert_array_equal(results[4].image, base)

    def test_thinning_uses_fill_on_the_same_side_of_the_image(self):
        base = canvas(colour=(240, 218, 198))
        base[:, SIZE // 2:] = (162, 181, 205)
        base[38:40] = INK
        result = lg.line_gloss(base, lg.LineGlossSettings(width_scale=0.5)).image
        for column in (SIZE // 4, 3 * SIZE // 4):
            fill = base[37, column]
            np.testing.assert_array_equal(result[38:40, column], np.tile(np.rint(0.1 * np.asarray(INK) + 0.9 * fill), (2, 1)))
        np.testing.assert_array_equal(result[:38], base[:38])
        np.testing.assert_array_equal(result[40:], base[40:])

    def test_contrast_darkens_ink(self):
        base = aa_line(2.0)
        row = lg.line_gloss(base, lg.LineGlossSettings(contrast_scale=0.5))
        self.assertLess(row.stats["after"]["ink_L"], row.stats["before"]["ink_L"])

    def test_gloss_scale_flattens_and_lifts_highlights(self):
        base = with_patch(canvas(), value=255)
        flatter = lg.line_gloss(base, lg.LineGlossSettings(gloss_scale=0.5))
        self.assertLess(flatter.stats["after"]["gloss_energy"], flatter.stats["before"]["gloss_energy"])
        killed = lg.line_gloss(base, lg.LineGlossSettings(gloss_scale=0.0))
        self.assertEqual(killed.stats["after"]["specular_ratio"], 0.0)

    def test_deterministic(self):
        rgb = with_patch(aa_line(2.0))
        settings = lg.LineGlossSettings(width_scale=1.5, contrast_scale=0.8, gloss_scale=0.5)
        first = lg.line_gloss(rgb, settings).image
        second = lg.line_gloss(rgb, settings).image
        np.testing.assert_array_equal(first, second)

    def test_settings_roundtrip_in_stats(self):
        row = lg.line_gloss(aa_line(2.0), lg.LineGlossSettings(width_scale=1.5))
        self.assertEqual(row.stats["settings"]["width_scale"], 1.5)


class TargetTests(unittest.TestCase):
    def test_targets_move_a_thin_flat_frame_toward_a_thick_glossy_og(self):
        og = with_patch(aa_line(5.0), value=255)
        # A dim highlight, so the gloss boost has something to lift (a flat frame has no
        # specular pixels and a boost must not invent light out of nothing).
        candidate = with_patch(aa_line(1.0), value=225)
        plan = lg.targets_from_pair(og, candidate)
        self.assertGreater(plan["ratio"]["width"], 1.0)
        self.assertGreater(plan["ratio"]["gloss"], 1.0)
        self.assertTrue(plan["changed"])
        applied = lg.line_gloss(candidate, plan["settings"])
        self.assertGreater(applied.stats["after"]["width"],
                           lg.measure(candidate)["width"])
        self.assertGreater(applied.stats["after"]["gloss_energy"],
                           applied.stats["before"]["gloss_energy"])

    def test_identical_pair_is_identity(self):
        rgb = with_patch(aa_line(2.0))
        plan = lg.targets_from_pair(rgb, rgb)
        self.assertEqual(plan["ratio"], {"width": 1.0, "contrast": 1.0, "gloss": 1.0})
        self.assertFalse(plan["changed"])
        np.testing.assert_array_equal(lg.line_gloss(rgb, plan["settings"]).image, rgb)

    def test_zero_measurements_are_guarded(self):
        blank = canvas()
        plan = lg.targets_from_pair(blank, blank)
        self.assertFalse(plan["changed"])
        self.assertIsInstance(plan["settings"], lg.LineGlossSettings)


class E7aTests(unittest.TestCase):
    def _scene(self) -> np.ndarray:
        # A flat fill with a thick two-tone shadow band, an ink outline and a highlight.
        rgb = canvas()
        rgb[30:60, 30:70] = (70, 60, 55)
        rgb[40:52, 35:45] = 250
        cv2.rectangle(rgb, (28, 28), (72, 62), INK, 3)
        return rgb

    def test_e7a_runs_both_stages(self):
        scene = self._scene()
        result = lg.e7a(scene)
        self.assertEqual(result["image"].shape, scene.shape)
        self.assertEqual(result["image"].dtype, np.uint8)
        self.assertIn("line_gloss", result)
        self.assertIn("flatten", result)
        self.assertIn("changed_pixels", result)

    def test_e7a_equals_flatten_then_line_gloss(self):
        scene = self._scene()
        flatten_settings = fp.FlattenSettings()
        gloss_settings = lg.LineGlossSettings(width_scale=1.5, gloss_scale=0.5)
        flat = fp.flatten(scene, flatten_settings)
        direct = lg.line_gloss(flat.image, gloss_settings)
        combined = lg.e7a(scene, flatten_settings, gloss_settings)
        np.testing.assert_array_equal(combined["image"], direct.image)

    def test_e7a_changes_more_than_flatten_alone_with_line_settings(self):
        scene = self._scene()
        flat_only = fp.flatten(scene).stats["changed_pixels"]
        combined = lg.e7a(scene, None, lg.LineGlossSettings(width_scale=2.0))
        self.assertGreaterEqual(combined["changed_pixels"], flat_only)


if __name__ == "__main__":
    unittest.main()
