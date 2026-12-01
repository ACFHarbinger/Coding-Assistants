"""Krita MCP server (stdio) for concept art, paint-over, and .kra archive workflows.

Supports:
- Binary discovery via KRITA_BIN, ~/Downloads/Apps/krita-*-x86_64.appimage (latest version), or PATH
- Pure-Python .kra archive inspection (maindoc.xml, documentinfo.xml, layer tree)
- Fast merged composite PNG extraction (zip mergedimage.png or Krita CLI headless export)
- Headless Krita CLI export across .kra/.png/.jpg/.psd/.webp/etc.
- Pure-Python multi-layer .kra assembly from PNG layers (Krita VERSION 2 tiles)
- Krita preset/resource listing and directory batch export
"""

from __future__ import annotations

import datetime
import io
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

try:
    from PIL import Image

    PIL_AVAILABLE = True
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    PIL_AVAILABLE = False

SERVER_NAME = "krita-mcp"
TILE_SIZE = 64
MAX_OUTPUT_TAIL_CHARS = 4000

SUPPORTED_EXPORT_FORMATS = (
    ".kra",
    ".png",
    ".jpg",
    ".jpeg",
    ".psd",
    ".webp",
    ".tif",
    ".tiff",
    ".bmp",
    ".ora",
    ".exr",
    ".pdf",
)

SUPPORTED_COMPOSITE_OPS = {
    "normal",
    "multiply",
    "screen",
    "overlay",
    "add",
    "darken",
    "lighten",
    "color",
    "soft_light",
    "hard_light",
    "difference",
    "divide",
    "subtract",
    "erase",
    "burn",
    "dodge",
    "hue",
    "saturation",
    "luminize",
}

TOOL_NAMES = [
    "health",
    "krita_info",
    "inspect_kra",
    "extract_kra_merged",
    "export_image",
    "create_kra_from_layers",
    "list_krita_presets",
    "batch_export",
]

mcp = FastMCP(SERVER_NAME)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _version_sort_key(path: Path) -> list[Any]:
    """Natural/version sort key so e.g. 5.10 sorts after 5.3."""
    parts = re.split(r"(\d+)", path.name)
    return [int(p) if p.isdigit() else p.lower() for p in parts]


def _tail(text: str | None, limit: int = MAX_OUTPUT_TAIL_CHARS) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return f"...[truncated {len(text) - limit} chars]...\n" + text[-limit:]


def _resolve_path(path_str: str) -> Path:
    return Path(path_str).expanduser().resolve()


def _is_locked_path(path: Path) -> bool:
    """Guard matching .agent/skills/krita/SKILL.md: never overwrite *-locked.* by accident."""
    return "-locked." in path.name.lower() or path.stem.lower().endswith("-locked")


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def find_krita_binary() -> tuple[str | None, str]:
    """Locate the Krita binary without hardcoding version numbers (AGENTS.md §6).

    Order:
    1. KRITA_BIN environment variable
    2. ~/Downloads/Apps/krita-*-x86_64.appimage (case-insensitive AppImage fallback), latest version
    3. `krita` on PATH
    """
    env_bin = os.environ.get("KRITA_BIN", "").strip()
    if env_bin:
        candidate = _resolve_path(env_bin)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate), "env:KRITA_BIN"

    apps_dir = Path.home() / "Downloads" / "Apps"
    if apps_dir.is_dir():
        matches = list(apps_dir.glob("krita-*-x86_64.appimage"))
        if not matches:
            matches = list(apps_dir.glob("krita-*-x86_64.AppImage"))
        executables = [p for p in matches if p.is_file() and os.access(p, os.X_OK)]
        if executables:
            executables.sort(key=_version_sort_key)
            return str(executables[-1].resolve()), "glob:~/Downloads/Apps"

    which_bin = shutil.which("krita")
    if which_bin:
        return str(Path(which_bin).resolve()), "PATH"

    return None, "not_found"


def find_krita_resource_dir() -> Path | None:
    """Locate Krita's user resource directory."""
    env_dir = os.environ.get("KRITA_RESOURCE_DIR", "").strip()
    if env_dir:
        p = _resolve_path(env_dir)
        if p.is_dir():
            return p

    xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
    candidates = []
    if xdg_data:
        candidates.append(Path(xdg_data).expanduser() / "krita")
    candidates.append(Path.home() / ".local" / "share" / "krita")
    for c in candidates:
        if c.is_dir():
            return c.resolve()
    return None


