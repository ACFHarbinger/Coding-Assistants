#!/usr/bin/env python3
"""MCP server for 2D game spritesheets, GIMP raster conversions, and Godot project workflows."""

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

from sprites_godot_mcp.analysis import analyze_sprite_impl
from sprites_godot_mcp.constants import CAPABILITIES, SERVER_NAME, TOOL_NAMES
from sprites_godot_mcp.gimp import gimp_convert_impl
from sprites_godot_mcp.godot import (
    godot_headless_check_impl,
    godot_inspect_project_impl,
)
from sprites_godot_mcp.spritesheet import (
    is_power_of_two,
    pack_spritesheet_impl,
    slice_spritesheet_impl,
)
from sprites_godot_mcp.toolchain import (
    collect_toolchain_info,
    find_gimp_binary,
    find_godot_binary,
    find_imagemagick_binary,
)

mcp = FastMCP(SERVER_NAME)


@mcp.tool()
def health() -> dict[str, Any]:
    """Return server health, discovered local binaries (Godot, GIMP, ImageMagick, Pillow), and capabilities."""
    return collect_toolchain_info()


@mcp.tool()
def toolchain_info() -> dict[str, Any]:
    """Locate Godot binary, GIMP binary, Pillow, and ImageMagick availability and versions."""
    return collect_toolchain_info()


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
    return pack_spritesheet_impl(
        output_image=output_image,
        inputs=inputs,
        input_dir=input_dir,
        pattern=pattern,
        output_json=output_json,
        layout=layout,
        columns=columns,
        padding=padding,
        extrude=extrude,
        trim_alpha=trim_alpha,
        power_of_two=power_of_two,
        animations=animations,
        fps=fps,
    )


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
    return slice_spritesheet_impl(
        sheet_path=sheet_path,
        output_dir=output_dir,
        metadata_json=metadata_json,
        columns=columns,
        rows=rows,
        tile_width=tile_width,
        tile_height=tile_height,
        prefix=prefix,
        padding=padding,
        margin=margin,
        skip_empty=skip_empty,
        restore_trimmed=restore_trimmed,
    )


@mcp.tool()
def analyze_sprite(image_path: str, top_colors_limit: int = 10) -> dict[str, Any]:
    """Inspect a sprite PNG: dimensions, alpha bbox, POT/alignment checks, palette/color count, and pivot suggestions."""
    return analyze_sprite_impl(image_path=image_path, top_colors_limit=top_colors_limit)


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
    return gimp_convert_impl(
        input_path=input_path,
        output_path=output_path,
        width=width,
        height=height,
        flatten=flatten,
        timeout=timeout,
    )


@mcp.tool()
def godot_inspect_project(
    project_dir: str,
    include_addons: bool = False,
    max_files: int = 500,
) -> dict[str, Any]:
    """Inspect a Godot project purely in Python (project.godot, .tscn/.tres references, broken res:// paths)."""
    return godot_inspect_project_impl(
        project_dir=project_dir,
        include_addons=include_addons,
        max_files=max_files,
    )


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
    return godot_headless_check_impl(
        project_dir=project_dir,
        script_path=script_path,
        timeout=timeout,
        check_imports=check_imports,
    )


def main() -> None:
    mcp.run(transport="stdio")


__all__ = [
    "CAPABILITIES",
    "SERVER_NAME",
    "TOOL_NAMES",
    "analyze_sprite",
    "find_gimp_binary",
    "find_godot_binary",
    "find_imagemagick_binary",
    "gimp_convert",
    "godot_headless_check",
    "godot_inspect_project",
    "health",
    "is_power_of_two",
    "main",
    "mcp",
    "pack_spritesheet",
    "slice_spritesheet",
    "toolchain_info",
]


if __name__ == "__main__":
    main()
