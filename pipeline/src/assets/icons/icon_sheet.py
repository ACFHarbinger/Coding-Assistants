#!/usr/bin/env python3
"""Rebuild the UI icon review sheets from the tracked SVG masters (T172).

``contact_sheet.png`` shows every icon at 128 px and at native 32 px on
both review backgrounds (dark navy UI ``#16192E`` and parchment ``#F4ECE0``).
``pairs_bw32.png`` adds pure-grayscale rows so silhouette pairs can be
judged without colour. Reads ``game/art/ui/<dir>/<id>.svg`` (``_template``
excluded; default ``icons`` — T192 generalised the tool so ``relics`` and
future sets reuse it) and the canonical ``png/<id>_32.png`` exports; run the
Inkscape export loop first when SVGs changed (see .agent/workflows/svg-icon.md).

CPU only. No Godot scene is edited.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

GAME_DIR = _paths.GAME_DIR
ART_UI_DIR = _paths.ART_UI_DIR
DEFAULT_DIR = "icons"
DARK = (22, 25, 46)  # #16192E navy_shadow
PARCHMENT = (244, 236, 224)  # #F4ECE0
LABEL_H = 14
PAD = 6


def icon_ids(icon_dir: Path) -> list[str]:
    ids = sorted(p.stem for p in icon_dir.glob("*.svg") if p.stem != "_template")
    if not ids:
        raise ValueError(f"no icon SVGs found in {icon_dir}")
    return ids


def _cell_rows(
    ids: list[str],
    px: int,
    rows: list[tuple[str, tuple[int, int, int], bool]],
    icon_dir: Path,
) -> Image.Image:
    """One row per (label, background, grayscale) entry, one column per icon."""
    width = PAD + len(ids) * (px + PAD)
    height = PAD + len(rows) * (px + LABEL_H + PAD)
    sheet = Image.new("RGB", (width, height), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for row, (label, bg, gray) in enumerate(rows):
        y0 = PAD + row * (px + LABEL_H + PAD)
        for col, icon_id in enumerate(ids):
            x0 = PAD + col * (px + PAD)
            draw.rectangle([x0, y0, x0 + px - 1, y0 + px - 1], fill=bg)
            png = icon_dir / "png" / f"{icon_id}_{px}.png"
            if not png.is_file():
                raise ValueError(f"missing export {png} (run the Inkscape export loop first)")
            with Image.open(png) as im:
                im = im.convert("RGBA")
                if gray:
                    alpha = im.getchannel("A")
                    lum = im.convert("L")
                    im = Image.merge("RGBA", (lum, lum, lum, alpha))
                sheet.paste(im, (x0, y0), im)
        draw.text((PAD, y0 + px + 2), label, fill=(200, 200, 210))
    return sheet


def build_contact_sheet(ids: list[str], icon_dir: Path) -> Path:
    rows = [
        ("128 dark", DARK, False),
        ("128 parchment", PARCHMENT, False),
        ("32 dark", DARK, False),
        ("32 parchment", PARCHMENT, False),
    ]
    # The 128 and 32 blocks need different cell sizes; render two grids.
    top = _cell_rows(ids, 128, rows[:2], icon_dir)
    bottom = _cell_rows(ids, 32, rows[2:], icon_dir)
    sheet = Image.new("RGB", (max(top.width, bottom.width), top.height + bottom.height), (24, 24, 28))
    sheet.paste(top, (0, 0))
    sheet.paste(bottom, (0, top.height))
    out = icon_dir / "contact_sheet.png"
    sheet.save(out)
    return out


def build_pairs_sheet(ids: list[str], icon_dir: Path) -> Path:
    rows = [
        ("32 colour dark", DARK, False),
        ("32 colour parchment", PARCHMENT, False),
        ("32 gray dark", DARK, True),
        ("32 gray parchment", PARCHMENT, True),
    ]
    sheet = _cell_rows(ids, 32, rows, icon_dir)
    out = icon_dir / "pairs_bw32.png"
    sheet.save(out)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--dir",
        default=DEFAULT_DIR,
        help=f"art/ui sub-directory of SVG masters (default: {DEFAULT_DIR})",
    )
    args = parser.parse_args(argv)
    icon_dir = ART_UI_DIR / args.dir
    if not icon_dir.is_dir():
        print(f"icon-sheet: no such directory {icon_dir}")
        return 1
    ids = icon_ids(icon_dir)
    contact = build_contact_sheet(ids, icon_dir)
    pairs = build_pairs_sheet(ids, icon_dir)
    print(f"icon-sheet: {len(ids)} icon(s) -> {contact}, {pairs}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
