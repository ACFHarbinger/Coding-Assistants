#!/usr/bin/env python3
"""RP-7D placeholder art generator for Project Rogue Play.

Draws the 20 P-A card illustrations, the 8 P-B card illustrations, the four
P-A enemy portraits, and the two prototype backgrounds as deterministic PNGs
with Pillow. Everything here
is hand-authored placeholder art (manifest origin: human, status: placeholder);
re-run any time with the same output::

    python3 pipeline/src/assets/images/generate_placeholder_art.py

Palette roles come from docs/design/ui_layout_v0.md (RP-7A, proposed values).
"""

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

GAME_DIR = Path(__file__).resolve().parents[4] / "game"
OUT_CARDS = GAME_DIR / "assets" / "cards"
OUT_ENEMIES = GAME_DIR / "assets" / "enemies"
OUT_CHARACTERS = GAME_DIR / "assets" / "characters"
OUT_BACKGROUNDS = GAME_DIR / "assets" / "backgrounds"

CARD_W, CARD_H = 360, 576  # 1:1.6, matches the card frame art slot (RP-8C, ui_layout_v0.md §6)
BG_W, BG_H = 1920, 1080

INK = "#12131C"
PAPER = "#F6F4EE"
SURFACE_DARK = "#1A1B26"
SURFACE_MID = "#24283B"
COMPOSURE = "#4E88E6"
ABANDON = "#E05353"
NEUTRAL = "#E5C07B"
HP = "#50C878"
BLOCK = "#4A90E2"
ENERGY = "#F5A623"
ALLURE = "#D45D9E"
DISABLED = "#4E536A"


def hex_rgb(value):
    if isinstance(value, tuple):
        return value
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """Blend two #rrggbb colors, t=0 -> a, t=1 -> b."""
    ca, cb = hex_rgb(a), hex_rgb(b)
    return tuple(round(ca[i] + (cb[i] - ca[i]) * t) for i in range(3))


def with_alpha(color, alpha):
    return hex_rgb(color) + (alpha,)


def vgrad(w, h, top, bottom):
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        draw.line([(0, y), (w, y)], fill=mix(top, bottom, y / max(1, h - 1)))
    return img


def radial_glow(base, center, radius, color, alpha):
    """Soft additive-ish glow: blurred solid disc pasted over base."""
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy = center
    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius],
        fill=with_alpha(color, alpha),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(radius * 0.55))
    base.alpha_composite(layer)


def ring_glow(base, center, radius, color, alpha, width=6, blur=8):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy = center
    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius],
        outline=with_alpha(color, alpha),
        width=width,
    )
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(layer)


def speed_lines(base, origin, angle_deg, count, length, color, alpha, seed):
    """Anime speed lines fanning from origin along a direction."""
    rng = random.Random(seed)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    ox, oy = origin
    for i in range(count):
        spread = rng.uniform(-38, 38)
        a = math.radians(angle_deg + spread)
        ln = length * rng.uniform(0.45, 1.0)
        x1, y1 = ox + math.cos(a) * ln * 0.35, oy + math.sin(a) * ln * 0.35
        x2, y2 = ox + math.cos(a) * ln, oy + math.sin(a) * ln
        w = rng.choice([1, 1, 2])
        draw.line([(x1, y1), (x2, y2)], fill=with_alpha(color, alpha), width=w)
    base.alpha_composite(layer)


def halftone(base, box, color, alpha, seed, spacing=14, max_r=4):
    """Screentone dot cluster fading with distance from the box corner."""
    rng = random.Random(seed)
    x0, y0, x1, y1 = box
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for gy in range(int(y0), int(y1), spacing):
        for gx in range(int(x0), int(x1), spacing):
            dx = (gx - x0) / max(1, x1 - x0)
            dy = (gy - y0) / max(1, y1 - y0)
            falloff = max(0.0, 1.0 - (dx + dy) * 0.6)
            r = max_r * falloff * rng.uniform(0.7, 1.1)
            if r < 0.8:
                continue
            draw.ellipse([gx - r, gy - r, gx + r, gy + r], fill=with_alpha(color, alpha))
    base.alpha_composite(layer)


def vignette(base, strength=110):
    mask = Image.new("L", base.size, 0)
    draw = ImageDraw.Draw(mask)
    w, h = base.size
    draw.ellipse([-w * 0.25, -h * 0.25, w * 1.25, h * 1.25], fill=strength)
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) * 0.18))
    dark = Image.new("RGBA", base.size, (0, 0, 0, 255))
    base.paste(dark, (0, 0), mask)


def paper_border(draw, w, h, inset=10, width=4, alpha=150):
    draw.rounded_rectangle(
        [inset, inset, w - inset, h - inset],
        radius=16,
        outline=with_alpha(PAPER, alpha),
        width=width,
    )


def regular_polygon(cx, cy, radius, sides, rotation=-90):
    pts = []
    for i in range(sides):
        a = math.radians(rotation + i * 360 / sides)
        pts.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius))
    return pts


def blade_polygon(cx, cy, length, width, angle_deg):
    """Simple tapered blade silhouette centered at (cx, cy)."""
    a = math.radians(angle_deg)
    tip = (cx + math.cos(a) * length / 2, cy + math.sin(a) * length / 2)
    tail = (cx - math.cos(a) * length / 2, cy - math.sin(a) * length / 2)
    px, py = -math.sin(a), math.cos(a)
    return [
        tip,
        (cx + px * width / 2 - math.cos(a) * length * 0.28, cy + py * width / 2 - math.sin(a) * length * 0.28),
        (tail[0] + px * width * 0.9, tail[1] + py * width * 0.9),
        (tail[0] - px * width * 0.9, tail[1] - py * width * 0.9),
        (cx - px * width / 2 - math.cos(a) * length * 0.28, cy - py * width / 2 - math.sin(a) * length * 0.28),
    ]


def spark_star(draw, cx, cy, radius, color, alpha, points=8, inner=0.42):
    pts = []
    for i in range(points * 2):
        r = radius if i % 2 == 0 else radius * inner
        a = math.radians(i * 180 / points - 90)
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    draw.polygon(pts, fill=with_alpha(color, alpha))


# ---------------------------------------------------------------------------
# Card art
# ---------------------------------------------------------------------------


def card_base(accent, seed, glow_y=0.5):
    """Shared canvas: tinted night gradient, central glow, tone, speed lines."""
    img = vgrad(CARD_W, CARD_H, mix(accent, INK, 0.82), INK).convert("RGBA")
    radial_glow(img, (CARD_W / 2, CARD_H * glow_y), 170, accent, 70)
    halftone(img, (CARD_W - 120, 24, CARD_W - 14, 130), PAPER, 46, seed + 1)
    speed_lines(img, (26, CARD_H - 60), -28, 12, 190, PAPER, 34, seed + 2)
    return img


def finish_card(img, draw):
    vignette(img, 96)
    paper_border(draw, CARD_W, CARD_H)
    return img


