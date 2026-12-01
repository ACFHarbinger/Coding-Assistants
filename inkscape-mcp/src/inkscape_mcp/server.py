"""Inkscape CLI MCP server (stdio via FastMCP).

Provides practical tools for SVG inspection, headless export, multi-size icon
batching, exact bounding-box queries, and plain SVG optimization.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parents[1]
_COMMON_SRC = _SRC_DIR.parents[1] / "_common" / "src"
for _p in (_SRC_DIR, _COMMON_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp.server.fastmcp import FastMCP

from inkscape_mcp.constants import (
    CAPABILITIES,
    DEFAULT_ICON_SIZES,
    SERVER_NAME,
    SUPPORTED_EXPORT_FORMATS,
    TOOL_NAMES,
)
from inkscape_mcp.export import batch_export_icons_impl, export_svg_impl
from inkscape_mcp.operations import optimize_plain_svg_impl, query_bounds_impl
from inkscape_mcp.runner import build_info_payload, find_inkscape_binary, resolve_path
from inkscape_mcp.svg_inspect import parse_svg_document

mcp = FastMCP(SERVER_NAME)


@mcp.tool()
def health() -> dict[str, Any]:
    """Check server health, locate the Inkscape binary, and report version and capabilities."""
    return build_info_payload()


@mcp.tool()
def inkscape_info() -> dict[str, Any]:
    """Locate Inkscape, report its version, capabilities, and supported export formats."""
    return build_info_payload()


@mcp.tool()
def inspect_svg(svg_path: str, max_objects: int = 200) -> dict[str, Any]:
    """Parse an SVG file in Python without spawning Inkscape GUI.

    Returns dimensions, viewBox, Inkscape layers (`inkscape:label`), named object
    IDs, text elements, embedded images, and element counts.
    """
    return parse_svg_document(resolve_path(svg_path), max_objects=max_objects)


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
    return export_svg_impl(
        svg_path=svg_path,
        output_path=output_path,
        export_type=export_type,
        area=area,
        export_id=export_id,
        export_id_only=export_id_only,
        width=width,
        height=height,
        dpi=dpi,
        background=background,
        background_opacity=background_opacity,
        plain_svg=plain_svg,
        text_to_path=text_to_path,
        area_snap=area_snap,
        overwrite=overwrite,
        timeout_seconds=timeout_seconds,
    )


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
    return batch_export_icons_impl(
        svg_path=svg_path,
        output_dir=output_dir,
        sizes=sizes,
        export_ids=export_ids,
        all_layers=all_layers,
        export_id_only=export_id_only,
        area=area,
        prefix=prefix,
        background=background,
        background_opacity=background_opacity,
        square=square,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def query_bounds(
    svg_path: str,
    object_ids: list[str] | None = None,
    max_objects: int = 500,
    timeout_seconds: int = 60,
) -> dict[str, Any]:
    """Run `inkscape --query-all` to get exact bounding boxes (id, x, y, width, height)."""
    return query_bounds_impl(
        svg_path=svg_path,
        object_ids=object_ids,
        max_objects=max_objects,
        timeout_seconds=timeout_seconds,
    )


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
    return optimize_plain_svg_impl(
        svg_path=svg_path,
        output_path=output_path,
        text_to_path=text_to_path,
        vacuum_defs=vacuum_defs,
        export_id=export_id,
        export_id_only=export_id_only,
        area=area,
        overwrite=overwrite,
        timeout_seconds=timeout_seconds,
    )


def main() -> None:
    mcp.run(transport="stdio")


__all__ = [
    "CAPABILITIES",
    "DEFAULT_ICON_SIZES",
    "SERVER_NAME",
    "SUPPORTED_EXPORT_FORMATS",
    "TOOL_NAMES",
    "batch_export_icons",
    "export_svg",
    "find_inkscape_binary",
    "health",
    "inkscape_info",
    "inspect_svg",
    "main",
    "mcp",
    "optimize_plain_svg",
    "query_bounds",
]


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
