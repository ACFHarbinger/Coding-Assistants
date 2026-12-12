"""Rogue Play's krita tools as a FastMCP server. ``local_tools.py`` serves them inside
``server.py``; running this file alone gives the standalone RP server.

Krita MCP server (stdio) for concept art, paint-over, and .kra archive workflows.

Supports:
- Binary discovery via KRITA_BIN, ~/Downloads/Apps/krita-*-x86_64.appimage (latest version), or PATH
- Pure-Python .kra archive inspection (maindoc.xml, documentinfo.xml, layer tree)
- Fast merged composite PNG extraction (zip mergedimage.png or Krita CLI headless export)
- Headless Krita CLI export across .kra/.png/.jpg/.psd/.webp/etc.
- Pure-Python multi-layer .kra assembly from PNG layers (Krita VERSION 2 tiles)
- Krita preset/resource listing and directory batch export
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parent
_BRIDGE_SRC = _SRC_DIR.parents[1] / "bridge" / "src"
for _p in (_SRC_DIR, _BRIDGE_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp.server.fastmcp import FastMCP

from project_constants import (
    PIL_AVAILABLE,
    SERVER_NAME,
    SUPPORTED_COMPOSITE_OPS,
    SUPPORTED_EXPORT_FORMATS,
    TILE_SIZE,
    TOOL_NAMES,
)
from discovery import (
    build_health_payload,
    find_krita_binary,
    find_krita_resource_dir,
    get_krita_version,
)
from export import batch_export_impl, export_image_impl
from kra_builder import (
    create_kra_from_layers_impl,
    extract_kra_merged_impl,
)
from kra_xml import inspect_kra_impl
from presets import list_krita_presets_impl

mcp = FastMCP(SERVER_NAME)


@mcp.tool()
def health() -> dict[str, Any]:
    """Check Krita MCP server health, binary discovery, version, and capabilities."""
    return build_health_payload(
        find_binary=find_krita_binary,
        get_version=get_krita_version,
    )


@mcp.tool()
def krita_info() -> dict[str, Any]:
    """Locate the Krita AppImage/binary, report version, resource directory, and capabilities."""
    return build_health_payload(
        find_binary=find_krita_binary,
        get_version=get_krita_version,
    )


@mcp.tool()
def inspect_kra(kra_path: str) -> dict[str, Any]:
    """Inspect a .kra archive purely in Python without launching Krita GUI.

    Parses maindoc.xml (dimensions, DPI, color space, animation settings, recursive layer tree),
    documentinfo.xml (title, author, dates), and archive summary.
    """
    return inspect_kra_impl(kra_path)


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
    return extract_kra_merged_impl(
        kra_path=kra_path,
        output_path=output_path,
        prefer_cli=prefer_cli,
        allow_overwrite_locked=allow_overwrite_locked,
        timeout_seconds=timeout_seconds,
        cli_exporter=export_image,
    )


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
    return export_image_impl(
        input_path=input_path,
        output_path=output_path,
        timeout_seconds=timeout_seconds,
        allow_overwrite_locked=allow_overwrite_locked,
        find_binary=find_krita_binary,
    )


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
    return create_kra_from_layers_impl(
        output_path=output_path,
        layers=layers,
        width=width,
        height=height,
        name=name,
        dpi=dpi,
        title=title,
        author=author,
        include_merged=include_merged,
        allow_overwrite_locked=allow_overwrite_locked,
    )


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
    return list_krita_presets_impl(
        category=category,
        query=query,
        limit=limit,
        resource_dir=resource_dir,
    )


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
    return batch_export_impl(
        input_dir=input_dir,
        output_dir=output_dir,
        output_format=output_format,
        recursive=recursive,
        glob_pattern=glob_pattern,
        prefer_zip_merged=prefer_zip_merged,
        suffix=suffix,
        timeout_seconds=timeout_seconds,
        allow_overwrite_locked=allow_overwrite_locked,
        merged_extractor=extract_kra_merged,
        cli_exporter=export_image,
    )


def main() -> None:
    mcp.run(transport="stdio")


__all__ = [
    "PIL_AVAILABLE",
    "SERVER_NAME",
    "SUPPORTED_COMPOSITE_OPS",
    "SUPPORTED_EXPORT_FORMATS",
    "TILE_SIZE",
    "TOOL_NAMES",
    "batch_export",
    "create_kra_from_layers",
    "export_image",
    "extract_kra_merged",
    "find_krita_binary",
    "find_krita_resource_dir",
    "get_krita_version",
    "health",
    "inspect_kra",
    "krita_info",
    "list_krita_presets",
    "main",
    "mcp",
]


if __name__ == "__main__":
    main()
