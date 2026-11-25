"""Streaming/low-memory stitch paths must match the old full-stack float64 paths.

``_ref_*`` below are the previous implementations (full ``(n, H, W, 3)`` float64
stacks, whole-canvas vstack), kept verbatim as the oracle.
"""

from __future__ import annotations

import math
import tracemalloc
import warnings
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from pipeline.src.stitch import composite, layouts
from pipeline.src.stitch.fft_align import bilinear_sample, rgb_to_luma
from pipeline.src.stitch.pose_graph import SolvedPose


def _ref_anchor_view(frames_rgb, poses, valid_masks, *, anchor=0, foreground_mask=None):
    anchor_rgb = np.asarray(frames_rgb[anchor], dtype=np.float64)
    h, w = anchor_rgb.shape[:2]
    cx, cy = (w - 1.0) * 0.5, (h - 1.0) * 0.5
    yy, xx = np.meshgrid(np.arange(h, dtype=np.float64), np.arange(w, dtype=np.float64), indexing="ij")
    stack = np.full((len(frames_rgb), h, w, 3), np.nan, dtype=np.float64)
    for idx, pose in enumerate(poses):
        frame = np.asarray(frames_rgb[idx], dtype=np.float64)
        fx = cx + pose.scale * (xx - cx - pose.tx)
        fy = cy + pose.scale * (yy - cy - pose.ty)
        sampled, in_b = bilinear_sample(frame, fx, fy)
        m_s, _ = bilinear_sample(valid_masks[idx].astype(np.float64), fx, fy)
        ok = in_b & (m_s > 0.75)
        stack[idx, ok] = sampled[ok]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        bg = np.nanmedian(stack, axis=0)
    missing = np.isnan(bg[..., 0])
    bg[missing] = anchor_rgb[missing]
    out = bg.copy()
    if foreground_mask is not None and np.any(foreground_mask):
        fg = np.asarray(foreground_mask, dtype=bool)
        out[fg] = anchor_rgb[fg]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def _ref_full_panorama(frames_rgb, poses, valid_masks, *, anchor=0, foreground_mask=None):
    h, w = frames_rgb[0].shape[:2]
    cx, cy = (w - 1.0) * 0.5, (h - 1.0) * 0.5
    xs, ys = [], []
    for pose in poses:
        for px, py in [(0.0, 0.0), (w - 1.0, 0.0), (0.0, h - 1.0), (w - 1.0, h - 1.0)]:
            xs.append(cx + (px - cx) / pose.scale + pose.tx)
            ys.append(cy + (py - cy) / pose.scale + pose.ty)
    min_x, max_x = int(math.floor(min(xs))), int(math.ceil(max(xs)))
    min_y, max_y = int(math.floor(min(ys))), int(math.ceil(max(ys)))
    out_w, out_h = max_x - min_x + 1, max_y - min_y + 1
    yy, xx = np.meshgrid(
        np.arange(min_y, max_y + 1, dtype=np.float64),
        np.arange(min_x, max_x + 1, dtype=np.float64),
        indexing="ij",
    )
    stack = np.full((len(frames_rgb), out_h, out_w, 3), np.nan, dtype=np.float64)
    for idx, pose in enumerate(poses):
        frame = np.asarray(frames_rgb[idx], dtype=np.float64)
        fx = cx + pose.scale * (xx - cx - pose.tx)
        fy = cy + pose.scale * (yy - cy - pose.ty)
        sampled, in_b = bilinear_sample(frame, fx, fy)
        m_s, _ = bilinear_sample(valid_masks[idx].astype(np.float64), fx, fy)
        ok = in_b & (m_s > 0.75)
        stack[idx, ok] = sampled[ok]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        pano = np.nanmedian(stack, axis=0)
    pano[np.isnan(pano[..., 0])] = 0.0
    if foreground_mask is not None and np.any(foreground_mask):
        fg = np.asarray(foreground_mask, dtype=bool)
        anchor_rgb = np.asarray(frames_rgb[anchor], dtype=np.float64)
        sub = pano[-min_y : -min_y + h, -min_x : -min_x + w]
        sub[fg] = anchor_rgb[fg]
    return np.clip(np.rint(pano), 0, 255).astype(np.uint8), (float(min_x), float(min_y))


def _fixture(n: int = 6, w: int = 96, h: int = 72):
    rng = np.random.default_rng(5)
    plate = np.clip(rng.normal(128, 55, (h + 40, w + 80, 3)), 0, 255)
    frames, poses, masks = [], [], []
    for i in range(n):
        ox, oy = 3 * i, i
        frames.append(plate[oy : oy + h, ox : ox + w].astype(np.uint8))
        poses.append(SolvedPose(tx=float(ox) + 0.37 * i, ty=float(oy) - 0.21 * i, scale=1.0 + 0.01 * (i % 3)))
        m = np.ones((h, w), dtype=bool)
        m[5 * i % h : 5 * i % h + 6, 10:30] = False  # subtitle-like hole
        masks.append(m)
    fg = np.zeros((h, w), dtype=bool)
    fg[20:40, 30:50] = True
    return frames, tuple(poses), masks, fg


