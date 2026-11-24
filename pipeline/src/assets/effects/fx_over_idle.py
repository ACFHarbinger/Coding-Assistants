#!/usr/bin/env python3
"""Composite cel smear arcs + impact flash over a kept idle `.ogv` (T175 / T185 / T195).

Produces an ~1 s Ogg Theora combat-attack clip on CPU (Pillow + NumPy +
ffmpeg/ogv_encode), using the owner-kept idle clip as a clean base and
compositing RGBA FX overlays from ``fx/`` timed across the strike beat.

With ``--warp-arm`` (T195), applies a smooth localized inverse warp strictly to
the dagger-arm capsule (forearm + hand + dagger, mask derived from the lock's
OpenPose-18 joints) with an eased coil -> slash -> recover motion synchronized
to the slash FX while keeping the rest of the body from the idle take.

CPU only. No GPU, no Godot scene edits.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

COMFY_DIR = _paths.COMFY_DATA_DIR
if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))

import ogv_encode  # noqa: E402

DEFAULT_IDLE = Path("game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv")
DEFAULT_FX_DIR = Path("game/art/concepts/cards/measured_cut-rig/fx")
DEFAULT_JOINTS = Path("game/tools/art/comfyui/clips/motions/measured_cut-locked.joints.json")
DEFAULT_OUT = Path("temp/renders/clips/measured-cut/measured-cut_attack-fx_idle-alert_seed7.ogv")
DEFAULT_WARP_OUT = Path(
    "temp/renders/clips/measured-cut/measured-cut_attack-warp_idle-alert_seed7.ogv"
)

# 16 frames @ 16 fps = 1.00 s attack beat:
#   f00..f04: poised idle anticipation (f03..f04 subtle steel glint on blade)
#   f05..f07: 3-frame razor-thin Bezier slash crescent (fx_smear_01..03)
#   f08:      tangent-aligned impact slash-cross + subtle (-3, +2) camera punch
#   f09:      clean recoil settle (+1, -1) with zero ghost echo
#   f10..f15: clean living idle follow-through
DEFAULT_TIMELINE: dict[int, tuple[str, float]] = {
    5: ("fx_smear_01.png", 1.0),
    6: ("fx_smear_02.png", 1.0),
    7: ("fx_smear_03.png", 1.0),
    8: ("fx_impact_flash.png", 1.0),
}

DEFAULT_SHAKE: dict[int, tuple[int, int]] = {
    8: (-3, 2),
    9: (1, -1),
}

# T195 eased forearm+hand+dagger swing synced to f03..f08 slash (deg CW, dx, dy @ 480x640).
# Positive degrees lift the viewer-left-pointing dagger UP (coil); negative swings DOWN (slash).
DEFAULT_ARM_WARP_KEYS: dict[int, tuple[float, float, float]] = {
    0: (0.0, 0.0, 0.0),
    1: (0.0, 0.0, 0.0),
    2: (0.0, 0.0, 0.0),
    3: (5.5, 1.5, -3.0),
    4: (9.5, 2.5, -5.5),
    5: (1.0, -0.5, -0.5),
    6: (-10.0, -2.5, 6.0),
    7: (-14.0, -3.5, 8.5),
    8: (-15.5, -4.0, 9.5),
    9: (-12.5, -3.0, 7.5),
    10: (-8.0, -2.0, 5.0),
    11: (-4.5, -1.0, 2.5),
    12: (-2.0, -0.5, 1.0),
    13: (-0.5, 0.0, 0.0),
    14: (0.0, 0.0, 0.0),
    15: (0.0, 0.0, 0.0),
}


def scale_swing_key(
    key: tuple[float, float, float], swing_scale: float = 1.0
) -> tuple[float, float, float]:
    """Scale one (deg, dx, dy) warp key by ``swing_scale`` (1.0 = unchanged)."""
    return (key[0] * swing_scale, key[1] * swing_scale, key[2] * swing_scale)


def swing_falloff(swing_scale: float = 1.0) -> tuple[float, float]:
    """(r_core, r_outer) for a swing scale; widened gently so a bigger swing keeps a smooth feather.

    Scale 1.0 returns the original (18, 44). The outer radius grows 12 px per +1.0 of scale
    (capped), which keeps the feather slope near the old one without reaching far into the shoji.
    """
    extra = max(0.0, swing_scale - 1.0)
    return 18.0 + 2.0 * extra, 44.0 + 12.0 * min(extra, 2.0)


def decode_frames(clip: Path, out_dir: Path, max_frames: int) -> list[Path]:
    """Decode the first ``max_frames`` frames of ``clip`` to PNGs via ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH")
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = out_dir / "src_%04d.png"
    cmd = [
        ffmpeg,
        "-y",
        "-v",
        "error",
        "-i",
        str(clip),
        "-frames:v",
        str(max_frames),
        "-start_number",
        "0",
        str(pattern),
    ]
    subprocess.run(cmd, check=True)
    frames = sorted(out_dir.glob("src_*.png"))
    if len(frames) < max_frames:
        raise RuntimeError(f"decoded only {len(frames)} frames from {clip} (needed {max_frames})")
    return frames


