"""XML parsers for OpenToonz `.tnz` scenes and `.tpl` palettes."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from project_utils import parse_floats, parse_ints, strip_quotes


def parse_tnz_xml(xml_text: str, source_path: str = "<memory>") -> dict[str, Any]:
    """Parse OpenToonz `.tnz` XML content into a structured dictionary."""
    root = ET.fromstring(xml_text)
    if root.tag != "tnz":
        raise ValueError(f"Expected root tag <tnz>, found <{root.tag}>")

    framecount_attr = root.attrib.get("framecount")
    frame_count = (
        int(framecount_attr)
        if framecount_attr and framecount_attr.lstrip("-").isdigit()
        else 0
    )
    tnz_version = root.attrib.get("version")

    gen_el = root.find("generator")
    generator = (
        strip_quotes(gen_el.text) if gen_el is not None and gen_el.text else None
    )

    props = root.find("properties")
    cameras: list[dict[str, Any]] = []
    outputs: list[dict[str, Any]] = []
    bg_color: list[int] | None = None
    fps: float | None = None

    if props is not None:
        for cam in props.findall("./cameras/camera"):
            size = parse_floats(cam.findtext("cameraSize"))
            res = parse_ints(cam.findtext("cameraRes"))
            x_prev = parse_ints(cam.findtext("cameraXPrevalence"))
            cameras.append(
                {
                    "size": size if len(size) == 2 else None,
                    "resolution": res if len(res) == 2 else None,
                    "x_prevalence": x_prev[0] if x_prev else None,
                }
            )

        for out in props.findall("./outputs/output"):
            out_name = out.attrib.get("name", "unnamed")
            out_fps_list = parse_floats(out.findtext("fps"))
            out_fps = out_fps_list[0] if out_fps_list else None
            out_range = parse_ints(out.findtext("range"))
            out_step = parse_ints(out.findtext("step"))
            out_shrink = parse_ints(out.findtext("shrink"))
            out_bpp = parse_ints(out.findtext("bpp"))
            raw_path = out.findtext("path")
            out_entry = {
                "name": out_name,
                "fps": out_fps,
                "range": out_range if len(out_range) == 2 else None,
                "step": out_step[0] if out_step else None,
                "shrink": out_shrink[0] if out_shrink else None,
                "bpp": out_bpp[0] if out_bpp else None,
                "path": strip_quotes(raw_path) if raw_path else None,
            }
            outputs.append(out_entry)
            if out_name == "main" and out_fps is not None:
                fps = out_fps

        if fps is None:
            for out_entry in outputs:
                if out_entry["fps"] is not None:
                    fps = out_entry["fps"]
                    break

        bg_vals = parse_ints(props.findtext("bgColor"))
        if len(bg_vals) == 4:
            bg_color = bg_vals

    levels: list[dict[str, Any]] = []
    levels_parent = root.find("./levelSet/levels")
    if levels_parent is not None:
        for lvl in levels_parent:
            lvl_id = lvl.attrib.get("id")
            lvl_name = strip_quotes(lvl.text or "")
            raw_path = lvl.findtext("path")
            lvl_path = strip_quotes(raw_path) if raw_path else None
            info_el = lvl.find("info")
            dpi_type = info_el.attrib.get("dpiType") if info_el is not None else None
            levels.append(
                {
                    "id": lvl_id,
                    "kind": lvl.tag,
                    "name": lvl_name,
                    "path": lvl_path,
                    "dpi_type": dpi_type,
                }
            )

    columns: list[dict[str, Any]] = []
    max_cell_frame = 0
    cols_parent = root.find("./xsheet/columns")
    if cols_parent is not None:
        for idx, col in enumerate(cols_parent, start=1):
            col_id = col.attrib.get("id")
            status_vals = parse_ints(col.findtext("status"))
            cells_parsed: list[dict[str, Any]] = []
            cells_el = col.find("cells")
            if cells_el is not None:
                for cell in cells_el.findall("cell"):
                    lead_ints = parse_ints(cell.text)
                    row_start = lead_ints[0] if len(lead_ints) >= 1 else None
                    length = lead_ints[1] if len(lead_ints) >= 2 else None
                    ref_level = None
                    frame_id = None
                    increment = None
                    lvl_ref_el = cell.find("level")
                    if lvl_ref_el is not None:
                        ref_level = lvl_ref_el.attrib.get("id")
                        tail_tokens = (lvl_ref_el.tail or "").strip().split()
                        if len(tail_tokens) >= 1:
                            frame_id = tail_tokens[0]
                        if len(tail_tokens) >= 2:
                            try:
                                increment = int(tail_tokens[1])
                            except ValueError:
                                pass
                    if row_start is not None and length is not None:
                        max_cell_frame = max(max_cell_frame, row_start + length)
                    cells_parsed.append(
                        {
                            "row": row_start,
                            "length": length,
                            "level_id": ref_level,
                            "frame_id": frame_id,
                            "increment": increment,
                        }
                    )
            columns.append(
                {
                    "index": idx,
                    "id": col_id,
                    "kind": col.tag,
                    "status": status_vals[0] if status_vals else None,
                    "cell_count": len(cells_parsed),
                    "cells": cells_parsed[:50],
                    "cells_truncated": len(cells_parsed) > 50,
                }
            )

    camera_resolution = (
        cameras[0]["resolution"] if cameras and cameras[0]["resolution"] else None
    )

    return {
        "ok": True,
        "path": source_path,
        "tnz_version": tnz_version,
        "generator": generator,
        "frame_count": frame_count if frame_count > 0 else max_cell_frame,
        "xsheet_max_frame": max_cell_frame,
        "fps": fps,
        "camera_resolution": camera_resolution,
        "cameras": cameras,
        "bg_color": bg_color,
        "outputs": outputs,
        "level_count": len(levels),
        "levels": levels,
        "column_count": len(columns),
        "columns": columns,
    }


def _parse_style_entry(raw_text: str, index: int) -> dict[str, Any]:
    """Parse a single OpenToonz `<style>` text entry.

    Handles both studio-palette global ID prefixes like
    `"|-1464902312_19169-1"black 3 0 0 0 255` and plain styles like
    `color_0 3 255 255 255 0` or `"my color" 3 10 20 30 255`.
    """
    s = raw_text.strip()
    global_id: str | None = None

    if s.startswith('"|'):
        end_quote = s.find('"', 1)
        if end_quote != -1:
            global_id = s[1:end_quote]
            s = s[end_quote + 1 :].lstrip()

    name = f"style_{index}"
    if s.startswith('"'):
        end_quote = s.find('"', 1)
        if end_quote != -1:
            name = s[1:end_quote]
            s = s[end_quote + 1 :].strip()
    else:
        parts = s.split(None, 1)
        if parts:
            name = parts[0]
            s = parts[1] if len(parts) > 1 else ""

    tokens = s.split()
    style_type: int | None = None
    rgba: list[int] | None = None
    extra_params: list[str] = []

    if tokens:
        try:
            style_type = int(tokens[0])
            rest = tokens[1:]
        except ValueError:
            rest = tokens
        if len(rest) >= 4:
            try:
                rgba = [int(rest[0]), int(rest[1]), int(rest[2]), int(rest[3])]
                extra_params = rest[4:]
            except ValueError:
                extra_params = rest
        else:
            extra_params = rest

    hex_rgb = None
    hex_rgba = None
    if rgba is not None and all(0 <= c <= 255 for c in rgba):
        hex_rgb = f"#{rgba[0]:02x}{rgba[1]:02x}{rgba[2]:02x}"
        hex_rgba = f"#{rgba[0]:02x}{rgba[1]:02x}{rgba[2]:02x}{rgba[3]:02x}"

    return {
        "index": index,
        "name": name,
        "global_id": global_id,
        "style_type": style_type,
        "rgba": rgba,
        "hex": hex_rgb,
        "hex_rgba": hex_rgba,
        "extra_params": extra_params,
    }


def parse_tpl_xml(xml_text: str, source_path: str = "<memory>") -> dict[str, Any]:
    """Parse OpenToonz `.tpl` palette XML into structured styles and pages."""
    root = ET.fromstring(xml_text)
    if root.tag != "palette":
        raise ValueError(f"Expected root tag <palette>, found <{root.tag}>")

    palette_name = root.attrib.get("name")
    version_text = root.findtext("version")
    version = version_text.strip() if version_text else None

    styles: list[dict[str, Any]] = []
    styles_el = root.find("styles")
    if styles_el is not None:
        for idx, style_el in enumerate(styles_el.findall("style")):
            styles.append(_parse_style_entry(style_el.text or "", idx))

    pages: list[dict[str, Any]] = []
    pages_el = root.find("stylepages")
    if pages_el is not None:
        for page_el in pages_el.findall("page"):
            page_name = strip_quotes(page_el.findtext("name") or "")
            indices = parse_ints(page_el.findtext("indices"))
            pages.append({"name": page_name, "indices": indices})

    shortcuts = parse_ints(root.findtext("shortcuts"))

    return {
        "ok": True,
        "path": source_path,
        "palette_name": palette_name,
        "version": version,
        "style_count": len(styles),
        "styles": styles,
        "pages": pages,
        "shortcuts": shortcuts,
    }