def m_strike(img, draw, rng):
    a = ABANDON
    cx, cy = CARD_W / 2, CARD_H * 0.52
    ring_glow(img, (cx, cy), 120, a, 60, 10, 10)
    # single diagonal slash: bright arc with ink core
    draw.arc([cx - 130, cy - 130, cx + 130, cy + 130], start=300, end=80, fill=with_alpha(PAPER, 230), width=12)
    draw.arc([cx - 130, cy - 130, cx + 130, cy + 130], start=304, end=76, fill=with_alpha(a, 200), width=5)
    draw.line([(cx - 70, cy + 70), (cx + 70, cy - 70)], fill=with_alpha(INK, 255), width=3)
    spark_star(draw, cx + 74, cy - 76, 26, PAPER, 220, points=6)


def m_block(img, draw, rng):
    a = BLOCK
    cx, cy = CARD_W / 2, CARD_H * 0.5
    ring_glow(img, (cx, cy), 118, a, 70, 8, 10)
    shield = [(cx, cy - 110), (cx + 92, cy - 72), (cx + 92, cy + 22), (cx, cy + 112),
              (cx - 92, cy + 22), (cx - 92, cy - 72)]
    draw.polygon(shield, fill=with_alpha(mix(a, INK, 0.55), 235), outline=with_alpha(PAPER, 220), width=5)
    inner = [(cx, cy - 66), (cx + 54, cy - 42), (cx + 54, cy + 12), (cx, cy + 66),
             (cx - 54, cy + 12), (cx - 54, cy - 42)]
    draw.polygon(inner, outline=with_alpha(a, 220), width=4)
    draw.line([(cx, cy - 66), (cx, cy + 66)], fill=with_alpha(PAPER, 140), width=3)


def m_draw(img, draw, rng):
    a = NEUTRAL
    cx, cy = CARD_W / 2, CARD_H * 0.54
    for i, ang in enumerate((-18, 0, 18)):
        card = Image.new("RGBA", (96, 140), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle([0, 0, 95, 139], radius=10, fill=with_alpha(PAPER, 235),
                             outline=with_alpha(INK, 255), width=4)
        cd.rectangle([14, 18, 82, 66], fill=with_alpha(mix(a, INK, 0.25), 255))
        cd.line([(16, 86), (80, 86)], fill=with_alpha(INK, 200), width=4)
        cd.line([(16, 102), (66, 102)], fill=with_alpha(INK, 160), width=4)
        card = card.rotate(ang, expand=True, resample=Image.BICUBIC)
        img.alpha_composite(card, (round(cx - card.width / 2), round(cy - card.height / 2 - abs(ang))))
    speed_lines(img, (cx - 150, cy), 0, 8, 130, a, 90, 41)


def m_energy(img, draw, rng):
    a = ENERGY
    cx, cy = CARD_W / 2, CARD_H * 0.5
    radial_glow(img, (cx, cy), 150, a, 90)
    # faceted crystal orb
    orb = [(cx, cy - 96), (cx + 58, cy - 30), (cx + 40, cy + 78), (cx - 40, cy + 78), (cx - 58, cy - 30)]
    draw.polygon(orb, fill=with_alpha(mix(a, PAPER, 0.25), 240), outline=with_alpha(INK, 255), width=4)
    draw.line([(cx, cy - 96), (cx, cy + 78)], fill=with_alpha(INK, 160), width=3)
    draw.line([(cx - 58, cy - 30), (cx + 58, cy - 30)], fill=with_alpha(INK, 160), width=3)
    draw.polygon([(cx, cy - 96), (cx + 20, cy - 34), (cx - 20, cy - 34)], fill=with_alpha(PAPER, 170))
    for ang in (-60, -20, 20, 60):
        x1 = cx + math.cos(math.radians(ang - 90)) * 116
        y1 = cy + math.sin(math.radians(ang - 90)) * 116
        x2 = cx + math.cos(math.radians(ang - 90)) * 148
        y2 = cy + math.sin(math.radians(ang - 90)) * 148
        draw.line([(x1, y1), (x2, y2)], fill=with_alpha(PAPER, 200), width=4)


def m_weak(img, draw, rng):
    a = DISABLED
    cx, cy = CARD_W / 2, CARD_H * 0.5
    steel = mix(a, PAPER, 0.4)
    # sagging sword: grip, then a blade whose tip bends down
    draw.line([(cx - 96, cy - 84), (cx - 52, cy - 48)], fill=with_alpha(mix(NEUTRAL, INK, 0.4), 255), width=12)
    draw.polygon([(cx - 62, cy - 58), (cx - 34, cy - 30), (cx + 66, cy + 26), (cx + 44, cy + 48)],
                 fill=with_alpha(steel, 235), outline=with_alpha(INK, 255), width=3)
    draw.polygon([(cx + 66, cy + 26), (cx + 44, cy + 48), (cx + 70, cy + 92), (cx + 88, cy + 70)],
                 fill=with_alpha(steel, 210), outline=with_alpha(INK, 255), width=3)
    for t in (0.25, 0.55, 0.8):
        bx = cx - 40 + 100 * t
        by = cy - 38 + 70 * t
        draw.line([(bx - 10, by + 18), (bx + 12, by - 6)], fill=with_alpha(INK, 220), width=3)
    # down chevron: weakened strike
    draw.line([(cx - 20, cy + 96), (cx, cy + 122)], fill=with_alpha(ABANDON, 190), width=6)
    draw.line([(cx, cy + 122), (cx + 20, cy + 96)], fill=with_alpha(ABANDON, 190), width=6)


def m_feint(img, draw, rng):
    a = ABANDON
    cx, cy = CARD_W / 2, CARD_H * 0.5
    # dashed zigzag lunge path with afterimage blades
    path = [(cx - 130, cy + 90), (cx - 40, cy + 10), (cx + 10, cy + 60), (cx + 130, cy - 80)]
    for i in range(len(path) - 1):
        (x1, y1), (x2, y2) = path[i], path[i + 1]
        steps = 7
        for s in range(steps):
            if s % 2:
                continue
            t1, t2 = s / steps, (s + 0.7) / steps
            draw.line([(x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1),
                       (x1 + (x2 - x1) * t2, y1 + (y2 - y1) * t2)], fill=with_alpha(PAPER, 220), width=5)
    for k, alpha in ((1, 60), (0, 235)):
        ox = -34 * k
        draw.polygon(blade_polygon(cx + 60 + ox, cy - 40 + ox, 150, 22, -52), fill=with_alpha(a, alpha))
    spark_star(draw, cx + 132, cy - 82, 22, PAPER, 210)


def m_parry(img, draw, rng):
    a = BLOCK
    cx, cy = CARD_W / 2, CARD_H * 0.5
    draw.polygon(blade_polygon(cx - 26, cy, 210, 24, 58), fill=with_alpha(mix(a, PAPER, 0.3), 235),
                 outline=with_alpha(INK, 255), width=3)
    draw.polygon(blade_polygon(cx + 26, cy, 210, 24, 122), fill=with_alpha(PAPER, 235),
                 outline=with_alpha(INK, 255), width=3)
    draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=with_alpha(a, 255))
    spark_star(draw, cx, cy, 54, PAPER, 235, points=10, inner=0.3)
    spark_star(draw, cx, cy, 26, ENERGY, 220, points=6)