def shift_clamp(image: Image.Image, dx: int, dy: int) -> Image.Image:
    """Shift an RGB/RGBA image by (dx, dy) clamping border pixels so no black edges appear."""
    if dx == 0 and dy == 0:
        return image
    w, h = image.size
    out = image.copy()
    shifted = ImageChops.offset(image, dx, dy)
    out.paste(shifted, (0, 0))
    if dx < 0:
        strip = image.crop((w - 1, 0, w, h)).resize((-dx, h), Image.Resampling.NEAREST)
        out.paste(strip, (w + dx, 0))
    elif dx > 0:
        strip = image.crop((0, 0, 1, h)).resize((dx, h), Image.Resampling.NEAREST)
        out.paste(strip, (0, 0))
    if dy < 0:
        strip = out.crop((0, h - 1, w, h)).resize((w, -dy), Image.Resampling.NEAREST)
        out.paste(strip, (0, h + dy))
    elif dy > 0:
        strip = out.crop((0, 0, w, 1)).resize((w, dy), Image.Resampling.NEAREST)
        out.paste(strip, (0, 0))
    return out


def scale_alpha(overlay: Image.Image, factor: float) -> Image.Image:
    """Scale the alpha channel of an RGBA overlay by ``factor`` in [0, 1]."""
    if factor >= 0.999:
        return overlay
    r, g, b, a = overlay.split()
    a = a.point(lambda v: max(0, min(255, round(v * factor))))
    return Image.merge("RGBA", (r, g, b, a))


def draw_blade_glint(
    size: tuple[int, int], *, cx: int, cy: int, radius: int, alpha: int
) -> Image.Image:
    """Small crisp cel 4-point steel glint on the poised dagger edge (anticipation)."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    r_long = radius
    r_short = max(4, round(radius * 0.55))
    w = max(2, round(radius * 0.18))
    pts = [
        (cx, cy - r_long),
        (cx + w, cy - w),
        (cx + r_short, cy),
        (cx + w, cy + w),
        (cx, cy + r_long),
        (cx - w, cy + w),
        (cx - r_short, cy),
        (cx - w, cy - w),
    ]
    draw.polygon(pts, fill=(255, 250, 238, alpha), outline=(30, 24, 36, min(255, alpha)))
    return layer


def load_arm_geometry(
    joints_path: Path, frame_size: tuple[int, int]
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Derive (elbow_pivot, wrist, blade_tip) in frame pixels from ``rp-still-joints@1``."""
    data = json.loads(joints_path.read_text(encoding="utf-8"))
    joints = data["joints"]
    w, h = frame_size
    rsho = (joints["Rsho"][0] * w, joints["Rsho"][1] * h)
    relb = (joints["Relb"][0] * w, joints["Relb"][1] * h)
    rwr = (joints["Rwr"][0] * w, joints["Rwr"][1] * h)
    # Idle alert frame shifts the extended forearm slightly inward/up vs the lock still.
    elbow = (
        0.45 * rsho[0] + 0.55 * relb[0] - 0.052 * w,
        0.35 * rsho[1] + 0.65 * relb[1] - 0.008 * h,
    )
    wrist = (rwr[0] - 0.014 * w, rwr[1] - 0.020 * h)
    # Extend past wrist along forearm direction to enclose the steel blade tip.
    vx, vy = wrist[0] - elbow[0], wrist[1] - elbow[1]
    mag = math.hypot(vx, vy) or 1.0
    blade_len = 0.132 * w
    tip = (wrist[0] + (vx / mag) * blade_len, wrist[1] + (vy / mag) * blade_len)
    return elbow, wrist, tip


def _segment_dist(
    gx: np.ndarray, gy: np.ndarray, a: tuple[float, float], b: tuple[float, float]
) -> np.ndarray:
    """Euclidean distance from grid (gx, gy) to segment AB."""
    abx, aby = b[0] - a[0], b[1] - a[1]
    denom = abx * abx + aby * aby
    if denom < 1e-6:
        return np.hypot(gx - a[0], gy - a[1])
    t = np.clip(((gx - a[0]) * abx + (gy - a[1]) * aby) / denom, 0.0, 1.0)
    px = a[0] + t * abx
    py = a[1] + t * aby
    return np.hypot(gx - px, gy - py)


def _rotate_pt(
    pt: tuple[float, float], pivot: tuple[float, float], deg_cw: float, dx: float, dy: float
) -> tuple[float, float]:
    rad = math.radians(deg_cw)
    c, s = math.cos(rad), math.sin(rad)
    rx, ry = pt[0] - pivot[0], pt[1] - pivot[1]
    return (pivot[0] + rx * c - ry * s + dx, pivot[1] + rx * s + ry * c + dy)


