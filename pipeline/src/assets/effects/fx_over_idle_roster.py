#!/usr/bin/env python3
"""Composite 4x-supersampled cel FX (and optional T197 arm/shield/cloak warp) over roster idles.

Reuses ``fx_over_idle`` helpers (``decode_frames``, ``shift_clamp``) and ``ogv_encode``
without modifying ``fx_over_idle.py``. Generates:
- ``block``: hexagonal cel shield barrier flash + directional parry sparks anchored
  to the measured kite-shield vertices on ``block_shield-guard_idle-breeze_seed42_fast.ogv``.
  With ``--warp`` (T197), applies a localized C1 cosine-feathered inverse warp to raise
  and brace the kite shield + shield-bearing arm while pinning face, torso, and legs.
- ``advance``: razor-thin tapered cubic-Bezier cloak-sweep wind trails + ember sparks
  sweeping off the burgundy coat tails on ``advance_cloak-guard_idle-breeze_seed11_fast.ogv``.
  With ``--warp`` (T197), applies localized C1 cosine-feathered inverse warps to sweep the
  trailing burgundy cloak + left balance arm and swing the right sword forearm + blade
  while pinning face, torso, and legs.

CPU only (Pillow + NumPy + ffmpeg). No GPU, no Godot scene edits.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.effects import fx_over_idle  # noqa: E402

COMFY_DIR = _paths.COMFY_DATA_DIR
if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))

import ogv_encode  # noqa: E402

REPO_ROOT = _paths.REPO_ROOT
DEFAULT_BLOCK_IDLE = Path("temp/renders/clips/block/block_shield-guard_idle-breeze_seed42_fast.ogv")
DEFAULT_ADVANCE_IDLE = Path(
    "temp/renders/clips/advance/advance_cloak-guard_idle-breeze_seed11_fast.ogv"
)
DEFAULT_BLOCK_JOINTS = Path("game/tools/art/comfyui/clips/motions/block-locked.joints.json")
DEFAULT_ADVANCE_JOINTS = Path("game/tools/art/comfyui/clips/motions/advance-locked.joints.json")

DEFAULT_BLOCK_OUT = Path("temp/renders/clips/block/block_fx_idle-breeze_seed42.ogv")
DEFAULT_ADVANCE_OUT = Path("temp/renders/clips/advance/advance_fx_idle-breeze_seed11.ogv")
DEFAULT_BLOCK_CROPS = Path("game/art/concepts/cards/block-fx-over-idle.crops.png")
DEFAULT_ADVANCE_CROPS = Path("game/art/concepts/cards/advance-fx-over-idle.crops.png")

DEFAULT_BLOCK_WARP_OUT = Path("temp/renders/clips/block/block_warp_idle-breeze_seed42.ogv")
DEFAULT_ADVANCE_WARP_OUT = Path("temp/renders/clips/advance/advance_warp_idle-breeze_seed11.ogv")
DEFAULT_BLOCK_WARP_CROPS = Path("game/art/concepts/cards/block-warp-over-idle.crops.png")
DEFAULT_ADVANCE_WARP_CROPS = Path("game/art/concepts/cards/advance-warp-over-idle.crops.png")

SS = 4  # 4x supersampling for crisp cel edges

# Palette constants matching docs/planning/ui-icon-spec.md s1.3
INK = (30, 24, 36)
WHITE = (255, 255, 255)
IVORY = (255, 245, 228)
COBALT_BRIGHT = (110, 198, 255)
COBALT_MID = (62, 114, 214)
MUSTARD_LIGHT = (242, 197, 107)
MUSTARD_BASE = (214, 154, 58)
CRIMSON = (201, 54, 110)
PLUM_LIGHT = (143, 75, 136)

# Measured kite-shield vertices on 480x640 block_shield-guard_idle-breeze_seed42_fast.ogv
SHIELD_VERTS: tuple[tuple[float, float], ...] = (
    (122.0, 134.0),  # top peak
    (188.0, 206.0),  # upper-right
    (150.0, 324.0),  # mid-right
    (46.0, 464.0),  # bottom tip
    (28.0, 336.0),  # mid-left
    (58.0, 188.0),  # upper-left
)
SHIELD_CENTER: tuple[float, float] = (106.0, 268.0)

# Measured billowing trailing burgundy cloak polygon on 480x640 advance idle f00
ADVANCE_CLOAK_VERTS: tuple[tuple[float, float], ...] = (
    (316.0, 252.0),  # upper-left cloak fold near left arm
    (474.0, 326.0),  # upper-right billowing outer crest
    (476.0, 598.0),  # lower-right hem corner
    (358.0, 626.0),  # bottom inner hem
    (316.0, 424.0),  # mid-inner hem beside rear thigh/boot
)
ADVANCE_CROSSGUARD: tuple[float, float] = (100.0, 344.0)
ADVANCE_BLADE_TIP: tuple[float, float] = (6.0, 580.0)

# T197 eased shield raise + impact brace keyframes (rot_deg CW, dx, dy @ 480x640).
# Kept strictly within bijective fold-free budget (|delta| < 0.65 * (r_outer - r_core)).
BLOCK_WARP_KEYS: dict[int, tuple[float, float, float]] = {
    0: (0.0, 0.0, 0.0),
    1: (0.0, 0.0, 0.0),
    2: (0.0, 0.0, 0.0),
    3: (-1.2, 0.8, 2.0),
    4: (-2.2, 1.5, 3.5),
    5: (3.8, -3.5, -9.5),
    6: (2.8, 2.0, -7.5),
    7: (2.0, -0.8, -5.0),
    8: (1.2, -0.4, -3.0),
    9: (0.7, 0.0, -1.5),
    10: (0.3, 0.0, -0.7),
    11: (0.0, 0.0, 0.0),
    12: (0.0, 0.0, 0.0),
    13: (0.0, 0.0, 0.0),
    14: (0.0, 0.0, 0.0),
    15: (0.0, 0.0, 0.0),
}

# T197 eased sword-arm coil -> forward surge (rot_deg CW, dx, dy @ 480x640 around Relb).
# Modest angles keep the long blade tip (375 px lever arm) strictly bijective (zero fold).
ADVANCE_SWORD_WARP_KEYS: dict[int, tuple[float, float, float]] = {
    0: (0.0, 0.0, 0.0),
    1: (0.0, 0.0, 0.0),
    2: (0.0, 0.0, 0.0),
    3: (-1.0, 0.8, -1.0),
    4: (-1.8, 1.5, -2.0),
    5: (1.6, -2.0, 1.8),
    6: (2.6, -3.5, 3.0),
    7: (2.0, -2.5, 2.2),
    8: (1.2, -1.5, 1.2),
    9: (0.6, -0.7, 0.6),
    10: (0.3, -0.3, 0.3),
    11: (0.0, 0.0, 0.0),
    12: (0.0, 0.0, 0.0),
    13: (0.0, 0.0, 0.0),
    14: (0.0, 0.0, 0.0),
    15: (0.0, 0.0, 0.0),
}

# T197 eased billowing cloak + trailing left hand lift (rot_deg CW, dx, dy @ 480x640 around Lelb).
# Uses upward/outward lift (dx >= 0, dy < 0 on surge) so src_x stays inside frame (no streaks).
ADVANCE_CLOAK_WARP_KEYS: dict[int, tuple[float, float, float]] = {
    0: (0.0, 0.0, 0.0),
    1: (0.0, 0.0, 0.0),
    2: (0.0, 0.0, 0.0),
    3: (1.2, 0.5, 1.5),
    4: (2.0, 1.0, 2.5),
    5: (-2.2, 2.0, -7.5),
    6: (-3.8, 3.5, -11.5),
    7: (-2.8, 2.5, -8.5),
    8: (-1.8, 1.5, -5.0),
    9: (-1.0, 0.8, -2.5),
    10: (-0.4, 0.3, -1.0),
    11: (0.0, 0.0, 0.0),
    12: (0.0, 0.0, 0.0),
    13: (0.0, 0.0, 0.0),
    14: (0.0, 0.0, 0.0),
    15: (0.0, 0.0, 0.0),
}


def scale_key(
    key: tuple[float, float, float], scale: float = 1.0
) -> tuple[float, float, float]:
    """Scale a (rot_deg, dx, dy) warp keyframe; ``scale == 1.0`` returns it unchanged."""
    if scale == 1.0:
        return key
    return (key[0] * scale, key[1] * scale, key[2] * scale)


def load_joints(joints_path: Path, frame_size: tuple[int, int]) -> dict[str, tuple[float, float]]:
    """Read an ``rp-still-joints@1`` JSON file and scale picture fractions to ``frame_size``."""
    data = json.loads(joints_path.read_text(encoding="utf-8"))
    w, h = frame_size
    return {name: (coords[0] * w, coords[1] * h) for name, coords in data["joints"].items()}


def _rotate_pt(
    pt: tuple[float, float], pivot: tuple[float, float], deg_cw: float, dx: float, dy: float
) -> tuple[float, float]:
    rad = math.radians(deg_cw)
    c, s = math.cos(rad), math.sin(rad)
    rx, ry = pt[0] - pivot[0], pt[1] - pivot[1]
    return (pivot[0] + rx * c - ry * s + dx, pivot[1] + rx * s + ry * c + dy)


def _segment_dist(
    gx: np.ndarray, gy: np.ndarray, a: tuple[float, float], b: tuple[float, float]
) -> np.ndarray:
    """Euclidean distance from pixel grid ``(gx, gy)`` to line segment ``AB``."""
    abx, aby = b[0] - a[0], b[1] - a[1]
    denom = abx * abx + aby * aby
    if denom < 1e-6:
        return np.hypot(gx - a[0], gy - a[1])
    t = np.clip(((gx - a[0]) * abx + (gy - a[1]) * aby) / denom, 0.0, 1.0)
    px = a[0] + t * abx
    py = a[1] + t * aby
    return np.hypot(gx - px, gy - py)


def _convex_poly_dist(
    gx: np.ndarray, gy: np.ndarray, verts: list[tuple[float, float]]
) -> np.ndarray:
    """0 inside a convex polygon and Euclidean distance to nearest edge outside."""
    n = len(verts)
    min_d = np.full(gx.shape, np.inf, dtype=np.float32)
    all_pos = np.ones(gx.shape, dtype=bool)
    all_neg = np.ones(gx.shape, dtype=bool)
    for i in range(n):
        a = verts[i]
        b = verts[(i + 1) % n]
        d = _segment_dist(gx, gy, a, b)
        min_d = np.minimum(min_d, d)
        cross = (gx - a[0]) * (b[1] - a[1]) - (gy - a[1]) * (b[0] - a[0])
        all_pos &= cross >= 0.0
        all_neg &= cross <= 0.0
    inside = all_pos | all_neg
    return np.where(inside, 0.0, min_d)


def _cosine_falloff(val: np.ndarray, start: float, end: float) -> np.ndarray:
    """1.0 for ``val <= start``, smooth C1 cosine to 0.0 at ``val >= end``."""
    u = np.clip((val - start) / max(1e-6, end - start), 0.0, 1.0)
    return 0.5 * (1.0 + np.cos(np.pi * u))


def _bilinear_sample(arr: np.ndarray, src_x: np.ndarray, src_y: np.ndarray) -> np.ndarray:
    """Vectorized bilinear sampling with clamped borders (matching T195)."""
    h, w = arr.shape[:2]
    sx = np.clip(src_x, 0.0, w - 1.001)
    sy = np.clip(src_y, 0.0, h - 1.001)
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx = (sx - x0)[..., None]
    fy = (sy - y0)[..., None]
    top = arr[y0, x0] * (1.0 - fx) + arr[y0, x1] * fx
    bot = arr[y1, x0] * (1.0 - fx) + arr[y1, x1] * fx
    sampled = top * (1.0 - fy) + bot * fy
    return np.clip(np.rint(sampled), 0, 255).astype(np.uint8)


def _block_pivot(
    joints: dict[str, tuple[float, float]], size: tuple[int, int]
) -> tuple[float, float]:
    """Shield-raise pivot behind the kite shield derived from ``Rsho``/``Relb``."""
    w, h = size
    rsho = joints["Rsho"]
    relb = joints["Relb"]
    return (
        0.45 * rsho[0] + 0.55 * relb[0] + 0.015 * w,
        0.35 * rsho[1] + 0.65 * relb[1] + 0.030 * h,
    )


def warp_block_frame(
    image: Image.Image,
    joints: dict[str, tuple[float, float]],
    rot_deg: float,
    dx: float,
    dy: float,
    *,
    r_core: float = 4.0,
    r_outer: float = 34.0,
) -> Image.Image:
    """Localized C1 cosine-feathered shield-raise + shield-arm warp for ``block`` (T197).

    Holds ``w = 1.0`` across the full kite-shield polygon so the rigid shield lifts
    without bending, feathers smoothly into the starfield across ``r_core..r_outer``,
    and pins her bust, torso, face, and forward thigh to ``w = 0.0``.
    """
    if abs(rot_deg) < 1e-3 and abs(dx) < 1e-3 and abs(dy) < 1e-3:
        return image
    arr = np.asarray(image, dtype=np.float32)
    h, w = arr.shape[:2]
    sx_f, sy_f = w / 480.0, h / 640.0
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)

    pivot = _block_pivot(joints, (w, h))
    relb = joints["Relb"]
    rwr = joints["Rwr"]
    shield_dst = [
        _rotate_pt((vx * sx_f, vy * sy_f), pivot, rot_deg, dx * sx_f, dy * sy_f)
        for vx, vy in SHIELD_VERTS
    ]
    relb_dst = (relb[0] + dx * sx_f * 0.35, relb[1] + dy * sy_f * 0.35)
    rwr_dst = _rotate_pt(rwr, pivot, rot_deg, dx * sx_f, dy * sy_f)

    d_shield = _convex_poly_dist(gx, gy, shield_dst)
    d_arm = _segment_dist(gx, gy, relb_dst, rwr_dst)
    dist = np.minimum(d_shield, np.maximum(0.0, d_arm - 10.0 * sx_f))
    weight = _cosine_falloff(dist, r_core * sx_f, r_outer * sx_f)

    # Pin bust/torso/face rightward of the shield right corner (x >= 188 @ 480w).
    torso_pin = _cosine_falloff(gx, 180.0 * sx_f, 196.0 * sx_f)
    # Pin forward thigh below/right of shield lower-right edge (150,324) -> (46,464).
    thigh_proj = (gx - 150.0 * sx_f) * 0.80 + (gy - 324.0 * sy_f) * 0.60
    thigh_pin = _cosine_falloff(thigh_proj, 2.0 * sx_f, 16.0 * sx_f)
    weight = weight * torso_pin * thigh_pin

    theta = -np.deg2rad(rot_deg) * weight
    ct, st = np.cos(theta), np.sin(theta)
    px = gx - (pivot[0] + dx * sx_f * weight)
    py = gy - (pivot[1] + dy * sy_f * weight)
    src_x = pivot[0] + px * ct - py * st
    src_y = pivot[1] + px * st + py * ct
    return Image.fromarray(_bilinear_sample(arr, src_x, src_y), mode=image.mode)


def _background_guard(arr: np.ndarray, blur_px: float = 5.0) -> np.ndarray:
    """1 on cloak/sword/dark pixels, ramping to 0 on bright saturated orange (beams, lava, embers).

    The orange mask is dilated and Gaussian-softened so the warp weight reaches zero before the
    beam edge instead of dragging it. Skin (lower saturation) is not matched.
    """
    from PIL import ImageFilter  # PIL only: no scipy dependency

    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    orange = (r > 130) & (r > 1.7 * g) & (b < 0.45 * r)
    mask = Image.fromarray((orange * 255).astype(np.uint8), "L")
    mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(blur_px))
    soft = np.asarray(mask, dtype=np.float32) / 255.0
    return np.clip(1.0 - soft * 1.0, 0.0, 1.0).astype(np.float32)


def warp_advance_frame(
    image: Image.Image,
    joints: dict[str, tuple[float, float]],
    sword_key: tuple[float, float, float],
    cloak_key: tuple[float, float, float],
    *,
    tight: bool = False,
) -> Image.Image:
    """Localized dual-region inverse warp for ``advance`` (T197): sword arm + billowing cloak.

    Region A (viewer-left): right forearm + ornate sword (capsule from ``Relb -> Rwr -> tip``),
    pinned right of ``x = 152`` and above ``y = 216`` so bust/waist/legs stay untouched.
    Region B (viewer-right): trailing left hand + billowing burgundy cloak drape,
    pinned left of ``x = 304`` and above ``y = 224`` so torso/legs/upper diamond stay untouched.

    ``tight=True`` (``--tight-warp``): narrower sword/cloak feathers, a background guard that
    fades the displacement out where the source is bright orange beam/lava (so those are not
    dragged into bands), and a right pin that lets the cloak edge move a little.
    """
    s_rot, s_dx, s_dy = sword_key
    c_rot, c_dx, c_dy = cloak_key
    has_sword = abs(s_rot) >= 1e-3 or abs(s_dx) >= 1e-3 or abs(s_dy) >= 1e-3
    has_cloak = abs(c_rot) >= 1e-3 or abs(c_dx) >= 1e-3 or abs(c_dy) >= 1e-3
    if not has_sword and not has_cloak:
        return image

    arr = np.asarray(image, dtype=np.float32)
    h, w = arr.shape[:2]
    sx_f, sy_f = w / 480.0, h / 640.0
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)

    src_x = gx.copy()
    src_y = gy.copy()
    guard = _background_guard(arr) if tight else None
    s_core, s_outer = (14.0, 40.0) if tight else (14.0, 44.0)
    c_core, c_outer = (6.0, 26.0) if tight else (8.0, 44.0)
    c_pin = (12.0, 3.0) if tight else (22.0, 4.0)

    if has_sword:
        s_piv = joints["Relb"]
        rwr = joints["Rwr"]
        tip = (ADVANCE_BLADE_TIP[0] * sx_f, ADVANCE_BLADE_TIP[1] * sy_f)
        s_piv_dst = (s_piv[0] + s_dx * sx_f * 0.25, s_piv[1] + s_dy * sy_f * 0.25)
        rwr_dst = _rotate_pt(rwr, s_piv, s_rot, s_dx * sx_f, s_dy * sy_f)
        tip_dst = _rotate_pt(tip, s_piv, s_rot, s_dx * sx_f, s_dy * sy_f)
        d_fore = _segment_dist(gx, gy, s_piv_dst, rwr_dst)
        d_blade = _segment_dist(gx, gy, rwr_dst, tip_dst)
        w_s = _cosine_falloff(np.minimum(d_fore, d_blade), s_core * sx_f, s_outer * sx_f)
        # Pin waist/hip/thigh rightward and bust upward.
        w_s *= _cosine_falloff(gx, 138.0 * sx_f, 158.0 * sx_f)
        w_s *= _cosine_falloff(-gy, -234.0 * sy_f, -214.0 * sy_f)
        if guard is not None:
            # Keep the blade rigid where it crosses a beam: guard only acts in the feather.
            core = _cosine_falloff(np.minimum(d_fore, d_blade), 8.0 * sx_f, 14.0 * sx_f)
            w_s *= guard + (1.0 - guard) * core

        theta_s = -np.deg2rad(s_rot) * w_s
        ct_s, st_s = np.cos(theta_s), np.sin(theta_s)
        px_s = gx - (s_piv[0] + s_dx * sx_f * w_s)
        py_s = gy - (s_piv[1] + s_dy * sy_f * w_s)
        src_x += (s_piv[0] + px_s * ct_s - py_s * st_s) - gx
        src_y += (s_piv[1] + px_s * st_s + py_s * ct_s) - gy

    if has_cloak:
        c_piv = joints["Lelb"]
        lwr = joints["Lwr"]
        cloak_dst = [
            _rotate_pt((vx * sx_f, vy * sy_f), c_piv, c_rot, c_dx * sx_f, c_dy * sy_f)
            for vx, vy in ADVANCE_CLOAK_VERTS
        ]
        c_piv_dst = (c_piv[0] + c_dx * sx_f * 0.20, c_piv[1] + c_dy * sy_f * 0.20)
        lwr_dst = _rotate_pt(lwr, c_piv, c_rot, c_dx * sx_f, c_dy * sy_f)
        d_cloak = _convex_poly_dist(gx, gy, cloak_dst)
        d_hand = _segment_dist(gx, gy, c_piv_dst, lwr_dst)
        w_c = _cosine_falloff(
            np.minimum(d_cloak, np.maximum(0.0, d_hand - 10.0 * sx_f)),
            c_core * sx_f,
            c_outer * sx_f,
        )
        # Pin torso/legs/boots leftward, upper shoulder/diamond upward, and right frame edge.
        w_c *= _cosine_falloff(-gx, -314.0 * sx_f, -294.0 * sx_f)
        w_c *= _cosine_falloff(-gy, -242.0 * sy_f, -220.0 * sy_f)
        w_c *= _cosine_falloff(gx, (480.0 - c_pin[0]) * sx_f, (480.0 - c_pin[1]) * sx_f)
        if guard is not None:
            w_c *= 1.0 - 0.55 * (1.0 - guard)  # softer than the blade: avoids a scalloped edge

        theta_c = -np.deg2rad(c_rot) * w_c
        ct_c, st_c = np.cos(theta_c), np.sin(theta_c)
        px_c = gx - (c_piv[0] + c_dx * sx_f * w_c)
        py_c = gy - (c_piv[1] + c_dy * sy_f * w_c)
        src_x += (c_piv[0] + px_c * ct_c - py_c * st_c) - gx
        src_y += (c_piv[1] + px_c * st_c + py_c * ct_c) - gy

    return Image.fromarray(_bilinear_sample(arr, src_x, src_y), mode=image.mode)


def _cubic_pt(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    t: float,
) -> tuple[float, float]:
    u = 1.0 - t
    x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
    y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
    return (x, y)


def _draw_tapered_ribbon(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    max_half_w: float,
    fill: tuple[int, int, int, int],
    *,
    outline: tuple[int, int, int, int] | None = None,
    peak_t: float = 0.65,
) -> None:
    """Draw a razor-thin needle-tapered cel ribbon along ``pts``."""
    n = len(pts)
    if n < 3:
        return
    left_edge: list[tuple[float, float]] = []
    right_edge: list[tuple[float, float]] = []
    for i, (px, py) in enumerate(pts):
        t = i / (n - 1)
        if t <= peak_t:
            w_frac = math.sin((t / max(1e-6, peak_t)) * math.pi * 0.5) ** 1.35
        else:
            w_frac = math.cos(((t - peak_t) / max(1e-6, 1.0 - peak_t)) * math.pi * 0.5) ** 1.15
        hw = max_half_w * w_frac
        if i == 0:
            tx, ty = pts[1][0] - px, pts[1][1] - py
        elif i == n - 1:
            tx, ty = px - pts[i - 1][0], py - pts[i - 1][1]
        else:
            tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        mag = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / mag, tx / mag
        left_edge.append((px + nx * hw, py + ny * hw))
        right_edge.append((px - nx * hw, py - ny * hw))
    poly = left_edge + list(reversed(right_edge))
    draw.polygon(poly, fill=fill)
    if outline is not None:
        draw.line([*poly, poly[0]], fill=outline, width=max(1, SS // 2))


def _draw_star(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r_major: float,
    r_minor: float,
    waist: float,
    angle_deg: float,
    fill: tuple[int, int, int, int],
    *,
    outline: tuple[int, int, int, int] | None = None,
) -> None:
    """Crisp asymmetric 4-point cel spark/star."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    raw = [
        (r_major, 0.0),
        (waist, waist),
        (0.0, r_minor),
        (-waist, waist),
        (-r_major, 0.0),
        (-waist, -waist),
        (0.0, -r_minor),
        (waist, -waist),
    ]
    pts = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in raw]
    draw.polygon(pts, fill=fill)
    if outline is not None:
        draw.line([*pts, pts[0]], fill=outline, width=max(2, SS))