def m_advance(img, draw, rng):
    a = ABANDON
    cx, cy = CARD_W / 2, CARD_H * 0.52
    speed_lines(img, (cx - 160, cy), 0, 10, 220, PAPER, 60, 77)
    # striding duelist silhouette (composure -> abandon advance)
    draw.ellipse([cx - 20, cy - 118, cx + 20, cy - 78], fill=with_alpha(INK, 255))
    draw.polygon([(cx - 30, cy - 76), (cx + 26, cy - 76), (cx + 40, cy + 10), (cx - 44, cy + 10)],
                 fill=with_alpha(INK, 255))
    draw.line([(cx + 8, cy - 60), (cx + 78, cy - 96)], fill=with_alpha(INK, 255), width=12)
    draw.polygon(blade_polygon(cx + 96, cy - 106, 120, 16, -28), fill=with_alpha(PAPER, 230))
    draw.line([(cx - 12, cy + 8), (cx - 60, cy + 96)], fill=with_alpha(INK, 255), width=14)
    draw.line([(cx + 18, cy + 8), (cx + 66, cy + 92)], fill=with_alpha(INK, 255), width=14)
    for i, s in enumerate((70, 46, 24)):
        x = cx - 96 - i * 34
        draw.line([(x, cy + 60), (x + s, cy + 60)], fill=with_alpha(a, 200 - i * 50), width=8)


def m_withdraw(img, draw, rng):
    a = COMPOSURE
    cx, cy = CARD_W / 2, CARD_H * 0.5

    def figure(offset_x, scale, alpha):
        d2 = draw
        ink = with_alpha(INK, alpha)
        rim = with_alpha(a, alpha)
        # composure rim offset up-left, then ink body
        for ox, col in ((-4, rim), (0, ink)):
            x = cx + offset_x + ox
            d2.ellipse([x - 18 * scale, cy - 96 * scale, x + 18 * scale, cy - 60 * scale], fill=col)
            d2.polygon([(x - 26 * scale, cy - 58 * scale), (x + 24 * scale, cy - 58 * scale),
                        (x + 30 * scale, cy + 26 * scale), (x - 32 * scale, cy + 26 * scale)], fill=col)
            d2.line([(x - 10 * scale, cy + 24 * scale), (x - 24 * scale, cy + 92 * scale)], fill=col, width=round(9 * scale))
            d2.line([(x + 12 * scale, cy + 24 * scale), (x + 26 * scale, cy + 92 * scale)], fill=col, width=round(9 * scale))

    # receding afterimages stepping back, nearest figure sharpest
    for k, alpha in ((2, 70), (1, 140), (0, 255)):
        figure(-56 * k, 1.0 - 0.12 * k, alpha)
    # curved retreat arrow
    draw.arc([cx - 40, cy + 40, cx + 190, cy + 200], start=180, end=300, fill=with_alpha(PAPER, 220), width=7)
    ex, ey = cx + 118, cy + 66
    draw.polygon([(ex, ey), (ex + 34, ey - 6), (ex + 14, ey + 30)], fill=with_alpha(PAPER, 220))


def m_focus(img, draw, rng):
    a = NEUTRAL
    cx, cy = CARD_W / 2, CARD_H * 0.5
    ring_glow(img, (cx, cy), 132, a, 90, 6, 6)
    for r, w, al in ((118, 5, 220), (86, 4, 170), (54, 3, 120)):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=with_alpha(PAPER, al), width=w)
    for ang in range(0, 360, 45):
        x1 = cx + math.cos(math.radians(ang)) * 96
        y1 = cy + math.sin(math.radians(ang)) * 96
        x2 = cx + math.cos(math.radians(ang)) * 132
        y2 = cy + math.sin(math.radians(ang)) * 132
        draw.line([(x1, y1), (x2, y2)], fill=with_alpha(a, 220), width=5)
    draw.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=with_alpha(a, 255))


def m_pressure(img, draw, rng):
    a = ABANDON
    cx, cy = CARD_W / 2, CARD_H * 0.5
    radial_glow(img, (cx, cy), 140, a, 80)
    for r, al in ((40, 240), (78, 190), (116, 140), (152, 90)):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=with_alpha(PAPER, al), width=6)
    for ang in (45, 135, 225, 315):
        x = cx + math.cos(math.radians(ang)) * 150
        y = cy + math.sin(math.radians(ang)) * 150
        spark_star(draw, x, y, 20, a, 200, points=6)


def m_recover(img, draw, rng):
    a = HP
    cx, cy = CARD_W / 2, CARD_H * 0.5
    radial_glow(img, (cx, cy), 150, a, 80)
    draw.rounded_rectangle([cx - 26, cy - 100, cx + 26, cy + 100], radius=12, fill=with_alpha(PAPER, 235))
    draw.rounded_rectangle([cx - 100, cy - 26, cx + 100, cy + 26], radius=12, fill=with_alpha(PAPER, 235))
    draw.rounded_rectangle([cx - 26, cy - 100, cx + 26, cy + 100], radius=12, outline=with_alpha(INK, 200), width=3)
    draw.rounded_rectangle([cx - 100, cy - 26, cx + 100, cy + 26], radius=12, outline=with_alpha(INK, 200), width=3)
    for ang in range(0, 360, 60):
        x1 = cx + math.cos(math.radians(ang)) * 112
        y1 = cy + math.sin(math.radians(ang)) * 112
        x2 = cx + math.cos(math.radians(ang)) * 142
        y2 = cy + math.sin(math.radians(ang)) * 142
        draw.line([(x1, y1), (x2, y2)], fill=with_alpha(a, 210), width=5)


def m_tempt(img, draw, rng):
    a = ALLURE
    cx, cy = CARD_W / 2, CARD_H * 0.52
    radial_glow(img, (cx, cy), 160, a, 90)
    # thorned rose with heart bloom
    stem = [(cx + 4, cy + 130), (cx - 8, cy + 40), (cx + 10, cy - 10)]
    for i in range(len(stem) - 1):
        draw.line([stem[i], stem[i + 1]], fill=with_alpha(HP, 220), width=7)
    for tx, ty, flip in ((cx - 6, cy + 78, -1), (cx + 8, cy + 36, 1)):
        draw.polygon([(tx, ty), (tx + 26 * flip, ty - 12), (tx + 4 * flip, ty - 20)],
                     fill=with_alpha(HP, 200))
    heart = []
    for t in [i / 40 * 2 * math.pi for i in range(41)]:
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        heart.append((cx + x * 2.6, cy - 40 + y * 2.6))
    draw.polygon(heart, fill=with_alpha(a, 240), outline=with_alpha(PAPER, 220), width=4)
    for ang in (200, 250, 290, 340):
        x = cx + math.cos(math.radians(ang)) * 96
        y = cy - 40 + math.sin(math.radians(ang)) * 96
        spark_star(draw, x, y, 12, PAPER, 190, points=5)


