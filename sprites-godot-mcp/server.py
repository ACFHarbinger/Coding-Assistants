#!/usr/bin/env python3
"""MCP server for 2D game spritesheets, GIMP raster conversions, and Godot project workflows."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from PIL import Image

SERVER_NAME = "sprites-godot-mcp"
MAX_TEXT_CHARS = 4000
MAX_LIST_ITEMS = 200

TOOL_NAMES = [
    "health",
    "toolchain_info",
    "pack_spritesheet",
    "slice_spritesheet",
    "analyze_sprite",
    "gimp_convert",
    "godot_inspect_project",
    "godot_headless_check",
]

CAPABILITIES = [
    "spritesheet-pack",
    "spritesheet-slice",
    "sprite-analysis",
    "gimp-headless-convert",
    "godot-project-inspect",
    "godot-headless-check",
]

mcp = FastMCP(SERVER_NAME)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _resolve_path(path_str: str) -> Path:
    return Path(path_str).expanduser().resolve()


def _cap_text(text: str | None, limit: int = MAX_TEXT_CHARS) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return f"...(truncated {len(text) - limit} chars)...\n" + text[-limit:]


def _version_sort_key(path: Path) -> tuple[tuple[int, ...], str]:
    nums = tuple(int(n) for n in re.findall(r"\d+", path.name))
    return (nums, path.name)


def _natural_sort_key(text: str) -> list[int | str]:
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", text)]


def _next_power_of_two(value: int) -> int:
    if value <= 1:
        return 1
    return 1 << (value - 1).bit_length()


def _is_power_of_two(value: int) -> bool:
    return value > 0 and (value & (value - 1)) == 0


def _run_version_cmd(cmd: list[str], timeout: int = 10) -> str | None:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = (proc.stdout or proc.stderr or "").strip()
    if not out:
        return None
    return out.splitlines()[0].strip()


def find_godot_binary() -> str | None:
    """Locate Godot binary dynamically per AGENTS.md §6 (never hardcode version numbers)."""
    for env_key in ("GODOT_BIN", "GODOT"):
        env_val = os.environ.get(env_key)
        if env_val:
            candidate = Path(env_val).expanduser()
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate.resolve())

    apps_dir = Path("~/Downloads/Apps").expanduser()
    if apps_dir.is_dir():
        matches = [
            p
            for p in apps_dir.glob("Godot_v*-stable_linux.x86_64")
            if p.is_file() and os.access(p, os.X_OK)
        ]
        if matches:
            matches.sort(key=_version_sort_key, reverse=True)
            return str(matches[0].resolve())

    for name in ("godot4", "godot"):
        found = shutil.which(name)
        if found:
            return str(Path(found).resolve())
    return None


def find_gimp_binary() -> str | None:
    """Locate GIMP binary via GIMP_BIN/GIMP env, PATH, or /usr/bin/gimp."""
    for env_key in ("GIMP_BIN", "GIMP"):
        env_val = os.environ.get(env_key)
        if env_val:
            candidate = Path(env_val).expanduser()
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate.resolve())

    found = shutil.which("gimp")
    if found:
        return str(Path(found).resolve())

    default_path = Path("/usr/bin/gimp")
    if default_path.is_file() and os.access(default_path, os.X_OK):
        return str(default_path)
    return None


def find_imagemagick_binary() -> str | None:
    """Locate ImageMagick (`magick` or `convert`) if installed."""
    for name in ("magick", "convert"):
        found = shutil.which(name)
        if found:
            return str(Path(found).resolve())
    return None


def _parse_gimp_major_version(version_str: str | None) -> int | None:
    if not version_str:
        return None
    m = re.search(r"(\d+)\.(\d+)", version_str)
    if not m:
        return None
    return int(m.group(1))


def _collect_toolchain_info() -> dict[str, Any]:
    godot_bin = find_godot_binary()
    godot_ver = _run_version_cmd([godot_bin, "--version"]) if godot_bin else None

    gimp_bin = find_gimp_binary()
    gimp_ver = _run_version_cmd([gimp_bin, "--version"]) if gimp_bin else None
    gimp_major = _parse_gimp_major_version(gimp_ver)

    im_bin = find_imagemagick_binary()
    im_ver = _run_version_cmd([im_bin, "--version"]) if im_bin else None

    pillow_ver = getattr(Image, "__version__", None)
    if pillow_ver is None:
        import PIL

        pillow_ver = getattr(PIL, "__version__", "unknown")

    return {
        "ok": True,
        "server": SERVER_NAME,
        "binary": godot_bin or gimp_bin,
        "version": godot_ver or gimp_ver,
        "capabilities": list(CAPABILITIES),
        "tools": list(TOOL_NAMES),
        "toolchain": {
            "godot": {
                "available": godot_bin is not None,
                "binary": godot_bin,
                "version": godot_ver,
            },
            "gimp": {
                "available": gimp_bin is not None,
                "binary": gimp_bin,
                "version": gimp_ver,
                "major_version": gimp_major,
            },
            "pillow": {
                "available": True,
                "version": str(pillow_ver),
            },
            "imagemagick": {
                "available": im_bin is not None,
                "binary": im_bin,
                "version": im_ver,
            },
        },
    }


def _infer_animations(
    frame_names: list[str],
    fps: float,
    explicit_animations: dict[str, list[Any]] | None,
) -> dict[str, dict[str, Any]]:
    name_to_idx = {name: i for i, name in enumerate(frame_names)}
    result: dict[str, dict[str, Any]] = {}

    if explicit_animations:
        for anim_name, entries in explicit_animations.items():
            indices: list[int] = []
            resolved_names: list[str] = []
            for entry in entries:
                if isinstance(entry, int):
                    if 0 <= entry < len(frame_names):
                        indices.append(entry)
                        resolved_names.append(frame_names[entry])
                elif isinstance(entry, str) and entry in name_to_idx:
                    idx = name_to_idx[entry]
                    indices.append(idx)
                    resolved_names.append(entry)
            result[anim_name] = {
                "frames": indices,
                "frame_names": resolved_names,
                "fps": fps,
                "loop": True,
            }
        return result

    grouped: dict[str, list[int]] = {}
    for idx, name in enumerate(frame_names):
        m = re.match(r"^(.+?)[_\-\s]+(\d+)$", name)
        key = m.group(1) if m else "default"
        grouped.setdefault(key, []).append(idx)

    for anim_name, indices in grouped.items():
        result[anim_name] = {
            "frames": indices,
            "frame_names": [frame_names[i] for i in indices],
            "fps": fps,
            "loop": True,
        }
    return result


def _extrude_tile(canvas: Image.Image, tile: Image.Image, x: int, y: int, extrude: int) -> None:
    if extrude <= 0:
        return
    tw, th = tile.size
    if tw == 0 or th == 0:
        return
    top_row = tile.crop((0, 0, tw, 1))
    bot_row = tile.crop((0, th - 1, tw, th))
    left_col = tile.crop((0, 0, 1, th))
    right_col = tile.crop((tw - 1, 0, tw, th))

    for e in range(1, extrude + 1):
        canvas.paste(top_row, (x, y - e))
        canvas.paste(bot_row, (x, y + th - 1 + e))
        canvas.paste(left_col, (x - e, y))
        canvas.paste(right_col, (x + tw - 1 + e, y))

    tl = tile.getpixel((0, 0))
    tr = tile.getpixel((tw - 1, 0))
    bl = tile.getpixel((0, th - 1))
    br = tile.getpixel((tw - 1, th - 1))
    for dx in range(1, extrude + 1):
        for dy in range(1, extrude + 1):
            canvas.putpixel((x - dx, y - dy), tl)
            canvas.putpixel((x + tw - 1 + dx, y - dy), tr)
            canvas.putpixel((x - dx, y + th - 1 + dy), bl)
            canvas.putpixel((x + tw - 1 + dx, y + th - 1 + dy), br)


def _snapshot_import_files(project_dir: Path) -> dict[str, tuple[int, int]]:
    snap: dict[str, tuple[int, int]] = {}
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in (".git", ".godot")]
        for fname in files:
            if fname.endswith(".import"):
                fpath = Path(root) / fname
                try:
                    st = fpath.stat()
                    rel = str(fpath.relative_to(project_dir))
                    snap[rel] = (st.st_mtime_ns, st.st_size)
                except OSError:
                    pass
    return snap


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def health() -> dict[str, Any]:
    """Return server health, discovered local binaries (Godot, GIMP, ImageMagick, Pillow), and capabilities."""
    return _collect_toolchain_info()


@mcp.tool()
def toolchain_info() -> dict[str, Any]:
    """Locate Godot binary, GIMP binary, Pillow, and ImageMagick availability and versions."""
    return _collect_toolchain_info()


@mcp.tool()
def pack_spritesheet(
    output_image: str,
    inputs: list[str] | None = None,
    input_dir: str | None = None,
    pattern: str = "*.png",
    output_json: str | None = None,
    layout: str = "grid",
    columns: int | None = None,
    padding: int = 0,
    extrude: int = 0,
    trim_alpha: bool = False,
    power_of_two: bool = False,
    animations: dict[str, list[Any]] | None = None,
    fps: float = 12.0,
) -> dict[str, Any]:
    """Pack PNG frames into a uniform-grid or tight spritesheet PNG + JSON metadata (Godot SpriteFrames-friendly).

    Args:
        output_image: Destination path for the packed PNG spritesheet.
        inputs: Explicit list of input frame PNG paths.
        input_dir: Directory to scan for frames (used if `inputs` is not provided).
        pattern: Glob pattern when scanning `input_dir` (default: "*.png").
        output_json: Destination path for JSON metadata (defaults to `<output_image>.json`).
        layout: Packing layout: "grid" (uniform cells) or "tight" (shelf row packing).
        columns: Number of columns for "grid" layout (auto square-ish if omitted).
        padding: Transparent gap in pixels between frames (default: 0).
        extrude: Edge pixel extrusion around each frame to avoid atlas bleeding (default: 0).
        trim_alpha: Trim transparent borders per frame while preserving original source offsets.
        power_of_two: Pad final sheet dimensions up to the next power of two.
        animations: Optional mapping of animation name -> list of frame indices or frame stems.
        fps: Default FPS recorded in animation & Godot SpriteFrames metadata.
    """
    if layout not in ("grid", "tight"):
        return {"ok": False, "error": f"Invalid layout '{layout}'. Expected 'grid' or 'tight'."}
    if padding < 0 or extrude < 0:
        return {"ok": False, "error": "padding and extrude must be >= 0."}
    if columns is not None and columns <= 0:
        return {"ok": False, "error": "columns must be > 0."}

    frame_paths: list[Path] = []
    if inputs:
        for p in inputs:
            rp = _resolve_path(p)
            if not rp.is_file():
                return {"ok": False, "error": f"Input frame not found: {rp}"}
            frame_paths.append(rp)
    elif input_dir:
        in_dir = _resolve_path(input_dir)
        if not in_dir.is_dir():
            return {"ok": False, "error": f"Input directory not found: {in_dir}"}
        matched = [p for p in in_dir.glob(pattern) if p.is_file()]
        matched.sort(key=lambda p: _natural_sort_key(p.name))
        frame_paths = matched
    else:
        return {"ok": False, "error": "Provide either `inputs` or `input_dir`."}

    if not frame_paths:
        return {"ok": False, "error": "No input frames found to pack."}

    # Load and optionally alpha-trim frames
    loaded: list[dict[str, Any]] = []
    try:
        for idx, fpath in enumerate(frame_paths):
            with Image.open(fpath) as raw:
                im = raw.convert("RGBA")
            src_w, src_h = im.size
            trimmed = False
            sx, sy, sw, sh = 0, 0, src_w, src_h
            if trim_alpha:
                bbox = im.getbbox()
                if bbox is not None:
                    sx, sy, bx2, by2 = bbox
                    sw, sh = bx2 - sx, by2 - sy
                    if (sx, sy, sw, sh) != (0, 0, src_w, src_h):
                        im = im.crop(bbox)
                        trimmed = True
                else:
                    # Fully transparent frame: keep 1x1 transparent pixel
                    im = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
                    sx, sy, sw, sh = 0, 0, 1, 1
                    trimmed = True
            loaded.append(
                {
                    "index": idx,
                    "name": fpath.stem,
                    "source_path": str(fpath),
                    "image": im,
                    "w": im.width,
                    "h": im.height,
                    "source_size": {"w": src_w, "h": src_h},
                    "sprite_source_size": {"x": sx, "y": sy, "w": sw, "h": sh},
                    "trimmed": trimmed,
                }
            )
    except Exception as exc:
        return {"ok": False, "error": f"Failed to load input frames: {exc}"}

    count = len(loaded)
    gap = padding + 2 * extrude
    placements: list[tuple[int, int]] = []
    cell_size: dict[str, int] | None = None
    grid_cols: int | None = None
    grid_rows: int | None = None

    if layout == "grid":
        max_w = max(item["w"] for item in loaded)
        max_h = max(item["h"] for item in loaded)
        cell_size = {"w": max_w, "h": max_h}
        grid_cols = columns if columns is not None else math.ceil(math.sqrt(count))
        grid_cols = min(grid_cols, count)
        grid_rows = math.ceil(count / grid_cols)

        sheet_w = grid_cols * max_w + (grid_cols - 1) * gap + 2 * extrude
        sheet_h = grid_rows * max_h + (grid_rows - 1) * gap + 2 * extrude

        for i, item in enumerate(loaded):
            col = i % grid_cols
            row = i // grid_cols
            px = extrude + col * (max_w + gap)
            py = extrude + row * (max_h + gap)
            placements.append((px, py))
    else:
        # Tight shelf packing sorted by height descending (preserving original index in metadata)
        total_area = sum((it["w"] + gap) * (it["h"] + gap) for it in loaded)
        max_item_w = max(it["w"] + 2 * extrude for it in loaded)
        target_w = max(max_item_w, int(math.ceil(math.sqrt(total_area) * 1.2)))

        order = sorted(range(count), key=lambda i: (-loaded[i]["h"], -loaded[i]["w"], i))
        pos_by_idx: dict[int, tuple[int, int]] = {}
        cur_x = extrude
        cur_y = extrude
        row_h = 0
        sheet_w = 0

        for idx in order:
            it = loaded[idx]
            if cur_x > extrude and cur_x + it["w"] + extrude > target_w:
                cur_x = extrude
                cur_y += row_h + gap
                row_h = 0
            pos_by_idx[idx] = (cur_x, cur_y)
            sheet_w = max(sheet_w, cur_x + it["w"] + extrude)
            row_h = max(row_h, it["h"])
            cur_x += it["w"] + gap

        sheet_h = cur_y + row_h + extrude
        placements = [pos_by_idx[i] for i in range(count)]

    if power_of_two:
        sheet_w = _next_power_of_two(sheet_w)
        sheet_h = _next_power_of_two(sheet_h)

    sheet = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))
    frames_meta: list[dict[str, Any]] = []
    for item, (px, py) in zip(loaded, placements):
        if extrude > 0:
            _extrude_tile(sheet, item["image"], px, py, extrude)
        sheet.paste(item["image"], (px, py))
        frames_meta.append(
            {
                "name": item["name"],
                "index": item["index"],
                "frame": {"x": px, "y": py, "w": item["w"], "h": item["h"]},
                "source_size": item["source_size"],
                "sprite_source_size": item["sprite_source_size"],
                "trimmed": item["trimmed"],
            }
        )

    out_img_path = _resolve_path(output_image)
    out_img_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_img_path, format="PNG")

    out_json_path = (
        _resolve_path(output_json)
        if output_json
        else out_img_path.with_suffix(".json")
    )
    out_json_path.parent.mkdir(parents=True, exist_ok=True)

    frame_names = [f["name"] for f in frames_meta]
    anims_meta = _infer_animations(frame_names, fps, animations)

    godot_anims: list[dict[str, Any]] = []
    for anim_name, anim_data in anims_meta.items():
        g_frames = []
        for idx in anim_data["frames"]:
            fm = frames_meta[idx]
            fr = fm["frame"]
            ss = fm["source_size"]
            sss = fm["sprite_source_size"]
            g_frames.append(
                {
                    "name": fm["name"],
                    "region": [fr["x"], fr["y"], fr["w"], fr["h"]],
                    "margin": [
                        sss["x"],
                        sss["y"],
                        ss["w"] - sss["w"],
                        ss["h"] - sss["h"],
                    ],
                }
            )
        godot_anims.append(
            {
                "name": anim_name,
                "fps": anim_data["fps"],
                "loop": anim_data["loop"],
                "frames": g_frames,
            }
        )

    metadata = {
        "meta": {
            "image": out_img_path.name,
            "size": {"w": sheet_w, "h": sheet_h},
            "layout": layout,
            "padding": padding,
            "extrude": extrude,
            "trim_alpha": trim_alpha,
            "power_of_two": power_of_two,
            "frame_count": count,
            "frame_size": cell_size,
            "columns": grid_cols,
            "rows": grid_rows,
        },
        "frames": frames_meta,
        "animations": anims_meta,
        "godot_sprite_frames": {
            "atlas": out_img_path.name,
            "animations": godot_anims,
        },
    }

    out_json_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "output_image": str(out_img_path),
        "output_json": str(out_json_path),
        "sheet_size": {"w": sheet_w, "h": sheet_h},
        "frame_count": count,
        "layout": layout,
        "frame_size": cell_size,
        "columns": grid_cols,
        "rows": grid_rows,
        "animation_names": list(anims_meta.keys()),
    }


@mcp.tool()
def slice_spritesheet(
    sheet_path: str,
    output_dir: str,
    metadata_json: str | None = None,
    columns: int | None = None,
    rows: int | None = None,
    tile_width: int | None = None,
    tile_height: int | None = None,
    prefix: str = "frame",
    padding: int = 0,
    margin: int = 0,
    skip_empty: bool = False,
    restore_trimmed: bool = True,
) -> dict[str, Any]:
    """Slice a spritesheet PNG into individual frame PNGs by metadata JSON, grid cols x rows, or tile w x h."""
    src_path = _resolve_path(sheet_path)
    if not src_path.is_file():
        return {"ok": False, "error": f"Spritesheet not found: {src_path}"}
    if padding < 0 or margin < 0:
        return {"ok": False, "error": "padding and margin must be >= 0."}

    out_dir = _resolve_path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        with Image.open(src_path) as raw:
            sheet = raw.convert("RGBA")
    except Exception as exc:
        return {"ok": False, "error": f"Failed to open spritesheet: {exc}"}

    sw, sh = sheet.size
    saved_files: list[str] = []

    if metadata_json:
        meta_path = _resolve_path(metadata_json)
        if not meta_path.is_file():
            return {"ok": False, "error": f"Metadata JSON not found: {meta_path}"}
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            frames = meta.get("frames", [])
        except Exception as exc:
            return {"ok": False, "error": f"Failed to parse metadata JSON: {exc}"}
        if not isinstance(frames, list) or not frames:
            return {"ok": False, "error": "Metadata JSON contains no frames."}

        for idx, entry in enumerate(frames):
            fr = entry.get("frame", {})
            fx, fy, fw, fh = int(fr["x"]), int(fr["y"]), int(fr["w"]), int(fr["h"])
            tile = sheet.crop((fx, fy, fx + fw, fy + fh))

            if restore_trimmed and entry.get("trimmed"):
                src_sz = entry.get("source_size", {})
                sss = entry.get("sprite_source_size", {})
                orig_w = int(src_sz.get("w", fw))
                orig_h = int(src_sz.get("h", fh))
                ox = int(sss.get("x", 0))
                oy = int(sss.get("y", 0))
                restored = Image.new("RGBA", (orig_w, orig_h), (0, 0, 0, 0))
                restored.paste(tile, (ox, oy))
                tile = restored

            if skip_empty and tile.getbbox() is None:
                continue

            raw_name = str(entry.get("name") or f"{prefix}_{idx:03d}")
            safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name)
            dest = out_dir / f"{safe_name}.png"
            tile.save(dest, format="PNG")
            saved_files.append(str(dest))

        return {
            "ok": True,
            "mode": "metadata",
            "output_dir": str(out_dir),
            "frame_count": len(saved_files),
            "files": saved_files[:MAX_LIST_ITEMS],
            "truncated": len(saved_files) > MAX_LIST_ITEMS,
        }

    # Grid-based slicing
    mode: str
    if columns is not None and rows is not None:
        if columns <= 0 or rows <= 0:
            return {"ok": False, "error": "columns and rows must be > 0."}
        usable_w = sw - 2 * margin - (columns - 1) * padding
        usable_h = sh - 2 * margin - (rows - 1) * padding
        if usable_w <= 0 or usable_h <= 0:
            return {"ok": False, "error": "Margin/padding exceed spritesheet dimensions."}
        tw = usable_w // columns
        th = usable_h // rows
        cols, rws = columns, rows
        mode = "grid"
    elif tile_width is not None and tile_height is not None:
        if tile_width <= 0 or tile_height <= 0:
            return {"ok": False, "error": "tile_width and tile_height must be > 0."}
        tw, th = tile_width, tile_height
        cols = (sw - 2 * margin + padding) // (tw + padding)
        rws = (sh - 2 * margin + padding) // (th + padding)
        mode = "tile_size"
    else:
        return {
            "ok": False,
            "error": "Provide `metadata_json`, or (`columns` & `rows`), or (`tile_width` & `tile_height`).",
        }

    if tw <= 0 or th <= 0 or cols <= 0 or rws <= 0:
        return {"ok": False, "error": "Computed tile dimensions or grid count are zero."}

    idx = 0
    for r in range(rws):
        for c in range(cols):
            x0 = margin + c * (tw + padding)
            y0 = margin + r * (th + padding)
            x1 = x0 + tw
            y1 = y0 + th
            if x1 > sw or y1 > sh:
                continue
            tile = sheet.crop((x0, y0, x1, y1))
            if skip_empty and tile.getbbox() is None:
                continue
            dest = out_dir / f"{prefix}_{idx:03d}.png"
            tile.save(dest, format="PNG")
            saved_files.append(str(dest))
            idx += 1

    return {
        "ok": True,
        "mode": mode,
        "output_dir": str(out_dir),
        "tile_size": {"w": tw, "h": th},
        "columns": cols,
        "rows": rws,
        "frame_count": len(saved_files),
        "files": saved_files[:MAX_LIST_ITEMS],
        "truncated": len(saved_files) > MAX_LIST_ITEMS,
    }


@mcp.tool()
def analyze_sprite(image_path: str, top_colors_limit: int = 10) -> dict[str, Any]:
    """Inspect a sprite PNG: dimensions, alpha bbox, POT/alignment checks, palette/color count, and pivot suggestions."""
    path = _resolve_path(image_path)
    if not path.is_file():
        return {"ok": False, "error": f"Image not found: {path}"}

    try:
        with Image.open(path) as raw:
            orig_mode = raw.mode
            has_alpha = "A" in raw.getbands() or "transparency" in raw.info
            im = raw.convert("RGBA")
    except Exception as exc:
        return {"ok": False, "error": f"Failed to open image: {exc}"}

    w, h = im.size
    total_pixels = w * h
    bbox = im.getbbox()
    if bbox is not None:
        bx0, by0, bx1, by1 = bbox
        bw, bh = bx1 - bx0, by1 - by0
        alpha_bbox: dict[str, int] | None = {"x": bx0, "y": by0, "w": bw, "h": bh}
    else:
        alpha_bbox = None

    # Count visible (alpha > 0) pixels and unique colors
    if hasattr(im, "get_flattened_data"):
        pixels = list(im.get_flattened_data())
    else:
        pixels = list(im.getdata())
    visible_rgba = [p for p in pixels if p[3] > 0]
    opaque_count = len(visible_rgba)
    transparent_count = total_pixels - opaque_count
    transparent_ratio = round(transparent_count / total_pixels, 4) if total_pixels else 0.0

    rgba_counts = Counter(visible_rgba)
    unique_rgb = {(r, g, b) for (r, g, b, _) in rgba_counts}
    limit = max(1, min(top_colors_limit, 32))
    top_colors = []
    for (r, g, b, a), cnt in rgba_counts.most_common(limit):
        top_colors.append(
            {
                "hex": f"#{r:02x}{g:02x}{b:02x}{a:02x}",
                "rgba": [r, g, b, a],
                "count": cnt,
                "ratio": round(cnt / opaque_count, 4) if opaque_count else 0.0,
            }
        )

    def _pivot(px: float, py: float) -> dict[str, Any]:
        return {
            "x": round(px, 2),
            "y": round(py, 2),
            "normalized": {
                "x": round(px / w, 4) if w else 0.0,
                "y": round(py / h, 4) if h else 0.0,
            },
        }

    pivots: dict[str, Any] = {
        "center": _pivot(w / 2.0, h / 2.0),
        "bottom_center": _pivot(w / 2.0, float(h)),
    }
    if alpha_bbox is not None:
        pivots["bbox_center"] = _pivot(
            alpha_bbox["x"] + alpha_bbox["w"] / 2.0,
            alpha_bbox["y"] + alpha_bbox["h"] / 2.0,
        )
        pivots["bbox_bottom_center"] = _pivot(
            alpha_bbox["x"] + alpha_bbox["w"] / 2.0,
            float(alpha_bbox["y"] + alpha_bbox["h"]),
        )

    trim_w_saved = (w - alpha_bbox["w"]) if alpha_bbox else w
    trim_h_saved = (h - alpha_bbox["h"]) if alpha_bbox else h

    return {
        "ok": True,
        "path": str(path),
        "dimensions": {"width": w, "height": h},
        "mode": orig_mode,
        "has_alpha": has_alpha,
        "alpha_bbox": alpha_bbox,
        "opaque_pixel_count": opaque_count,
        "transparent_ratio": transparent_ratio,
        "trim_savings": {
            "can_trim": (trim_w_saved > 0 or trim_h_saved > 0),
            "width_saved": trim_w_saved,
            "height_saved": trim_h_saved,
        },
        "alignment": {
            "is_power_of_two": _is_power_of_two(w) and _is_power_of_two(h),
            "width_pot": _is_power_of_two(w),
            "height_pot": _is_power_of_two(h),
            "next_pot": {"w": _next_power_of_two(w), "h": _next_power_of_two(h)},
            "divisible_by_4": (w % 4 == 0 and h % 4 == 0),
            "divisible_by_8": (w % 8 == 0 and h % 8 == 0),
            "divisible_by_16": (w % 16 == 0 and h % 16 == 0),
            "is_square": (w == h),
        },
        "colors": {
            "unique_rgba_count": len(rgba_counts),
            "unique_rgb_count": len(unique_rgb),
            "top_colors": top_colors,
        },
        "pivot_suggestions": pivots,
    }


@mcp.tool()
def gimp_convert(
    input_path: str,
    output_path: str,
    width: int | None = None,
    height: int | None = None,
    flatten: bool = False,
    timeout: int = 60,
) -> dict[str, Any]:
    """Run headless GIMP batch convert/export (e.g. .xcf to .png, .png to .xcf, optional resize/flatten)."""
    src = _resolve_path(input_path)
    if not src.is_file():
        return {"ok": False, "error": f"Input file not found: {src}"}
    if (width is not None and width <= 0) or (height is not None and height <= 0):
        return {"ok": False, "error": "width and height must be > 0 when specified."}

    gimp_bin = find_gimp_binary()
    if not gimp_bin:
        return {"ok": False, "error": "GIMP binary not found (checked GIMP_BIN, GIMP, PATH, /usr/bin/gimp)."}

    dst = _resolve_path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    gimp_ver = _run_version_cmd([gimp_bin, "--version"])
    major = _parse_gimp_major_version(gimp_ver) or 3

    env = os.environ.copy()
    # Scrub uv/virtualenv overrides so GIMP's system python-fu plug-in finds system python3 + gi
    venv_dir = env.pop("VIRTUAL_ENV", None)
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    if venv_dir and "PATH" in env:
        venv_bin = str(Path(venv_dir) / "bin")
        env["PATH"] = os.pathsep.join(
            p for p in env["PATH"].split(os.pathsep) if p != venv_bin
        )
    env["GIMP_MCP_INPUT"] = str(src)
    env["GIMP_MCP_OUTPUT"] = str(dst)
    env["GIMP_MCP_WIDTH"] = str(width or 0)
    env["GIMP_MCP_HEIGHT"] = str(height or 0)
    env["GIMP_MCP_FLATTEN"] = "1" if flatten else "0"

    if major >= 3:
        py_script = (
            "import os, gi; "
            "gi.require_version('Gimp', '3.0'); "
            "from gi.repository import Gimp, Gio; "
            "src = os.environ['GIMP_MCP_INPUT']; "
            "dst = os.environ['GIMP_MCP_OUTPUT']; "
            "w = int(os.environ.get('GIMP_MCP_WIDTH', '0')); "
            "h = int(os.environ.get('GIMP_MCP_HEIGHT', '0')); "
            "fl = os.environ.get('GIMP_MCP_FLATTEN', '0') == '1'; "
            "img = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(src)); "
            "assert img is not None, f'Failed to load {src}'; "
            "tw = w if w > 0 else img.get_width(); "
            "th = h if h > 0 else img.get_height(); "
            "(img.scale(tw, th) if (tw != img.get_width() or th != img.get_height()) else None); "
            "(img.flatten() if fl else None); "
            "ok = Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, img, Gio.File.new_for_path(dst)); "
            "img.delete(); "
            "assert ok, f'Failed to save {dst}'"
        )
        cmd = [
            gimp_bin,
            "-i",
            "-d",
            "-f",
            "--batch-interpreter=python-fu-eval",
            "-b",
            py_script,
            "--quit",
        ]
    else:
        # GIMP 2.x Script-Fu fallback
        src_esc = str(src).replace("\\", "\\\\").replace('"', '\\"')
        dst_esc = str(dst).replace("\\", "\\\\").replace('"', '\\"')
        scale_expr = ""
        if width or height:
            w_expr = str(width) if width else "(car (gimp-image-width image))"
            h_expr = str(height) if height else "(car (gimp-image-height image))"
            scale_expr = f"(gimp-image-scale image {w_expr} {h_expr})"
        merge_expr = (
            "(gimp-image-flatten image)"
            if flatten
            else "(gimp-image-merge-visible-layers image CLIP-TO-IMAGE)"
        )
        sf_script = (
            f'(let* ((image (car (gimp-file-load RUN-NONINTERACTIVE "{src_esc}" "{src_esc}"))) '
            f"(drawable (car {merge_expr}))) "
            f"{scale_expr} "
            f'(gimp-file-save RUN-NONINTERACTIVE image drawable "{dst_esc}" "{dst_esc}") '
            f"(gimp-image-delete image))"
        )
        cmd = [gimp_bin, "-i", "-d", "-f", "-b", sf_script, "-b", "(gimp-quit 0)"]

    try:
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "error": f"GIMP conversion timed out after {timeout}s.",
            "gimp_binary": gimp_bin,
        }
    except OSError as exc:
        return {"ok": False, "error": f"Failed to launch GIMP: {exc}", "gimp_binary": gimp_bin}

    exists = dst.is_file()
    ok = proc.returncode == 0 and exists
    result: dict[str, Any] = {
        "ok": ok,
        "input_path": str(src),
        "output_path": str(dst),
        "gimp_binary": gimp_bin,
        "gimp_version": gimp_ver,
        "returncode": proc.returncode,
        "output_size_bytes": dst.stat().st_size if exists else 0,
        "stdout": _cap_text(proc.stdout),
        "stderr": _cap_text(proc.stderr),
    }
    if not ok:
        result["error"] = (
            f"GIMP exited with code {proc.returncode}"
            if proc.returncode != 0
            else "GIMP exited 0 but output file was not created."
        )
    return result


# ---------------------------------------------------------------------------
# Godot pure-Python inspection
# ---------------------------------------------------------------------------

_RES_PATH_RE = re.compile(r'"(res://[^"\s]+)"')
_EXT_RES_RE = re.compile(
    r'^\[ext_resource\s+[^\]]*path="(res://[^"]+)"[^\]]*\]', re.MULTILINE
)
_TSCN_NODE_RE = re.compile(
    r'^\[node\s+name="([^"]+)"(?:\s+type="([^"]+)")?(?:\s+parent="([^"]+)")?',
    re.MULTILINE,
)


def _parse_project_godot(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    section = ""
    config_version: int | None = None
    project_name: str | None = None
    main_scene: str | None = None
    features: list[str] = []
    autoloads: dict[str, str] = {}
    res_refs: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()

        if section == "" and key == "config_version":
            try:
                config_version = int(val)
            except ValueError:
                pass
        elif section == "application":
            if key == "config/name":
                project_name = val.strip('"')
            elif key == "run/main_scene":
                main_scene = val.strip('"')
            elif key == "config/features":
                features = re.findall(r'"([^"]+)"', val)
        elif section == "autoload":
            autoloads[key] = val.strip('"').lstrip("*")

        for m in _RES_PATH_RE.finditer(val):
            ref = m.group(1)
            # Strip autoload "*" prefix if present inside quotes
            if ref.startswith("*res://"):
                ref = ref[1:]
            res_refs.append(ref)

    return {
        "config_version": config_version,
        "project_name": project_name,
        "main_scene": main_scene,
        "features": features,
        "autoloads": autoloads,
        "res_refs": res_refs,
    }


def _inspect_tscn_file(path: Path, project_dir: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    nodes = _TSCN_NODE_RE.findall(text)
    root_name = nodes[0][0] if nodes else None
    root_type = nodes[0][1] if nodes else None
    ext_refs = _EXT_RES_RE.findall(text)
    all_refs = list(dict.fromkeys(ext_refs + _RES_PATH_RE.findall(text)))
    return {
        "file": str(path.relative_to(project_dir)),
        "root_name": root_name,
        "root_type": root_type,
        "node_count": len(nodes),
        "ext_resource_count": len(ext_refs),
        "res_refs": all_refs,
    }


@mcp.tool()
def godot_inspect_project(
    project_dir: str,
    include_addons: bool = False,
    max_files: int = 500,
) -> dict[str, Any]:
    """Inspect a Godot project purely in Python (project.godot, .tscn/.tres references, broken res:// paths)."""
    proj = _resolve_path(project_dir)
    if not proj.is_dir():
        return {"ok": False, "error": f"Project directory not found: {proj}"}
    proj_file = proj / "project.godot"
    if not proj_file.is_file():
        return {"ok": False, "error": f"project.godot not found in: {proj}"}

    parsed_proj = _parse_project_godot(proj_file)

    tscn_files: list[Path] = []
    tres_files: list[Path] = []
    skip_dirs = {".git", ".godot", ".import"}
    if not include_addons:
        skip_dirs.add("addons")

    for root, dirs, files in os.walk(proj):
        dirs[:] = sorted(d for d in dirs if d not in skip_dirs)
        for fname in sorted(files):
            if fname.endswith(".tscn"):
                tscn_files.append(Path(root) / fname)
            elif fname.endswith(".tres"):
                tres_files.append(Path(root) / fname)

    scanned_limit = max(1, max_files)
    scenes_summary: list[dict[str, Any]] = []
    broken_refs: list[dict[str, str]] = []
    total_refs_checked = 0

    def _check_refs(source_rel: str, refs: list[str]) -> None:
        nonlocal total_refs_checked
        for ref in refs:
            if not ref.startswith("res://"):
                continue
            rel_target = ref[len("res://") :]
            # Ignore Godot generated cache paths or UID-only references
            if not rel_target or rel_target.startswith(".godot/"):
                continue
            # Strip sub-resource fragment (e.g. res://foo.tscn::1)
            rel_target = rel_target.split("::", 1)[0]
            total_refs_checked += 1
            expected = proj / rel_target
            if not expected.exists():
                broken_refs.append(
                    {
                        "source_file": source_rel,
                        "res_path": ref,
                        "expected_file": str(expected),
                    }
                )

    _check_refs("project.godot", parsed_proj["res_refs"])
    for autoload_name, autoload_path in parsed_proj["autoloads"].items():
        if autoload_path.startswith("res://"):
            _check_refs(f"project.godot[autoload:{autoload_name}]", [autoload_path])

    for tscn in tscn_files[:scanned_limit]:
        info = _inspect_tscn_file(tscn, proj)
        _check_refs(info["file"], info["res_refs"])
        scenes_summary.append(
            {
                "file": info["file"],
                "root_name": info["root_name"],
                "root_type": info["root_type"],
                "node_count": info["node_count"],
                "ext_resource_count": info["ext_resource_count"],
            }
        )

    for tres in tres_files[:scanned_limit]:
        text = tres.read_text(encoding="utf-8", errors="replace")
        refs = list(dict.fromkeys(_EXT_RES_RE.findall(text) + _RES_PATH_RE.findall(text)))
        _check_refs(str(tres.relative_to(proj)), refs)

    return {
        "ok": True,
        "project_dir": str(proj),
        "project_name": parsed_proj["project_name"],
        "config_version": parsed_proj["config_version"],
        "features": parsed_proj["features"],
        "main_scene": parsed_proj["main_scene"],
        "autoloads": parsed_proj["autoloads"],
        "scene_count": len(tscn_files),
        "resource_count": len(tres_files),
        "scenes": scenes_summary[:MAX_LIST_ITEMS],
        "scenes_truncated": len(scenes_summary) > MAX_LIST_ITEMS,
        "total_references_checked": total_refs_checked,
        "broken_reference_count": len(broken_refs),
        "broken_references": broken_refs[:MAX_LIST_ITEMS],
        "broken_references_truncated": len(broken_refs) > MAX_LIST_ITEMS,
    }


@mcp.tool()
def godot_headless_check(
    project_dir: str,
    script_path: str | None = None,
    timeout: int = 30,
    check_imports: bool = True,
) -> dict[str, Any]:
    """Run Godot --headless --check-only validation safely without running --import (per AGENTS.md §6).

    Args:
        project_dir: Path to Godot project directory containing `project.godot`.
        script_path: Optional GDScript path (`res://...` or filesystem path) to validate with `--script`.
        timeout: Subprocess timeout in seconds (default: 30).
        check_imports: Detect if any `.import` sidecars changed during the run (default: True).
    """
    proj = _resolve_path(project_dir)
    if not proj.is_dir() or not (proj / "project.godot").is_file():
        return {"ok": False, "error": f"Valid Godot project (with project.godot) not found at: {proj}"}

    godot_bin = find_godot_binary()
    if not godot_bin:
        return {
            "ok": False,
            "error": "Godot binary not found (checked GODOT_BIN, GODOT, ~/Downloads/Apps/Godot_v*-stable_linux.x86_64, PATH).",
        }

    cmd = [godot_bin, "--headless", "--path", str(proj)]
    if script_path:
        if script_path.startswith("res://"):
            cmd.extend(["--script", script_path])
        else:
            sp = _resolve_path(script_path)
            if not sp.is_file():
                return {"ok": False, "error": f"Script file not found: {sp}"}
            cmd.extend(["--script", str(sp)])
    cmd.extend(["--check-only", "--quit"])

    before_imports = _snapshot_import_files(proj) if check_imports else {}

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        timed_out = False
        returncode = proc.returncode
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        returncode = -1
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    except OSError as exc:
        return {"ok": False, "error": f"Failed to execute Godot: {exc}", "godot_binary": godot_bin}

    dirty_imports: list[str] = []
    if check_imports:
        after_imports = _snapshot_import_files(proj)
        for rel, meta in after_imports.items():
            if before_imports.get(rel) != meta:
                dirty_imports.append(rel)

    combined_lines = (stdout + "\n" + stderr).splitlines()
    errors = [ln.strip() for ln in combined_lines if "ERROR:" in ln or "SCRIPT ERROR:" in ln or "Parse Error:" in ln]
    warnings = [ln.strip() for ln in combined_lines if "WARNING:" in ln]

    ok = (not timed_out) and (returncode == 0) and (len(errors) == 0)
    result: dict[str, Any] = {
        "ok": ok,
        "godot_binary": godot_bin,
        "command": cmd,
        "returncode": returncode,
        "timed_out": timed_out,
        "error_count": len(errors),
        "errors": errors[:50],
        "warning_count": len(warnings),
        "warnings": warnings[:50],
        "dirty_import_files": dirty_imports[:50],
        "stdout": _cap_text(stdout),
        "stderr": _cap_text(stderr),
    }
    if not ok:
        if timed_out:
            result["error"] = f"Godot headless check timed out after {timeout}s."
        elif errors:
            result["error"] = errors[0]
        else:
            result["error"] = f"Godot exited with code {returncode}."
    return result


if __name__ == "__main__":
    mcp.run(transport="stdio")