def _draw_spark_needle(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    half_w: float,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
) -> None:
    dx, dy = x1 - x0, y1 - y0
    mag = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / mag * half_w, dx / mag * half_w
    mx, my = x0 + dx * 0.72, y0 + dy * 0.72
    poly = [(x0, y0), (mx + nx, my + ny), (x1, y1), (mx - nx, my - ny)]
    draw.polygon(poly, fill=fill)
    if outline is not None:
        draw.line([*poly, poly[0]], fill=outline, width=max(1, SS // 2))


def _scale_poly(
    verts: tuple[tuple[float, float], ...] | list[tuple[float, float]],
    center: tuple[float, float],
    scale: float,
) -> list[tuple[float, float]]:
    cx, cy = center
    return [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in verts]


def _make_block_fx(
    size: tuple[int, int],
    *,
    warp_pivot_480: tuple[float, float] | None = None,
    swing_scale: float = 1.0,
) -> tuple[dict[int, Image.Image], dict[int, tuple[int, int]]]:
    """Build 4x-supersampled cel shield barrier flash & parry sparks for ``block``."""
    w, h = size
    sx, sy = (w / 480.0) * SS, (h / 640.0) * SS

    def xf(frame_idx: int, x: float, y: float) -> tuple[float, float]:
        if warp_pivot_480 is None:
            return (x, y)
        rot, dx, dy = scale_key(BLOCK_WARP_KEYS.get(frame_idx, (0.0, 0.0, 0.0)), swing_scale)
        return _rotate_pt((x, y), warp_pivot_480, rot, dx, dy)

    def pt(frame_idx: int, x: float, y: float) -> tuple[float, float]:
        tx, ty = xf(frame_idx, x, y)
        return (tx * sx, ty * sy)

    def scaled_ring(frame_idx: int, scale: float) -> list[tuple[float, float]]:
        return [pt(frame_idx, x, y) for x, y in _scale_poly(SHIELD_VERTS, SHIELD_CENTER, scale)]

    layers: dict[int, Image.Image] = {}

    # f03: anticipation glint sliding down the upper-right chamfer rim
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    p0, p1 = pt(3, 122, 134), pt(3, 188, 206)
    rim_pts_3 = [
        (p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1]))
        for t in (i / 16.0 for i in range(17))
    ]
    _draw_tapered_ribbon(d, rim_pts_3[:11], 2.5 * sx, (*COBALT_BRIGHT, 220))
    _draw_tapered_ribbon(d, rim_pts_3[:11], 1.2 * sx, (*WHITE, 245))
    gx, gy = pt(3, 145, 160)
    _draw_star(d, gx, gy, 16 * sx, 9 * sx, 2.4 * sx, 42, (*WHITE, 240), outline=(*INK, 220))
    layers[3] = hi.resize(size, Image.Resampling.LANCZOS)

    # f04: rim charge reaches upper-right corner + crisp upper barrier arc
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    p0, p1 = pt(4, 122, 134), pt(4, 188, 206)
    rim_pts_4 = [
        (p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1]))
        for t in (i / 16.0 for i in range(17))
    ]
    _draw_tapered_ribbon(d, rim_pts_4[4:], 3.2 * sx, (*COBALT_BRIGHT, 235), outline=(*INK, 200))
    _draw_tapered_ribbon(d, rim_pts_4[4:], 1.5 * sx, (*WHITE, 255))
    gx, gy = pt(4, 174, 191)
    _draw_star(d, gx, gy, 22 * sx, 12 * sx, 3.0 * sx, 42, (*IVORY, 250), outline=(*INK, 230))
    layers[4] = hi.resize(size, Image.Resampling.LANCZOS)

    # f05: sharp hexagonal cel barrier ring snapping around the raised shield + emerging parry cross
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    r1 = scaled_ring(5, 1.09)
    closed_r1 = [*r1, r1[0]]
    d.line(closed_r1, fill=(*INK, 235), width=round(7.5 * sx), joint="curve")
    d.line(closed_r1, fill=(*COBALT_MID, 240), width=round(5.2 * sx), joint="curve")
    d.line(closed_r1, fill=(*COBALT_BRIGHT, 245), width=round(3.0 * sx), joint="curve")
    d.line(closed_r1, fill=(*WHITE, 255), width=round(1.3 * sx), joint="curve")
    cx, cy = pt(5, 108, 258)
    _draw_star(
        d, cx, cy, 34 * sx, 16 * sx, 4.0 * sx, -22, (*COBALT_BRIGHT, 240), outline=(*INK, 220)
    )
    _draw_star(d, cx, cy, 24 * sx, 10 * sx, 2.5 * sx, -22, (*WHITE, 255))
    layers[5] = hi.resize(size, Image.Resampling.LANCZOS)

    # f06: peak shield parry spark + broken hexagonal shock-arcs + directional steel/gold sparks
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    r2 = scaled_ring(6, 1.24)
    for seg in ([r2[5], r2[0], r2[1]], [r2[1], r2[2]], [r2[3], r2[4]]):
        d.line(seg, fill=(*INK, 220), width=round(6.0 * sx), joint="curve")
        d.line(seg, fill=(*COBALT_BRIGHT, 240), width=round(3.4 * sx), joint="curve")
        d.line(seg, fill=(*WHITE, 250), width=round(1.4 * sx), joint="curve")
    cx, cy = pt(6, 108, 258)
    _draw_star(
        d, cx, cy, 74 * sx, 38 * sx, 7.0 * sx, -26, (*COBALT_BRIGHT, 240), outline=(*INK, 230)
    )
    _draw_star(
        d, cx, cy, 52 * sx, 22 * sx, 5.0 * sx, 18, (*MUSTARD_LIGHT, 245), outline=(*INK, 210)
    )
    _draw_star(d, cx, cy, 44 * sx, 18 * sx, 3.6 * sx, -26, (*WHITE, 255))
    sparks = [
        ((118, 236), (176, 174), 2.4, MUSTARD_LIGHT),
        ((130, 254), (206, 232), 2.2, WHITE),
        ((126, 282), (194, 316), 2.0, COBALT_BRIGHT),
        ((88, 234), (40, 172), 2.2, WHITE),
        ((82, 266), (18, 268), 2.0, COBALT_BRIGHT),
        ((90, 294), (36, 354), 2.2, MUSTARD_LIGHT),
        ((114, 218), (138, 132), 1.8, WHITE),
    ]
    for (x0, y0), (x1, y1), hw, col in sparks:
        _draw_spark_needle(d, *pt(6, x0, y0), *pt(6, x1, y1), hw * sx, (*col, 250), (*INK, 210))
    layers[6] = hi.resize(size, Image.Resampling.LANCZOS)

    # f07: crisp fading spark wake + outer shock shards dissipating cleanly
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    r3 = scaled_ring(7, 1.38)
    for seg in ([r3[0], r3[1]], [r3[4], r3[5]]):
        d.line(seg, fill=(*COBALT_BRIGHT, 180), width=round(2.4 * sx), joint="curve")
        d.line(seg, fill=(*WHITE, 210), width=round(1.0 * sx), joint="curve")
    wake_sparks = [
        ((164, 186), (204, 146), 1.7, MUSTARD_LIGHT),
        ((188, 236), (234, 224), 1.6, WHITE),
        ((176, 308), (218, 330), 1.5, COBALT_BRIGHT),
        ((52, 188), (20, 148), 1.6, WHITE),
        ((46, 342), (16, 378), 1.5, MUSTARD_LIGHT),
    ]
    for (x0, y0), (x1, y1), hw, col in wake_sparks:
        _draw_spark_needle(d, *pt(7, x0, y0), *pt(7, x1, y1), hw * sx, (*col, 225), (*INK, 180))
    layers[7] = hi.resize(size, Image.Resampling.LANCZOS)

    shake = {6: (3, 1), 7: (-1, 0)}
    return layers, shake


