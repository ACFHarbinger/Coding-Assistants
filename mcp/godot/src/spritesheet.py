"""Spritesheet packing and slicing logic for the godot MCP server."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from runtime import error_response
from PIL import Image

from project_constants import MAX_LIST_ITEMS
from toolchain import resolve_path


def natural_sort_key(text: str) -> list[int | str]:
    return [
        int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", text)
    ]


def next_power_of_two(value: int) -> int:
    if value <= 1:
        return 1
    return 1 << (value - 1).bit_length()


def is_power_of_two(value: int) -> bool:
    return value > 0 and (value & (value - 1)) == 0


def infer_animations(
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


def extrude_tile(
    canvas: Image.Image, tile: Image.Image, x: int, y: int, extrude: int
) -> None:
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


def pack_spritesheet_impl(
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
    """Pack PNG frames into a grid or tight spritesheet PNG + JSON metadata."""
    if layout not in ("grid", "tight"):
        return error_response(f"Invalid layout '{layout}'. Expected 'grid' or 'tight'.")
    if padding < 0 or extrude < 0:
        return error_response("padding and extrude must be >= 0.")
    if columns is not None and columns <= 0:
        return error_response("columns must be > 0.")

    frame_paths: list[Path] = []
    if inputs:
        for p in inputs:
            rp = resolve_path(p)
            if not rp.is_file():
                return error_response(f"Input frame not found: {rp}")
            frame_paths.append(rp)
    elif input_dir:
        in_dir = resolve_path(input_dir)
        if not in_dir.is_dir():
            return error_response(f"Input directory not found: {in_dir}")
        matched = [p for p in in_dir.glob(pattern) if p.is_file()]
        matched.sort(key=lambda p: natural_sort_key(p.name))
        frame_paths = matched
    else:
        return error_response("Provide either `inputs` or `input_dir`.")

    if not frame_paths:
        return error_response("No input frames found to pack.")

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
        return error_response(f"Failed to load input frames: {exc}")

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

        for i in range(count):
            col = i % grid_cols
            row = i // grid_cols
            px = extrude + col * (max_w + gap)
            py = extrude + row * (max_h + gap)
            placements.append((px, py))
    else:
        total_area = sum((it["w"] + gap) * (it["h"] + gap) for it in loaded)
        max_item_w = max(it["w"] + 2 * extrude for it in loaded)
        target_w = max(max_item_w, int(math.ceil(math.sqrt(total_area) * 1.2)))

        order = sorted(
            range(count), key=lambda i: (-loaded[i]["h"], -loaded[i]["w"], i)
        )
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
        sheet_w = next_power_of_two(sheet_w)
        sheet_h = next_power_of_two(sheet_h)

    sheet = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))
    frames_meta: list[dict[str, Any]] = []
    for item, (px, py) in zip(loaded, placements):
        if extrude > 0:
            extrude_tile(sheet, item["image"], px, py, extrude)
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

    out_img_path = resolve_path(output_image)
    out_img_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_img_path, format="PNG")

    out_json_path = (
        resolve_path(output_json) if output_json else out_img_path.with_suffix(".json")
    )
    out_json_path.parent.mkdir(parents=True, exist_ok=True)

    frame_names = [f["name"] for f in frames_meta]
    anims_meta = infer_animations(frame_names, fps, animations)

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


def slice_spritesheet_impl(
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
    """Slice a spritesheet PNG into individual frame PNGs."""
    src_path = resolve_path(sheet_path)
    if not src_path.is_file():
        return error_response(f"Spritesheet not found: {src_path}")
    if padding < 0 or margin < 0:
        return error_response("padding and margin must be >= 0.")

    out_dir = resolve_path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        with Image.open(src_path) as raw:
            sheet = raw.convert("RGBA")
    except Exception as exc:
        return error_response(f"Failed to open spritesheet: {exc}")

    sw, sh = sheet.size
    saved_files: list[str] = []

    if metadata_json:
        meta_path = resolve_path(metadata_json)
        if not meta_path.is_file():
            return error_response(f"Metadata JSON not found: {meta_path}")
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            frames = meta.get("frames", [])
        except Exception as exc:
            return error_response(f"Failed to parse metadata JSON: {exc}")
        if not isinstance(frames, list) or not frames:
            return error_response("Metadata JSON contains no frames.")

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

    mode: str
    if columns is not None and rows is not None:
        if columns <= 0 or rows <= 0:
            return error_response("columns and rows must be > 0.")
        usable_w = sw - 2 * margin - (columns - 1) * padding
        usable_h = sh - 2 * margin - (rows - 1) * padding
        if usable_w <= 0 or usable_h <= 0:
            return error_response("Margin/padding exceed spritesheet dimensions.")
        tw = usable_w // columns
        th = usable_h // rows
        cols, rws = columns, rows
        mode = "grid"
    elif tile_width is not None and tile_height is not None:
        if tile_width <= 0 or tile_height <= 0:
            return error_response("tile_width and tile_height must be > 0.")
        tw, th = tile_width, tile_height
        cols = (sw - 2 * margin + padding) // (tw + padding)
        rws = (sh - 2 * margin + padding) // (th + padding)
        mode = "tile_size"
    else:
        return error_response(
            "Provide `metadata_json`, or (`columns` & `rows`), or (`tile_width` & `tile_height`)."
        )

    if tw <= 0 or th <= 0 or cols <= 0 or rws <= 0:
        return error_response("Computed tile dimensions or grid count are zero.")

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
