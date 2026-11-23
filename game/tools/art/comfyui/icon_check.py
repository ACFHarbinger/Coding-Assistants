#!/usr/bin/env python3
"""UI icon registration gate: `ui.icon.<id>` rows in the asset manifest (T151).

For every entry in the central asset manifest whose id starts with `ui.icon.`:

1. the row is well-formed: kind `ui_icon`, status `draft` or `locked`, a tier word
   (T0/T1/T2), and `path` == `res://art/ui/icons/<id>.svg`;
2. the SVG file exists under `game/`, and its PNG export
   `res://art/ui/icons/png/<id>_128.png` exists and is exactly 128x128
   (PNG IHDR, no imaging library needed);
3. the SVG is hygienic: no `<script>`, no event-handler attributes (`on*=`),
   no external references (`href`/`xlink:href`/`url(...)` pointing at http(s),
   `<image>` with an external href, `<foreignObject>`, `<text>` — the icons must
   render as pure shapes).
2. the SVG file exists under `game/` and is hygienic: no `<script>`, no
   event-handler attributes (`on*=`), no external references
   (`href`/`xlink:href`/`url(...)` pointing at http(s), `<image>` with an external
   href, `<foreignObject>`, `<text>` — the icons must render as pure shapes);
3. the PNG export exists and is exactly 128x128 (PNG IHDR, no imaging library
   needed) at `res://art/ui/icons/png/<id>_128.png` (canonical since T161) or
   `res://art/ui/icons/exports/<id>_128.png` (T151 layout, accepted until the
   move lands). The PNG gate is hard for `locked` rows; for `draft` rows a
   missing export is reported but does not fail (draft = SVG registered, owner
   promotes when the exports are tracked).

The manifest's own asset_rows_check requires the row's res:// path to exist, so
rows land together with the SVG files. With no `ui.icon.*` rows this prints
`ok (0 ...)` and exits 0.

GPU-free. Run from the repo root:

    python3 game/tools/art/comfyui/icon_check.py --check    # gate; exit 1 on any problem
"""

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
GAME_DIR = REPO_ROOT / "game"
MANIFEST_PATH = GAME_DIR / "data" / "assets" / "manifest.json"

ICON_PREFIX = "ui.icon."
ICON_DIR = "art/ui/icons"
EXPORT_SIZE = 128
TIER_WORD = re.compile(r"\bT[012]\b")
ALLOWED_STATUSES = ("draft", "locked")

# SVG hygiene patterns (T151): scripts, event handlers, external refs, text.
SVG_FORBIDDEN = (
    ("<script", "script element"),
    ("<foreignobject", "foreignObject element"),
    ("<text", "text element (icons must be pure shapes)"),
    (r"\son[a-z]+\s*=", "event-handler attribute"),
    (r"""(?:xlink:)?href\s*=\s*["']https?://""", "external href"),
    (r"""url\(\s*["']?https?://""", "external url() reference"),
    (r"""<image[^>]+href\s*=\s*["']https?://""", "external image href"),
)
# xmlns declarations are namespaces, not external references.
XMLNS = re.compile(r"""xmlns(:[a-z]+)?\s*=\s*["']https?://[^"']+["']""")


def png_size(path: Path) -> tuple[int, int] | None:
    """(width, height) from the PNG IHDR chunk, or None when not a PNG."""
    data = path.read_bytes()[:33]
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def svg_problems(text: str) -> list[str]:
    """Hygiene problems in one SVG document (empty list = clean)."""
    problems: list[str] = []
    cleaned = XMLNS.sub("", text)
    lowered = cleaned.lower()
    for pattern, label in SVG_FORBIDDEN:
        if re.search(pattern, lowered):
            problems.append(f"forbidden {label} (/{pattern}/)")
    return problems


