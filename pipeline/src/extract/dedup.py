"""Motion-compensated 3-regime hold deduplication (hold / pan_static / pose_change / ambiguous).

Physics of 2D cel animation compositing:
Between consecutive frames ``prev`` and ``curr`` in a shot, each interior pixel
belongs to one of three regimes:
  1. Static / screen-fixed cel layer: matches ``prev`` at ``(0, 0, scale=1)``.
  2. Camera-tracked background layer: matches ``prev`` under global camera
     transform ``(tx, ty, rel_scale)``.
  3. Changed drawing (``pose_change``): fails BOTH the static model and the
     camera-warped model over a coherent local block.

Camera estimation masks out static pixels (``|curr - prev| <= 3``) before
fitting ``(tx, ty, rel_scale)`` so a screen-fixed foreground character cannot
lock the motion estimator to ``(0, 0)``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .image_ops import RgbFrame, bilinear_sample_luma, box_blur_luma
from .quality import QualityAssessment

try:  # optional accelerator; the stdlib scalar path is the fallback
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None


@dataclass(frozen=True)
class CameraStep:
    tx: float
    ty: float
    rel_scale: float
    static_err: float
    camera_err: float
    is_moving: bool


@dataclass(frozen=True)
class DedupDecision:
    index: int
    label: str  # "hold" | "pan_static" | "pose_change" | "ambiguous"
    hold_id: int
    keep: bool
    camera_tx: float
    camera_ty: float
    camera_scale: float
    static_block_max: float
    dual_block_max: float
    reason: str


def _valid_bounds(
    w: int,
    h: int,
    qa_prev: QualityAssessment | None,
    qa_curr: QualityAssessment | None,
    margin: int = 2,
) -> tuple[int, int, int, int]:
    """Interior ``(x0, y0, x1, y1)`` excluding quality-flagged borders and subtitle bands."""
    top_b = max(
        qa_prev.border_px[0] if qa_prev else 0,
        qa_curr.border_px[0] if qa_curr else 0,
    )
    bot_b = max(
        qa_prev.border_px[1] if qa_prev else 0,
        qa_curr.border_px[1] if qa_curr else 0,
    )
    left_b = max(
        qa_prev.border_px[2] if qa_prev else 0,
        qa_curr.border_px[2] if qa_curr else 0,
    )
    right_b = max(
        qa_prev.border_px[3] if qa_prev else 0,
        qa_curr.border_px[3] if qa_curr else 0,
    )
    y0 = max(margin, top_b + 1)
    y1 = min(h - margin, h - bot_b - 1)
    x0 = max(margin, left_b + 1)
    x1 = min(w - margin, w - right_b - 1)

    for qa in (qa_prev, qa_curr):
        if qa and qa.subtitle_band is not None:
            sub_y0, _sub_y1 = qa.subtitle_band
            y1 = min(y1, max(y0 + 8, sub_y0 - 1))
    return x0, y0, x1, y1


def _effective_lumas(
    prev: RgbFrame,
    curr: RgbFrame,
    qa_prev: QualityAssessment | None,
    qa_curr: QualityAssessment | None,
) -> tuple[list[int], list[int]]:
    """Match frequency support when exactly one frame of a pair is blur-flagged."""
    prev_blur = bool(qa_prev and "blur" in qa_prev.flags)
    curr_blur = bool(qa_curr and "blur" in qa_curr.flags)
    lp = prev.luma
    lc = curr.luma
    if prev_blur and not curr_blur:
        lc = box_blur_luma(lc, curr.width, curr.height, 1)
    elif curr_blur and not prev_blur:
        lp = box_blur_luma(lp, prev.width, prev.height, 1)
    return lp, lc


def _block_max_mad(
    lp: Sequence[int],
    lc: Sequence[int],
    w: int,
    bounds: tuple[int, int, int, int],
    block: int,
) -> float:
    x0, y0, x1, y1 = bounds
    best = 0.0
    for by in range(y0, y1, block):
        by1 = min(y1, by + block)
        for bx in range(x0, x1, block):
            bx1 = min(x1, bx + block)
            total = 0
            cnt = 0
            for y in range(by, by1):
                base = y * w
                for x in range(bx, bx1):
                    total += abs(lc[base + x] - lp[base + x])
                    cnt += 1
            if cnt >= 4:
                mad = total / float(cnt)
                if mad > best:
                    best = mad
    return best


def _estimate_motion_on_lumas(
    lp: Sequence[int],
    lc: Sequence[int],
    w: int,
    h: int,
    bounds: tuple[int, int, int, int],
    *,
    max_shift: int = 6,
    active_thresh: int = 4,
    allow_low_edge_guard: bool = False,
) -> CameraStep:
    """Core camera motion estimator over arbitrary luma rasters."""
    x0, y0, x1, y1 = bounds
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return CameraStep(0.0, 0.0, 1.0, 0.0, 0.0, False)

    active: list[tuple[int, int, int]] = []
    total_edges = 0
    moving_edges = 0
    for y in range(y0, y1):
        row = y * w
        for x in range(x0, x1):
            c = lc[row + x]
            p = lp[row + x]
            d = abs(c - p)
            g = abs(lc[row + x + 1] - lc[row + x - 1]) + abs(
                lc[(y + 1) * w + x] - lc[(y - 1) * w + x]
            )
            if g >= 20:
                total_edges += 1
                if d >= active_thresh:
                    moving_edges += 1
            if d >= active_thresh:
                active.append((x, y, c))

    if len(active) < 8:
        return CameraStep(0.0, 0.0, 1.0, 0.0, 0.0, False)

    if len(active) > 1200:
        stride = max(1, len(active) // 1200)
        active = active[::stride]

    cx = (w - 1) / 2.0
    cy = (h - 1) / 2.0
    tau = 28.0

    if _np is not None:
        # numpy fast path: same math as the scalar loop below (clamped bilinear
        # sample, error clipped at tau), ~50x faster on 1080p-derived rasters.
        lp_a = _np.asarray(lp, dtype=_np.float64).reshape(h, w)
        ax = _np.fromiter((a[0] for a in active), dtype=_np.float64, count=len(active))
        ay = _np.fromiter((a[1] for a in active), dtype=_np.float64, count=len(active))
        ac = _np.fromiter((a[2] for a in active), dtype=_np.float64, count=len(active))

        def _eval(tx: float, ty: float, rel_scale: float) -> float:
            inv_s = 1.0 / rel_scale
            px = cx + (ax - cx) * inv_s + tx
            py = cy + (ay - cy) * inv_s + ty
            ok = (px >= 0.0) & (px <= w - 1) & (py >= 0.0) & (py <= h - 1)
            cnt = int(ok.sum())
            if cnt < 4:
                return 1e9
            px, py, c_ok = px[ok], py[ok], ac[ok]
            x0 = _np.minimum(px.astype(_np.int64), max(w - 2, 0))
            y0 = _np.minimum(py.astype(_np.int64), max(h - 2, 0))
            x1 = _np.minimum(x0 + 1, w - 1)
            y1 = _np.minimum(y0 + 1, h - 1)
            wx = px - x0
            wy = py - y0
            top = lp_a[y0, x0] + (lp_a[y0, x1] - lp_a[y0, x0]) * wx
            bot = lp_a[y1, x0] + (lp_a[y1, x1] - lp_a[y1, x0]) * wx
            sample = top + (bot - top) * wy
            return float(_np.minimum(_np.abs(c_ok - sample), tau).sum()) / cnt

    else:

        def _eval(tx: float, ty: float, rel_scale: float) -> float:
            return _eval_scalar(tx, ty, rel_scale)

    def _eval_scalar(tx: float, ty: float, rel_scale: float) -> float:
        inv_s = 1.0 / rel_scale
        total = 0.0
        cnt = 0
        for x, y, c in active:
            px = cx + (x - cx) * inv_s + tx
            py = cy + (y - cy) * inv_s + ty
            if px < 0.0 or px > w - 1 or py < 0.0 or py > h - 1:
                continue
            diff = abs(c - bilinear_sample_luma(lp, w, h, px, py))
            total += diff if diff < tau else tau
            cnt += 1
        return (total / cnt) if cnt >= 4 else 1e9

    err_0 = _eval(0.0, 0.0, 1.0)

    best_tx = 0.0
    best_ty = 0.0
    best_s = 1.0
    best_err = err_0
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            if dx == 0 and dy == 0:
                continue
            e = _eval(float(dx), float(dy), 1.0)
            if e < best_err:
                best_err = e
                best_tx = float(dx)
                best_ty = float(dy)

    for step in (0.5, 0.25, 0.125):
        cur_tx, cur_ty = best_tx, best_ty
        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                if ox == 0 and oy == 0:
                    continue
                cand_tx = cur_tx + ox * step
                cand_ty = cur_ty + oy * step
                e = _eval(cand_tx, cand_ty, 1.0)
                if e < best_err:
                    best_err = e
                    best_tx = cand_tx
                    best_ty = cand_ty

    zoom_tx, zoom_ty, zoom_s, zoom_err = best_tx, best_ty, 1.0, best_err
    for base_tx, base_ty in ((0.0, 0.0), (best_tx, best_ty)):
        for s_cand in (0.92, 0.96, 0.98, 1.02, 1.04, 1.06, 1.08):
            e = _eval(base_tx, base_ty, s_cand)
            if e < zoom_err:
                zoom_err = e
                zoom_tx, zoom_ty, zoom_s = base_tx, base_ty, s_cand
    if zoom_s != 1.0:
        for step_s in (0.01, 0.005):
            cur_s = zoom_s
            for ds in (-step_s, step_s):
                s_cand = cur_s + ds
                if 0.85 <= s_cand <= 1.18:
                    e = _eval(zoom_tx, zoom_ty, s_cand)
                    if e < zoom_err:
                        zoom_err = e
                        zoom_s = s_cand
        if zoom_err < best_err * 0.92:
            best_tx, best_ty, best_s, best_err = zoom_tx, zoom_ty, zoom_s, zoom_err

    motion_mag = math.hypot(best_tx, best_ty) + abs(best_s - 1.0) * 40.0
    moving_edge_ratio = moving_edges / float(max(total_edges, 1))
    edge_ok = allow_low_edge_guard or moving_edge_ratio >= 0.12 or total_edges < 16
    is_moving = motion_mag >= 0.15 and best_err <= err_0 * 0.80 and edge_ok
    if not is_moving:
        return CameraStep(0.0, 0.0, 1.0, err_0, err_0, False)
    return CameraStep(best_tx, best_ty, best_s, err_0, best_err, True)


def estimate_camera_motion(
    prev: RgbFrame,
    curr: RgbFrame,
    *,
    qa_prev: QualityAssessment | None = None,
    qa_curr: QualityAssessment | None = None,
    max_shift: int = 6,
) -> CameraStep:
    """Estimate global camera ``(tx, ty, rel_scale)`` between ``prev`` and ``curr``.

    Sampling sign matches ``stitch_harness.cases``:
    ``prev_x = cx + (x - cx) / rel_scale + tx``,
    ``prev_y = cy + (y - cy) / rel_scale + ty``.
    """
    w, h = curr.width, curr.height
    lp, lc = _effective_lumas(prev, curr, qa_prev, qa_curr)
    bounds = _valid_bounds(w, h, qa_prev, qa_curr, margin=max(2, min(max_shift, 4)))
    return _estimate_motion_on_lumas(lp, lc, w, h, bounds, max_shift=max_shift)


def _dual_model_block_max(
    lp: Sequence[int],
    lc: Sequence[int],
    w: int,
    h: int,
    bounds: tuple[int, int, int, int],
    step: CameraStep,
    block: int,
) -> float:
    """Block-max residual under min(static_cel, camera_warped_bg) with ±1 px jitter tolerance.

    A pixel explained by EITHER the screen-fixed cel (at (0,0)) OR the camera
    motion (at (tx, ty, rel_scale) within ±1 px for codec/quantization jitter)
    contributes ~0. Only a genuine drawing change (pose_change) leaves high
    residual across a coherent block.
    """
    x0, y0, x1, y1 = bounds
    cx = (w - 1) / 2.0
    cy = (h - 1) / 2.0
    inv_s = 1.0 / step.rel_scale

    # Margin needed so camera-warped coordinates stay strictly inside prev (avoids disocclusion).
    pad_x = int(math.ceil(abs(step.tx))) + int(math.ceil(abs(1.0 - inv_s) * cx)) + 2
    pad_y = int(math.ceil(abs(step.ty))) + int(math.ceil(abs(1.0 - inv_s) * cy)) + 2
    ix0 = max(x0, pad_x)
    ix1 = min(x1, w - 1 - pad_x)
    iy0 = max(y0, pad_y)
    iy1 = min(y1, h - 1 - pad_y)
    if ix1 <= ix0 + 4 or iy1 <= iy0 + 4:
        ix0, iy0, ix1, iy1 = x0, y0, x1, y1

    best_block = 0.0
    # Use half-block stride so a 5x12 limb change cannot straddle block edges cleanly.
    stride = max(2, block // 2)
    integral = None
    if _np is not None and not step.is_moving:
        # Static model only: |curr - prev| block sums from an integral image.
        diff = _np.abs(
            _np.asarray(lc, dtype=_np.int64).reshape(h, w) - _np.asarray(lp, dtype=_np.int64).reshape(h, w)
        )
        integral = _np.zeros((h + 1, w + 1), dtype=_np.int64)
        integral[1:, 1:] = diff.cumsum(axis=0).cumsum(axis=1)
    for by in range(iy0, iy1, stride):
        by1 = min(iy1, by + block)
        if by1 - by < max(3, block // 2):
            continue
        for bx in range(ix0, ix1, stride):
            bx1 = min(ix1, bx + block)
            if bx1 - bx < max(3, block // 2):
                continue
            if integral is not None:
                cnt = (by1 - by) * (bx1 - bx)
                if cnt >= 6:
                    total = int(
                        integral[by1, bx1] - integral[by, bx1] - integral[by1, bx] + integral[by, bx]
                    )
                    mad = total / float(cnt)
                    if mad > best_block:
                        best_block = mad
                continue
            total = 0.0
            cnt = 0
            for y in range(by, by1):
                row = y * w
                for x in range(bx, bx1):
                    c = lc[row + x]
                    # Model 1: static screen-fixed pixel (with ±1 px tolerance when camera moves).
                    e_stat = abs(c - lp[row + x])
                    if step.is_moving and e_stat > 4:
                        for oy in (-1, 0, 1):
                            yy = y + oy
                            if 0 <= yy < h:
                                prow = yy * w
                                for ox in (-1, 0, 1):
                                    xx = x + ox
                                    if 0 <= xx < w:
                                        d = abs(c - lp[prow + xx])
                                        if d < e_stat:
                                            e_stat = d

                    if not step.is_moving:
                        total += e_stat
                        cnt += 1
                        continue

                    # Model 2: camera-warped background pixel (with ±1 px tolerance for codec/block noise).
                    px = cx + (x - cx) * inv_s + step.tx
                    py = cy + (y - cy) * inv_s + step.ty
                    e_cam = abs(c - bilinear_sample_luma(lp, w, h, px, py))
                    if e_cam > 4.0:
                        for oy in (-1.0, 0.0, 1.0):
                            for ox in (-1.0, 0.0, 1.0):
                                if ox == 0.0 and oy == 0.0:
                                    continue
                                d = abs(c - bilinear_sample_luma(lp, w, h, px + ox, py + oy))
                                if d < e_cam:
                                    e_cam = d

                    total += e_stat if e_stat < e_cam else e_cam
                    cnt += 1
            if cnt >= 6:
                mad = total / float(cnt)
                if mad > best_block:
                    best_block = mad
    return best_block


def classify_shot_frames(
    frames: Sequence[RgbFrame],
    quality: Sequence[QualityAssessment] | None = None,
    *,
    static_hold_threshold: float = 3.0,
    pose_change_moving_threshold: float = 22.0,
    pose_change_static_threshold: float = 12.0,
    ambiguous_margin: float = 0.72,
    min_pan_run_frames: int = 2,
) -> list[DedupDecision]:
    """Classify every frame of one shot into ``hold`` / ``pan_static`` / ``pose_change`` / ``ambiguous``.

    Guarantees:
    - Frame 0 inherits ``pan_static`` when ``0 -> 1`` has camera motion, else ``hold``.
    - ``hold_id`` increments strictly on each ``pose_change``.
    - Every ``pose_change`` and ``ambiguous`` frame has ``keep=True``.
    - Every ``pan_static`` run retains at least ``min_pan_run_frames`` (>= 2) keyframes
      so the downstream stitcher never receives a 1-frame pan.
    """
    n = len(frames)
    if n == 0:
        return []
    qa_list: list[QualityAssessment | None] = (
        list(quality) if quality is not None else [None] * n
    )
    if n == 1:
        return [
            DedupDecision(
                index=0,
                label="hold",
                hold_id=0,
                keep=True,
                camera_tx=0.0,
                camera_ty=0.0,
                camera_scale=1.0,
                static_block_max=0.0,
                dual_block_max=0.0,
                reason="single-frame shot",
            )
        ]

    block = 8 if min(frames[0].width, frames[0].height) <= 128 else 16

    steps: list[CameraStep] = []
    static_mads: list[float] = []
    dual_mads: list[float] = []

    for i in range(1, n):
        prev_f = frames[i - 1]
        curr_f = frames[i]
        qa_p = qa_list[i - 1]
        qa_c = qa_list[i]
        bounds = _valid_bounds(curr_f.width, curr_f.height, qa_p, qa_c, margin=2)
        lp, lc = _effective_lumas(prev_f, curr_f, qa_p, qa_c)
        s_mad = _block_max_mad(lp, lc, curr_f.width, bounds, block)
        static_mads.append(s_mad)
        if s_mad <= static_hold_threshold:
            step = CameraStep(0.0, 0.0, 1.0, s_mad, s_mad, False)
            steps.append(step)
            dual_mads.append(s_mad)
            continue
        step = estimate_camera_motion(prev_f, curr_f, qa_prev=qa_p, qa_curr=qa_c)
        eval_lp, eval_lc = lp, lc
        if not step.is_moving:
            # Deblocking fallback (9x9 box low-pass) for 8x8 macroblock-quantized
            # or low-bitrate codec streams where block seams pin raw matching to (0, 0).
            lp_db = box_blur_luma(lp, curr_f.width, curr_f.height, 4)
            lc_db = box_blur_luma(lc, curr_f.width, curr_f.height, 4)
            db_bounds = _valid_bounds(curr_f.width, curr_f.height, qa_p, qa_c, margin=4)
            db_step = _estimate_motion_on_lumas(
                lp_db,
                lc_db,
                curr_f.width,
                curr_f.height,
                db_bounds,
                active_thresh=2,
                allow_low_edge_guard=True,
            )
            if db_step.is_moving and db_step.camera_err <= db_step.static_err * 0.80:
                step = db_step
                eval_lp, eval_lc = lp_db, lc_db
        steps.append(step)
        d_mad = _dual_model_block_max(
            eval_lp, eval_lc, curr_f.width, curr_f.height, bounds, step, block
        )
        dual_mads.append(d_mad)

    # Frame 0 label reflects whether the shot opens on camera motion or a static hold.
    first_moving = steps[0].is_moving
    decisions: list[DedupDecision] = [
        DedupDecision(
            index=0,
            label="pan_static" if first_moving else "hold",
            hold_id=0,
            keep=True,
            camera_tx=0.0,
            camera_ty=0.0,
            camera_scale=1.0,
            static_block_max=0.0,
            dual_block_max=0.0,
            reason="shot anchor (pan start)" if first_moving else "shot anchor (static start)",
        )
    ]

    hold_id = 0
    for i in range(1, n):
        step = steps[i - 1]
        s_mad = static_mads[i - 1]
        d_mad = dual_mads[i - 1]

        if s_mad <= static_hold_threshold:
            decisions.append(
                DedupDecision(
                    index=i,
                    label="hold",
                    hold_id=hold_id,
                    keep=False,
                    camera_tx=0.0,
                    camera_ty=0.0,
                    camera_scale=1.0,
                    static_block_max=s_mad,
                    dual_block_max=d_mad,
                    reason=f"static hold (block_max_mad={s_mad:.2f})",
                )
            )
            continue

        if step.is_moving:
            if d_mad >= pose_change_moving_threshold:
                hold_id += 1
                decisions.append(
                    DedupDecision(
                        index=i,
                        label="pose_change",
                        hold_id=hold_id,
                        keep=True,
                        camera_tx=step.tx,
                        camera_ty=step.ty,
                        camera_scale=step.rel_scale,
                        static_block_max=s_mad,
                        dual_block_max=d_mad,
                        reason=(
                            f"pose change during camera motion "
                            f"(dual_block_max={d_mad:.2f}, tx={step.tx:.2f}, s={step.rel_scale:.3f})"
                        ),
                    )
                )
            elif d_mad >= pose_change_moving_threshold * ambiguous_margin:
                decisions.append(
                    DedupDecision(
                        index=i,
                        label="ambiguous",
                        hold_id=hold_id,
                        keep=True,
                        camera_tx=step.tx,
                        camera_ty=step.ty,
                        camera_scale=step.rel_scale,
                        static_block_max=s_mad,
                        dual_block_max=d_mad,
                        reason=f"ambiguous residual during pan (dual_block_max={d_mad:.2f})",
                    )
                )
            else:
                decisions.append(
                    DedupDecision(
                        index=i,
                        label="pan_static",
                        hold_id=hold_id,
                        keep=True,
                        camera_tx=step.tx,
                        camera_ty=step.ty,
                        camera_scale=step.rel_scale,
                        static_block_max=s_mad,
                        dual_block_max=d_mad,
                        reason=(
                            f"camera motion with static drawing "
                            f"(tx={step.tx:.2f}, ty={step.ty:.2f}, s={step.rel_scale:.3f}, "
                            f"dual_max={d_mad:.2f})"
                        ),
                    )
                )
        else:
            # Camera is static; check whether a local drawing change occurred.
            if d_mad >= pose_change_static_threshold:
                hold_id += 1
                decisions.append(
                    DedupDecision(
                        index=i,
                        label="pose_change",
                        hold_id=hold_id,
                        keep=True,
                        camera_tx=0.0,
                        camera_ty=0.0,
                        camera_scale=1.0,
                        static_block_max=s_mad,
                        dual_block_max=d_mad,
                        reason=f"pose change on static camera (block_max={d_mad:.2f})",
                    )
                )
            elif d_mad >= pose_change_static_threshold * ambiguous_margin:
                decisions.append(
                    DedupDecision(
                        index=i,
                        label="ambiguous",
                        hold_id=hold_id,
                        keep=True,
                        camera_tx=0.0,
                        camera_ty=0.0,
                        camera_scale=1.0,
                        static_block_max=s_mad,
                        dual_block_max=d_mad,
                        reason=f"ambiguous static-camera change (block_max={d_mad:.2f})",
                    )
                )
            else:
                decisions.append(
                    DedupDecision(
                        index=i,
                        label="hold",
                        hold_id=hold_id,
                        keep=False,
                        camera_tx=0.0,
                        camera_ty=0.0,
                        camera_scale=1.0,
                        static_block_max=s_mad,
                        dual_block_max=d_mad,
                        reason=f"near-static hold (block_max={d_mad:.2f})",
                    )
                )

    # Guarantee >= min_pan_run_frames kept in any contiguous pan_static run.
    if min_pan_run_frames >= 2:
        run_start: int | None = None
        for idx in range(n + 1):
            in_pan = idx < n and decisions[idx].label == "pan_static"
            if in_pan and run_start is None:
                run_start = idx
            elif not in_pan and run_start is not None:
                run_end = idx
                kept_in_run = sum(1 for k in range(run_start, run_end) if decisions[k].keep)
                if kept_in_run < min_pan_run_frames and (run_end - run_start) >= 2:
                    for edge in (run_start, run_end - 1):
                        d = decisions[edge]
                        if not d.keep:
                            decisions[edge] = DedupDecision(
                                index=d.index,
                                label=d.label,
                                hold_id=d.hold_id,
                                keep=True,
                                camera_tx=d.camera_tx,
                                camera_ty=d.camera_ty,
                                camera_scale=d.camera_scale,
                                static_block_max=d.static_block_max,
                                dual_block_max=d.dual_block_max,
                                reason=d.reason + "; kept for stitcher >=2-frame guard",
                            )
                run_start = None

    return decisions