def _bezier_samples(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    t_start: float,
    t_end: float,
    steps: int = 36,
) -> list[tuple[float, float]]:
    return [
        _cubic_pt(p0, p1, p2, p3, t_start + (t_end - t_start) * (i / (steps - 1)))
        for i in range(steps)
    ]


def _draw_sweep_ribbon(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    scale_px: float,
    outer_w: float,
    core_w: float,
    rim_col: tuple[int, int, int],
    *,
    alpha: int = 245,
) -> None:
    """Multi-layered cel speed ribbon: hairline ink -> crimson/plum edge -> gold/ivory hot core."""
    _draw_tapered_ribbon(draw, pts, (outer_w + 1.4) * scale_px, (*INK, min(255, alpha)))
    _draw_tapered_ribbon(draw, pts, outer_w * scale_px, (*rim_col, alpha))
    _draw_tapered_ribbon(draw, pts, (outer_w * 0.62) * scale_px, (*MUSTARD_LIGHT, alpha))
    _draw_tapered_ribbon(draw, pts, core_w * scale_px, (*IVORY, min(255, alpha + 10)))


def _make_advance_fx(
    size: tuple[int, int],
    *,
    sword_pivot_480: tuple[float, float] | None = None,
    swing_scale: float = 1.0,
    fx_scale: float = 1.0,
) -> tuple[dict[int, Image.Image], dict[int, tuple[int, int]]]:
    """Build 4x-supersampled cel cloak-sweep Bezier trails & ember sparks for ``advance``."""
    w, h = size
    sx, sy = (w / 480.0) * SS, (h / 640.0) * SS

    def pt(x: float, y: float) -> tuple[float, float]:
        return (x * sx, y * sy)

    def sword_pt(frame_idx: int, x: float, y: float) -> tuple[float, float]:
        if sword_pivot_480 is None:
            return pt(x, y)
        rot, dx, dy = scale_key(
            ADVANCE_SWORD_WARP_KEYS.get(frame_idx, (0.0, 0.0, 0.0)), swing_scale
        )
        tx, ty = _rotate_pt((x, y), sword_pivot_480, rot, dx, dy)
        return (tx * sx, ty * sy)

    fs = fx_scale

    def ribbon(d, arc, t0, t1, steps, outer, core, col, alpha):  # noqa: ANN001
        """Sweep ribbon whose length (t span) and widths shrink with ``fx_scale``."""
        t1 = t0 + (t1 - t0) * fs
        w_o = max(1.2, outer * fs) if fs != 1.0 else outer
        w_c = max(0.6, core * fs) if fs != 1.0 else core
        _draw_sweep_ribbon(
            d, _bezier_samples(*arc, t0, t1, steps=steps), sx, w_o, w_c, col, alpha=alpha
        )

    upper_arc = (pt(472, 336), pt(342, 412), pt(186, 444), pt(12, 396))
    lower_arc = (pt(456, 496), pt(312, 558), pt(158, 554), pt(14, 494))

    layers: dict[int, Image.Image] = {}

    # f03: anticipation — warm crossguard glint + first speed wisp off trailing cloak hem
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    gx, gy = sword_pt(3, *ADVANCE_CROSSGUARD)
    _draw_star(d, gx, gy, 15 * sx * fs, 8 * sx * fs, 2.2 * sx, -18, (*MUSTARD_LIGHT, 235), outline=(*INK, 200)
    )
    _draw_star(d, gx, gy, 9 * sx * fs, 4.5 * sx * fs, 1.4 * sx, -18, (*WHITE, 250))
    wisp = _bezier_samples(*upper_arc, 0.0, 0.28, steps=20)
    _draw_sweep_ribbon(d, wisp, sx, 3.2, 1.1, CRIMSON, alpha=210)
    layers[3] = hi.resize(size, Image.Resampling.LANCZOS)

    # f04: anticipation gathers along trailing cloak edge & lower hem
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    gx, gy = sword_pt(4, *ADVANCE_CROSSGUARD)
    _draw_star(d, gx, gy, 21 * sx * fs, 11 * sx * fs, 2.8 * sx, -18, (*IVORY, 245), outline=(*INK, 220))
    ribbon(d, upper_arc, 0.04, 0.44, 24, 4.4, 1.6, CRIMSON, 230)
    ribbon(d, lower_arc, 0.0, 0.36, 24, 3.6, 1.2, PLUM_LIGHT, 215)
    layers[4] = hi.resize(size, Image.Resampling.LANCZOS)

    # f05: sweep launch — razor-thin crimson/gold Bezier cloak trails whip forward
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    ribbon(d, upper_arc, 0.14, 0.78, 36, 6.2, 2.3, CRIMSON, 248)
    ribbon(d, lower_arc, 0.10, 0.72, 36, 5.2, 1.9, CRIMSON, 240)
    u_sub = (pt(448, 366), pt(332, 434), pt(186, 462), pt(26, 418))
    ribbon(d, u_sub, 0.18, 0.72, 24, 2.4, 0.9, MUSTARD_BASE, 220)
    layers[5] = hi.resize(size, Image.Resampling.LANCZOS)

    # f06: peak forward rush + (-3, 0) camera punch + tracked blade edge streak + ember sparks
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    ribbon(d, upper_arc, 0.30, 0.98, 36, 7.2, 2.8, CRIMSON, 255)
    ribbon(d, lower_arc, 0.26, 0.96, 36, 6.0, 2.2, CRIMSON, 250)
    blade_arc = (
        sword_pt(6, 130, 326),
        sword_pt(6, 94, 412),
        sword_pt(6, 54, 492),
        sword_pt(6, 10, 568),
    )
    ribbon(d, blade_arc, 0.12, 0.96, 28, 3.4, 1.4, MUSTARD_BASE, 240)
    bx, by = sword_pt(6, 30, 530)
    _draw_star(d, bx, by, 30 * sx * fs, 14 * sx * fs, 3.4 * sx, -64, (*MUSTARD_LIGHT, 250), outline=(*INK, 220)
    )
    _draw_star(d, bx, by, 18 * sx * fs, 7 * sx * fs, 2.0 * sx, -64, (*WHITE, 255))
    embers = [
        ((355, 396), (275, 416), 2.0, MUSTARD_LIGHT),
        ((240, 428), (156, 430), 2.2, WHITE),
        ((310, 540), (225, 548), 2.0, CRIMSON),
        ((180, 544), (96, 526), 2.2, MUSTARD_LIGHT),
        ((120, 412), (48, 396), 1.8, WHITE),
        ((410, 476), (340, 502), 1.8, MUSTARD_LIGHT),
    ]
    for (x0, y0), (x1, y1), hw, col in embers:
        _draw_spark_needle(
            d, *pt(x0, y0), *pt(x0 + (x1 - x0) * fs, y0 + (y1 - y0) * fs), hw * sx, (*col, 245), (*INK, 200))
    layers[6] = hi.resize(size, Image.Resampling.LANCZOS)

    # f07: decelerating needle-thin wake exiting viewer-left + trailing sparks
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    ribbon(d, upper_arc, 0.58, 1.0, 24, 3.6, 1.3, CRIMSON, 215)
    ribbon(d, lower_arc, 0.56, 1.0, 24, 3.0, 1.1, PLUM_LIGHT, 205)
    wake = [
        ((176, 428), (104, 418), 1.5, MUSTARD_LIGHT),
        ((118, 528), (52, 508), 1.5, WHITE),
        ((254, 416), (192, 426), 1.4, CRIMSON),
        ((210, 542), (144, 536), 1.4, MUSTARD_LIGHT),
    ]
    for (x0, y0), (x1, y1), hw, col in wake:
        _draw_spark_needle(
            d, *pt(x0, y0), *pt(x0 + (x1 - x0) * fs, y0 + (y1 - y0) * fs), hw * sx, (*col, 220), (*INK, 175))
    layers[7] = hi.resize(size, Image.Resampling.LANCZOS)

    shake = {6: (-3, 0), 7: (1, 0)}
    return layers, shake


