#!/usr/bin/env python3
"""Composite 4x-supersampled cel FX over best `block` and `advance` idle takes (T187).

Reuses ``fx_over_idle`` helpers (``decode_frames``, ``shift_clamp``) and ``ogv_encode``
without modifying ``fx_over_idle.py``. Generates:
- ``block``: hexagonal cel shield barrier flash + directional parry sparks anchored
  to the measured kite-shield vertices on ``block_shield-guard_idle-breeze_seed42_fast.ogv``.
- ``advance``: razor-thin tapered cubic-Bezier cloak-sweep wind trails + ember sparks
  sweeping off the burgundy coat tails on ``advance_cloak-guard_idle-breeze_seed11_fast.ogv``.

CPU only (Pillow + ffmpeg). No GPU, no Godot scene edits.
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ART_DIR = Path(__file__).resolve().parent
COMFY_DIR = ART_DIR / "comfyui"
for _p in (ART_DIR, COMFY_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import fx_over_idle  # noqa: E402

import ogv_encode  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_BLOCK_IDLE = Path("temp/renders/clips/block/block_shield-guard_idle-breeze_seed42_fast.ogv")
DEFAULT_ADVANCE_IDLE = Path(
    "temp/renders/clips/advance/advance_cloak-guard_idle-breeze_seed11_fast.ogv"
)
DEFAULT_BLOCK_OUT = Path("temp/renders/clips/block/block_fx_idle-breeze_seed42.ogv")
DEFAULT_ADVANCE_OUT = Path("temp/renders/clips/advance/advance_fx_idle-breeze_seed11.ogv")
DEFAULT_BLOCK_CROPS = Path("game/art/concepts/cards/block-fx-over-idle.crops.png")
DEFAULT_ADVANCE_CROPS = Path("game/art/concepts/cards/advance-fx-over-idle.crops.png")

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
    verts: tuple[tuple[float, float], ...],
    center: tuple[float, float],
    scale: float,
) -> list[tuple[float, float]]:
    cx, cy = center
    return [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in verts]


def _make_block_fx(
    size: tuple[int, int],
) -> tuple[dict[int, Image.Image], dict[int, tuple[int, int]]]:
    """Build 4x-supersampled cel shield barrier flash & parry sparks for ``block``."""
    w, h = size
    sx, sy = (w / 480.0) * SS, (h / 640.0) * SS

    def pt(x: float, y: float) -> tuple[float, float]:
        return (x * sx, y * sy)

    def scaled_ring(scale: float) -> list[tuple[float, float]]:
        return [pt(x, y) for x, y in _scale_poly(SHIELD_VERTS, SHIELD_CENTER, scale)]

    layers: dict[int, Image.Image] = {}

    # f03: anticipation glint sliding down the upper-right chamfer rim
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    rim_pts = [
        (
            pt(122, 134)[0] + t * (pt(188, 206)[0] - pt(122, 134)[0]),
            pt(122, 134)[1] + t * (pt(188, 206)[1] - pt(122, 134)[1]),
        )
        for t in (i / 16.0 for i in range(17))
    ]
    _draw_tapered_ribbon(d, rim_pts[:11], 2.5 * sx, (*COBALT_BRIGHT, 220))
    _draw_tapered_ribbon(d, rim_pts[:11], 1.2 * sx, (*WHITE, 245))
    gx, gy = pt(145, 160)
    _draw_star(d, gx, gy, 16 * sx, 9 * sx, 2.4 * sx, 42, (*WHITE, 240), outline=(*INK, 220))
    layers[3] = hi.resize(size, Image.Resampling.LANCZOS)

    # f04: rim charge reaches upper-right corner + crisp upper barrier arc
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    _draw_tapered_ribbon(d, rim_pts[4:], 3.2 * sx, (*COBALT_BRIGHT, 235), outline=(*INK, 200))
    _draw_tapered_ribbon(d, rim_pts[4:], 1.5 * sx, (*WHITE, 255))
    gx, gy = pt(174, 191)
    _draw_star(d, gx, gy, 22 * sx, 12 * sx, 3.0 * sx, 42, (*IVORY, 250), outline=(*INK, 230))
    layers[4] = hi.resize(size, Image.Resampling.LANCZOS)

    # f05: sharp hexagonal cel barrier ring snapping around the shield + emerging parry cross
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    r1 = scaled_ring(1.09)
    closed_r1 = [*r1, r1[0]]
    d.line(closed_r1, fill=(*INK, 235), width=round(7.5 * sx), joint="curve")
    d.line(closed_r1, fill=(*COBALT_MID, 240), width=round(5.2 * sx), joint="curve")
    d.line(closed_r1, fill=(*COBALT_BRIGHT, 245), width=round(3.0 * sx), joint="curve")
    d.line(closed_r1, fill=(*WHITE, 255), width=round(1.3 * sx), joint="curve")
    cx, cy = pt(108, 258)
    _draw_star(
        d, cx, cy, 34 * sx, 16 * sx, 4.0 * sx, -22, (*COBALT_BRIGHT, 240), outline=(*INK, 220)
    )
    _draw_star(d, cx, cy, 24 * sx, 10 * sx, 2.5 * sx, -22, (*WHITE, 255))
    layers[5] = hi.resize(size, Image.Resampling.LANCZOS)

    # f06: peak shield parry spark + broken hexagonal shock-arcs + directional steel/gold sparks
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    r2 = scaled_ring(1.24)
    # Three crisp broken shock-arc segments (avoid solid washed ring)
    for seg in ([r2[5], r2[0], r2[1]], [r2[1], r2[2]], [r2[3], r2[4]]):
        d.line(seg, fill=(*INK, 220), width=round(6.0 * sx), joint="curve")
        d.line(seg, fill=(*COBALT_BRIGHT, 240), width=round(3.4 * sx), joint="curve")
        d.line(seg, fill=(*WHITE, 250), width=round(1.4 * sx), joint="curve")
    cx, cy = pt(108, 258)
    # Asymmetric diagonal cel impact star (white hot core + gold/cobalt outer cross)
    _draw_star(
        d, cx, cy, 74 * sx, 38 * sx, 7.0 * sx, -26, (*COBALT_BRIGHT, 240), outline=(*INK, 230)
    )
    _draw_star(
        d, cx, cy, 52 * sx, 22 * sx, 5.0 * sx, 18, (*MUSTARD_LIGHT, 245), outline=(*INK, 210)
    )
    _draw_star(d, cx, cy, 44 * sx, 18 * sx, 3.6 * sx, -26, (*WHITE, 255))
    # 7 directional tapered parry spark needles flying off the shield boss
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
        _draw_spark_needle(d, *pt(x0, y0), *pt(x1, y1), hw * sx, (*col, 250), (*INK, 210))
    layers[6] = hi.resize(size, Image.Resampling.LANCZOS)

    # f07: crisp fading spark wake + outer shock shards dissipating cleanly
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    r3 = scaled_ring(1.38)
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
        _draw_spark_needle(d, *pt(x0, y0), *pt(x1, y1), hw * sx, (*col, 225), (*INK, 180))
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
) -> tuple[dict[int, Image.Image], dict[int, tuple[int, int]]]:
    """Build 4x-supersampled cel cloak-sweep Bezier trails & ember sparks for ``advance``."""
    w, h = size
    sx, sy = (w / 480.0) * SS, (h / 640.0) * SS

    def pt(x: float, y: float) -> tuple[float, float]:
        return (x * sx, y * sy)

    # Two continuous cubic Bezier sweep arcs wrapping from billowing cloak hem forward past blade
    upper_arc = (pt(472, 336), pt(342, 412), pt(186, 444), pt(12, 396))
    lower_arc = (pt(456, 496), pt(312, 558), pt(158, 554), pt(14, 494))
    blade_arc = (pt(130, 326), pt(94, 412), pt(54, 492), pt(10, 568))

    layers: dict[int, Image.Image] = {}

    # f03: anticipation — warm crossguard glint + first speed wisp off trailing cloak hem
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    gx, gy = pt(100, 344)
    _draw_star(
        d, gx, gy, 15 * sx, 8 * sx, 2.2 * sx, -18, (*MUSTARD_LIGHT, 235), outline=(*INK, 200)
    )
    _draw_star(d, gx, gy, 9 * sx, 4.5 * sx, 1.4 * sx, -18, (*WHITE, 250))
    wisp = _bezier_samples(*upper_arc, 0.0, 0.28, steps=20)
    _draw_sweep_ribbon(d, wisp, sx, 3.2, 1.1, CRIMSON, alpha=210)
    layers[3] = hi.resize(size, Image.Resampling.LANCZOS)

    # f04: anticipation gathers along trailing cloak edge & lower hem
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    gx, gy = pt(100, 344)
    _draw_star(d, gx, gy, 21 * sx, 11 * sx, 2.8 * sx, -18, (*IVORY, 245), outline=(*INK, 220))
    _draw_sweep_ribbon(
        d, _bezier_samples(*upper_arc, 0.04, 0.44, steps=24), sx, 4.4, 1.6, CRIMSON, alpha=230
    )
    _draw_sweep_ribbon(
        d, _bezier_samples(*lower_arc, 0.0, 0.36, steps=24), sx, 3.6, 1.2, PLUM_LIGHT, alpha=215
    )
    layers[4] = hi.resize(size, Image.Resampling.LANCZOS)

    # f05: sweep launch — razor-thin crimson/gold Bezier cloak trails whip forward
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    _draw_sweep_ribbon(
        d, _bezier_samples(*upper_arc, 0.14, 0.78, steps=36), sx, 6.2, 2.3, CRIMSON, alpha=248
    )
    _draw_sweep_ribbon(
        d, _bezier_samples(*lower_arc, 0.10, 0.72, steps=36), sx, 5.2, 1.9, CRIMSON, alpha=240
    )
    # Parallel crisp speed wisps
    u_sub = (pt(448, 366), pt(332, 434), pt(186, 462), pt(26, 418))
    _draw_sweep_ribbon(
        d, _bezier_samples(*u_sub, 0.18, 0.72, steps=24), sx, 2.4, 0.9, MUSTARD_BASE, alpha=220
    )
    layers[5] = hi.resize(size, Image.Resampling.LANCZOS)

    # f06: peak forward rush + (-3, 0) camera punch + blade edge streak + ember sparks
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    _draw_sweep_ribbon(
        d, _bezier_samples(*upper_arc, 0.30, 0.98, steps=36), sx, 7.2, 2.8, CRIMSON, alpha=255
    )
    _draw_sweep_ribbon(
        d, _bezier_samples(*lower_arc, 0.26, 0.96, steps=36), sx, 6.0, 2.2, CRIMSON, alpha=250
    )
    _draw_sweep_ribbon(
        d, _bezier_samples(*blade_arc, 0.12, 0.96, steps=28), sx, 3.4, 1.4, MUSTARD_BASE, alpha=240
    )
    # Crisp 4-point blade-edge flash near lower sword tip
    bx, by = pt(30, 530)
    _draw_star(
        d, bx, by, 30 * sx, 14 * sx, 3.4 * sx, -64, (*MUSTARD_LIGHT, 250), outline=(*INK, 220)
    )
    _draw_star(d, bx, by, 18 * sx, 7 * sx, 2.0 * sx, -64, (*WHITE, 255))
    # Forward ember needles
    embers = [
        ((355, 396), (275, 416), 2.0, MUSTARD_LIGHT),
        ((240, 428), (156, 430), 2.2, WHITE),
        ((310, 540), (225, 548), 2.0, CRIMSON),
        ((180, 544), (96, 526), 2.2, MUSTARD_LIGHT),
        ((120, 412), (48, 396), 1.8, WHITE),
        ((410, 476), (340, 502), 1.8, MUSTARD_LIGHT),
    ]
    for (x0, y0), (x1, y1), hw, col in embers:
        _draw_spark_needle(d, *pt(x0, y0), *pt(x1, y1), hw * sx, (*col, 245), (*INK, 200))
    layers[6] = hi.resize(size, Image.Resampling.LANCZOS)

    # f07: decelerating needle-thin wake exiting viewer-left + trailing sparks
    hi = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    _draw_sweep_ribbon(
        d, _bezier_samples(*upper_arc, 0.58, 1.0, steps=24), sx, 3.6, 1.3, CRIMSON, alpha=215
    )
    _draw_sweep_ribbon(
        d, _bezier_samples(*lower_arc, 0.56, 1.0, steps=24), sx, 3.0, 1.1, PLUM_LIGHT, alpha=205
    )
    wake = [
        ((176, 428), (104, 418), 1.5, MUSTARD_LIGHT),
        ((118, 528), (52, 508), 1.5, WHITE),
        ((254, 416), (192, 426), 1.4, CRIMSON),
        ((210, 542), (144, 536), 1.4, MUSTARD_LIGHT),
    ]
    for (x0, y0), (x1, y1), hw, col in wake:
        _draw_spark_needle(d, *pt(x0, y0), *pt(x1, y1), hw * sx, (*col, 220), (*INK, 175))
    layers[7] = hi.resize(size, Image.Resampling.LANCZOS)

    shake = {6: (-3, 0), 7: (1, 0)}
    return layers, shake


def build_roster_crops(
    frame_paths: list[Path],
    out_path: Path,
    *,
    crop_box: tuple[int, int, int, int],
    labels: dict[int, str],
) -> Path:
    """Save 100% native-pixel crops (4x2 grid) of key FX-beat frames for visual QA."""
    sel = [0, 3, 4, 5, 6, 7, 8, len(frame_paths) - 1]
    cw, ch = crop_box[2] - crop_box[0], crop_box[3] - crop_box[1]
    hdr = 22
    sheet = Image.new("RGB", (4 * cw, 2 * (ch + hdr)), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for i, f_idx in enumerate(sel):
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
    crops_out: Path | None = None,
) -> Path:
    """Decode idle frames, composite procedural cel FX for ``block`` or ``advance``, encode OGV."""
    out_ogv.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"rp_fx_{kind}_") as tmp:
        tmp_path = Path(tmp)
        src_paths = fx_over_idle.decode_frames(idle_ogv, tmp_path / "src", frames_count)
        comp_dir = tmp_path / "comp"
        comp_dir.mkdir(parents=True, exist_ok=True)
        with Image.open(src_paths[0]) as probe:
            frame_size = probe.size

        if kind == "block":
            fx_layers, shake = _make_block_fx(frame_size)
            crop_box = (0, 100, 360, 480)
            labels = {
                0: "f00 rest idle",
                3: "f03 rim glint",
                4: "f04 rim charge",
                5: "f05 barrier snap",
                6: "f06 parry spark",
                7: "f07 spark wake",
                8: "f08 clean settle",
                frames_count - 1: f"f{frames_count - 1:02d} idle end",
            }
        elif kind == "advance":
            fx_layers, shake = _make_advance_fx(frame_size)
            crop_box = (0, 220, 480, 620)
            labels = {
                0: "f00 rest idle",
                3: "f03 guard glint",
                4: "f04 cloak wisps",
                5: "f05 sweep launch",
                6: "f06 peak rush",
                7: "f07 trail wake",
                8: "f08 clean settle",
                frames_count - 1: f"f{frames_count - 1:02d} idle end",
            }
        else:
            raise ValueError(f"unsupported kind: {kind!r} (expected 'block' or 'advance')")

        rendered: list[Path] = []
        for idx, src_path in enumerate(src_paths):
            with Image.open(src_path) as base_im:
                frame = base_im.convert("RGBA")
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
            build_roster_crops(rendered, crops_out, crop_box=crop_box, labels=labels)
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
        description="Composite cel FX overlays over best block and advance idle takes (T187)"
    )
    parser.add_argument(
        "--only",
        choices=("block", "advance", "all"),
        default="all",
        help="Render block, advance, or both (default: all)",
    )
    parser.add_argument("--block-idle", type=Path, default=DEFAULT_BLOCK_IDLE)
    parser.add_argument("--advance-idle", type=Path, default=DEFAULT_ADVANCE_IDLE)
    parser.add_argument("--block-out", type=Path, default=DEFAULT_BLOCK_OUT)
    parser.add_argument("--advance-out", type=Path, default=DEFAULT_ADVANCE_OUT)
    parser.add_argument("--block-crops", type=Path, default=DEFAULT_BLOCK_CROPS)
    parser.add_argument("--advance-crops", type=Path, default=DEFAULT_ADVANCE_CROPS)
    parser.add_argument("--frames", type=int, default=16)
    parser.add_argument("--fps", type=float, default=16.0)
    args = parser.parse_args(argv)

    if args.only in ("block", "all"):
        out_b = compose_roster_fx(
            "block",
            _resolve_idle(args.block_idle),
            args.block_out,
            frames_count=args.frames,
            fps=args.fps,
            crops_out=args.block_crops,
        )
        print(f"fx-over-idle-roster: wrote {out_b}")
    if args.only in ("advance", "all"):
        out_a = compose_roster_fx(
            "advance",
            _resolve_idle(args.advance_idle),
            args.advance_out,
            frames_count=args.frames,
            fps=args.fps,
            crops_out=args.advance_crops,
        )
        print(f"fx-over-idle-roster: wrote {out_a}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