def warp_arm_frame(
    image: Image.Image,
    elbow: tuple[float, float],
    wrist: tuple[float, float],
    tip: tuple[float, float],
    rot_deg: float,
    dx: float,
    dy: float,
    *,
    r_core: float = 18.0,
    r_outer: float = 44.0,
) -> Image.Image:
    """Smooth localized inverse warp of only the forearm+hand+dagger region (T195).

    The hand and dagger sit inside ``r_core`` (``w = 1.0``) so the steel blade
    moves rigidly without bending; ``w`` ramps smoothly via C1 cosine falloff to
    ``0.0`` at ``r_outer`` and at the shoulder boundary so the torso, face, and
    rest of the idle frame remain pixel-identical.
    """
    if abs(rot_deg) < 1e-3 and abs(dx) < 1e-3 and abs(dy) < 1e-3:
        return image
    arr = np.asarray(image, dtype=np.float32)
    h, w = arr.shape[:2]
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)

    # Evaluate destination capsule so the moved hand/blade stays 100% rigid (w=1.0).
    wrist_dst = _rotate_pt(wrist, elbow, rot_deg, dx, dy)
    tip_dst = _rotate_pt(tip, elbow, rot_deg, dx, dy)
    elbow_dst = (elbow[0] + dx * 0.25, elbow[1] + dy * 0.25)

    d_fore = _segment_dist(gx, gy, elbow_dst, wrist_dst)
    d_blade = _segment_dist(gx, gy, wrist_dst, tip_dst)
    dist = np.minimum(d_fore, d_blade)

    # Smooth cosine radial falloff: 1 inside r_core, 0 outside r_outer.
    u = np.clip((dist - r_core) / max(1.0, r_outer - r_core), 0.0, 1.0)
    weight = 0.5 * (1.0 + np.cos(np.pi * u))

    # Pin shoulder/torso side (x >= elbow_x + 12) smoothly to 0 so chest/face never flex.
    pin_start = elbow[0] - 10.0
    pin_end = elbow[0] + 14.0
    v = np.clip((gx - pin_start) / max(1.0, pin_end - pin_start), 0.0, 1.0)
    pin = 0.5 * (1.0 + np.cos(np.pi * v))
    weight = weight * pin

    # Inverse-map each destination pixel back into source idle coordinates.
    theta = -np.deg2rad(rot_deg) * weight
    ct = np.cos(theta)
    st = np.sin(theta)
    px = gx - (elbow[0] + dx * weight)
    py = gy - (elbow[1] + dy * weight)
    src_x = elbow[0] + px * ct - py * st
    src_y = elbow[1] + px * st + py * ct

    # Vectorized bilinear sampling with clamped borders.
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
    out = np.clip(np.rint(sampled), 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode=image.mode)


# ---------------------------------------------------------------------------
# warp3: rigid-composite trail warp + shorter/smaller FX (Claude, owner decision)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ArmRig:
    """Rigid arm: pivot plus capsule segments ``(a, b, r_core, r_outer)`` in frame pixels.

    ``pin_x`` (start, end) fades the mask to 0 for x past ``end`` (torso side), ``elbow_ramp``
    (r0, r1) fades the mask near the pivot so the forearm bends at the elbow instead of seaming.
    """

    elbow: tuple[float, float]
    segments: tuple[tuple[tuple[float, float], tuple[float, float], float, float], ...]
    pin_x: tuple[float, float] | None = None
    elbow_ramp: tuple[float, float] = (8.0, 36.0)
    # (a, b, radius) zones whose ORIGINAL pixels are cross-dissolved away as the arm leaves.
    vacate: tuple[tuple[tuple[float, float], tuple[float, float], float], ...] = ()
    # segment indices whose alpha is also gated by the copied pixel's brightness (lo, hi), so a
    # thin bright blade on a dark sky does not paste its dark halo over the hair.
    matte_segments: tuple[int, ...] = ()
    matte_lum: tuple[float, float] = (22.0, 55.0)

    @property
    def wrist(self) -> tuple[float, float]:
        return self.segments[0][1]


Pose = tuple[float, float, float]  # (deg CW, dx, dy)

# Strike (katana raised behind her): eyeballed on the 480x848 idle frame (the lock joints sit
# ~35 px off the real glove, so they are not used for the mask).
STRIKE_ELBOW = (62.0, 250.0)
STRIKE_WRIST = (78.0, 150.0)
STRIKE_POMMEL = (10.0, 215.0)
STRIKE_TIP = (345.0, 0.0)
STRIKE_RIG = ArmRig(
    elbow=STRIKE_ELBOW,
    segments=(
        (STRIKE_ELBOW, STRIKE_WRIST, 22.0, 34.0),  # forearm + glove
        (STRIKE_POMMEL, STRIKE_TIP, 7.0, 15.0),  # whole katana, hilt to frame edge
    ),
    vacate=((STRIKE_POMMEL, STRIKE_TIP, 6.0), (STRIKE_WRIST, STRIKE_WRIST, 24.0)),
    matte_segments=(1,),
)
# deg CW (blade up-right swings down-right), dx, dy at 480x848. Coil back, then cut.
STRIKE_WARP_KEYS: dict[int, Pose] = {
    3: (-3.0, -1.0, -3.0),
    4: (-6.0, -2.0, -6.0),
    5: (-1.0, 0.0, -1.0),
    6: (6.0, 6.0, 9.0),
    7: (11.0, 12.0, 18.0),
    8: (13.0, 15.0, 22.0),
    9: (11.0, 12.0, 18.0),
    10: (8.0, 9.0, 13.0),
    11: (5.0, 5.0, 8.0),
    12: (2.0, 2.0, 4.0),
    13: (1.0, 1.0, 1.0),
}


