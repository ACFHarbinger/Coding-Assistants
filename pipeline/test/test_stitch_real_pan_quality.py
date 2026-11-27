"""Regression tests for ASP real-pan registration, multi-band blending, and Animation Clusters (#239)."""

from __future__ import annotations

import unittest

import numpy as np

from pipeline.src.stitch.asp_sidecars import build_match_graph_payload
from pipeline.src.stitch.composite import _fuse_median, composite_full_panorama
from pipeline.src.stitch.fft_align import align_pair, rgb_to_luma
from pipeline.src.stitch.pose_graph import SolvedPose
from pipeline.src.stitch.runner import stitch_frames


def _make_textured_canvas(h: int, w: int, seed: int = 239) -> np.ndarray:
    """Create a deterministic anime-like canvas with smooth shading + crisp dark ink lines."""
    rng = np.random.default_rng(seed)
    yy, xx = np.meshgrid(np.linspace(0.0, 1.0, h), np.linspace(0.0, 1.0, w), indexing="ij")
    base = np.stack(
        [
            150.0 + 40.0 * np.sin(2.0 * np.pi * xx) + 18.0 * yy,
            135.0 + 30.0 * np.cos(2.0 * np.pi * yy) + 15.0 * xx,
            120.0 + 35.0 * np.sin(2.0 * np.pi * (xx + yy)),
        ],
        axis=-1,
    )
    # Add crisp high-frequency geometric ink lines and blocks for registration anchors.
    for _ in range(18):
        x0 = int(rng.integers(10, w - 30))
        y0 = int(rng.integers(10, h - 30))
        bw = int(rng.integers(12, 26))
        bh = int(rng.integers(12, 26))
        col = rng.integers(50, 210, size=3)
        base[y0 : y0 + bh, x0 : x0 + bw] = col
        base[y0 : y0 + 2, x0 : x0 + bw] = 25.0
        base[y0 + bh - 2 : y0 + bh, x0 : x0 + bw] = 25.0
        base[y0 : y0 + bh, x0 : x0 + 2] = 25.0
        base[y0 : y0 + bh, x0 + bw - 2 : x0 + bw] = 25.0
    return np.clip(np.rint(base), 0, 255).astype(np.uint8)


def _apply_screen_vignette(frame: np.ndarray, strength: float = 38.0) -> np.ndarray:
    """Apply a strong vertical screen-space lighting/vignette gradient traveling with the camera."""
    h, w = frame.shape[:2]
    ramp = np.linspace(strength, -strength, h, dtype=np.float64)[:, None, None]
    return np.clip(np.rint(frame.astype(np.float64) + ramp), 0, 255).astype(np.uint8)