def blend_trail(frame: Image.Image, ghost: Image.Image, amount: float) -> Image.Image:
    """Short temporal trail: mix the previous frame's pose in, only where the pose moved.

    ``amount`` (0..1) is the peak ghost opacity; the mask is the softened per-pixel difference,
    so static pixels (and the pinned body) stay bit-identical and nothing is stretched.
    """
    from PIL import ImageFilter

    a = np.asarray(frame, dtype=np.float32)
    g = np.asarray(ghost, dtype=np.float32)
    diff = np.abs(a[..., :3] - g[..., :3]).max(axis=2)
    m = Image.fromarray(np.clip(diff * 6.0, 0, 255).astype(np.uint8), "L")
    m = m.filter(ImageFilter.GaussianBlur(1.0))
    mk = (np.asarray(m, dtype=np.float32) / 255.0 * amount)[..., None]
    out = a * (1.0 - mk) + g * mk
    out[..., 3] = a[..., 3]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode=frame.mode)


def build_roster_crops(
    frame_paths: list[Path],
    out_path: Path,
    *,
    crop_box: tuple[int, int, int, int],
    labels: dict[int, str],
    sel: list[int] | None = None,
) -> Path:
    """Save 100% native-pixel crops (4x2 grid) of key FX/warp frames for visual QA."""
    chosen = sel if sel is not None else [0, 3, 4, 5, 6, 7, 8, len(frame_paths) - 1]
    cw, ch = crop_box[2] - crop_box[0], crop_box[3] - crop_box[1]
    hdr = 22
    sheet = Image.new("RGB", (4 * cw, 2 * (ch + hdr)), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for i, f_idx in enumerate(chosen):
        with Image.open(frame_paths[f_idx]) as im:
            crop = im.crop(crop_box)
        x = (i % 4) * cw
        y = (i // 4) * (ch + hdr)
        sheet.paste(crop, (x, y + hdr))
        draw.text((x + 8, y + 4), labels[f_idx], fill=(240, 240, 245))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def compose_roster_fx(
    kind: str,
    idle_ogv: Path,
    out_ogv: Path,
    *,
    frames_count: int = 16,
    fps: float = 16.0,
    warp: bool = False,
    joints_path: Path | None = None,
    crops_out: Path | None = None,
    swing_scale: float = 1.0,
    fx_scale: float = 1.0,
    tight_warp: bool = False,
    trail: float = 0.0,
    cloak_scale: float | None = None,
) -> Path:
    """Decode idle frames, optionally warp shield/cloak/arm, composite cel FX, encode OGV."""
    out_ogv.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"rp_fx_{kind}_") as tmp:
        tmp_path = Path(tmp)
        src_paths = fx_over_idle.decode_frames(idle_ogv, tmp_path / "src", frames_count)
        comp_dir = tmp_path / "comp"
        comp_dir.mkdir(parents=True, exist_ok=True)
        with Image.open(src_paths[0]) as probe:
            frame_size = probe.size

        joints: dict[str, tuple[float, float]] | None = None
        if warp:
            jp = joints_path or (
                DEFAULT_BLOCK_JOINTS if kind == "block" else DEFAULT_ADVANCE_JOINTS
            )
            joints = load_joints(jp, frame_size)

        last = frames_count - 1
        c_scale = swing_scale if cloak_scale is None else cloak_scale
        if kind == "block":
            piv_480: tuple[float, float] | None = None
            if warp and joints is not None:
                p = _block_pivot(joints, frame_size)
                piv_480 = (p[0] * (480.0 / frame_size[0]), p[1] * (640.0 / frame_size[1]))
            fx_layers, shake = _make_block_fx(
                frame_size, warp_pivot_480=piv_480, swing_scale=swing_scale
            )
            crop_box = (0, 100, 360, 480)
            sel = [0, 4, 5, 6, 7, 8, 10, last] if warp else [0, 3, 4, 5, 6, 7, 8, last]
            labels = {
                0: "f00 rest idle (warp)" if warp else "f00 rest idle",
                3: "f03 rim glint",
                4: "f04 dip + rim charge" if warp else "f04 rim charge",
                5: "f05 raise + barrier" if warp else "f05 barrier snap",
                6: "f06 brace + parry" if warp else "f06 parry spark",
                7: "f07 settle + wake" if warp else "f07 spark wake",
                8: "f08 recovery" if warp else "f08 clean settle",
                10: "f10 late recovery",
                last: f"f{last:02d} idle end",
            }
        elif kind == "advance":
            s_piv_480: tuple[float, float] | None = None
            if warp and joints is not None:
                sp = joints["Relb"]
                s_piv_480 = (sp[0] * (480.0 / frame_size[0]), sp[1] * (640.0 / frame_size[1]))
            fx_layers, shake = _make_advance_fx(
                frame_size,
                sword_pivot_480=s_piv_480,
                swing_scale=swing_scale,
                fx_scale=fx_scale,
            )
            crop_box = (0, 220, 480, 620)
            sel = [0, 4, 5, 6, 7, 8, 10, last] if warp else [0, 3, 4, 5, 6, 7, 8, last]
            labels = {
                0: "f00 rest idle (warp)" if warp else "f00 rest idle",
                3: "f03 guard glint",
                4: "f04 coil + wisps" if warp else "f04 cloak wisps",
                5: "f05 sweep launch",
                6: "f06 surge + cloak whip" if warp else "f06 peak rush",
                7: "f07 follow + wake" if warp else "f07 trail wake",
                8: "f08 recovery" if warp else "f08 clean settle",
                10: "f10 late recovery",
                last: f"f{last:02d} idle end",
            }
        else:
            raise ValueError(f"unsupported kind: {kind!r} (expected 'block' or 'advance')")

        rendered: list[Path] = []
        for idx, src_path in enumerate(src_paths):
            with Image.open(src_path) as base_im:
                frame = base_im.convert("RGBA")
            if warp and joints is not None:
                if kind == "block":
                    rot, dx_w, dy_w = scale_key(
                        BLOCK_WARP_KEYS.get(idx, (0.0, 0.0, 0.0)), swing_scale
                    )
                    frame = warp_block_frame(frame, joints, rot, dx_w, dy_w)
                else:
                    s_key = scale_key(
                        ADVANCE_SWORD_WARP_KEYS.get(idx, (0.0, 0.0, 0.0)), swing_scale
                    )
                    c_key = scale_key(
                        ADVANCE_CLOAK_WARP_KEYS.get(idx, (0.0, 0.0, 0.0)), c_scale
                    )
                    base_frame = frame
                    frame = warp_advance_frame(frame, joints, s_key, c_key, tight=tight_warp)
                    if trail > 0.0 and idx >= 1 and tight_warp:
                        prev_s = scale_key(
                            ADVANCE_SWORD_WARP_KEYS.get(idx - 1, (0.0, 0.0, 0.0)), swing_scale
                        )
                        prev_c = scale_key(
                            ADVANCE_CLOAK_WARP_KEYS.get(idx - 1, (0.0, 0.0, 0.0)), c_scale
                        )
                        ghost = warp_advance_frame(base_frame, joints, prev_s, prev_c, tight=True)
                        frame = blend_trail(frame, ghost, trail)
            dx, dy = shake.get(idx, (0, 0))
            if dx or dy:
                frame = fx_over_idle.shift_clamp(frame, dx, dy)
            if idx in fx_layers:
                frame.alpha_composite(fx_layers[idx])
            out_frame = comp_dir / f"frame_{idx:04d}.png"
            frame.convert("RGB").save(out_frame)
            rendered.append(out_frame)

        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on PATH")
        cmd = [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-framerate",
            f"{fps:g}",
            "-i",
            str(comp_dir / "frame_%04d.png"),
            "-c:v",
            "libtheora",
            "-q:v",
            str(ogv_encode.DEFAULT_QUALITY),
            "-an",
            str(out_ogv),
        ]
        subprocess.run(cmd, check=True)

        if crops_out is not None:
            build_roster_crops(rendered, crops_out, crop_box=crop_box, labels=labels, sel=sel)
    return out_ogv


def _resolve_idle(path: Path) -> Path:
    if path.is_file():
        return path
    # Support running from an isolated git worktree whose temp/ lacks renders from main checkout.
    main_candidate = REPO_ROOT.parent / "Project-Rogue-Play" / path
    if main_candidate.is_file():
        return main_candidate
    main_worktree = REPO_ROOT.parent.parent / "Project-Rogue-Play" / path
    if main_worktree.is_file():
        return main_worktree
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Composite cel FX (and optional T197 warp) over block and advance idle takes"
    )
    parser.add_argument(
        "--only",
        choices=("block", "advance", "all"),
        default="all",
        help="Render block, advance, or both (default: all)",
    )
    parser.add_argument(
        "--warp",
        action="store_true",
        help="Apply T197 localized shield-raise / cloak-sweep + sword-arm warp synced to FX",
    )
    parser.add_argument(
        "--swing-scale",
        type=float,
        default=1.0,
        help="Multiply the --warp rot/dx/dy keyframes for block and advance (default 1.0)",
    )
    parser.add_argument(
        "--fx-scale",
        type=float,
        default=1.0,
        help="Shrink/shorten the advance effects (ribbon length+width, stars, embers); 1.0 = as is",
    )
    parser.add_argument(
        "--cloak-scale",
        type=float,
        default=None,
        help="advance: swing scale for the cloak/left hand only (default: same as --swing-scale)",
    )
    parser.add_argument(
        "--tight-warp",
        action="store_true",
        help="advance: narrower feathers, orange-background guard, freer right cloak edge",
    )
    parser.add_argument(
        "--trail",
        type=float,
        default=0.0,
        help="advance with --tight-warp: peak opacity (0..1) of a one-frame-back pose trail",
    )
    parser.add_argument("--block-idle", type=Path, default=DEFAULT_BLOCK_IDLE)
    parser.add_argument("--advance-idle", type=Path, default=DEFAULT_ADVANCE_IDLE)
    parser.add_argument("--block-joints", type=Path, default=DEFAULT_BLOCK_JOINTS)
    parser.add_argument("--advance-joints", type=Path, default=DEFAULT_ADVANCE_JOINTS)
    parser.add_argument("--block-out", type=Path, default=None)
    parser.add_argument("--advance-out", type=Path, default=None)
    parser.add_argument("--block-crops", type=Path, default=None)
    parser.add_argument("--advance-crops", type=Path, default=None)
    parser.add_argument("--frames", type=int, default=16)
    parser.add_argument("--fps", type=float, default=16.0)
    args = parser.parse_args(argv)

    block_out = args.block_out or (DEFAULT_BLOCK_WARP_OUT if args.warp else DEFAULT_BLOCK_OUT)
    advance_out = args.advance_out or (
        DEFAULT_ADVANCE_WARP_OUT if args.warp else DEFAULT_ADVANCE_OUT
    )
    block_crops = args.block_crops or (
        DEFAULT_BLOCK_WARP_CROPS if args.warp else DEFAULT_BLOCK_CROPS
    )
    advance_crops = args.advance_crops or (
        DEFAULT_ADVANCE_WARP_CROPS if args.warp else DEFAULT_ADVANCE_CROPS
    )

    if args.only in ("block", "all"):
        out_b = compose_roster_fx(
            "block",
            _resolve_idle(args.block_idle),
            block_out,
            frames_count=args.frames,
            fps=args.fps,
            warp=args.warp,
            joints_path=args.block_joints,
            crops_out=block_crops,
            swing_scale=args.swing_scale,
        )
        print(f"fx-over-idle-roster: wrote {out_b}")
    if args.only in ("advance", "all"):
        out_a = compose_roster_fx(
            "advance",
            _resolve_idle(args.advance_idle),
            advance_out,
            frames_count=args.frames,
            fps=args.fps,
            warp=args.warp,
            joints_path=args.advance_joints,
            crops_out=advance_crops,
            swing_scale=args.swing_scale,
            fx_scale=args.fx_scale,
            tight_warp=args.tight_warp,
            trail=args.trail,
            cloak_scale=args.cloak_scale,
        )
        print(f"fx-over-idle-roster: wrote {out_a}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
