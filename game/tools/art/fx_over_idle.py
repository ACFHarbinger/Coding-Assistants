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
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

COMFY_DIR = Path(__file__).resolve().parent / "comfyui"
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

        elbow, wrist, tip = load_arm_geometry(joints_path, frame_size)

        fx_cache: dict[str, Image.Image] = {}
        for filename, _ in DEFAULT_TIMELINE.values():
            if filename in fx_cache:
                continue
            fx_path = fx_dir / filename
            if not fx_path.is_file():
                raise FileNotFoundError(f"missing FX overlay: {fx_path}")
            with Image.open(fx_path) as raw_fx:
                resized = raw_fx.convert("RGBA").resize(frame_size, Image.Resampling.LANCZOS)
                if fx_offset != (0, 0):
                    shifted = Image.new("RGBA", frame_size, (0, 0, 0, 0))
                    shifted.paste(resized, fx_offset)
                    fx_cache[filename] = shifted
                else:
                    fx_cache[filename] = resized

        # Anticipation blade glint anchored to actual (or coiled-warped) blade tip.
        glints: dict[int, Image.Image] = {}
        for f_idx, rad, alpha in ((3, 14, 215), (4, 21, 250)):
            if warp_arm:
                rot, dx, dy = scale_swing_key(
                    DEFAULT_ARM_WARP_KEYS.get(f_idx, (0.0, 0.0, 0.0)), swing_scale
                )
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
            if warp_arm:
                rot, dx_w, dy_w = scale_swing_key(
                    DEFAULT_ARM_WARP_KEYS.get(idx, (0.0, 0.0, 0.0)), swing_scale
                )
                r_core, r_outer = swing_falloff(swing_scale)
                frame = warp_arm_frame(
                    frame, elbow, wrist, tip, rot, dx_w, dy_w, r_core=r_core, r_outer=r_outer
                )
            dx, dy = DEFAULT_SHAKE.get(idx, (0, 0))
            if dx or dy:
                frame = shift_clamp(frame, dx, dy)
            if idx in glints:
                frame.alpha_composite(glints[idx])
            if idx in DEFAULT_TIMELINE:
                fname, alpha_scale = DEFAULT_TIMELINE[idx]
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
            build_crops_sheet(rendered, crops_out, warp_arm=warp_arm)
    return out_ogv


def build_crops_sheet(frame_paths: list[Path], out_path: Path, *, warp_arm: bool = False) -> Path:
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
    box = (0, 20, 360, 380)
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
    )
    print(f"fx-over-idle: wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