def m_tease(img, draw, rng):
    a = ALLURE
    cx, cy = CARD_W / 2, CARD_H * 0.52
    # half-snapped folding fan
    for i, ang in enumerate(range(-64, 65, 16)):
        x2 = cx + math.cos(math.radians(ang - 90)) * 150
        y2 = cy + 70 + math.sin(math.radians(ang - 90)) * 150
        draw.line([(cx, cy + 70), (x2, y2)], fill=with_alpha(PAPER if i % 2 else mix(a, PAPER, 0.3), 225), width=9)
    draw.pieslice([cx - 152, cy + 70 - 152, cx + 152, cy + 70 + 152], start=26, end=154,
                  outline=with_alpha(INK, 230), width=4)
    draw.ellipse([cx - 12, cy + 58, cx + 12, cy + 82], fill=with_alpha(ENERGY, 255))
    spark_star(draw, cx + 108, cy - 96, 22, a, 220, points=6)
    spark_star(draw, cx - 96, cy - 70, 14, PAPER, 170, points=5)


def m_hold_back(img, draw, rng):
    a = COMPOSURE
    cx, cy = CARD_W / 2, CARD_H * 0.52
    # coiled rope under a locking bar
    for i in range(4):
        r = 96 - i * 22
        draw.ellipse([cx - r, cy - r * 0.62, cx + r, cy + r * 0.62], outline=with_alpha(PAPER, 220 - i * 34), width=8)
    draw.rounded_rectangle([cx - 118, cy - 16, cx + 118, cy + 16], radius=10,
                           fill=with_alpha(mix(a, INK, 0.3), 255), outline=with_alpha(PAPER, 220), width=4)
    draw.rectangle([cx - 22, cy - 30, cx + 22, cy + 30], fill=with_alpha(INK, 255),
                   outline=with_alpha(PAPER, 200), width=3)
    speed_lines(img, (cx - 160, cy), 0, 6, 90, a, 80, 99)


def m_escalate(img, draw, rng):
    a = ABANDON
    cx, cy = CARD_W / 2, CARD_H * 0.55
    radial_glow(img, (cx, cy + 10), 150, a, 80)
    # rising flame tiers
    for i, (w, h, al) in enumerate(((150, 60, 90), (112, 78, 130), (76, 96, 180), (42, 116, 235))):
        base_y = cy + 110 - i * 34
        draw.polygon([(cx - w / 2, base_y), (cx + w / 2, base_y), (cx + w * 0.16, base_y - h),
                      (cx, base_y - h * 0.7), (cx - w * 0.16, base_y - h)],
                     fill=with_alpha(mix(a, ENERGY, i * 0.18), al), outline=with_alpha(INK, 160), width=2)
    for i, h in enumerate((40, 78, 116, 154)):
        draw.line([(cx + 132, cy + 110), (cx + 132, cy + 110 - h)], fill=with_alpha(PAPER, 200), width=4)
        draw.line([(cx + 124, cy + 110 - h), (cx + 140, cy + 110 - h)], fill=with_alpha(PAPER, 200), width=4)


def m_soften(img, draw, rng):
    a = ALLURE
    cx, cy = CARD_W / 2, CARD_H * 0.5
    # drooping petal over a melting shield
    shield = [(cx, cy - 96), (cx + 84, cy - 60), (cx + 84, cy + 18), (cx, cy + 100),
              (cx - 84, cy + 18), (cx - 84, cy - 60)]
    draw.polygon(shield, outline=with_alpha(DISABLED, 230), width=6)
    drip_top = cy - 30
    draw.polygon([(cx - 60, drip_top), (cx + 60, drip_top), (cx + 44, cy + 70),
                  (cx + 12, cy + 96), (cx - 28, cy + 78), (cx - 52, cy + 40)],
                 fill=with_alpha(mix(a, DISABLED, 0.35), 200))
    for dx in (-30, 6, 38):
        r = 8 + abs(dx) * 0.08
        draw.ellipse([cx + dx - r, cy + 96, cx + dx + r, cy + 96 + r * 2.4], fill=with_alpha(a, 170))


def m_break_point(img, draw, rng):
    cx, cy = CARD_W / 2, CARD_H * 0.5
    # fracturing gem: gold below threshold 7, crimson above
    gem = [(cx, cy - 110), (cx + 78, cy - 40), (cx + 62, cy + 74), (cx, cy + 116),
           (cx - 62, cy + 74), (cx - 78, cy - 40)]
    left = [(cx, cy - 110), (cx - 78, cy - 40), (cx - 62, cy + 74), (cx, cy + 116), (cx - 6, cy + 10), (cx - 16, cy - 56)]
    right = [(cx, cy - 110), (cx + 78, cy - 40), (cx + 62, cy + 74), (cx, cy + 116), (cx + 8, cy + 22), (cx + 18, cy - 48)]
    draw.polygon(left, fill=with_alpha(NEUTRAL, 215), outline=with_alpha(INK, 255), width=4)
    draw.polygon(right, fill=with_alpha(ABANDON, 215), outline=with_alpha(INK, 255), width=4)
    crack = [(cx - 16, cy - 56), (cx + 8, cy - 18), (cx - 6, cy + 10), (cx + 12, cy + 52)]
    for i in range(len(crack) - 1):
        draw.line([crack[i], crack[i + 1]], fill=with_alpha(PAPER, 240), width=5)
    ring_glow(img, (cx, cy), 130, ABANDON, 70, 8, 10)


def m_afterglow(img, draw, rng):
    a = HP
    cx, cy = CARD_W / 2, CARD_H * 0.52
    radial_glow(img, (cx, cy + 40), 160, NEUTRAL, 90)
    # storm line parting under emerging rays
    draw.polygon([(20, cy - 90), (CARD_W - 20, cy - 110), (CARD_W - 20, cy - 30), (20, cy - 10)],
                 fill=with_alpha(mix(DISABLED, INK, 0.4), 220))
    for ang in range(-60, 61, 24):
        x2 = cx + math.cos(math.radians(ang - 90)) * 190
        y2 = cy + 150 + math.sin(math.radians(ang - 90)) * 190
        draw.line([(cx, cy + 150), (x2, y2)], fill=with_alpha(NEUTRAL, 160), width=7)
    draw.ellipse([cx - 44, cy + 96, cx + 44, cy + 150], fill=with_alpha(a, 230))
    draw.arc([cx - 70, cy + 70, cx + 70, cy + 176], start=200, end=340, fill=with_alpha(PAPER, 220), width=5)


def m_mutual_gaze(img, draw, rng):
    a = ALLURE
    cx, cy = CARD_W / 2, CARD_H * 0.5
    # two facing profile silhouettes with a gaze line
    for flip in (-1, 1):
        bx = cx + flip * 66
        draw.ellipse([bx - 40, cy - 96, bx + 40, cy - 16], fill=with_alpha(INK, 255))
        if flip < 0:
            pts = [(bx + 40, cy - 70), (bx + 58, cy - 56), (bx + 40, cy - 44)]
        else:
            pts = [(bx - 40, cy - 70), (bx - 58, cy - 56), (bx - 40, cy - 44)]
        draw.polygon(pts, fill=with_alpha(INK, 255))
        draw.polygon([(bx - 44, cy - 12), (bx + 44, cy - 12), (bx + 60 * flip, cy + 120),
                      (bx - 60 * flip, cy + 120)], fill=with_alpha(INK, 255))
        eye_x = bx + flip * 26
        draw.ellipse([eye_x - 7, cy - 62, eye_x + 7, cy - 48], fill=with_alpha(a, 255))
    ring_glow(img, (cx, cy - 55), 60, a, 80, 5, 8)
    draw.line([(cx - 40, cy - 55), (cx + 40, cy - 55)], fill=with_alpha(a, 230), width=4)
    spark_star(draw, cx, cy - 55, 16, PAPER, 220, points=6)