class RealPanQualityTests(unittest.TestCase):
    def test_highpass_gn_eliminates_vignette_registration_drift(self) -> None:
        canvas = _make_textured_canvas(260, 320, seed=11)
        fh, fw = 180, 240
        true_dx, true_dy = 14, 24
        f0 = _apply_screen_vignette(canvas[0:fh, 0:fw], strength=42.0)
        f1 = _apply_screen_vignette(canvas[true_dy : true_dy + fh, true_dx : true_dx + fw], strength=42.0)
        mask = np.ones((fh, fw), dtype=bool)

        pair = align_pair(rgb_to_luma(f0), rgb_to_luma(f1), mask, mask, src_index=0, dst_index=1)
        self.assertTrue(pair.valid)
        self.assertAlmostEqual(pair.ux, float(true_dx), delta=0.35)
        self.assertAlmostEqual(pair.uy, float(true_dy), delta=0.35)
        self.assertAlmostEqual(pair.rel_scale, 1.0, delta=0.005)

    def test_multiband_blending_removes_frame_border_vignette_seam(self) -> None:
        h, w = 180, 240
        # Flat mid-gray background with a strong vertical screen-space vignette per frame.
        base = np.full((h, w, 3), 135, dtype=np.uint8)
        f0 = _apply_screen_vignette(base, strength=35.0)
        f1 = _apply_screen_vignette(base, strength=35.0)
        poses = (SolvedPose(0.0, 0.0, 1.0), SolvedPose(0.0, 36.0, 1.0))
        masks = [np.ones((h, w), dtype=bool), np.ones((h, w), dtype=bool)]

        diag: dict[str, object] = {}
        pano_mb, origin = composite_full_panorama(
            [f0, f1], poses, masks, anchor=0, diagnostics=diag
        )
        self.assertEqual(diag["blending_mode"], "multiband_cluster")

        # Compare frame-1 top seam line (y = 36) against legacy raw median.
        pano_med = _fuse_median(
            [f0, f1], poses, masks, x_origin=int(origin[0]), y_origin=int(origin[1]),
            out_w=pano_mb.shape[1], out_h=pano_mb.shape[0],
            cx=(w - 1.0) * 0.5, cy=(h - 1.0) * 0.5,
        )
        y_seam = 36
        luma_med = rgb_to_luma(pano_med)
        luma_mb = rgb_to_luma(pano_mb)
        jump_med = float(np.mean(np.abs(luma_med[y_seam + 1, 20:-20] - luma_med[y_seam - 1, 20:-20])))
        jump_mb = float(np.mean(np.abs(luma_mb[y_seam + 1, 20:-20] - luma_mb[y_seam - 1, 20:-20])))
        self.assertGreater(jump_med, 5.0)
        self.assertLess(jump_mb, jump_med * 0.25)

    def test_animation_cluster_single_frame_ownership_prevents_ghosting(self) -> None:
        h, w = 180, 240
        bg = _make_textured_canvas(h + 20, w + 40, seed=42)
        f0 = bg[0:h, 0:w].copy()
        f1 = bg[0:h, 24 : 24 + w].copy()

        # Paint a crisp high-contrast moving red square in different canvas positions in f0 vs f1.
        # In canvas coords: f0 puts it at x=[90..130], y=[65..105]; f1 puts it at x=[112..152], y=[65..105].
        f0[65:105, 90:130] = (230, 35, 35)
        f1[65:105, 88:128] = (35, 195, 235)  # same canvas x=[112..152] shifted by 24 px -> disagrees!

        poses = (SolvedPose(0.0, 0.0, 1.0), SolvedPose(24.0, 0.0, 1.0))
        masks = [np.ones((h, w), dtype=bool), np.ones((h, w), dtype=bool)]
        diag: dict[str, object] = {}
        pano, _ = composite_full_panorama([f0, f1], poses, masks, anchor=0, diagnostics=diag)

        self.assertEqual(diag["blending_mode"], "multiband_cluster")
        self.assertGreaterEqual(int(diag["animation_cluster_count"]), 1)
        self.assertGreater(int(diag["animation_cluster_pixels"]), 0)

        # In the disagreement region (canvas x=[114..128], y=[70..100]), single-frame ownership
        # picks either pure red (R > 190, B < 80) or pure cyan (B > 190, R < 80), NOT 50/50 gray!
        patch = pano[75:95, 116:126].astype(np.float64)
        mean_r, mean_b = float(patch[..., 0].mean()), float(patch[..., 2].mean())
        self.assertGreater(abs(mean_r - mean_b), 120.0)

    def test_dark_codec_border_excluded_from_interior_seam(self) -> None:
        h, w = 180, 240
        f0 = np.full((h, w, 3), 180, dtype=np.uint8)
        f1 = np.full((h, w, 3), 180, dtype=np.uint8)
        # Inject a 2 px dark codec rim on both frames.
        for f in (f0, f1):
            f[:2, :] = 5
            f[-2:, :] = 5
            f[:, :2] = 5
            f[:, -2:] = 5
        poses = (SolvedPose(0.0, 0.0, 1.0), SolvedPose(40.0, 0.0, 1.0))
        masks = [np.ones((h, w), dtype=bool), np.ones((h, w), dtype=bool)]
        pano, _ = composite_full_panorama([f0, f1], poses, masks, anchor=0)

        # Interior column x=40 (f1's left border) and x=239 (f0's right border) must remain ~180, not 5!
        self.assertGreater(float(pano[20:-20, 40].mean()), 170.0)
        self.assertGreater(float(pano[20:-20, 239].mean()), 170.0)

    def test_stitch_frames_populates_multiband_sidecar_summary(self) -> None:
        canvas = _make_textured_canvas(220, 280, seed=7)
        frames = [canvas[0:180, x : x + 220].copy() for x in (0, 16, 32)]
        out = stitch_frames(frames, mode="skip")
        self.assertEqual(out.blending_mode, "multiband_cluster")
        from pathlib import Path

        mg = build_match_graph_payload(
            out,
            input_paths=[Path(f"f{i}.png") for i in range(3)],
            output_path=Path("out.png"),
        )
        self.assertEqual(mg["summary"]["blending_mode"], "multiband_cluster")
        self.assertIn("animation_cluster_count", mg["summary"])
        self.assertIn("animation_cluster_pct", mg["summary"])


if __name__ == "__main__":
    unittest.main()