def measured_cut_rig(joints_path: Path, frame_size: tuple[int, int]) -> ArmRig:
    elbow, wrist, tip = load_arm_geometry(joints_path, frame_size)
    return ArmRig(
        elbow=elbow,
        segments=((elbow, wrist, 17.0, 30.0), (wrist, tip, 15.0, 26.0)),
        pin_x=(elbow[0] - 10.0, elbow[0] + 14.0),
        vacate=((wrist, tip, 9.0), (wrist, wrist, 22.0)),
    )


def pose_point(pt: tuple[float, float], rig: ArmRig, pose: Pose) -> tuple[float, float]:
    return _rotate_pt(pt, rig.elbow, *pose)


def pose_travel(rig: ArmRig, pose: Pose) -> dict[str, float]:
    """Pixel travel of wrist and far blade point for ``pose`` vs rest."""
    wrist = rig.wrist
    tip = rig.segments[-1][1]
    out = {}
    for name, pt in (("wrist", wrist), ("tip", tip)):
        q = pose_point(pt, rig, pose)
        out[name] = math.hypot(q[0] - pt[0], q[1] - pt[1])
    return out


def rigid_pose_layer(arr: np.ndarray, rig: ArmRig, pose: Pose) -> tuple[np.ndarray, np.ndarray]:
    """Rigidly moved copy of the arm capsule and its soft alpha (no inverse-weighted flex).

    Returns ``(rgb_float, alpha)`` over the full frame; alpha is 0 outside the destination
    capsule. Inside it every pixel is a plain rigid rotate+shift of the source, so the shoji or
    sky behind the arm is never bent; only a feathered patch of it travels with the arm.
    """
    h, w = arr.shape[:2]
    rot, dx, dy = pose
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    alpha = np.zeros((h, w), dtype=np.float32)
    seg_alpha = []
    for a, b, r_core, r_outer in rig.segments:
        a2, b2 = pose_point(a, rig, pose), pose_point(b, rig, pose)
        d = _segment_dist(gx, gy, a2, b2)
        u = np.clip((d - r_core) / max(1.0, r_outer - r_core), 0.0, 1.0)
        seg_alpha.append(0.5 * (1.0 + np.cos(np.pi * u)))
    r0, r1 = rig.elbow_ramp
    de = np.hypot(gx - rig.elbow[0], gy - rig.elbow[1])

    rad = math.radians(-rot)
    c, s = math.cos(rad), math.sin(rad)
    px = gx - rig.elbow[0] - dx
    py = gy - rig.elbow[1] - dy
    sx = np.clip(rig.elbow[0] + px * c - py * s, 0.0, w - 1.001)
    sy = np.clip(rig.elbow[1] + px * s + py * c, 0.0, h - 1.001)
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx = (sx - x0)[..., None]
    fy = (sy - y0)[..., None]
    top = arr[y0, x0] * (1.0 - fx) + arr[y0, x1] * fx
    bot = arr[y1, x0] * (1.0 - fx) + arr[y1, x1] * fx
    layer = top * (1.0 - fy) + bot * fy
    lum = layer[..., 0] * 0.3 + layer[..., 1] * 0.59 + layer[..., 2] * 0.11
    lo, hi = rig.matte_lum
    matte = np.clip((lum - lo) / max(1.0, hi - lo), 0.0, 1.0)
    for i, sa in enumerate(seg_alpha):
        alpha = np.maximum(alpha, sa * matte if i in rig.matte_segments else sa)
    if rig.pin_x is not None:
        v = np.clip((gx - rig.pin_x[0]) / max(1.0, rig.pin_x[1] - rig.pin_x[0]), 0.0, 1.0)
        alpha = alpha * (0.5 * (1.0 + np.cos(np.pi * v)))
    alpha = alpha * np.clip((de - r0) / max(1.0, r1 - r0), 0.0, 1.0)
    return layer, alpha


