"""Pure-Python SVG XML document inspection without spawning Inkscape."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from mcp_common import error_response, ok_response

from .constants import MAX_TEXT_PREVIEW, NS_INKSCAPE, NS_SODIPODI, NS_XLINK


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _parse_style(style_str: str | None) -> dict[str, str]:
    result: dict[str, str] = {}
    if not style_str:
        return result
    for part in style_str.split(";"):
        if ":" in part:
            key, value = part.split(":", 1)
            k = key.strip().lower()
            v = value.strip()
            if k:
                result[k] = v
    return result


def parse_svg_document(svg_path: Path, max_objects: int = 200) -> dict[str, Any]:
    if not svg_path.exists():
        return error_response(f"SVG file not found: {svg_path}")
    if not svg_path.is_file():
        return error_response(f"Path is not a file: {svg_path}")

    try:
        file_size = svg_path.stat().st_size
        raw_text = svg_path.read_text(encoding="utf-8")
        root = ET.fromstring(raw_text)
    except UnicodeDecodeError as exc:
        return error_response(f"SVG file is not valid UTF-8: {exc}")
    except ET.ParseError as exc:
        return error_response(f"Invalid SVG XML: {exc}")
    except OSError as exc:
        return error_response(f"Failed to read SVG file: {exc}")

    root_tag = _local_name(root.tag)
    if root_tag != "svg":
        return error_response(f"Root XML element is <{root_tag}>, expected <svg>.")

    width = root.attrib.get("width")
    height = root.attrib.get("height")
    viewbox_raw = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    viewbox_parsed: list[float] | None = None
    if viewbox_raw:
        parts = re.split(r"[\s,]+", viewbox_raw.strip())
        if len(parts) == 4:
            try:
                viewbox_parsed = [float(p) for p in parts]
            except ValueError:
                viewbox_parsed = None

    inkscape_version = root.attrib.get(f"{{{NS_INKSCAPE}}}version")
    docname = root.attrib.get(f"{{{NS_SODIPODI}}}docname")

    layers: list[dict[str, Any]] = []
    named_objects: list[dict[str, Any]] = []
    text_elements: list[dict[str, Any]] = []
    embedded_images: list[dict[str, Any]] = []
    element_counts: dict[str, int] = {}
    total_named_objects = 0
    has_inkscape_metadata = bool(inkscape_version or docname)
    cap = max(1, min(int(max_objects), 1000))

    def _walk(elem: ET.Element, current_layer_id: str | None, in_defs: bool) -> None:
        nonlocal total_named_objects, has_inkscape_metadata

        tag_local = _local_name(elem.tag)
        element_counts[tag_local] = element_counts.get(tag_local, 0) + 1

        if elem.tag.startswith(f"{{{NS_INKSCAPE}}}") or elem.tag.startswith(
            f"{{{NS_SODIPODI}}}"
        ):
            has_inkscape_metadata = True
        for attr_key in elem.attrib:
            if attr_key.startswith(f"{{{NS_INKSCAPE}}}") or attr_key.startswith(
                f"{{{NS_SODIPODI}}}"
            ):
                has_inkscape_metadata = True
                break

        next_in_defs = in_defs or tag_local == "defs"
        next_layer_id = current_layer_id

        elem_id = elem.attrib.get("id")
        label = elem.attrib.get(f"{{{NS_INKSCAPE}}}label")
        groupmode = elem.attrib.get(f"{{{NS_INKSCAPE}}}groupmode")
        style = _parse_style(elem.attrib.get("style"))

        if tag_local == "g" and groupmode == "layer":
            display_val = style.get("display", elem.attrib.get("display", "")).lower()
            visible = display_val != "none"
            opacity_raw = style.get("opacity", elem.attrib.get("opacity", "1"))
            try:
                opacity = float(opacity_raw)
            except ValueError:
                opacity = 1.0
            layers.append(
                {
                    "id": elem_id,
                    "label": label or elem_id or "",
                    "visible": visible,
                    "opacity": opacity,
                    "child_count": len(list(elem)),
                }
            )
            next_layer_id = elem_id or current_layer_id

        if elem is not root and elem_id and not next_in_defs:
            total_named_objects += 1
            if len(named_objects) < cap:
                entry: dict[str, Any] = {"id": elem_id, "tag": tag_local}
                if label:
                    entry["label"] = label
                if next_layer_id and next_layer_id != elem_id:
                    entry["layer_id"] = next_layer_id
                named_objects.append(entry)

        if tag_local == "text" and not next_in_defs:
            text_content = "".join(elem.itertext()).strip()
            if len(text_content) > MAX_TEXT_PREVIEW:
                text_content = text_content[:MAX_TEXT_PREVIEW] + "..."
            text_entry: dict[str, Any] = {"id": elem_id, "text": text_content}
            font_family = style.get("font-family") or elem.attrib.get("font-family")
            font_size = style.get("font-size") or elem.attrib.get("font-size")
            if font_family:
                text_entry["font_family"] = font_family
            if font_size:
                text_entry["font_size"] = font_size
            if len(text_elements) < cap:
                text_elements.append(text_entry)

        if tag_local == "image" and not next_in_defs:
            href = (
                elem.attrib.get(f"{{{NS_XLINK}}}href") or elem.attrib.get("href") or ""
            )
            if href.startswith("data:"):
                href_type = "data_uri"
                header = href.split(",", 1)[0]
                mime_match = re.match(r"data:([^;,]+)", header)
                mime_type = mime_match.group(1) if mime_match else None
                href_preview = header[:80]
            elif href:
                href_type = "external"
                mime_type = None
                href_preview = href[:120]
            else:
                href_type = "empty"
                mime_type = None
                href_preview = ""
            if len(embedded_images) < cap:
                embedded_images.append(
                    {
                        "id": elem_id,
                        "href_type": href_type,
                        "mime_type": mime_type,
                        "href_preview": href_preview,
                        "width": elem.attrib.get("width"),
                        "height": elem.attrib.get("height"),
                    }
                )

        for child in elem:
            _walk(child, next_layer_id, next_in_defs)

    _walk(root, None, False)

    return ok_response(
        path=str(svg_path),
        file_size_bytes=file_size,
        width=width,
        height=height,
        viewBox=viewbox_raw,
        viewBox_values=viewbox_parsed,
        inkscape_version=inkscape_version,
        docname=docname,
        has_inkscape_metadata=has_inkscape_metadata,
        layers=layers,
        named_objects=named_objects,
        total_named_objects=total_named_objects,
        named_objects_truncated=total_named_objects > len(named_objects),
        text_elements=text_elements,
        embedded_images=embedded_images,
        element_counts=element_counts,
    )