def m_weave_strike(img, draw, rng):
    cx, cy = CARD_W / 2, CARD_H * 0.5
    ring_glow(img, (cx - 48, cy), 78, COMPOSURE, 70, 8, 8)
    ring_glow(img, (cx + 48, cy), 78, ABANDON, 70, 8, 8)
    draw.arc([cx - 150, cy - 90, cx - 10, cy + 50], start=200, end=340, fill=with_alpha(COMPOSURE, 230), width=12)
    draw.arc([cx + 10, cy - 50, cx + 150, cy + 90], start=20, end=160, fill=with_alpha(ABANDON, 230), width=12)
    draw.polygon([(cx - 16, cy - 8), (cx + 16, cy - 8), (cx, cy + 22)], fill=with_alpha(PAPER, 230))
    spark_star(draw, cx - 148, cy - 78, 16, PAPER, 210, points=5)
    spark_star(draw, cx + 148, cy + 78, 16, PAPER, 210, points=5)


def m_weave_guard(img, draw, rng):
    a = BLOCK
    cx, cy = CARD_W / 2, CARD_H * 0.5
    ring_glow(img, (cx, cy), 118, a, 60, 8, 10)
    shield = [(cx, cy - 110), (cx + 92, cy - 72), (cx + 92, cy + 22), (cx, cy + 112),
              (cx - 92, cy + 22), (cx - 92, cy - 72)]
    draw.polygon(shield, fill=with_alpha(mix(a, INK, 0.55), 235), outline=with_alpha(PAPER, 220), width=5)
    for i in range(-3, 4):
        y = cy - 70 + i * 22
        draw.line([(cx - 70, y), (cx + 70, y + 36)], fill=with_alpha(COMPOSURE, 160), width=3)
        draw.line([(cx - 70, y + 36), (cx + 70, y)], fill=with_alpha(ABANDON, 120), width=3)
    draw.line([(cx, cy - 70), (cx, cy + 78)], fill=with_alpha(PAPER, 150), width=3)


def m_pivot(img, draw, rng):
    a = NEUTRAL
    cx, cy = CARD_W / 2, CARD_H * 0.48
    ring_glow(img, (cx, cy), 120, a, 70, 6, 8)
    draw.arc([cx - 100, cy - 100, cx + 100, cy + 100], start=40, end=300, fill=with_alpha(PAPER, 230), width=10)
    tip = (cx + 86, cy - 52)
    draw.polygon([tip, (tip[0] - 28, tip[1] - 8), (tip[0] - 8, tip[1] + 26)], fill=with_alpha(a, 240))
    draw.rounded_rectangle([cx - 78, cy + 28, cx - 18, cy + 108], radius=6, fill=with_alpha(PAPER, 220),
                           outline=with_alpha(INK, 255), width=3)
    draw.polygon([(cx + 48, cy + 20), (cx + 78, cy + 48), (cx + 48, cy + 96), (cx + 18, cy + 68)],
                 fill=with_alpha(ENERGY, 230), outline=with_alpha(INK, 255), width=3)


def m_measured_cut(img, draw, rng):
    a = COMPOSURE
    cx, cy = CARD_W / 2, CARD_H * 0.5
    draw.polygon(blade_polygon(cx, cy - 10, 220, 22, -8), fill=with_alpha(mix(PAPER, a, 0.35), 235),
                 outline=with_alpha(INK, 255), width=3)
    for i, x in enumerate((-80, -20, 40)):
        h = 18 + i * 10
        draw.line([(cx + x, cy + 70), (cx + x, cy + 70 + h)], fill=with_alpha(PAPER, 210), width=4)
    draw.rounded_rectangle([cx - 36, cy + 108, cx + 90, cy + 132], radius=6,
                           fill=with_alpha(BLOCK, 220), outline=with_alpha(PAPER, 200), width=3)


def m_lunge(img, draw, rng):
    a = ABANDON
    cx, cy = CARD_W / 2, CARD_H * 0.52
    speed_lines(img, (cx - 150, cy + 40), -24, 8, 200, PAPER, 50, 81)
    draw.polygon(blade_polygon(cx + 10, cy - 6, 240, 26, -32), fill=with_alpha(PAPER, 235),
                 outline=with_alpha(INK, 255), width=3)
    for i, (dx, dy) in enumerate(((-40, 70), (10, 96), (60, 122))):
        spark_star(draw, cx + dx, cy + dy, 14 - i * 2, a, 210, points=5)


def m_anchor(img, draw, rng):
    a = COMPOSURE
    cx, cy = CARD_W / 2, CARD_H * 0.52
    ring_glow(img, (cx, cy), 120, a, 70, 8, 10)
    shield = [(cx, cy - 100), (cx + 78, cy - 64), (cx + 78, cy + 16), (cx, cy + 96),
              (cx - 78, cy + 16), (cx - 78, cy - 64)]
    draw.polygon(shield, outline=with_alpha(a, 180), width=6)
    draw.ellipse([cx - 22, cy - 118, cx + 22, cy - 74], outline=with_alpha(PAPER, 230), width=8)
    draw.line([(cx, cy - 74), (cx, cy + 78)], fill=with_alpha(PAPER, 235), width=10)
    draw.line([(cx - 64, cy - 10), (cx + 64, cy - 10)], fill=with_alpha(PAPER, 235), width=10)
    draw.arc([cx - 70, cy + 20, cx + 6, cy + 110], start=20, end=180, fill=with_alpha(PAPER, 235), width=10)
    draw.arc([cx - 6, cy + 20, cx + 70, cy + 110], start=0, end=160, fill=with_alpha(PAPER, 235), width=10)