def trail_poses(
    keys: dict[int, Pose], idx: int, *, trail: int = 3, step: float = 0.5, scale: float = 1.0
) -> list[tuple[Pose, float]]:
    """Poses for frame ``idx``: current (weight 1) plus ``trail`` earlier sub-frame poses.

    Older poses get linearly lower weight; they are interpolated from the idle's own key
    timeline (``idx - k*step``), so the trail follows the real path of the hand. Returned
    oldest first so the newest pose is composited last (on top).
    """
    zero: Pose = (0.0, 0.0, 0.0)

    def at(t: float) -> Pose:
        if t <= 0:
            return zero
        lo = math.floor(t)
        fr = t - lo
        a = keys.get(lo, zero)
        b = keys.get(lo + 1, zero)
        return scale_swing_key(tuple(a[i] * (1 - fr) + b[i] * fr for i in range(3)), scale)

    out = [(at(float(idx)), 1.0)]
    for k in range(1, trail + 1):
        out.append((at(idx - k * step), max(0.0, 1.0 - k / (trail + 1.0)) * 0.7))
    out.reverse()
    return out


def vacate_old_arm(arr: np.ndarray, rig: ArmRig, strength: float) -> np.ndarray:
    """Cross-dissolve the original blade/hand pixels (only inside the ``rig.vacate`` zones).

    Each zone pixel is blended toward the same idle frame sampled just OUTSIDE the zone
    (mirrored across the zone edge), so no new paint is invented, but the local background is
    reflected into the old blade position. ``strength`` 0 = untouched, 1 = fully replaced.
    """
    if strength <= 0.0 or not rig.vacate:
        return arr
    h, w = arr.shape[:2]
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    out = arr.copy()
    for a, b, rad in rig.vacate:
        d = _segment_dist(gx, gy, a, b)
        near = d < rad + 3.0
        if not near.any():
            continue
        abx, aby = b[0] - a[0], b[1] - a[1]
        den = abx * abx + aby * aby
        t = np.clip(((gx - a[0]) * abx + (gy - a[1]) * aby) / den, 0.0, 1.0) if den > 1e-6 else 0.0
        qx, qy = a[0] + t * abx, a[1] + t * aby
        nx, ny = gx - qx, gy - qy
        nl = np.hypot(nx, ny)
        nx = np.where(nl < 1e-3, 0.0, nx / np.maximum(nl, 1e-3))
        ny = np.where(nl < 1e-3, -1.0, ny / np.maximum(nl, 1e-3))
        # Always reflect to the upper side of the segment so one side's texture is reused.
        flip = ny > 0
        nx, ny = np.where(flip, -nx, nx), np.where(flip, -ny, ny)
        dist_up = np.where(flip, -d, d)
        reach = rad + 4.0
        sx = np.clip(qx + nx * (2 * reach - dist_up), 0, w - 1.001)
        sy = np.clip(qy + ny * (2 * reach - dist_up), 0, h - 1.001)
        x0, y0 = np.floor(sx).astype(np.int32), np.floor(sy).astype(np.int32)
        x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
        fx, fy = (sx - x0)[..., None], (sy - y0)[..., None]
        top = arr[y0, x0] * (1 - fx) + arr[y0, x1] * fx
        bot = arr[y1, x0] * (1 - fx) + arr[y1, x1] * fx
        samp = top * (1 - fy) + bot * fy
        al = (np.clip((rad + 3.0 - d) / 3.0, 0.0, 1.0) * strength)[..., None]
        out = out * (1 - al) + samp * al
    return out


def warp_trail_frame(
    image: Image.Image,
    rig: ArmRig,
    poses: list[tuple[Pose, float]],
    *,
    min_move: float = 1.5,
    vacate: float = 0.0,
    source: Image.Image | None = None,
) -> Image.Image:
    """Composite rigid copies of the arm at each trail pose (oldest first) over ``image``.

    ``source`` (default ``image``) is the untouched idle frame the rigid copies are cut from;
    the hybrid mode passes the inverse-warped frame as ``image`` and the idle as ``source``.
    """
    arr = np.asarray((source or image).convert("RGB"), dtype=np.float32)
    base = np.asarray(image.convert("RGB"), dtype=np.float32)
    cur = poses[-1][0]
    moved = pose_travel(rig, cur)
    out = vacate_old_arm(base, rig, vacate * min(1.0, max(moved["wrist"], moved["tip"]) / 25.0))
    for pose, weight in poses:
        mv = pose_travel(rig, pose)
        if max(mv["wrist"], mv["tip"]) < min_move or weight <= 0:
            continue
        layer, alpha = rigid_pose_layer(arr, rig, pose)
        a = (alpha * weight)[..., None]
        out = out * (1.0 - a) + layer * a
    img = Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8), mode="RGB")
    return img.convert(image.mode)