@pytest.mark.parametrize("budget", [None, 1])  # 1 byte -> 4-row strips: strip seams must not show
def test_composites_match_reference_within_one_level(monkeypatch: pytest.MonkeyPatch, budget: int | None) -> None:
    if budget is not None:
        monkeypatch.setattr(composite, "STRIP_BUDGET_BYTES", budget)
    frames, poses, masks, fg = _fixture()
    got_a = composite.composite_anchor_view(frames, poses, masks, anchor=2, foreground_mask=fg)
    ref_a = _ref_anchor_view(frames, poses, masks, anchor=2, foreground_mask=fg)
    assert got_a.shape == ref_a.shape and got_a.dtype == np.uint8
    assert np.abs(got_a.astype(int) - ref_a.astype(int)).max() <= 1
    got_p, org = composite.composite_full_panorama(frames, poses, masks, anchor=2, foreground_mask=fg)
    ref_p, ref_org = _ref_full_panorama(frames, poses, masks, anchor=2, foreground_mask=fg)
    assert org == ref_org and got_p.shape == ref_p.shape
    d = np.abs(got_p.astype(int) - ref_p.astype(int))
    assert d.max() <= 1 and (d > 0).mean() < 1e-3
    assert np.array_equal(got_p[fg.nonzero()[0] - int(org[1]), fg.nonzero()[1] - int(org[0])],
                          frames[2][fg])  # anchor owns the foreground exactly


def test_panorama_memory_is_bounded_by_strip_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(composite, "STRIP_BUDGET_BYTES", 2 * 1024 * 1024)
    rng = np.random.default_rng(1)
    n, h, w = 10, 300, 400
    frames = [rng.integers(0, 255, (h, w, 3), dtype=np.uint8) for _ in range(n)]
    poses = tuple(SolvedPose(tx=float(8 * i), ty=float(2 * i), scale=1.0) for i in range(n))
    masks = [np.ones((h, w), dtype=bool) for _ in range(n)]
    old_stack_bytes = n * (h + 20) * (w + 72) * 3 * 8  # what the old path allocated (before nanmedian copies)
    tracemalloc.start()
    pano, _ = composite.composite_full_panorama(frames, poses, masks)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert pano.dtype == np.uint8
    # nanmedian copies the strip several times; still well under the old full stack.
    assert peak < old_stack_bytes / 2, (peak, old_stack_bytes)


# ---------------------------------------------------------------- sequential


def _ref_sequential(arrays_u8: list[np.ndarray], spacing: int = 0) -> np.ndarray:
    """The previous render_sequential blend/placement logic on plain arrays (float64 vstack)."""
    arrays = [a.astype(np.float64) for a in arrays_u8]
    target_w = arrays[0].shape[1]
    canvas = arrays[0].copy()
    prev_h = arrays[0].shape[0]
    for next_img in arrays[1:]:
        h_canvas, h_next = canvas.shape[0], next_img.shape[0]
        if spacing > 0:
            canvas = np.vstack([canvas, np.full((spacing, target_w, 3), 255.0), next_img])
            prev_h = h_next
            continue
        slice_h = min(64, max(8, prev_h // 3), max(8, h_next // 3))
        max_search = min(int(h_next * 0.90), 5000)
        ovlp_search = min(h_canvas, max_search)
        min_valid_cut = max(h_canvas - prev_h, int(h_canvas * 0.05))
        best_val, best_cut = 0.0, None
        if ovlp_search > slice_h:
            c_luma = rgb_to_luma(canvas[-ovlp_search:])
            n_luma = rgb_to_luma(next_img[:ovlp_search])
            tmpl_a = c_luma[-slice_h:]
            if float(tmpl_a.std()) > 3.0 and n_luma.shape[0] >= slice_h:
                val_a, spy_a = layouts._ncc_vertical_strip(n_luma, tmpl_a)
                cut_a = (h_canvas - slice_h) - round(spy_a)
                if val_a > 0.35 and min_valid_cut <= cut_a < h_canvas and val_a > best_val:
                    best_val, best_cut = val_a, cut_a
            tmpl_b = n_luma[:slice_h]
            if float(tmpl_b.std()) > 3.0 and c_luma.shape[0] >= slice_h:
                val_b, spy_b = layouts._ncc_vertical_strip(c_luma, tmpl_b)
                cut_b = (h_canvas - ovlp_search) + round(spy_b)
                if val_b > 0.35 and min_valid_cut <= cut_b < h_canvas and val_b > best_val:
                    best_val, best_cut = val_b, cut_b
        if best_cut is not None:
            final_cut = max(min_valid_cut, min(best_cut, h_canvas - 1))
            blend_h = max(1, min(h_canvas - final_cut, h_next, 96))
            top_part = canvas[:final_cut]
            strip_a = canvas[final_cut : final_cut + blend_h].copy()
            strip_b = next_img[:blend_h].copy()
            tail_img = next_img[blend_h:].copy()
            skip_rows = min(4, max(0, final_cut - 1))
            win = min(48, max(0, final_cut - skip_rows), max(0, h_next - skip_rows))
            if win >= 4:
                delta = canvas[final_cut - skip_rows - win : final_cut - skip_rows].mean(axis=(0, 1)) - \
                    next_img[skip_rows : skip_rows + win].mean(axis=(0, 1))
                if float(np.abs(delta).max()) < 30.0:
                    strip_b = strip_b + delta * np.linspace(1.0, 0.0, blend_h).reshape(-1, 1, 1)
                    tail_n = min(tail_img.shape[0], 300)
                    if tail_n > 0:
                        tail_img[:tail_n] += delta * np.linspace(1.0, 0.0, tail_n).reshape(-1, 1, 1)
            alpha = ((1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, blend_h))) / 2.0).reshape(-1, 1, 1)
            canvas = np.vstack([top_part, strip_a * alpha + np.clip(strip_b, 0.0, 255.0) * (1.0 - alpha), tail_img])
        else:
            canvas = np.vstack([canvas, next_img])
        prev_h = h_next
    return np.clip(np.rint(canvas), 0, 255).astype(np.uint8)