def m_tempo(img, draw, rng):
    a = NEUTRAL
    cx, cy = CARD_W / 2, CARD_H * 0.42
    ring_glow(img, (cx, cy + 20), 110, a, 60, 6, 8)
    draw.line([(cx, cy - 90), (cx, cy + 70)], fill=with_alpha(INK, 255), width=8)
    draw.polygon([(cx, cy - 96), (cx - 16, cy - 70), (cx + 16, cy - 70)], fill=with_alpha(PAPER, 230))
    draw.line([(cx, cy - 20), (cx + 78, cy + 36)], fill=with_alpha(a, 240), width=8)
    draw.ellipse([cx + 64, cy + 22, cx + 96, cy + 54], fill=with_alpha(ENERGY, 240))
    for i, ang in enumerate((-14, 12)):
        card = Image.new("RGBA", (70, 100), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle([0, 0, 69, 99], radius=8, fill=with_alpha(PAPER, 230),
                             outline=with_alpha(INK, 255), width=3)
        card = card.rotate(ang, expand=True, resample=Image.BICUBIC)
        img.alpha_composite(card, (round(cx - 120 + i * 36), round(cy + 40)))


def m_cross(img, draw, rng):
    cx, cy = CARD_W / 2, CARD_H * 0.5
    ring_glow(img, (cx, cy), 100, ABANDON, 60, 8, 8)
    draw.polygon(blade_polygon(cx, cy, 230, 22, 48), fill=with_alpha(COMPOSURE, 230),
                 outline=with_alpha(INK, 255), width=3)
    draw.polygon(blade_polygon(cx, cy, 230, 22, 132), fill=with_alpha(ABANDON, 230),
                 outline=with_alpha(INK, 255), width=3)
    shield = [(cx, cy - 28), (cx + 22, cy - 16), (cx + 22, cy + 8), (cx, cy + 30),
              (cx - 22, cy + 8), (cx - 22, cy - 16)]
    draw.polygon(shield, fill=with_alpha(BLOCK, 235), outline=with_alpha(PAPER, 220), width=3)


CARD_MOTIFS = {
    "strike": (ABANDON, m_strike, "Slash arc with impact spark (attack)"),
    "block": (BLOCK, m_block, "Layered hex guard shield (defense)"),
    "draw": (NEUTRAL, m_draw, "Fanned cards with motion streaks"),
    "energy": (ENERGY, m_energy, "Faceted amber crystal orb"),
    "weak": (DISABLED, m_weak, "Drooping cracked blade (debuff)"),
    "feint": (ABANDON, m_feint, "Dashed zigzag lunge with afterimage blade"),
    "parry": (BLOCK, m_parry, "Crossed blades with parry spark"),
    "advance": (ABANDON, m_advance, "Striding duelist silhouette with chevrons"),
    "withdraw": (COMPOSURE, m_withdraw, "Receding afterimages with retreat arrow"),
    "focus": (NEUTRAL, m_focus, "Concentric crosshair rings"),
    "pressure": (ABANDON, m_pressure, "Radiating impact rings, all enemies"),
    "recover": (HP, m_recover, "Emerald mending cross with rays (heal)"),
    "tempt": (ALLURE, m_tempt, "Thorned rose with heart bloom (allure)"),
    "tease": (ALLURE, m_tease, "Snapping folding fan with sparkles"),
    "hold_back": (COMPOSURE, m_hold_back, "Coiled rope under a locking bar"),
    "escalate": (ABANDON, m_escalate, "Rising flame tiers with gauge marks"),
    "soften": (ALLURE, m_soften, "Petal drip over a dissolving shield"),
    "break_point": (ABANDON, m_break_point, "Gem fractured at the Allure 7 threshold"),
    "afterglow": (HP, m_afterglow, "Rays breaking through a storm line (post-climax heal)"),
    "mutual_gaze": (ALLURE, m_mutual_gaze, "Two facing silhouettes with a gaze line"),
}


PB_CARD_MOTIFS = {
    "weave_strike": (ABANDON, m_weave_strike, "Two slash arcs, composure then abandon, with a flip mark"),
    "weave_guard": (BLOCK, m_weave_guard, "Woven shield, composure lattice over a guard"),
    "pivot": (NEUTRAL, m_pivot, "Turning arrow between a card and an energy crystal"),
    "measured_cut": (COMPOSURE, m_measured_cut, "Short precise blade with measure ticks and a block bar"),
    "lunge": (ABANDON, m_lunge, "Long lunge blade with three impact sparks"),
    "anchor": (COMPOSURE, m_anchor, "Anchor over a composure shield"),
    "tempo": (NEUTRAL, m_tempo, "Pendulum beside two cards and an energy spark"),
    "cross": (ABANDON, m_cross, "Crossed composure and abandon blades over a small shield"),
}


def build_card(card_id, accent, motif_fn, seed):
    img = card_base(accent, seed)
    draw = ImageDraw.Draw(img, "RGBA")
    motif_fn(img, draw, random.Random(seed))
    return finish_card(img, draw)


# ---------------------------------------------------------------------------
# Enemy portraits
# ---------------------------------------------------------------------------


def portrait_base(accent, seed):
    img = vgrad(CARD_W, CARD_H, mix(accent, SURFACE_DARK, 0.55), INK).convert("RGBA")
    radial_glow(img, (CARD_W / 2, CARD_H * 0.34), 190, accent, 66)
    # spotlight cone to the floor
    cone = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cone)
    cd.polygon([(CARD_W / 2 - 52, 0), (CARD_W / 2 + 52, 0), (CARD_W - 30, CARD_H * 0.86), (30, CARD_H * 0.86)],
               fill=with_alpha(PAPER, 26))
    img.alpha_composite(cone.filter(ImageFilter.GaussianBlur(10)))
    return img


def rim_light(img, shape_layer, accent, offset=(5, -4), blur=6, alpha=190):
    """Colored offset copy of a silhouette layer = anime rim light."""
    rim = Image.new("RGBA", img.size, (0, 0, 0, 0))
    solid = Image.new("RGBA", img.size, (0, 0, 0, 0))
    alpha_ch = shape_layer.split()[3].point(lambda a: min(a, alpha))
    solid.paste(with_alpha(accent, 255), offset, alpha_ch)
    rim.alpha_composite(solid)
    img.alpha_composite(rim.filter(ImageFilter.GaussianBlur(blur)))


def ground_shadow(img, cy=430, rx=110, ry=22):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([CARD_W / 2 - rx, cy - ry, CARD_W / 2 + rx, cy + ry], fill=(0, 0, 0, 150))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(8)))


def figure_layer():
    return Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))


def e_sparring_partner(img, draw, rng, y_offset=36):
    """Wooden practice post: the humble first opponent."""
    a = COMPOSURE
    body = figure_layer()
    d = ImageDraw.Draw(body, "RGBA")
    wood = mix(NEUTRAL, INK, 0.35)
    wood_dark = mix(NEUTRAL, INK, 0.6)
    cx = CARD_W / 2
    # log trunk
    d.rounded_rectangle([cx - 44, 130 + y_offset, cx + 44, 430 + y_offset], radius=26, fill=with_alpha(wood, 255))
    # head post
    d.ellipse([cx - 40, 84 + y_offset, cx + 40, 150 + y_offset], fill=with_alpha(wood, 255))
    d.ellipse([cx - 22, 102 + y_offset, cx - 6, 118 + y_offset], fill=with_alpha(INK, 255))
    d.ellipse([cx + 6, 102 + y_offset, cx + 22, 118 + y_offset], fill=with_alpha(INK, 255))
    # rope wraps
    for i in range(4):
        y = 200 + y_offset + i * 52
        d.line([(cx - 46, y), (cx + 46, y + 16)], fill=with_alpha(wood_dark, 255), width=12)
    # stubby arm pegs
    d.rounded_rectangle([cx - 96, 232 + y_offset, cx - 34, 258 + y_offset], radius=12, fill=with_alpha(wood_dark, 255))
    d.rounded_rectangle([cx + 34, 232 + y_offset, cx + 96, 258 + y_offset], radius=12, fill=with_alpha(wood_dark, 255))
    # wood grain
    for gx in (-18, 6, 24):
        d.line([(cx + gx, 300 + y_offset), (cx + gx + 6, 420 + y_offset)], fill=with_alpha(wood_dark, 200), width=3)
    rim_light(img, body, a, blur=5)
    img.alpha_composite(body)
    ground_shadow(img, 436 + y_offset, 116, 20)


