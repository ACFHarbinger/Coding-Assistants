#!/usr/bin/env python3
"""UI asset registration gate: ui.* rows in the asset manifest (T151/T174/T194).

For every entry in the central asset manifest whose id starts with a known ui prefix:

1. the row is well-formed: kind `ui_icon`, status `draft` or `locked`, a tier word
   (T0/T1/T2), and `path` == `res://art/ui/icons/<id>.svg`;
2. the SVG file exists under `game/` and is hygienic: no `<script>`, no
   event-handler attributes (`on*=`), no external references
   (`href`/`xlink:href`/`url(...)` pointing at http(s), `<image>` with an external
   href, `<foreignObject>`, `<text>` — the icons must render as pure shapes);
3. the PNG export exists and has the exact expected size (PNG IHDR, no imaging
   library needed): icons `res://art/ui/icons/png/<id>_128.png` 128x128 (canonical
   since T161; `exports/` accepted until the move lands), frames
   `res://art/ui/frames/png/<name>_250x400.png` 250x400 (5:8 card ratio, T157),
   widgets `res://art/ui/widgets/png/<id>_<W>x<H>.png` at their 1x 9-slice size
   (T168/T194), card back `res://art/ui/cards/png/card_back_250x400.png`,
   rarity pips `res://art/ui/cards/png/rarity_<name>_128.png` (T178/T194).
   map nodes `res://art/ui/map/png/<id>_128.png` and relics
   `res://art/ui/relics/png/<id>_128.png` (T188/T192, both 128x128 like the
   icons; SVG files are `<id>.svg`). SVG files are `<id>.svg` for
   icons/frames/widgets/map/relics, `card_<id>.svg` for `ui.card.*` and
   `rarity_<name>.svg` for `ui.pip.rarity_*` (T178 file names).
   The PNG gate is hard for `locked` rows; for `draft` rows a missing export is
   reported but does not fail (draft = SVG registered, owner promotes when the
   exports are tracked).

The manifest's own asset_rows_check requires the row's res:// path to exist, so
rows land together with the SVG files. With no `ui.icon.*` rows this prints
`ok (0 ...)` and exits 0.

GPU-free. Run from the repo root:

    python3 pipeline/src/assets/icons/icon_check.py --check    # gate; exit 1 on any problem
"""

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any, cast

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

REPO_ROOT = _paths.REPO_ROOT
GAME_DIR = _paths.GAME_DIR
MANIFEST_PATH = _paths.MANIFEST_PATH

ICON_PREFIX = "ui.icon."
FRAME_PREFIX = "ui.frame.card_"
WIDGET_PREFIX = "ui.widget."
CARD_PREFIX = "ui.card."
PIP_PREFIX = "ui.pip.rarity_"
MAP_PREFIX = "ui.map."
RELIC_PREFIX = "ui.relic."
ICON_DIR = "art/ui/icons"
FRAME_DIR = "art/ui/frames"
WIDGET_DIR = "art/ui/widgets"
CARDS_DIR = "art/ui/cards"
MAP_DIR = "art/ui/map"
RELIC_DIR = "art/ui/relics"
EXPORT_SIZE = 128
FRAME_EXPORT = "250x400"
FRAME_SIZE = (250, 400)
TIER_WORD = re.compile(r"\bT[012]\b")
ALLOWED_STATUSES = ("draft", "locked")

# 9-slice widget 1x sizes (T168 README): buttons 192x64, panel 256x256, tooltip 192x96.
WIDGET_SIZES: dict[str, tuple[int, int]] = {
    "button_normal": (192, 64),
    "button_hover": (192, 64),
    "button_pressed": (192, 64),
    "panel": (256, 256),
    "tooltip": (192, 96),
}


def _widget_png(short: str) -> str:
    w, h = WIDGET_SIZES[short]  # KeyError -> reported as unknown widget id
    return f"{short}_{w}x{h}.png"


# Row specs per manifest prefix: kind, art dir, PNG export name and exact PNG size
# (callables take the id suffix). T174: frames are 5:8 250x400 at 1x; T194: widgets
# carry their 1x 9-slice size, card back is 250x400, rarity pips are 128x128.
ROW_SPECS: dict[str, dict[str, Any]] = {
    ICON_PREFIX: {
        "kind": "ui_icon",
        "dir": ICON_DIR,
        "svg_name": lambda short: f"{short}.svg",
        "png_name": lambda short: f"{short}_{EXPORT_SIZE}.png",
        "png_size": (EXPORT_SIZE, EXPORT_SIZE),
        "png_dirs": ("png", "exports"),
    },
    FRAME_PREFIX: {
        "kind": "ui_frame",
        "dir": FRAME_DIR,
        "svg_name": lambda short: f"{short}.svg",
        "png_name": lambda short: f"{short}_{FRAME_EXPORT}.png",
        "png_size": FRAME_SIZE,
        "png_dirs": ("png",),
    },
    WIDGET_PREFIX: {
        "kind": "ui_widget",
        "dir": WIDGET_DIR,
        "svg_name": lambda short: f"{short}.svg",
        "png_name": _widget_png,
        "png_size": lambda short: WIDGET_SIZES[short],
        "png_dirs": ("png",),
    },
    CARD_PREFIX: {
        "kind": "ui_card",
        "dir": CARDS_DIR,
        "svg_name": lambda short: f"card_{short}.svg",
        "png_name": lambda short: f"card_{short}_250x400.png",
        "png_size": FRAME_SIZE,
        "png_dirs": ("png",),
    },
    PIP_PREFIX: {
        "kind": "ui_pip",
        "dir": CARDS_DIR,
        "svg_name": lambda short: f"rarity_{short}.svg",
        "png_name": lambda short: f"rarity_{short}_{EXPORT_SIZE}.png",
        "png_size": (EXPORT_SIZE, EXPORT_SIZE),
        "png_dirs": ("png",),
    },
    MAP_PREFIX: {
        "kind": "ui_map",
        "dir": MAP_DIR,
        "svg_name": lambda short: f"{short}.svg",
        "png_name": lambda short: f"{short}_{EXPORT_SIZE}.png",
        "png_size": (EXPORT_SIZE, EXPORT_SIZE),
        "png_dirs": ("png",),
    },
    RELIC_PREFIX: {
        "kind": "ui_relic",
        "dir": RELIC_DIR,
        "svg_name": lambda short: f"{short}.svg",
        "png_name": lambda short: f"{short}_{EXPORT_SIZE}.png",
        "png_size": (EXPORT_SIZE, EXPORT_SIZE),
        "png_dirs": ("png",),
    },
}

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