def check_icon_entry(entry: dict[str, Any]) -> list[str]:
    """All problems for one `ui.icon.*` manifest entry (empty list = pass)."""
    asset_id = str(entry.get("id", ""))
    short = asset_id.removeprefix(ICON_PREFIX)
    where = f"manifest:{asset_id}"
    problems: list[str] = []
    if str(entry.get("kind", "")) != "ui_icon":
        problems.append(f"{where}: kind must be 'ui_icon'")
    if str(entry.get("status", "")) not in ALLOWED_STATUSES:
        problems.append(f"{where}: status must be one of {ALLOWED_STATUSES} (draft until promoted)")
    if not TIER_WORD.search(str(entry.get("tier", ""))):
        problems.append(f"{where}: tier must name T0/T1/T2")
    path = str(entry.get("path", ""))
    expected_path = f"res://{ICON_DIR}/{short}.svg"
    if path != expected_path:
        problems.append(f"{where}: path must be {expected_path!r}")
    svg = GAME_DIR / ICON_DIR / f"{short}.svg"
    if not svg.is_file():
        problems.append(f"{where}: SVG not found at res://{ICON_DIR}/{short}.svg")
        return problems
    problems.extend(f"{where}: SVG {p}" for p in svg_problems(svg.read_text(encoding="utf-8")))
    png = GAME_DIR / ICON_DIR / "png" / f"{short}_{EXPORT_SIZE}.png"
    if not png.is_file():
        problems.append(
            f"{where}: PNG export not found at res://{ICON_DIR}/png/{short}_{EXPORT_SIZE}.png"
        )
    png: Path | None = None
    for export_dir in ("png", "exports"):  # png/ canonical since T161
        candidate = GAME_DIR / ICON_DIR / export_dir / f"{short}_{EXPORT_SIZE}.png"
        if candidate.is_file():
            png = candidate
            break
    if png is None:
        # hard failure only for locked rows; draft rows are listed as export-pending
        if str(entry.get("status", "")) == "locked":
            problems.append(
                f"{where}: no {EXPORT_SIZE}px PNG export at res://{ICON_DIR}/png/ or "
                f"exports/ ({short}_{EXPORT_SIZE}.png)"
            )
    else:
        size = png_size(png)
        if size is None:
            problems.append(f"{where}: {png.name} is not a PNG")
        elif size != (EXPORT_SIZE, EXPORT_SIZE):
            problems.append(
                f"{where}: {png.name} is {size[0]}x{size[1]}, expected {EXPORT_SIZE}x{EXPORT_SIZE}"
            )
    return problems


def icon_listing(manifest_path: Path = MANIFEST_PATH) -> list[str]:
    """One line per ui.icon.* row with on-disk sizes (T163: confirm exists/size)."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    lines: list[str] = []
    for entry in data.get("assets", []):
        asset_id = str(entry.get("id", ""))
        if not asset_id.startswith(ICON_PREFIX):
            continue
        short = asset_id.removeprefix(ICON_PREFIX)
        svg = GAME_DIR / ICON_DIR / f"{short}.svg"
        svg_txt = f"{svg.stat().st_size} B" if svg.is_file() else "MISSING"
        png_txt = "no 128px export (draft ok)"
        for export_dir in ("png", "exports"):
            png = GAME_DIR / ICON_DIR / export_dir / f"{short}_{EXPORT_SIZE}.png"
            if png.is_file():
                size = png_size(png)
                dims = f"{size[0]}x{size[1]}" if size else "not-a-png"
                png_txt = f"{png.parent.name}/{png.name} {dims} {png.stat().st_size} B"
                break
        lines.append(f"  {asset_id} [{entry.get('status', '?')}]: svg {svg_txt}, {png_txt}")
    return lines


def check_manifest(manifest_path: Path = MANIFEST_PATH) -> tuple[list[str], int]:
    """(problems, icon row count) for the central manifest."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = [e for e in data.get("assets", []) if str(e.get("id", "")).startswith(ICON_PREFIX)]
    problems: list[str] = []
    for entry in entries:
        problems.extend(check_icon_entry(entry))
    return problems, len(entries)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--check", action="store_true", help="gate; exit 1 on any problem")
    args = parser.parse_args(argv)
    problems, count = check_manifest(args.manifest)
    if problems:
        for problem in problems:
            print(f"icon-check: {problem}", file=sys.stderr)
        print(f"icon-check: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(f"icon-check: ok ({count} ui.icon row(s) registered)")
    for line in icon_listing(args.manifest):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