def e_street_duelist(img, draw, rng, y_offset=36):
    """Lean hooded back-alley fighter under a lantern glow."""
    a = ENERGY
    body = figure_layer()
    d = ImageDraw.Draw(body, "RGBA")
    cx = CARD_W / 2
    # hunched lean silhouette
    d.polygon([(cx - 46, 168 + y_offset), (cx + 30, 156 + y_offset), (cx + 54, 240 + y_offset),
               (cx + 40, 424 + y_offset), (cx - 42, 424 + y_offset), (cx - 60, 250 + y_offset)],
              fill=with_alpha(INK, 255))
    # hood + cap brim
    d.polygon([(cx - 40, 176 + y_offset), (cx + 34, 162 + y_offset), (cx + 20, 118 + y_offset), (cx - 28, 124 + y_offset)], fill=with_alpha(INK, 255))
    d.polygon([(cx + 18, 122 + y_offset), (cx + 66, 132 + y_offset), (cx + 20, 142 + y_offset)], fill=with_alpha(INK, 255))
    # relaxed blade at side
    d.line([(cx + 38, 260 + y_offset), (cx + 66, 396 + y_offset)], fill=with_alpha(INK, 255), width=14)
    d.polygon(blade_polygon(cx + 72, cy=416 + y_offset, length=86, width=12, angle_deg=76), fill=with_alpha(PAPER, 220))
    # lantern glow behind shoulder
    d.ellipse([cx - 130, 96 + y_offset, cx - 74, 152 + y_offset], fill=with_alpha(INK, 255))
    rim_light(img, body, a, offset=(6, -3), blur=6)
    img.alpha_composite(body)
    radial_glow(img, (cx - 102, 124 + y_offset), 60, a, 120)
    ground_shadow(img, 428 + y_offset, 100, 18)


def e_twin_blades(img, draw, rng, y_offset=36):
    """Combatant with two blades crossed behind the shoulders."""
    a = ABANDON
    body = figure_layer()
    d = ImageDraw.Draw(body, "RGBA")
    cx = CARD_W / 2
    # twin blades first (behind figure)
    d.polygon(blade_polygon(cx - 52, 210 + y_offset, 300, 26, 58), fill=with_alpha(mix(PAPER, COMPOSURE, 0.3), 235))
    d.polygon(blade_polygon(cx + 52, 210 + y_offset, 300, 26, 122), fill=with_alpha(mix(PAPER, COMPOSURE, 0.3), 235))
    # figure
    d.ellipse([cx - 26, 118 + y_offset, cx + 26, 170 + y_offset], fill=with_alpha(INK, 255))
    d.polygon([(cx - 52, 178 + y_offset), (cx + 52, 178 + y_offset), (cx + 40, 330 + y_offset), (cx - 40, 330 + y_offset)], fill=with_alpha(INK, 255))
    d.polygon([(cx - 40, 330 + y_offset), (cx + 40, 330 + y_offset), (cx + 30, 424 + y_offset), (cx - 30, 424 + y_offset)], fill=with_alpha(INK, 255))
    # sash
    d.line([(cx - 46, 268 + y_offset), (cx + 46, 268 + y_offset)], fill=with_alpha(a, 220), width=10)
    rim_light(img, body, a, offset=(5, -5), blur=6)
    img.alpha_composite(body)
    spark_star(draw, cx - 128, 116 + y_offset, 18, PAPER, 200, points=5)
    spark_star(draw, cx + 128, 116 + y_offset, 18, PAPER, 200, points=5)
    ground_shadow(img, 430 + y_offset, 104, 18)


def e_rival_adept(img, draw, rng, y_offset=36):
    """The elite rival: robed adept with a halo ring and a charge gem."""
    a = NEUTRAL
    body = figure_layer()
    d = ImageDraw.Draw(body, "RGBA")
    cx = CARD_W / 2
    # halo ring behind head
    d.ellipse([cx - 84, 52 + y_offset, cx + 84, 220 + y_offset], outline=with_alpha(a, 220), width=10)
    # robed figure with wide hem
    d.ellipse([cx - 30, 96 + y_offset, cx + 30, 156 + y_offset], fill=with_alpha(INK, 255))
    d.polygon([(cx - 58, 168 + y_offset), (cx + 58, 168 + y_offset), (cx + 96, 432 + y_offset), (cx - 96, 432 + y_offset)], fill=with_alpha(INK, 255))
    # shoulder plates + sash
    d.polygon([(cx - 66, 176 + y_offset), (cx - 30, 160 + y_offset), (cx - 34, 196 + y_offset)], fill=with_alpha(mix(a, INK, 0.4), 255))
    d.polygon([(cx + 66, 176 + y_offset), (cx + 30, 160 + y_offset), (cx + 34, 196 + y_offset)], fill=with_alpha(mix(a, INK, 0.4), 255))
    d.line([(cx - 60, 250 + y_offset), (cx + 60, 250 + y_offset)], fill=with_alpha(ALLURE, 220), width=10)
    rim_light(img, body, a, offset=(5, -5), blur=6)
    img.alpha_composite(body)
    # charge gem on the chest
    radial_glow(img, (cx, 300 + y_offset), 56, ALLURE, 150)
    draw.polygon(regular_polygon(cx, 300 + y_offset, 26, 6), fill=with_alpha(ALLURE, 240), outline=with_alpha(PAPER, 230), width=3)
    ground_shadow(img, 434 + y_offset, 120, 20)


ENEMIES = {
    "e1_sparring_partner": (COMPOSURE, e_sparring_partner, "Wooden practice post, rope wraps"),
    "e2_street_duelist": (ENERGY, e_street_duelist, "Hooded lean silhouette under lantern glow"),
    "e3_twin_blades": (ABANDON, e_twin_blades, "Figure with twin blades crossed behind"),
    "elite_rival_adept": (NEUTRAL, e_rival_adept, "Robed rival with halo ring and charge gem"),
}


def build_enemy(enemy_id, accent, fn, seed):
    img = portrait_base(accent, seed)
    draw = ImageDraw.Draw(img, "RGBA")
    fn(img, draw, random.Random(seed), y_offset=36)
    vignette(img, 96)
    paper_border(draw, CARD_W, CARD_H)
    return img


def build_enemy_sprite(enemy_id, accent, fn, seed):
    """Standing arena sprite: transparent background with soft underglow (RP-8C)."""
    img = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    radial_glow(img, (CARD_W / 2, CARD_H * 0.42), 160, accent, 44)
    draw = ImageDraw.Draw(img, "RGBA")
    fn(img, draw, random.Random(seed), y_offset=36)
    return img


def build_character_card(enemy_id, accent, fn, seed):
    """Character art card: framed portrait card at 1:1.6 (RP-8C)."""
    img = portrait_base(accent, seed)
    draw = ImageDraw.Draw(img, "RGBA")
    fn(img, draw, random.Random(seed), y_offset=36)
    vignette(img, 96)
    paper_border(draw, CARD_W, CARD_H)
    return img


# ---------------------------------------------------------------------------
# Backgrounds
# ---------------------------------------------------------------------------


def petal(layer, x, y, size, angle, color, alpha):
    size = max(2, round(size))
    p = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(p)
    d.ellipse([size * 0.5, size * 0.7, size * 1.5, size * 1.7], fill=with_alpha(color, alpha))
    d.ellipse([size * 0.62, size * 0.5, size * 1.38, size * 1.2], fill=with_alpha(color, alpha))
    layer.alpha_composite(p.rotate(angle, expand=True, resample=Image.BICUBIC),
                          (round(x - size), round(y - size)))