def _spec_for(asset_id: str) -> tuple[str, dict[str, Any]] | None:
    for prefix, spec in ROW_SPECS.items():
        if asset_id.startswith(prefix):
            return prefix, spec
    return None


def check_icon_entry(entry: dict[str, Any]) -> list[str]:
    """All problems for one ui.* manifest row (empty = pass)."""
    asset_id = str(entry.get("id", ""))
    found = _spec_for(asset_id)
    if found is None:
        return [f"manifest:{asset_id}: unknown ui row prefix"]
    prefix, spec = found
    short = asset_id.removeprefix(prefix)
    where = f"manifest:{asset_id}"
    art_dir = str(spec["dir"])
    problems: list[str] = []
    if str(entry.get("kind", "")) != spec["kind"]:
        problems.append(f"{where}: kind must be {spec['kind']!r}")
    if str(entry.get("status", "")) not in ALLOWED_STATUSES:
        problems.append(f"{where}: status must be one of {ALLOWED_STATUSES} (draft until promoted)")
    if not TIER_WORD.search(str(entry.get("tier", ""))):
        problems.append(f"{where}: tier must name T0/T1/T2")
    svg_name = str(spec["svg_name"](short))
    path = str(entry.get("path", ""))
    expected_path = f"res://{art_dir}/{svg_name}"
    if path != expected_path:
        problems.append(f"{where}: path must be {expected_path!r}")
    svg = GAME_DIR / art_dir / svg_name
    if not svg.is_file():
        problems.append(f"{where}: SVG not found at res://{art_dir}/{svg_name}")
        return problems
    problems.extend(f"{where}: SVG {p}" for p in svg_problems(svg.read_text(encoding="utf-8")))
    try:
        png_name = str(spec["png_name"](short))
        raw_size: Any = spec["png_size"]
        png_size_expected = cast(
            "tuple[int, int]", raw_size(short) if callable(raw_size) else raw_size
        )
    except KeyError:
        problems.append(f"{where}: unknown id suffix {short!r} for prefix {prefix!r}")
        return problems
    png: Path | None = None
    for export_dir in spec["png_dirs"]:
        candidate = GAME_DIR / art_dir / export_dir / png_name
        if candidate.is_file():
            png = candidate
            break
    if png is None:
        dirs = "/".join(spec["png_dirs"])
        # hard failure only for locked rows; draft rows are listed as export-pending
        if str(entry.get("status", "")) == "locked":
            problems.append(f"{where}: no PNG export at res://{art_dir}/{dirs}/ ({png_name})")
    else:
        size = png_size(png)
        if size is None:
            problems.append(f"{where}: {png.name} is not a PNG")
        elif size != png_size_expected:
            problems.append(
                f"{where}: {png.name} is {size[0]}x{size[1]}, expected "
                f"{png_size_expected[0]}x{png_size_expected[1]}"
            )
    return problems


def icon_listing(manifest_path: Path = MANIFEST_PATH) -> list[str]:
    """One line per ui.* row with on-disk sizes (T163/T174: confirm exists/size)."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    lines: list[str] = []
    for entry in data.get("assets", []):
        asset_id = str(entry.get("id", ""))
        found = _spec_for(asset_id)
        if found is None:
            continue
        prefix, spec = found
        short = asset_id.removeprefix(prefix)
        art_dir = str(spec["dir"])
        svg = GAME_DIR / art_dir / str(spec["svg_name"](short))
        svg_txt = f"{svg.stat().st_size} B" if svg.is_file() else "MISSING"
        try:
            png_name = str(spec["png_name"](short))
            raw_want: Any = spec["png_size"]
            want = cast("tuple[int, int]", raw_want(short) if callable(raw_want) else raw_want)
        except KeyError:
            lines.append(f"  {asset_id} [{entry.get('status', '?')}]: unknown id suffix")
            continue
        png_txt = "no export (draft ok)"
        for export_dir in spec["png_dirs"]:
            png = GAME_DIR / art_dir / export_dir / png_name
            if png.is_file():
                size = png_size(png)
                dims = f"{size[0]}x{size[1]}" if size else "not-a-png"
                ok = "ok" if size == want else "WRONG SIZE"
                png_txt = f"{png.parent.name}/{png.name} {dims} {png.stat().st_size} B [{ok}]"
                break
        lines.append(f"  {asset_id} [{entry.get('status', '?')}]: svg {svg_txt}, {png_txt}")
    return lines


def check_manifest(manifest_path: Path = MANIFEST_PATH) -> tuple[list[str], int]:
    """(problems, icon row count) for the central manifest."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = [e for e in data.get("assets", []) if _spec_for(str(e.get("id", ""))) is not None]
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
    print(f"icon-check: ok ({count} ui.* row(s) registered)")
    for line in icon_listing(args.manifest):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