def _plate(seed: int, w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.full((h, w, 3), 128.0)
    for _ in range(120):
        x, y = int(rng.integers(0, w - 20)), int(rng.integers(0, h - 20))
        img[y : y + int(rng.integers(6, 30)), x : x + int(rng.integers(6, 30))] = rng.integers(10, 245, 3)
    return np.clip(img + rng.normal(0, 2, img.shape), 0, 255).astype(np.uint8)


def _save(tmp_path: Path, crops: list[np.ndarray]) -> list[Path]:
    out = []
    for i, c in enumerate(crops):
        p = tmp_path / f"s{i}.png"
        Image.fromarray(c).save(p)
        out.append(p)
    return out


@pytest.mark.parametrize("spacing", [0, 6])
def test_sequential_overlap_matches_reference(tmp_path: Path, spacing: int) -> None:
    p = _plate(7, 120, 500)
    crops = [p[0:180], p[110:290], p[220:400], p[320:500]]
    crops = [np.clip(c.astype(int) + 4 * i, 0, 255).astype(np.uint8) for i, c in enumerate(crops)]
    out = tmp_path / "o.png"
    res = layouts.render_sequential(_save(tmp_path, crops), out, spacing=spacing)
    got = np.asarray(Image.open(out).convert("RGB"))
    ref = _ref_sequential(crops, spacing)
    assert got.shape == ref.shape == (res.height, res.width, 3)
    if spacing == 0:
        assert got.shape[0] == 500  # overlaps were found and merged back into the plate
    assert np.abs(got.astype(int) - ref.astype(int)).max() <= 1


def test_sequential_no_overlap_and_mixed_widths(tmp_path: Path) -> None:
    crops = [_plate(7, 120, 100), _plate(9, 90, 80), _plate(11, 150, 120)]
    paths = _save(tmp_path, crops)
    out = tmp_path / "o.png"
    layouts.render_sequential(paths, out)
    got = np.asarray(Image.open(out).convert("RGB"))
    # Width-normalised to the first image, then plain stacking (no overlap found).
    assert got.shape[1] == 120 and got.shape[0] >= 100


def test_ncc_column_blocking_matches_unblocked(monkeypatch: pytest.MonkeyPatch) -> None:
    rng = np.random.default_rng(3)
    roi = rng.normal(100, 30, (400, 77))
    tmpl = roi[150:214].copy()
    base = layouts._ncc_vertical_strip(roi, tmpl)
    monkeypatch.setattr(layouts, "_NCC_BLOCK_BYTES", 1)  # one column per FFT block
    blocked = layouts._ncc_vertical_strip(roi, tmpl)
    assert blocked[0] == pytest.approx(base[0], abs=1e-9)
    assert blocked[1] == pytest.approx(base[1], abs=1e-9) and round(blocked[1]) == 150


def test_sequential_peak_memory_is_a_few_canvases(tmp_path: Path) -> None:
    rng = np.random.default_rng(2)
    base = rng.integers(0, 255, (1600, 480, 3), dtype=np.uint8)
    crops = [base[i * 400 : i * 400 + 600] for i in range(3)]  # 200 px overlaps
    paths = _save(tmp_path, crops)
    final_f32 = 1600 * 480 * 3 * 4
    tracemalloc.start()
    layouts.render_sequential(paths, tmp_path / "o.png")
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert peak < 6 * final_f32, peak  # old float64-vstack path needed >> 10x
