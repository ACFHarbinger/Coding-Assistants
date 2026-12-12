"""Rogue Play's OpenToonz tools as a FastMCP instance, served in-process by server.py.

``local_tools.py`` reads this instance's tool list and calls its tools; it is never run
on its own. Provides headless 2D frame-by-frame animation tooling backed by Flatpak
OpenToonz (`io.github.OpenToonz` / `tcomposer`) and pure-Python XML/level
inspection for `.tnz` scenes and `.tpl` palettes.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parent
_BRIDGE_SRC = _SRC_DIR.parents[1] / "bridge" / "src"
for _p in (_SRC_DIR, _BRIDGE_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp.server.fastmcp import FastMCP
from runtime import error_response

from project_constants import MAX_LIST_ITEMS, SERVER_NAME, TOOLS
from project_discovery import (
    collect_opentoonz_info,
    scan_project_directory,
)
from project_levels import package_level_from_frames
from project_parsers import parse_tnz_xml, parse_tpl_xml
from project_tcomposer import (
    build_tcomposer_command,
    execute_render_scene,
)
from project_utils import resolve_path

mcp = FastMCP(SERVER_NAME)


@mcp.tool()
def health() -> dict[str, Any]:
    """Check OpenToonz Flatpak installation, tcomposer availability, and default directories."""
    return collect_opentoonz_info()


@mcp.tool()
def opentoonz_info() -> dict[str, Any]:
    """Return detailed OpenToonz Flatpak, tcomposer, and stuff/project directory status."""
    return collect_opentoonz_info()


@mcp.tool()
def inspect_tnz(tnz_path: str) -> dict[str, Any]:
    """Parse an OpenToonz `.tnz` scene XML file and return frame count, FPS, camera, levels, columns, and outputs."""
    path = resolve_path(tnz_path)
    if not path.is_file():
        return error_response(f"Scene file not found: {path}")
    try:
        xml_text = path.read_text(encoding="utf-8", errors="replace")
        return parse_tnz_xml(xml_text, source_path=str(path))
    except (ET.ParseError, ValueError, OSError) as exc:
        return error_response(f"Failed to parse .tnz file: {exc}", path=str(path))


@mcp.tool()
def list_scenes_and_levels(
    project_dir: str,
    recursive: bool = True,
    max_items: int = MAX_LIST_ITEMS,
) -> dict[str, Any]:
    """Scan an OpenToonz project directory for `.tnz` scenes, `.tlv`/`.pli`/raster levels, and `.tpl` palettes."""
    return scan_project_directory(project_dir, recursive=recursive, max_items=max_items)


@mcp.tool()
def render_scene(
    scene_path: str,
    output_path: str | None = None,
    start_frame: int | None = None,
    end_frame: int | None = None,
    step: int | None = None,
    shrink: int | None = None,
    nthreads: int | None = None,
    toonz_root: str | None = None,
    timeout_seconds: int = 300,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Render an OpenToonz `.tnz` scene headlessly via Flatpak `tcomposer`."""
    return execute_render_scene(
        scene_path=scene_path,
        output_path=output_path,
        start_frame=start_frame,
        end_frame=end_frame,
        step=step,
        shrink=shrink,
        nthreads=nthreads,
        toonz_root=toonz_root,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool()
def create_level_from_frames(
    output_dir: str,
    level_name: str = "A",
    source_frames: list[str] | None = None,
    source_dir: str | None = None,
    start_frame: int = 1,
    pad_width: int = 4,
    copy_mode: str = "copy",
    create_tnz: bool = True,
    tnz_path: str | None = None,
    fps: float = 24.0,
    width: int | None = None,
    height: int | None = None,
    hold_frames: int = 1,
) -> dict[str, Any]:
    """Package a PNG frame sequence into an OpenToonz-ready numbered level (`<name>.0001.png`) + optional minimal `.tnz` scene."""
    return package_level_from_frames(
        output_dir=output_dir,
        level_name=level_name,
        source_frames=source_frames,
        source_dir=source_dir,
        start_frame=start_frame,
        pad_width=pad_width,
        copy_mode=copy_mode,
        create_tnz=create_tnz,
        tnz_path=tnz_path,
        fps=fps,
        width=width,
        height=height,
        hold_frames=hold_frames,
    )


@mcp.tool()
def inspect_palette(tpl_path: str) -> dict[str, Any]:
    """Parse an OpenToonz `.tpl` palette XML file and return style names, RGBA values, hex swatches, and pages."""
    path = resolve_path(tpl_path)
    if not path.is_file():
        return error_response(f"Palette file not found: {path}")
    try:
        xml_text = path.read_text(encoding="utf-8", errors="replace")
        return parse_tpl_xml(xml_text, source_path=str(path))
    except (ET.ParseError, ValueError, OSError) as exc:
        return error_response(f"Failed to parse .tpl file: {exc}", path=str(path))


def main() -> None:
    mcp.run(transport="stdio")


__all__ = [
    "SERVER_NAME",
    "TOOLS",
    "build_tcomposer_command",
    "create_level_from_frames",
    "health",
    "inspect_palette",
    "inspect_tnz",
    "list_scenes_and_levels",
    "main",
    "mcp",
    "opentoonz_info",
    "parse_tnz_xml",
    "parse_tpl_xml",
    "render_scene",
]

if __name__ == "__main__":
    main()
