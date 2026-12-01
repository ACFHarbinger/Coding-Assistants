"""Inkscape CLI MCP server (stdio via FastMCP).

Provides practical tools for SVG inspection, headless export, multi-size icon
batching, exact bounding-box queries, and plain SVG optimization.
"""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

SERVER_NAME = "inkscape-mcp"
SUPPORTED_EXPORT_FORMATS = ("png", "svg", "pdf", "eps", "ps", "emf", "wmf", "xaml")
DEFAULT_ICON_SIZES = [16, 32, 64, 128, 256, 512]
MAX_STDERR_CHARS = 2000
MAX_STDOUT_CHARS = 4000
MAX_TEXT_PREVIEW = 200

NS_SVG = "http://www.w3.org/2000/svg"
NS_INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
NS_SODIPODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
NS_XLINK = "http://www.w3.org/1999/xlink"

TOOL_NAMES = [
    "health",
    "inkscape_info",
    "inspect_svg",
    "export_svg",
    "batch_export_icons",
    "query_bounds",
    "optimize_plain_svg",
]

CAPABILITIES = [
    "svg_inspect",
    "svg_export",
    "batch_icon_export",
    "query_bounds",
    "plain_svg_optimize",
]

mcp = FastMCP(SERVER_NAME)


def _tail(text: str | None, limit: int = MAX_STDERR_CHARS) -> str:
    if not text:
        return ""
    stripped = text.strip()
    if len(stripped) <= limit:
        return stripped
    return "..." + stripped[-limit:]


def _resolve_path(path_str: str) -> Path:
    return Path(path_str).expanduser().resolve()


