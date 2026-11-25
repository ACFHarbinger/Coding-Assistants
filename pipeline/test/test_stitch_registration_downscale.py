"""Stitcher v0 must register large frames at reduced resolution (real 1080p took ~50 s/pair)."""

from __future__ import annotations

import time

import numpy as np

from pipeline.src.stitch import runner


def _scene(w: int, h: int, shift: int) -> np.ndarray:
    rng = np.random.default_rng(7)
    base = rng.integers(0, 255, size=(h, w + 200), dtype=np.uint8)
    # Smooth it a little so there is structure at every scale.
    k = np.ones(9) / 9.0
    base = np.apply_along_axis(lambda r: np.convolve(r, k, mode="same"), 1, base.astype(float))
    base = np.apply_along_axis(lambda c: np.convolve(c, k, mode="same"), 0, base)
    base = (base - base.min()) / (np.ptp(base) + 1e-9) * 255
    crop = base[:, shift : shift + w]
    return np.repeat(crop.astype(np.uint8)[:, :, None], 3, axis=2)


def test_large_frames_register_fast_and_in_full_res_pixels() -> None:
    w, h, true_shift = 1280, 720, 40
    frames = [_scene(w, h, 0), _scene(w, h, true_shift)]
    t0 = time.perf_counter()
    out = runner.stitch_frames(frames, mode="adjacent")
    elapsed = time.perf_counter() - t0
    assert elapsed < 30.0, f"registration at {w}x{h} took {elapsed:.1f}s"
    (pair,) = out.alignments
    # Shift is reported in full-resolution pixels, not registration-resolution ones.
    assert abs(abs(pair.ux) - true_shift) < 4.0
    assert abs(pair.uy) < 3.0
    assert out.panorama_rgb.shape[1] >= w + true_shift - 8