def get_krita_version(binary: str, timeout_seconds: int = 15) -> str | None:
    """Run `<krita> --version` and return the parsed version line."""
    try:
        proc = subprocess.run(
            [binary, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    for line in combined.splitlines():
        line = line.strip()
        if line.lower().startswith("krita"):
            return line
    first = combined.strip().splitlines()
    return first[0].strip() if first else None


def _parse_layer_element(elem: ET.Element) -> dict[str, Any]:
    """Recursively parse a Krita <layer> or <mask> XML element."""
    opacity_raw = elem.attrib.get("opacity", "255")
    try:
        opacity = int(opacity_raw)
    except ValueError:
        opacity = 255

    def _int_attr(key: str, default: int = 0) -> int:
        try:
            return int(elem.attrib.get(key, str(default)))
        except ValueError:
            return default

    node: dict[str, Any] = {
        "name": elem.attrib.get("name", ""),
        "nodetype": elem.attrib.get("nodetype", _strip_ns(elem.tag)),
        "filename": elem.attrib.get("filename", ""),
        "visible": elem.attrib.get("visible", "1") == "1",
        "opacity": opacity,
        "opacity_percent": round(opacity / 255.0 * 100.0, 1),
        "compositeop": elem.attrib.get("compositeop", "normal"),
        "locked": elem.attrib.get("locked", "0") == "1",
        "collapsed": elem.attrib.get("collapsed", "0") == "1",
        "x": _int_attr("x", 0),
        "y": _int_attr("y", 0),
        "colorspacename": elem.attrib.get("colorspacename", ""),
        "colorlabel": _int_attr("colorlabel", 0),
        "uuid": elem.attrib.get("uuid", ""),
    }

    children: list[dict[str, Any]] = []
    for child in elem:
        tag = _strip_ns(child.tag)
        if tag in ("layers", "masks"):
            for sub in child:
                sub_tag = _strip_ns(sub.tag)
                if sub_tag in ("layer", "mask"):
                    children.append(_parse_layer_element(sub))
        elif tag in ("layer", "mask"):
            children.append(_parse_layer_element(child))
    if children:
        node["children"] = children
    return node


def _count_layers(layers: list[dict[str, Any]]) -> int:
    total = 0
    for layer in layers:
        total += 1
        if "children" in layer:
            total += _count_layers(layer["children"])
    return total


def _parse_documentinfo_xml(xml_bytes: bytes) -> dict[str, Any]:
    """Parse Krita documentinfo.xml metadata."""
    info: dict[str, Any] = {}
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return info

    for section in root:
        sec_name = _strip_ns(section.tag)
        if sec_name == "about":
            about: dict[str, str] = {}
            for child in section:
                key = _strip_ns(child.tag).replace("-", "_")
                val = (child.text or "").strip()
                if val:
                    about[key] = val
            if about:
                info["about"] = about
        elif sec_name == "author":
            author: dict[str, str] = {}
            for child in section:
                key = _strip_ns(child.tag).replace("-", "_")
                val = (child.text or "").strip()
                if val:
                    author[key] = val
            if author:
                info["author"] = author
    return info


def _encode_krita_layer_tiles(img_rgba: Any) -> bytes:
    """Encode a Pillow RGBA image into Krita VERSION 2 64x64 uncompressed BGRA tiles.

    In Krita's KisTiledDataManager VERSION 2 format:
    - Each tile is TILEWIDTH x TILEHEIGHT x PIXELSIZE (64x64x4 = 16384 bytes)
    - Pixel byte order for RGBA8 is BGRA (little-endian)
    - Each tile block starts with `<x>,<y>,LZF,<byte_len>\\n` followed by a 1-byte
      compression flag (`0x00` = uncompressed raw bytes, `0x01` = LZF compressed)
      and the tile payload.
    """
    w, h = img_rgba.size
    tw = TILE_SIZE
    th = TILE_SIZE
    raw_rgba = img_rgba.tobytes("raw", "BGRA")
    stride = w * 4

    tiles: list[tuple[int, int, bytes]] = []
    for ty in range(0, h, th):
        tile_h = min(th, h - ty)
        for tx in range(0, w, tw):
            tile_w = min(tw, w - tx)
            buf = bytearray(tw * th * 4)
            row_bytes = tile_w * 4
            for row in range(tile_h):
                src_off = (ty + row) * stride + tx * 4
                dst_off = row * tw * 4
                buf[dst_off : dst_off + row_bytes] = raw_rgba[
                    src_off : src_off + row_bytes
                ]
            tiles.append((tx, ty, b"\x00" + bytes(buf)))

    header = (
        f"VERSION 2\nTILEWIDTH {tw}\nTILEHEIGHT {th}\nPIXELSIZE 4\nDATA {len(tiles)}\n"
    ).encode("ascii")
    parts = [header]
    for tx, ty, payload in tiles:
        parts.append(f"{tx},{ty},LZF,{len(payload)}\n".encode("ascii"))
        parts.append(payload)
    return b"".join(parts)


def _xml_escape(val: str) -> str:
    return (
        val.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _build_maindoc_xml(
    doc_name: str,
    width: int,
    height: int,
    dpi: int,
    layer_records_top_first: list[dict[str, Any]],
) -> str:
    layer_lines: list[str] = []
    for rec in layer_records_top_first:
        vis = "1" if rec["visible"] else "0"
        locked = "1" if rec["locked"] else "0"
        layer_lines.append(
            f'   <layer intimeline="0" locked="{locked}" filename="{_xml_escape(rec["filename"])}" '
            f'compositeop="{_xml_escape(rec["compositeop"])}" collapsed="0" channellockflags="" '
            f'onionskin="0" channelflags="" nodetype="paintlayer" opacity="{rec["opacity"]}" '
            f'y="{rec["y"]}" uuid="{_xml_escape(rec["uuid"])}" colorlabel="0" x="{rec["x"]}" '
            f'colorspacename="RGBA" name="{_xml_escape(rec["name"])}" visible="{vis}"/>'
        )
    layers_block = "\n".join(layer_lines)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!DOCTYPE DOC PUBLIC '-//KDE//DTD krita 2.0//EN' 'http://www.calligra.org/DTD/krita-2.0.dtd'>\n"
        '<DOC xmlns="http://www.calligra.org/DTD/krita" syntaxVersion="2.0" editor="Krita">\n'
        f' <IMAGE height="{height}" description="" x-res="{dpi}" mime="application/x-kra" '
        f'y-res="{dpi}" width="{width}" colorspacename="RGBA" name="{_xml_escape(doc_name)}">\n'
        "  <layers>\n"
        f"{layers_block}\n"
        "  </layers>\n"
        '  <ProjectionBackgroundColor ColorData="AAAAAA=="/>\n'
        '  <GlobalAssistantsColor SimpleColorData="176,176,176,255"/>\n'
        "  <ColorHistory/>\n"
        "  <Palettes/>\n"
        "  <resources/>\n"
        " </IMAGE>\n"
        "</DOC>\n"
    )


def _build_documentinfo_xml(title: str = "", author: str = "") -> str:
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!DOCTYPE document-info PUBLIC '-//KDE//DTD document-info 1.1//EN' "
        "'http://www.calligra.org/DTD/document-info-1.1.dtd'>\n"
        '<document-info xmlns="http://www.calligra.org/DTD/document-info">\n'
        " <about>\n"
        f"  <title>{_xml_escape(title)}</title>\n"
        "  <description></description>\n"
        "  <subject></subject>\n"
        "  <abstract><![CDATA[]]></abstract>\n"
        "  <keyword></keyword>\n"
        f"  <initial-creator>{_xml_escape(author or 'krita-mcp')}</initial-creator>\n"
        "  <editing-cycles>1</editing-cycles>\n"
        "  <editing-time></editing-time>\n"
        f"  <date>{now}</date>\n"
        f"  <creation-date>{now}</creation-date>\n"
        "  <language></language>\n"
        "  <license></license>\n"
        " </about>\n"
        " <author>\n"
        f"  <full-name>{_xml_escape(author)}</full-name>\n"
        " </author>\n"
        "</document-info>\n"
    )


def _get_image_dimensions(path: Path) -> tuple[int, int] | None:
    if not PIL_AVAILABLE or not path.is_file():
        return None
    try:
        with Image.open(path) as img:
            return img.size
    except Exception:
        return None


def _build_health_payload() -> dict[str, Any]:
    binary, source = find_krita_binary()
    version = get_krita_version(binary) if binary else None
    resource_dir = find_krita_resource_dir()

    capabilities = ["pure_python_kra_inspect"]
    if PIL_AVAILABLE:
        capabilities.extend(["pure_python_kra_assemble", "zip_mergedimage_extract"])
    if binary:
        capabilities.append("headless_cli_export")
    if resource_dir:
        capabilities.append("resource_preset_discovery")

    return {
        "ok": True,
        "server": SERVER_NAME,
        "binary": binary,
        "binary_source": source,
        "version": version,
        "pillow_available": PIL_AVAILABLE,
        "resource_dir": str(resource_dir) if resource_dir else None,
        "supported_export_formats": list(SUPPORTED_EXPORT_FORMATS),
        "capabilities": capabilities,
        "tools": list(TOOL_NAMES),
    }


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def health() -> dict[str, Any]:
    """Check Krita MCP server health, binary discovery, version, and capabilities."""
    return _build_health_payload()


@mcp.tool()
def krita_info() -> dict[str, Any]:
    """Locate the Krita AppImage/binary, report version, resource directory, and capabilities."""
    return _build_health_payload()


@mcp.tool()
def inspect_kra(kra_path: str) -> dict[str, Any]:
    """Inspect a .kra archive purely in Python without launching Krita GUI.

    Parses maindoc.xml (dimensions, DPI, color space, animation settings, recursive layer tree),
    documentinfo.xml (title, author, dates), and archive summary.
    """
    path = _resolve_path(kra_path)
    if not path.is_file():
        return {"ok": False, "error": f"File not found: {path}"}

    if not zipfile.is_zipfile(path):
        return {"ok": False, "error": f"Not a valid .kra/zip archive: {path}"}

    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()
            if "maindoc.xml" not in names:
                return {
                    "ok": False,
                    "error": f"Archive is missing maindoc.xml (not a valid .kra): {path}",
                }

            maindoc_bytes = zf.read("maindoc.xml")
            root = ET.fromstring(maindoc_bytes)

            image_elem = None
            for child in root:
                if _strip_ns(child.tag) == "IMAGE":
                    image_elem = child
                    break

            if image_elem is None:
                return {
                    "ok": False,
                    "error": f"maindoc.xml contains no <IMAGE> element: {path}",
                }

            layers: list[dict[str, Any]] = []
            animation: dict[str, Any] = {}
            for child in image_elem:
                tag = _strip_ns(child.tag)
                if tag == "layers":
                    for layer_elem in child:
                        if _strip_ns(layer_elem.tag) in ("layer", "mask"):
                            layers.append(_parse_layer_element(layer_elem))
                elif tag == "animation":
                    for anim_child in child:
                        atag = _strip_ns(anim_child.tag)
                        if atag == "framerate" and "value" in anim_child.attrib:
                            animation["framerate"] = int(anim_child.attrib["value"])
                        elif atag == "range":
                            animation["range_from"] = int(
                                anim_child.attrib.get("from", "0")
                            )
                            animation["range_to"] = int(
                                anim_child.attrib.get("to", "0")
                            )
                        elif atag == "currentTime" and "value" in anim_child.attrib:
                            animation["current_time"] = int(anim_child.attrib["value"])

            doc_info = (
                _parse_documentinfo_xml(zf.read("documentinfo.xml"))
                if "documentinfo.xml" in names
                else {}
            )

            mimetype = (
                zf.read("mimetype").decode("utf-8", errors="replace").strip()
                if "mimetype" in names
                else None
            )

            return {
                "ok": True,
                "path": str(path),
                "file_size_bytes": path.stat().st_size,
                "mimetype": mimetype,
                "krita_version": root.attrib.get("kritaVersion"),
                "syntax_version": root.attrib.get("syntaxVersion"),
                "image": {
                    "name": image_elem.attrib.get("name", ""),
                    "width": int(image_elem.attrib.get("width", "0")),
                    "height": int(image_elem.attrib.get("height", "0")),
                    "x_res": float(image_elem.attrib.get("x-res", "72")),
                    "y_res": float(image_elem.attrib.get("y-res", "72")),
                    "colorspacename": image_elem.attrib.get("colorspacename", ""),
                    "profile": image_elem.attrib.get("profile", ""),
                    "description": image_elem.attrib.get("description", ""),
                },
                "layer_count": _count_layers(layers),
                "layers": layers,
                "animation": animation or None,
                "document_info": doc_info or None,
                "has_mergedimage": "mergedimage.png" in names,
                "has_preview": "preview.png" in names,
                "archive_entries_count": len(names),
            }
    except (zipfile.BadZipFile, ET.ParseError, OSError, ValueError) as exc:
        return {"ok": False, "error": f"Failed to inspect .kra: {exc}"}


@mcp.tool()
def extract_kra_merged(
    kra_path: str,
    output_path: str,
    prefer_cli: bool = False,
    allow_overwrite_locked: bool = False,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Extract the merged composite PNG from a .kra file.

    By default extracts `mergedimage.png` directly from the .kra zip archive (instant, no GUI).
    If `prefer_cli=True` or `mergedimage.png` is missing, falls back to Krita CLI headless export.
    """
    src = _resolve_path(kra_path)
    dst = _resolve_path(output_path)

    if not src.is_file():
        return {"ok": False, "error": f"Input .kra file not found: {src}"}
    if not allow_overwrite_locked and _is_locked_path(dst):
        return {
            "ok": False,
            "error": f"Refusing to overwrite locked file '{dst.name}' (pass allow_overwrite_locked=True to override).",
        }

    if not prefer_cli and zipfile.is_zipfile(src):
        try:
            with zipfile.ZipFile(src, "r") as zf:
                if "mergedimage.png" in zf.namelist():
                    data = zf.read("mergedimage.png")
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(data)
                    dims = _get_image_dimensions(dst)
                    return {
                        "ok": True,
                        "method": "zip_mergedimage",
                        "kra_path": str(src),
                        "output_path": str(dst),
                        "file_size_bytes": dst.stat().st_size,
                        "width": dims[0] if dims else None,
                        "height": dims[1] if dims else None,
                    }
        except (zipfile.BadZipFile, OSError) as exc:
            return {"ok": False, "error": f"Failed reading .kra archive: {exc}"}

    # Fallback or explicit CLI export
    res = export_image(
        input_path=str(src),
        output_path=str(dst),
        timeout_seconds=timeout_seconds,
        allow_overwrite_locked=allow_overwrite_locked,
    )
    if res.get("ok"):
        res["method"] = "krita_cli"
        res["kra_path"] = str(src)
    return res


@mcp.tool()
def export_image(
    input_path: str,
    output_path: str,
    timeout_seconds: int = 120,
    allow_overwrite_locked: bool = False,
) -> dict[str, Any]:
    """Run Krita CLI headless export (`--nosplash --export --export-filename`).

    Converts between .kra, .png, .jpg/.jpeg, .psd, .webp, .tif/.tiff, .bmp, .ora, .exr, .pdf.
    """
    src = _resolve_path(input_path)
    dst = _resolve_path(output_path)

    if not src.is_file():
        return {"ok": False, "error": f"Input file not found: {src}"}
    if not allow_overwrite_locked and _is_locked_path(dst):
        return {
            "ok": False,
            "error": f"Refusing to overwrite locked file '{dst.name}' (pass allow_overwrite_locked=True to override).",
        }

    ext = dst.suffix.lower()
    if ext not in SUPPORTED_EXPORT_FORMATS:
        return {
            "ok": False,
            "error": f"Unsupported output extension '{ext}'. Supported: {', '.join(SUPPORTED_EXPORT_FORMATS)}",
        }

    binary, _source = find_krita_binary()
    if not binary:
        return {
            "ok": False,
            "error": "Krita binary not found. Set KRITA_BIN or place krita-*-x86_64.appimage in ~/Downloads/Apps/.",
        }

    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [binary, "--nosplash", "--export", "--export-filename", str(dst), str(src)]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "error": f"Krita export timed out after {timeout_seconds}s",
            "command": cmd,
        }
    except OSError as exc:
        return {"ok": False, "error": f"Failed to launch Krita: {exc}", "command": cmd}

    if proc.returncode != 0 or not dst.is_file():
        return {
            "ok": False,
            "error": f"Krita export failed (exit code {proc.returncode})",
            "returncode": proc.returncode,
            "command": cmd,
            "stdout": _tail(proc.stdout),
            "stderr": _tail(proc.stderr),
        }

    dims = _get_image_dimensions(dst)
    return {
        "ok": True,
        "input_path": str(src),
        "output_path": str(dst),
        "returncode": proc.returncode,
        "file_size_bytes": dst.stat().st_size,
        "width": dims[0] if dims else None,
        "height": dims[1] if dims else None,
        "stdout": _tail(proc.stdout),
        "stderr": _tail(proc.stderr),
    }


@mcp.tool()
def create_kra_from_layers(
    output_path: str,
    layers: list[dict[str, Any]],
    width: int | None = None,
    height: int | None = None,
    name: str = "Document",
    dpi: int = 72,
    title: str = "",
    author: str = "",
    include_merged: bool = True,
    allow_overwrite_locked: bool = False,
) -> dict[str, Any]:
    """Assemble a Krita-compatible multi-layer .kra file from PNG/image layers purely in Python.

    `layers` is ordered bottom-to-top (index 0 is the bottom base layer, last index is the top layer).
    Each layer dict may contain:
      - `path` (str, optional): source image path; omit for a blank transparent paint layer
      - `name` (str, optional): layer name (defaults to file stem or `Layer N`)
      - `visible` (bool, default True)
      - `opacity` (int 0..255, default 255)
      - `compositeop` (str, default "normal")
      - `locked` (bool, default False)
      - `x` (int, default 0), `y` (int, default 0)
    """
    if not PIL_AVAILABLE:
        return {"ok": False, "error": "Pillow is required for create_kra_from_layers."}
    if not layers:
        return {"ok": False, "error": "At least one layer specification is required."}

    dst = _resolve_path(output_path)
    if dst.suffix.lower() != ".kra":
        return {"ok": False, "error": f"Output path must end with .kra: {dst}"}
    if not allow_overwrite_locked and _is_locked_path(dst):
        return {
            "ok": False,
            "error": f"Refusing to overwrite locked file '{dst.name}' (pass allow_overwrite_locked=True to override).",
        }

    # First pass: load images and infer canvas size if needed
    loaded: list[tuple[dict[str, Any], Any]] = []
    inferred_w = width
    inferred_h = height

    for idx, spec in enumerate(layers):
        if not isinstance(spec, dict):
            return {"ok": False, "error": f"Layer at index {idx} must be a dict."}

        img_path_raw = spec.get("path")
        img: Any = None
        default_name = f"Layer {idx + 1}"
        if img_path_raw:
            img_path = _resolve_path(str(img_path_raw))
            if not img_path.is_file():
                return {
                    "ok": False,
                    "error": f"Layer {idx} image not found: {img_path}",
                }
            default_name = img_path.stem
            try:
                with Image.open(img_path) as opened:
                    img = opened.convert("RGBA")
            except Exception as exc:
                return {
                    "ok": False,
                    "error": f"Failed to open layer {idx} image '{img_path}': {exc}",
                }
            if inferred_w is None:
                inferred_w = img.width
            if inferred_h is None:
                inferred_h = img.height

        opacity = int(spec.get("opacity", 255))
        if not (0 <= opacity <= 255):
            return {
                "ok": False,
                "error": f"Layer {idx} opacity must be 0..255, got {opacity}",
            }

        compositeop = str(spec.get("compositeop", "normal")).strip() or "normal"
        if compositeop not in SUPPORTED_COMPOSITE_OPS:
            return {
                "ok": False,
                "error": f"Layer {idx} unsupported compositeop '{compositeop}'.",
            }

        rec = {
            "name": str(spec.get("name") or default_name),
            "filename": f"layer{idx + 2}",
            "visible": bool(spec.get("visible", True)),
            "opacity": opacity,
            "compositeop": compositeop,
            "locked": bool(spec.get("locked", False)),
            "x": int(spec.get("x", 0)),
            "y": int(spec.get("y", 0)),
            "uuid": "{" + str(uuid.uuid4()) + "}",
            "source_path": str(_resolve_path(str(img_path_raw)))
            if img_path_raw
            else None,
        }
        loaded.append((rec, img))

    if not inferred_w or not inferred_h or inferred_w <= 0 or inferred_h <= 0:
        return {
            "ok": False,
            "error": "Canvas width and height must be positive (specify width/height or provide at least one image layer).",
        }

    doc_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip() or "Document")
    # Krita XML lists top-most layer first; caller passed bottom-to-top.
    records_top_first = [rec for rec, _ in reversed(loaded)]
    maindoc_xml = _build_maindoc_xml(
        doc_name=doc_name,
        width=inferred_w,
        height=inferred_h,
        dpi=dpi,
        layer_records_top_first=records_top_first,
    )
    docinfo_xml = _build_documentinfo_xml(title=title or doc_name, author=author)

    merged_canvas = Image.new("RGBA", (inferred_w, inferred_h), (0, 0, 0, 0))

    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # mimetype MUST be first and stored uncompressed per Krita/Calligra spec
            zf.writestr(
                "mimetype", "application/x-krita", compress_type=zipfile.ZIP_STORED
            )
            zf.writestr("maindoc.xml", maindoc_xml.encode("utf-8"))
            zf.writestr("documentinfo.xml", docinfo_xml.encode("utf-8"))

            for rec, img in loaded:
                layer_img = (
                    img
                    if img is not None
                    else Image.new("RGBA", (inferred_w, inferred_h), (0, 0, 0, 0))
                )
                tile_bytes = _encode_krita_layer_tiles(layer_img)
                zf.writestr(f"{doc_name}/layers/{rec['filename']}", tile_bytes)
                zf.writestr(
                    f"{doc_name}/layers/{rec['filename']}.defaultpixel",
                    b"\x00\x00\x00\x00",
                )

                if include_merged and rec["visible"] and rec["opacity"] > 0:
                    overlay = Image.new("RGBA", (inferred_w, inferred_h), (0, 0, 0, 0))
                    src_for_comp = layer_img
                    if rec["opacity"] < 255:
                        r, g, b, a = src_for_comp.split()
                        scale = rec["opacity"] / 255.0
                        a = a.point(lambda v: int(round(v * scale)))
                        src_for_comp = Image.merge("RGBA", (r, g, b, a))
                    overlay.paste(src_for_comp, (rec["x"], rec["y"]))
                    merged_canvas = Image.alpha_composite(merged_canvas, overlay)

            if include_merged:
                merged_buf = io.BytesIO()
                merged_canvas.save(merged_buf, format="PNG")
                zf.writestr("mergedimage.png", merged_buf.getvalue())

                preview = merged_canvas.copy()
                preview.thumbnail((256, 256))
                prev_buf = io.BytesIO()
                preview.save(prev_buf, format="PNG")
                zf.writestr("preview.png", prev_buf.getvalue())
    except OSError as exc:
        return {"ok": False, "error": f"Failed to write .kra archive: {exc}"}

    return {
        "ok": True,
        "output_path": str(dst),
        "name": doc_name,
        "width": inferred_w,
        "height": inferred_h,
        "dpi": dpi,
        "layer_count": len(loaded),
        "layers": [
            {
                "name": rec["name"],
                "filename": rec["filename"],
                "visible": rec["visible"],
                "opacity": rec["opacity"],
                "compositeop": rec["compositeop"],
                "locked": rec["locked"],
                "x": rec["x"],
                "y": rec["y"],
            }
            for rec, _ in loaded
        ],
        "include_merged": include_merged,
        "file_size_bytes": dst.stat().st_size,
    }


@mcp.tool()
def list_krita_presets(
    category: str = "all",
    query: str = "",
    limit: int = 100,
    resource_dir: str | None = None,
) -> dict[str, Any]:
    """List Krita brush presets, brushes, palettes, templates, and bundles from Krita's resource dir.

    Also reads Krita 5's `resourcecache.sqlite` (read-only) when available so bundled presets are included.
    """
    valid_categories = {
        "all",
        "paintoppresets",
        "brushes",
        "palettes",
        "templates",
        "bundles",
    }
    if category not in valid_categories:
        return {
            "ok": False,
            "error": f"Invalid category '{category}'. Choose from: {', '.join(sorted(valid_categories))}",
        }
    if limit <= 0:
        return {"ok": False, "error": "limit must be > 0"}

    rdir = _resolve_path(resource_dir) if resource_dir else find_krita_resource_dir()
    if not rdir or not rdir.is_dir():
        return {
            "ok": False,
            "error": "Krita resource directory not found. Launch Krita once or pass resource_dir.",
        }

    q = query.strip().lower()
    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def _add(cat: str, name: str, source: str, path: str | None = None) -> None:
        if q and q not in name.lower():
            return
        key = (cat, name)
        if key in seen:
            return
        seen.add(key)
        entry: dict[str, Any] = {"category": cat, "name": name, "source": source}
        if path:
            entry["path"] = path
        items.append(entry)

    dir_map = {
        "paintoppresets": ("paintoppresets", (".kpp",)),
        "brushes": ("brushes", (".gbr", ".gih", ".abr", ".png", ".svg")),
        "palettes": ("palettes", (".kpl", ".gpl", ".pal", ".aco")),
        "templates": ("templates", (".kra", ".desktop")),
    }

    target_cats = (
        list(dir_map.keys()) + ["bundles"] if category == "all" else [category]
    )

    for cat in target_cats:
        if cat == "bundles":
            for b in sorted(rdir.glob("*.bundle")):
                _add("bundles", b.stem, "filesystem", str(b))
        elif cat in dir_map:
            sub_name, exts = dir_map[cat]
            sub_dir = rdir / sub_name
            if sub_dir.is_dir():
                for f in sorted(sub_dir.rglob("*")):
                    if f.is_file() and f.suffix.lower() in exts:
                        _add(cat, f.stem, "filesystem", str(f))

    # Krita 5 indexes bundled presets in resourcecache.sqlite
    cache_db = rdir / "resourcecache.sqlite"
    sqlite_cats = [
        c for c in target_cats if c in ("paintoppresets", "brushes", "palettes")
    ]
    if cache_db.is_file() and sqlite_cats:
        try:
            conn = sqlite3.connect(f"file:{cache_db}?mode=ro", uri=True)
            try:
                cur = conn.cursor()
                placeholders = ",".join("?" for _ in sqlite_cats)
                rows = cur.execute(
                    f"""
                    SELECT rt.name, r.name, s.location
                    FROM resources r
                    JOIN resource_types rt ON r.resource_type_id = rt.id
                    LEFT JOIN storages s ON r.storage_id = s.id
                    WHERE rt.name IN ({placeholders}) AND r.status = 1
                    ORDER BY rt.name, r.name
                    """,
                    sqlite_cats,
                ).fetchall()
                for rt_name, res_name, storage_loc in rows:
                    _add(
                        str(rt_name),
                        str(res_name),
                        f"sqlite:{storage_loc or 'default'}",
                    )
            finally:
                conn.close()
        except sqlite3.Error as exc:
            print(f"[krita-mcp] sqlite read warning: {exc}", file=sys.stderr)

    total_matched = len(items)
    return {
        "ok": True,
        "resource_dir": str(rdir),
        "category": category,
        "query": query,
        "total_matched": total_matched,
        "truncated": total_matched > limit,
        "items": items[:limit],
    }


@mcp.tool()
def batch_export(
    input_dir: str,
    output_dir: str,
    output_format: str = "png",
    recursive: bool = False,
    glob_pattern: str = "*.kra",
    prefer_zip_merged: bool = False,
    suffix: str = "",
    timeout_seconds: int = 120,
    allow_overwrite_locked: bool = False,
) -> dict[str, Any]:
    """Batch export .kra (or matching) files from a directory to PNG/JPG/WebP/PSD/etc.

    Set `prefer_zip_merged=True` with `output_format="png"` to extract embedded `mergedimage.png`
    directly without spawning Krita for each file.
    """
    src_dir = _resolve_path(input_dir)
    dst_dir = _resolve_path(output_dir)

    if not src_dir.is_dir():
        return {"ok": False, "error": f"Input directory not found: {src_dir}"}

    fmt = output_format.strip().lower().lstrip(".")
    ext = f".{fmt}"
    if ext not in SUPPORTED_EXPORT_FORMATS:
        return {
            "ok": False,
            "error": f"Unsupported output_format '{output_format}'. Supported: {', '.join(SUPPORTED_EXPORT_FORMATS)}",
        }

    iterator = src_dir.rglob(glob_pattern) if recursive else src_dir.glob(glob_pattern)
    files = sorted(p for p in iterator if p.is_file())

    dst_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    succeeded = 0
    failed = 0

    for f in files:
        rel = f.relative_to(src_dir)
        out_name = f"{f.stem}{suffix}{ext}"
        out_file = dst_dir / rel.parent / out_name

        if prefer_zip_merged and ext == ".png" and f.suffix.lower() == ".kra":
            res = extract_kra_merged(
                kra_path=str(f),
                output_path=str(out_file),
                prefer_cli=False,
                allow_overwrite_locked=allow_overwrite_locked,
                timeout_seconds=timeout_seconds,
            )
        else:
            res = export_image(
                input_path=str(f),
                output_path=str(out_file),
                timeout_seconds=timeout_seconds,
                allow_overwrite_locked=allow_overwrite_locked,
            )

        if res.get("ok"):
            succeeded += 1
        else:
            failed += 1
        results.append(
            {
                "input_path": str(f),
                "output_path": str(out_file),
                "ok": bool(res.get("ok")),
                "method": res.get("method", "krita_cli"),
                "error": res.get("error"),
                "file_size_bytes": res.get("file_size_bytes"),
            }
        )

    return {
        "ok": failed == 0,
        "input_dir": str(src_dir),
        "output_dir": str(dst_dir),
        "output_format": fmt,
        "glob_pattern": glob_pattern,
        "recursive": recursive,
        "total": len(files),
        "succeeded": succeeded,
        "failed": failed,
        "results": results,
    }


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