def _sanitize_filename_token(token: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", token.strip())
    cleaned = cleaned.strip("._-")
    return cleaned or "object"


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


def _read_png_dimensions(png_path: Path) -> tuple[int | None, int | None]:
    """Read (width, height) from a PNG IHDR chunk without external dependencies."""
    try:
        with png_path.open("rb") as fh:
            header = fh.read(24)
        if len(header) == 24 and header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
            width, height = struct.unpack(">II", header[16:24])
            return int(width), int(height)
    except OSError:
        pass
    return None, None


def find_inkscape_binary() -> str | None:
    """Locate the Inkscape binary via INKSCAPE_BIN override or PATH."""
    override = os.environ.get("INKSCAPE_BIN", "").strip()
    if override:
        override_path = Path(override).expanduser()
        if override_path.is_file() and os.access(override_path, os.X_OK):
            return str(override_path.resolve())
        resolved = shutil.which(override)
        if resolved:
            return resolved
        return None

    found = shutil.which("inkscape")
    if found:
        return found

    fallback = Path("/usr/bin/inkscape")
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return str(fallback)
    return None


def _get_inkscape_version(binary: str, timeout_seconds: int = 15) -> str | None:
    try:
        proc = subprocess.run(
            [binary, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    output = (proc.stdout or proc.stderr or "").strip()
    if not output:
        return None
    first_line = output.splitlines()[0].strip()
    return first_line


def _run_inkscape(
    args: list[str],
    timeout_seconds: int = 120,
) -> tuple[bool, dict[str, Any]]:
    """Run Inkscape with the given arguments (never shell=True)."""
    binary = find_inkscape_binary()
    if not binary:
        return False, {
            "ok": False,
            "error": (
                "Inkscape binary not found. Install Inkscape or set INKSCAPE_BIN "
                "to the executable path."
            ),
        }

    cmd = [binary, *args]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=max(1, int(timeout_seconds)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, {
            "ok": False,
            "error": f"Inkscape command timed out after {timeout_seconds}s.",
            "command": cmd,
        }
    except OSError as exc:
        return False, {
            "ok": False,
            "error": f"Failed to execute Inkscape: {exc}",
            "command": cmd,
        }

    if proc.returncode != 0:
        return False, {
            "ok": False,
            "error": f"Inkscape exited with status {proc.returncode}.",
            "returncode": proc.returncode,
            "command": cmd,
            "stdout_tail": _tail(proc.stdout, MAX_STDOUT_CHARS),
            "stderr_tail": _tail(proc.stderr, MAX_STDERR_CHARS),
        }

    return True, {
        "command": cmd,
        "stdout": proc.stdout or "",
        "stderr_tail": _tail(proc.stderr, MAX_STDERR_CHARS),
    }


def _build_info_payload() -> dict[str, Any]:
    binary = find_inkscape_binary()
    if not binary:
        return {
            "ok": False,
            "server": SERVER_NAME,
            "binary": None,
            "version": None,
            "capabilities": list(CAPABILITIES),
            "tools": list(TOOL_NAMES),
            "supported_export_formats": list(SUPPORTED_EXPORT_FORMATS),
            "error": "Inkscape binary not found on PATH or INKSCAPE_BIN.",
        }

    version = _get_inkscape_version(binary)
    return {
        "ok": version is not None,
        "server": SERVER_NAME,
        "binary": binary,
        "version": version,
        "capabilities": list(CAPABILITIES),
        "tools": list(TOOL_NAMES),
        "supported_export_formats": list(SUPPORTED_EXPORT_FORMATS),
        **(
            {}
            if version is not None
            else {"error": f"Inkscape binary at {binary} did not report a version."}
        ),
    }


@mcp.tool()
def health() -> dict[str, Any]:
    """Check server health, locate the Inkscape binary, and report version and capabilities."""
    return _build_info_payload()


@mcp.tool()
def inkscape_info() -> dict[str, Any]:
    """Locate Inkscape, report its version, capabilities, and supported export formats."""
    return _build_info_payload()


def _parse_svg_document(svg_path: Path, max_objects: int = 200) -> dict[str, Any]:
    if not svg_path.exists():
        return {"ok": False, "error": f"SVG file not found: {svg_path}"}
    if not svg_path.is_file():
        return {"ok": False, "error": f"Path is not a file: {svg_path}"}

    try:
        file_size = svg_path.stat().st_size
        raw_text = svg_path.read_text(encoding="utf-8")
        root = ET.fromstring(raw_text)
    except UnicodeDecodeError as exc:
        return {"ok": False, "error": f"SVG file is not valid UTF-8: {exc}"}
    except ET.ParseError as exc:
        return {"ok": False, "error": f"Invalid SVG XML: {exc}"}
    except OSError as exc:
        return {"ok": False, "error": f"Failed to read SVG file: {exc}"}

    root_tag = _local_name(root.tag)
    if root_tag != "svg":
        return {
            "ok": False,
            "error": f"Root XML element is <{root_tag}>, expected <svg>.",
        }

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

        if elem.tag.startswith(f"{{{NS_INKSCAPE}}}") or elem.tag.startswith(f"{{{NS_SODIPODI}}}"):
            has_inkscape_metadata = True
        for attr_key in elem.attrib:
            if attr_key.startswith(f"{{{NS_INKSCAPE}}}") or attr_key.startswith(f"{{{NS_SODIPODI}}}"):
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
                entry: dict[str, Any] = {
                    "id": elem_id,
                    "tag": tag_local,
                }
                if label:
                    entry["label"] = label
                if next_layer_id and next_layer_id != elem_id:
                    entry["layer_id"] = next_layer_id
                named_objects.append(entry)

        if tag_local == "text" and not next_in_defs:
            text_content = "".join(elem.itertext()).strip()
            if len(text_content) > MAX_TEXT_PREVIEW:
                text_content = text_content[:MAX_TEXT_PREVIEW] + "..."
            text_entry: dict[str, Any] = {
                "id": elem_id,
                "text": text_content,
            }
            font_family = style.get("font-family") or elem.attrib.get("font-family")
            font_size = style.get("font-size") or elem.attrib.get("font-size")
            if font_family:
                text_entry["font_family"] = font_family
            if font_size:
                text_entry["font_size"] = font_size
            if len(text_elements) < cap:
                text_elements.append(text_entry)

        if tag_local == "image" and not next_in_defs:
            href = elem.attrib.get(f"{{{NS_XLINK}}}href") or elem.attrib.get("href") or ""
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

    return {
        "ok": True,
        "path": str(svg_path),
        "file_size_bytes": file_size,
        "width": width,
        "height": height,
        "viewBox": viewbox_raw,
        "viewBox_values": viewbox_parsed,
        "inkscape_version": inkscape_version,
        "docname": docname,
        "has_inkscape_metadata": has_inkscape_metadata,
        "layers": layers,
        "named_objects": named_objects,
        "total_named_objects": total_named_objects,
        "named_objects_truncated": total_named_objects > len(named_objects),
        "text_elements": text_elements,
        "embedded_images": embedded_images,
        "element_counts": element_counts,
    }


@mcp.tool()
def inspect_svg(svg_path: str, max_objects: int = 200) -> dict[str, Any]:
    """Parse an SVG file in Python without spawning Inkscape GUI.

    Returns dimensions, viewBox, Inkscape layers (`inkscape:label`), named object
    IDs, text elements, embedded images, and element counts.
    """
    return _parse_svg_document(_resolve_path(svg_path), max_objects=max_objects)


def _validate_area_arg(area: str | None) -> tuple[list[str], str | None]:
    if area is None or area == "":
        return [], None
    lower = area.strip().lower()
    if lower == "page":
        return ["--export-area-page"], None
    if lower == "drawing":
        return ["--export-area-drawing"], None
    parts = area.strip().split(":")
    if len(parts) == 4:
        try:
            coords = [float(p) for p in parts]
        except ValueError:
            return [], f"Invalid area '{area}': expected 'page', 'drawing', or 'x0:y0:x1:y1'."
        if coords[2] <= coords[0] or coords[3] <= coords[1]:
            return [], f"Invalid area '{area}': x1 must be > x0 and y1 must be > y0."
        return [f"--export-area={area.strip()}"], None
    return [], f"Invalid area '{area}': expected 'page', 'drawing', or 'x0:y0:x1:y1'."


@mcp.tool()
def export_svg(
    svg_path: str,
    output_path: str,
    export_type: str | None = None,
    area: str = "page",
    export_id: str | None = None,
    export_id_only: bool = False,
    width: int | None = None,
    height: int | None = None,
    dpi: float | None = None,
    background: str | None = None,
    background_opacity: float | None = None,
    plain_svg: bool = False,
    text_to_path: bool = False,
    area_snap: bool = False,
    overwrite: bool = True,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Export an SVG (full page, drawing, custom area, or specific object ID) via Inkscape CLI.

    Supports PNG (with custom width/height/DPI/background), PDF, plain SVG, EPS, PS, etc.
    """
    in_path = _resolve_path(svg_path)
    out_path = _resolve_path(output_path)

    if not in_path.exists() or not in_path.is_file():
        return {"ok": False, "error": f"Input SVG file not found: {in_path}"}

    if out_path.exists() and not overwrite:
        return {"ok": False, "error": f"Output file already exists and overwrite=False: {out_path}"}

    fmt = (export_type or out_path.suffix.lstrip(".")).strip().lower()
    if not fmt:
        return {
            "ok": False,
            "error": "Could not determine export_type; pass export_type or include a file extension.",
        }
    if fmt not in SUPPORTED_EXPORT_FORMATS:
        return {
            "ok": False,
            "error": (
                f"Unsupported export_type '{fmt}'. "
                f"Supported: {', '.join(SUPPORTED_EXPORT_FORMATS)}."
            ),
        }

    if width is not None and width <= 0:
        return {"ok": False, "error": "width must be a positive integer."}
    if height is not None and height <= 0:
        return {"ok": False, "error": "height must be a positive integer."}
    if dpi is not None and dpi <= 0:
        return {"ok": False, "error": "dpi must be positive."}
    if background_opacity is not None and not (0.0 <= background_opacity <= 1.0):
        return {"ok": False, "error": "background_opacity must be between 0.0 and 1.0."}

    args: list[str] = [
        str(in_path),
        f"--export-type={fmt}",
        f"--export-filename={out_path}",
    ]

    if export_id:
        args.append(f"--export-id={export_id}")
        if export_id_only:
            args.append("--export-id-only")
    else:
        area_flags, area_err = _validate_area_arg(area)
        if area_err:
            return {"ok": False, "error": area_err}
        args.extend(area_flags)

    if width is not None:
        args.append(f"--export-width={int(width)}")
    if height is not None:
        args.append(f"--export-height={int(height)}")
    if dpi is not None:
        args.append(f"--export-dpi={dpi}")
    if background is not None:
        args.append(f"--export-background={background}")
    if background_opacity is not None:
        args.append(f"--export-background-opacity={background_opacity}")
    if plain_svg and fmt == "svg":
        args.append("--export-plain-svg")
    if text_to_path:
        args.append("--export-text-to-path")
    if area_snap:
        args.append("--export-area-snap")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    ok, res = _run_inkscape(args, timeout_seconds=timeout_seconds)
    if not ok:
        return res

    if not out_path.exists():
        return {
            "ok": False,
            "error": f"Inkscape succeeded but output file was not created: {out_path}",
            "command": res["command"],
            "stderr_tail": res["stderr_tail"],
        }

    file_size = out_path.stat().st_size
    pixel_w: int | None = None
    pixel_h: int | None = None
    if fmt == "png":
        pixel_w, pixel_h = _read_png_dimensions(out_path)

    payload: dict[str, Any] = {
        "ok": True,
        "svg_path": str(in_path),
        "output_path": str(out_path),
        "export_type": fmt,
        "file_size_bytes": file_size,
        "command": res["command"],
    }
    if fmt == "png":
        payload["pixel_width"] = pixel_w
        payload["pixel_height"] = pixel_h
    if res["stderr_tail"]:
        payload["stderr_tail"] = res["stderr_tail"]
    return payload


@mcp.tool()
def batch_export_icons(
    svg_path: str,
    output_dir: str,
    sizes: list[int] | None = None,
    export_ids: list[str] | None = None,
    all_layers: bool = False,
    export_id_only: bool = True,
    area: str = "page",
    prefix: str | None = None,
    background: str | None = None,
    background_opacity: float | None = 0.0,
    square: bool = True,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Export an SVG (or named object IDs / visible layers) at multiple icon pixel sizes.

    Defaults to sizes [16, 32, 64, 128, 256, 512] with transparent background.
    """
    in_path = _resolve_path(svg_path)
    out_dir = _resolve_path(output_dir)

    if not in_path.exists() or not in_path.is_file():
        return {"ok": False, "error": f"Input SVG file not found: {in_path}"}

    target_sizes = list(DEFAULT_ICON_SIZES if sizes is None else sizes)
    if not target_sizes:
        return {"ok": False, "error": "sizes must contain at least one pixel size."}
    for size in target_sizes:
        if not isinstance(size, int) or size <= 0 or size > 16384:
            return {
                "ok": False,
                "error": f"Invalid icon size '{size}': must be an integer between 1 and 16384.",
            }

    targets: list[tuple[str | None, str]] = []
    skipped_hidden_layers: list[str] = []
    base_prefix = _sanitize_filename_token(prefix if prefix else in_path.stem)

    if export_ids is not None:
        if not export_ids:
            return {"ok": False, "error": "export_ids was provided but is empty."}
        for obj_id in export_ids:
            token = _sanitize_filename_token(obj_id)
            targets.append((obj_id, f"{base_prefix}_{token}"))
    elif all_layers:
        parsed = _parse_svg_document(in_path)
        if not parsed.get("ok"):
            return parsed
        for layer in parsed.get("layers", []):
            layer_id = layer.get("id")
            if not layer_id:
                continue
            if not layer.get("visible", True):
                skipped_hidden_layers.append(layer_id)
                continue
            label_token = _sanitize_filename_token(layer.get("label") or layer_id)
            targets.append((layer_id, f"{base_prefix}_{label_token}"))
        if not targets:
            return {
                "ok": False,
                "error": "all_layers=True requested, but no visible Inkscape layers with IDs were found.",
                "skipped_hidden_layers": skipped_hidden_layers,
            }
    else:
        targets.append((None, base_prefix))

    out_dir.mkdir(parents=True, exist_ok=True)
    exported: list[dict[str, Any]] = []
    failed_count = 0

    for target_id, name_stem in targets:
        for size in target_sizes:
            out_file = out_dir / f"{name_stem}_{size}.png"
            result = export_svg(
                svg_path=str(in_path),
                output_path=str(out_file),
                export_type="png",
                area=area,
                export_id=target_id,
                export_id_only=export_id_only if target_id else False,
                width=size,
                height=size if square else None,
                background=background,
                background_opacity=background_opacity,
                overwrite=True,
                timeout_seconds=timeout_seconds,
            )
            if result.get("ok"):
                exported.append(
                    {
                        "target": target_id or "__document__",
                        "size": size,
                        "path": result["output_path"],
                        "file_size_bytes": result["file_size_bytes"],
                        "pixel_width": result.get("pixel_width"),
                        "pixel_height": result.get("pixel_height"),
                        "ok": True,
                    }
                )
            else:
                failed_count += 1
                exported.append(
                    {
                        "target": target_id or "__document__",
                        "size": size,
                        "path": str(out_file),
                        "ok": False,
                        "error": result.get("error", "Unknown export error"),
                    }
                )

    payload: dict[str, Any] = {
        "ok": failed_count == 0,
        "svg_path": str(in_path),
        "output_dir": str(out_dir),
        "total_exported": len(exported) - failed_count,
        "failed_count": failed_count,
        "files": exported,
    }
    if skipped_hidden_layers:
        payload["skipped_hidden_layers"] = skipped_hidden_layers
    if failed_count > 0:
        payload["error"] = f"{failed_count} of {len(exported)} icon exports failed."
    return payload


@mcp.tool()
def query_bounds(
    svg_path: str,
    object_ids: list[str] | None = None,
    max_objects: int = 500,
    timeout_seconds: int = 60,
) -> dict[str, Any]:
    """Run `inkscape --query-all` to get exact bounding boxes (id, x, y, width, height)."""
    in_path = _resolve_path(svg_path)
    if not in_path.exists() or not in_path.is_file():
        return {"ok": False, "error": f"Input SVG file not found: {in_path}"}

    ok, res = _run_inkscape([str(in_path), "--query-all"], timeout_seconds=timeout_seconds)
    if not ok:
        return res

    all_objects: list[dict[str, Any]] = []
    for raw_line in res["stdout"].splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(",")
        if len(parts) != 5:
            continue
        obj_id = parts[0].strip()
        try:
            x, y, w, h = (float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4]))
        except ValueError:
            continue
        all_objects.append(
            {
                "id": obj_id,
                "x": round(x, 4),
                "y": round(y, 4),
                "width": round(w, 4),
                "height": round(h, 4),
            }
        )

    missing_ids: list[str] = []
    if object_ids is not None:
        by_id = {obj["id"]: obj for obj in all_objects}
        filtered: list[dict[str, Any]] = []
        for req_id in object_ids:
            if req_id in by_id:
                filtered.append(by_id[req_id])
            else:
                missing_ids.append(req_id)
        selected = filtered
    else:
        selected = all_objects

    cap = max(1, min(int(max_objects), 2000))
    truncated = len(selected) > cap
    returned = selected[:cap]

    payload: dict[str, Any] = {
        "ok": True,
        "svg_path": str(in_path),
        "count": len(returned),
        "total_objects": len(selected),
        "truncated": truncated,
        "objects": returned,
    }
    if object_ids is not None:
        payload["missing_ids"] = missing_ids
    if res["stderr_tail"]:
        payload["stderr_tail"] = res["stderr_tail"]
    return payload


@mcp.tool()
def optimize_plain_svg(
    svg_path: str,
    output_path: str,
    text_to_path: bool = False,
    vacuum_defs: bool = True,
    export_id: str | None = None,
    export_id_only: bool = False,
    area: str | None = None,
    overwrite: bool = True,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Convert an Inkscape SVG to clean plain SVG (--export-plain-svg) with optional text-to-path."""
    in_path = _resolve_path(svg_path)
    out_path = _resolve_path(output_path)

    if not in_path.exists() or not in_path.is_file():
        return {"ok": False, "error": f"Input SVG file not found: {in_path}"}
    if out_path.exists() and not overwrite:
        return {"ok": False, "error": f"Output file already exists and overwrite=False: {out_path}"}

    input_size = in_path.stat().st_size
    args: list[str] = [
        str(in_path),
        "--export-type=svg",
        "--export-plain-svg",
        f"--export-filename={out_path}",
    ]
    if text_to_path:
        args.append("--export-text-to-path")
    if vacuum_defs:
        args.append("--vacuum-defs")
    if export_id:
        args.append(f"--export-id={export_id}")
        if export_id_only:
            args.append("--export-id-only")
    elif area is not None:
        area_flags, area_err = _validate_area_arg(area)
        if area_err:
            return {"ok": False, "error": area_err}
        args.extend(area_flags)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    ok, res = _run_inkscape(args, timeout_seconds=timeout_seconds)
    if not ok:
        return res

    if not out_path.exists():
        return {
            "ok": False,
            "error": f"Inkscape succeeded but plain SVG was not created: {out_path}",
            "command": res["command"],
            "stderr_tail": res["stderr_tail"],
        }

    output_size = out_path.stat().st_size
    bytes_saved = input_size - output_size
    percent_saved = round((bytes_saved / input_size) * 100.0, 2) if input_size > 0 else 0.0

    payload: dict[str, Any] = {
        "ok": True,
        "svg_path": str(in_path),
        "output_path": str(out_path),
        "text_to_path": text_to_path,
        "vacuum_defs": vacuum_defs,
        "input_size_bytes": input_size,
        "output_size_bytes": output_size,
        "bytes_saved": bytes_saved,
        "percent_saved": percent_saved,
        "command": res["command"],
    }
    if res["stderr_tail"]:
        payload["stderr_tail"] = res["stderr_tail"]
    return payload


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