def lantern_bokeh(img, rng, count, y_range, x_range, color=ENERGY):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x = rng.uniform(*x_range)
        y = rng.uniform(*y_range)
        r = rng.uniform(6, 26)
        d.ellipse([x - r, y - r, x + r, y + r], fill=with_alpha(color, rng.randint(28, 84)))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(7)))


def bg_fight_arena():
    seed = 7101
    rng = random.Random(seed)
    img = vgrad(BG_W, BG_H, SURFACE_DARK, INK).convert("RGBA")
    horizon = int(BG_H * 0.62)
    # Allure horizon glow: sapphire -> amber -> rose
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    for x in range(0, BG_W, 6):
        t = x / BG_W
        if t < 0.5:
            c = mix(COMPOSURE, NEUTRAL, t * 2)
        else:
            c = mix(NEUTRAL, ALLURE, (t - 0.5) * 2)
        d.line([(x, horizon - 110), (x, horizon + 26)], fill=with_alpha(c, 60))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(26)))
    # moon
    radial_glow(img, (BG_W * 0.78, BG_H * 0.2), 130, PAPER, 70)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([BG_W * 0.78 - 46, BG_H * 0.2 - 46, BG_W * 0.78 + 46, BG_H * 0.2 + 46],
              fill=with_alpha(PAPER, 150))
    # arena floor with perspective lines from a vanishing point
    vp = (BG_W / 2, horizon)
    d.line([(0, horizon), (BG_W, horizon)], fill=with_alpha(PAPER, 60), width=2)
    for i in range(-8, 9):
        x2 = BG_W / 2 + i * 240
        d.line([vp, (x2, BG_H)], fill=with_alpha(PAPER, 26), width=2)
    for k, t in ((0.30, 60), (0.55, 46), (0.82, 32)):
        y = horizon + (BG_H - horizon) * t
        d.line([(0, y), (BG_W, y)], fill=with_alpha(PAPER, t * 40), width=2)
    # center duel ring on the floor
    d.ellipse([BG_W / 2 - 340, horizon + 150, BG_W / 2 + 340, horizon + 320],
              outline=with_alpha(NEUTRAL, 70), width=5)
    lantern_bokeh(img, rng, 26, (BG_H * 0.14, BG_H * 0.44), (40, BG_W - 40))
    vignette(img, 120)
    return img


def bg_main_menu():
    seed = 7202
    rng = random.Random(seed)
    img = vgrad(BG_W, BG_H, mix(COMPOSURE, SURFACE_DARK, 0.8), INK).convert("RGBA")
    # hero spotlight stage right (art region from the RP-7A menu wireframe)
    radial_glow(img, (BG_W * 0.70, BG_H * 0.42), 330, PAPER, 46)
    radial_glow(img, (BG_W * 0.70, BG_H * 0.46), 220, ALLURE, 40)
    d = ImageDraw.Draw(img, "RGBA")
    # stage ellipse under the hero slot
    d.ellipse([BG_W * 0.70 - 300, BG_H * 0.78, BG_W * 0.70 + 300, BG_H * 0.90],
              outline=with_alpha(PAPER, 60), width=4)
    d.line([(0, BG_H * 0.84), (BG_W, BG_H * 0.84)], fill=with_alpha(PAPER, 34), width=2)
    # drifting petals around the hero region
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    for _ in range(34):
        x = rng.uniform(BG_W * 0.44, BG_W * 0.97)
        y = rng.uniform(BG_H * 0.08, BG_H * 0.9)
        petal(layer, x, y, rng.uniform(6, 16), rng.uniform(0, 360), ALLURE, rng.randint(50, 120))
    img.alpha_composite(layer)
    lantern_bokeh(img, rng, 14, (BG_H * 0.1, BG_H * 0.5), (BG_W * 0.05, BG_W * 0.4), color=NEUTRAL)
    vignette(img, 120)
    return img


BACKGROUNDS = {
    "fight_arena": (bg_fight_arena, "Night duel arena: Allure horizon, moon, perspective floor"),
    "main_menu": (bg_main_menu, "Menu backdrop: hero spotlight stage-right, drifting petals"),
}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    card_dir = GAME_DIR / "data" / "cards" / "p_a"
    data_cards = sorted(p.stem for p in card_dir.glob("*.json"))
    motif_cards = sorted(CARD_MOTIFS)
    if data_cards != motif_cards:
        raise SystemExit(f"card id mismatch:\n data: {data_cards}\n motifs: {motif_cards}")
    pb_dir = GAME_DIR / "data" / "cards" / "p_b"
    pb_cards = sorted(p.stem for p in pb_dir.glob("*.json"))
    pb_motifs = sorted(PB_CARD_MOTIFS)
    if pb_cards != pb_motifs:
        raise SystemExit(f"P-B card id mismatch:\n data: {pb_cards}\n motifs: {pb_motifs}")

    for out_dir in (OUT_CARDS, OUT_ENEMIES, OUT_CHARACTERS, OUT_BACKGROUNDS):
        out_dir.mkdir(parents=True, exist_ok=True)

    written = []
    for index, card_id in enumerate(motif_cards):
        accent, fn, _ = CARD_MOTIFS[card_id]
        path = OUT_CARDS / f"{card_id}.png"
        build_card(card_id, accent, fn, seed=1000 + index * 17).save(path, optimize=True)
        written.append(path)

    for index, card_id in enumerate(pb_motifs):
        accent, fn, _ = PB_CARD_MOTIFS[card_id]
        path = OUT_CARDS / f"{card_id}.png"
        build_card(card_id, accent, fn, seed=5000 + index * 19).save(path, optimize=True)
        written.append(path)

    for index, (enemy_id, (accent, fn, _)) in enumerate(ENEMIES.items()):
        # 1. Existing portrait asset (res://assets/enemies/<id>.png)
        portrait_path = OUT_ENEMIES / f"{enemy_id}.png"
        build_enemy(enemy_id, accent, fn, seed=3000 + index * 23).save(portrait_path, optimize=True)
        written.append(portrait_path)

        # 2. Standing arena sprite (res://assets/enemies/<id>_sprite.png)
        sprite_path = OUT_ENEMIES / f"{enemy_id}_sprite.png"
        build_enemy_sprite(enemy_id, accent, fn, seed=3000 + index * 23).save(sprite_path, optimize=True)
        written.append(sprite_path)

        # 3. Character art card at 1:1.6 (res://assets/characters/<id>.png)
        char_path = OUT_CHARACTERS / f"{enemy_id}.png"
        build_character_card(enemy_id, accent, fn, seed=3000 + index * 23).save(char_path, optimize=True)
        written.append(char_path)

    for name, (fn, _) in BACKGROUNDS.items():
        path = OUT_BACKGROUNDS / f"{name}.png"
        fn().save(path, optimize=True)
        written.append(path)

    for path in written:
        print(f"{path.relative_to(GAME_DIR)} {path.stat().st_size} bytes")
    print(f"{len(written)} placeholder assets written")


if __name__ == "__main__":
    main()