def scale_fx_overlay(
    overlay: Image.Image, factor: float, anchor: tuple[float, float]
) -> Image.Image:
    """Scale an RGBA overlay about ``anchor`` (frame px); 1.0 returns it unchanged."""
    if abs(factor - 1.0) < 1e-3:
        return overlay
    w, h = overlay.size
    nw, nh = max(1, round(w * factor)), max(1, round(h * factor))
    small = overlay.resize((nw, nh), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(small, (round(anchor[0] - anchor[0] * factor), round(anchor[1] - anchor[1] * factor)))
    return out


def fx_timeline(fx_frames: int | None, names: list[str] | None = None) -> dict[int, tuple[str, float]]:
    """Slash timeline with ``fx_frames`` smear frames (1..3, default all) + impact on f08.

    The smears are the LAST ``fx_frames`` of the three, placed right before the impact, so a
    shorter slash ends on the same beat as the longer one.
    """
    names = names or ["fx_smear_01.png", "fx_smear_02.png", "fx_smear_03.png"]
    n = len(names) if fx_frames is None else max(0, min(len(names), fx_frames))
    out: dict[int, tuple[str, float]] = {}
    for k, name in enumerate(names[len(names) - n :]):
        out[8 - n + k] = (name, 1.0)
    out[8] = ("fx_impact_flash.png", 1.0)
    return out


def fx_arc_length(overlays: list[Image.Image]) -> float:
    """Approximate centerline length (px) of the smear arcs: summed PCA extent of each mask."""
    total = 0.0
    for ov in overlays:
        a = np.asarray(ov.getchannel("A"))
        ys, xs = np.nonzero(a > 40)
        if len(xs) < 5:
            continue
        pts = np.stack([xs, ys], 1).astype(np.float64)
        pts -= pts.mean(0)
        _, vec = np.linalg.eigh(np.cov(pts.T))
        proj = pts @ vec[:, 1]
        total += float(proj.max() - proj.min())
    return total


def draw_strike_fx(
    size: tuple[int, int], rig: ArmRig, keys: dict[int, Pose], swing_scale: float, fx_frames: int
) -> dict[str, Image.Image]:
    """Procedural katana slash crescents (smear_01..03 + impact) swept about the elbow.

    Each smear is the path the mid-blade covered during one frame (pose of f-1 to f), a thin
    cel crescent. Built at full size; ``scale_fx_overlay`` shrinks it afterwards.
    """
    ss = 2
    w, h = size
    mid = (200.0, 115.0)
    ex, ey = rig.elbow
    r_mid = math.hypot(mid[0] - ex, mid[1] - ey)
    a_rest = math.atan2(mid[1] - ey, mid[0] - ex)
    zero: Pose = (0.0, 0.0, 0.0)
    n = max(1, min(3, fx_frames))
    frames = list(range(8 - n, 8))
    out: dict[str, Image.Image] = {}
    names = ["fx_smear_01.png", "fx_smear_02.png", "fx_smear_03.png"][3 - n :]
    for name, f in zip(names, frames):
        a0 = a_rest + math.radians(keys.get(f - 1, zero)[0] * swing_scale)
        a1 = a_rest + math.radians(keys.get(f, zero)[0] * swing_scale)
        if a1 - a0 < math.radians(1.0):
            a0 = a1 - math.radians(3.0)
        layer = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        steps = 24
        outer, inner = [], []
        for i in range(steps + 1):
            t = i / steps
            ang = a0 + (a1 - a0) * t
            bulge = math.sin(math.pi * t)
            half = max(2.0, min(15.0, 0.16 * r_mid * (a1 - a0)))
            ro = r_mid + half * bulge
            ri = r_mid - half * bulge
            outer.append(((ex + ro * math.cos(ang)) * ss, (ey + ro * math.sin(ang)) * ss))
            inner.append(((ex + ri * math.cos(ang)) * ss, (ey + ri * math.sin(ang)) * ss))
        poly = outer + inner[::-1]
        d.polygon(poly, fill=(255, 236, 240, 235))
        core = [
            (ex + r_mid * math.cos(a0 + (a1 - a0) * i / steps),
             ey + r_mid * math.sin(a0 + (a1 - a0) * i / steps))
            for i in range(steps + 1)
        ]
        d.line([(x * ss, y * ss) for x, y in core], fill=(255, 120, 150, 255), width=2 * ss)
        out[name] = layer.resize((w, h), Image.Resampling.LANCZOS)
    a_end = a_rest + math.radians(keys.get(8, zero)[0] * swing_scale)
    cx, cy = ex + r_mid * math.cos(a_end), ey + r_mid * math.sin(a_end)
    out["fx_impact_flash.png"] = draw_blade_glint(
        size, cx=round(cx), cy=round(cy), radius=34, alpha=245
    )
    return out


def compose_attack_clip(
    idle_ogv: Path,
    fx_dir: Path,
    out_ogv: Path,
    *,
    frames_count: int = 16,
    fps: float = 16.0,
    fx_offset: tuple[int, int] = (0, 0),
    warp_arm: bool = False,
    joints_path: Path = DEFAULT_JOINTS,
    keep_frames_dir: Path | None = None,
    crops_out: Path | None = None,
    swing_scale: float = 1.0,
    warp_mode: str = "inverse",
    trail: int = 3,
    vacate: float = 0.0,
    fx_scale: float = 1.0,
    fx_frames: int | None = None,
    fx_anchor: tuple[float, float] | None = None,
    character: str = "measured-cut",
) -> Path:
    """Decode idle frames, optionally warp dagger arm, composite cel FX, encode Ogg Theora."""
    out_ogv.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rp_fx_idle_") as tmp:
        tmp_path = Path(tmp)
        src_paths = decode_frames(idle_ogv, tmp_path / "src", frames_count)
        comp_dir = keep_frames_dir if keep_frames_dir is not None else (tmp_path / "comp")
        comp_dir.mkdir(parents=True, exist_ok=True)

        with Image.open(src_paths[0]) as probe:
            frame_size = probe.size

        strike = character == "strike"
        elbow, wrist, tip = load_arm_geometry(joints_path, frame_size)
        keys = STRIKE_WARP_KEYS if strike else DEFAULT_ARM_WARP_KEYS
        rig = STRIKE_RIG if strike else measured_cut_rig(joints_path, frame_size)
        if strike:
            warp_arm = True
        timeline = fx_timeline(fx_frames)
        # Shrink the slash about the displaced wrist at the follow-through pose (f07) by default.
        if fx_anchor is None:
            pk = scale_swing_key(keys.get(7, (0.0, 0.0, 0.0)), swing_scale)
            fx_anchor = pose_point(rig.wrist, rig, pk) if warp_arm else rig.wrist

        procedural = (
            draw_strike_fx(frame_size, rig, keys, swing_scale, fx_frames if fx_frames else 3)
            if strike
            else {}
        )
        fx_cache: dict[str, Image.Image] = {}
        for filename, _ in timeline.values():
            if filename in fx_cache:
                continue
            if filename in procedural:
                fx_cache[filename] = scale_fx_overlay(procedural[filename], fx_scale, fx_anchor)
                continue
            fx_path = fx_dir / filename
            if not fx_path.is_file():
                raise FileNotFoundError(f"missing FX overlay: {fx_path}")
            with Image.open(fx_path) as raw_fx:
                resized = raw_fx.convert("RGBA").resize(frame_size, Image.Resampling.LANCZOS)
                if fx_offset != (0, 0):
                    shifted = Image.new("RGBA", frame_size, (0, 0, 0, 0))
                    shifted.paste(resized, fx_offset)
                    resized = shifted
                fx_cache[filename] = scale_fx_overlay(resized, fx_scale, fx_anchor)

        # Anticipation blade glint anchored to actual (or coiled-warped) blade tip.
        glints: dict[int, Image.Image] = {}
        for f_idx, rad, alpha in (() if strike else ((3, 14, 215), (4, 21, 250))):
            if warp_arm:
                rot, dx, dy = scale_swing_key(keys.get(f_idx, (0.0, 0.0, 0.0)), swing_scale)
                tx, ty = _rotate_pt(tip, elbow, rot, dx, dy)
                gx, gy = round(tx) + fx_offset[0], round(ty) + fx_offset[1]
            else:
                gx = round(130 * frame_size[0] / 864) + fx_offset[0] - (2 if f_idx == 4 else 0)
                gy = round(320 * frame_size[1] / 1152) + fx_offset[1]
            glints[f_idx] = draw_blade_glint(frame_size, cx=gx, cy=gy, radius=rad, alpha=alpha)

        rendered: list[Path] = []
        for idx, src_path in enumerate(src_paths):
            with Image.open(src_path) as base_im:
                frame = base_im.convert("RGBA")
            if warp_arm and warp_mode == "hybrid":
                rot, dx_w, dy_w = scale_swing_key(keys.get(idx, (0.0, 0.0, 0.0)), swing_scale)
                r_core, r_outer = swing_falloff(swing_scale)
                warped = warp_arm_frame(
                    frame, elbow, wrist, tip, rot, dx_w, dy_w, r_core=r_core, r_outer=r_outer
                )
                tp = trail_poses(keys, idx, trail=trail, scale=swing_scale)[:-1]
                frame = warp_trail_frame(warped, rig, tp, source=frame) if tp else warped
            elif warp_arm and warp_mode == "trail":
                frame = warp_trail_frame(
                    frame,
                    rig,
                    trail_poses(keys, idx, trail=trail, scale=swing_scale),
                    vacate=vacate,
                )
            elif warp_arm:
                rot, dx_w, dy_w = scale_swing_key(keys.get(idx, (0.0, 0.0, 0.0)), swing_scale)
                r_core, r_outer = swing_falloff(swing_scale)
                frame = warp_arm_frame(
                    frame, elbow, wrist, tip, rot, dx_w, dy_w, r_core=r_core, r_outer=r_outer
                )
            dx, dy = DEFAULT_SHAKE.get(idx, (0, 0))
            if dx or dy:
                frame = shift_clamp(frame, dx, dy)
            if idx in glints:
                frame.alpha_composite(glints[idx])
            if idx in timeline:
                fname, alpha_scale = timeline[idx]
                ov = scale_alpha(fx_cache[fname], alpha_scale)
                frame.alpha_composite(ov)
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
            build_crops_sheet(
                rendered,
                crops_out,
                warp_arm=warp_arm,
                box=(0, 0, 400, 360) if strike else (0, 20, 360, 380),
            )
    return out_ogv


def build_crops_sheet(
    frame_paths: list[Path],
    out_path: Path,
    *,
    warp_arm: bool = False,
    box: tuple[int, int, int, int] = (0, 20, 360, 380),
) -> Path:
    """Save 100% native-pixel crops (4x2 grid) of key attack-beat frames for visual QA."""
    last = len(frame_paths) - 1
    sel = [0, 4, 5, 6, 7, 8, 10 if warp_arm else 9, last]
    tag = "warp" if warp_arm else "fx"
    labels = {
        0: f"f00 rest idle ({tag})",
        4: "f04 coil + glint" if warp_arm else "f04 blade glint",
        5: "f05 snap + smear_01" if warp_arm else "f05 fx_smear_01",
        6: "f06 slash + smear_02" if warp_arm else "f06 fx_smear_02",
        7: "f07 follow + smear_03" if warp_arm else "f07 fx_smear_03",
        8: "f08 impact flash",
        9: "f09 settle",
        10: "f10 arm recovery",
        last: f"f{last:02d} idle end",
    }
    cw, ch = box[2] - box[0], box[3] - box[1]
    hdr = 22
    sheet = Image.new("RGB", (4 * cw, 2 * (ch + hdr)), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for i, f_idx in enumerate(sel):
        with Image.open(frame_paths[f_idx]) as im:
            crop = im.crop(box)
        x = (i % 4) * cw
        y = (i // 4) * (ch + hdr)
        sheet.paste(crop, (x, y + hdr))
        draw.text((x + 8, y + 4), labels[f_idx], fill=(240, 240, 245))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Composite cel FX overlays over a kept idle .ogv")
    parser.add_argument("--idle", type=Path, default=DEFAULT_IDLE, help="Input keeper idle .ogv")
    parser.add_argument(
        "--fx-dir", type=Path, default=DEFAULT_FX_DIR, help="Directory containing fx_*.png"
    )
    parser.add_argument("--out", type=Path, default=None, help="Output .ogv path")
    parser.add_argument(
        "--frames", type=int, default=16, help="Number of frames to decode (~1 s at 16 fps)"
    )
    parser.add_argument("--fps", type=float, default=16.0, help="Output frame rate")
    parser.add_argument(
        "--fx-dx", type=int, default=0, help="Horizontal pixel offset for FX overlays"
    )
    parser.add_argument(
        "--fx-dy", type=int, default=0, help="Vertical pixel offset for FX overlays"
    )
    parser.add_argument(
        "--warp-arm",
        action="store_true",
        help="Warp only the forearm+hand+dagger capsule synced to the slash (T195)",
    )
    parser.add_argument(
        "--swing-scale",
        type=float,
        default=1.0,
        help="Multiply the warp rotation and translation (default 1.0 = unchanged); widens falloff",
    )
    parser.add_argument(
        "--warp-mode",
        choices=("inverse", "trail", "hybrid"),
        default="inverse",
        help="inverse = T195; trail = rigid capsule copies; hybrid = inverse warp + faint trail",
    )
    parser.add_argument("--trail", type=int, default=3, help="Trail poses behind the hand")
    parser.add_argument(
        "--vacate",
        type=float,
        default=0.0,
        help="0..1 cross-dissolve of the old blade/hand pixels (reflected neighbours, trail mode)",
    )
    parser.add_argument(
        "--fx-scale", type=float, default=1.0, help="Scale the slash FX about the hand (0.5 = half)"
    )
    parser.add_argument(
        "--fx-frames", type=int, default=None, help="Smear frames 1..3 before the impact (default 3)"
    )
    parser.add_argument(
        "--character", choices=("measured-cut", "strike"), default="measured-cut"
    )
    parser.add_argument(
        "--joints",
        type=Path,
        default=DEFAULT_JOINTS,
        help="Lock joints JSON (rp-still-joints@1) used for --warp-arm mask",
    )
    parser.add_argument(
        "--frames-dir", type=Path, default=None, help="Optional directory to save composited PNGs"
    )
    parser.add_argument(
        "--crops-out", type=Path, default=None, help="Optional 100%% native crop QA sheet PNG"
    )
    args = parser.parse_args(argv)
    out_path = args.out or (DEFAULT_WARP_OUT if args.warp_arm else DEFAULT_OUT)
    if args.character == "strike" and args.joints == DEFAULT_JOINTS:
        args.joints = DEFAULT_JOINTS.with_name("strike-locked.joints.json")
    out = compose_attack_clip(
        args.idle,
        args.fx_dir,
        out_path,
        frames_count=args.frames,
        fps=args.fps,
        fx_offset=(args.fx_dx, args.fx_dy),
        warp_arm=args.warp_arm,
        joints_path=args.joints,
        keep_frames_dir=args.frames_dir,
        crops_out=args.crops_out,
        swing_scale=args.swing_scale,
        warp_mode=args.warp_mode,
        trail=args.trail,
        vacate=args.vacate,
        fx_scale=args.fx_scale,
        fx_frames=args.fx_frames,
        character=args.character,
    )
    print(f"fx-over-idle: wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
