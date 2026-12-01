"""Headless Blender MCP server (stdio via FastMCP).

Provides practical tools for 3D modelling, rigging inspection, Godot-ready GLB
export, single/turntable preview rendering, controlled headless scripting, and
starter scene blockout.

Binary discovery follows AGENTS.md §6: never hardcode version numbers.
Override via ``BLENDER_BIN`` or glob ``~/Downloads/Apps/blender-*-linux-x64/blender``.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parents[1]
_COMMON_SRC = _SRC_DIR.parents[1] / "_common" / "src"
for _p in (_SRC_DIR, _COMMON_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp.server.fastmcp import FastMCP

from blender_mcp.operations import (
    create_primitive_scene_impl,
    export_glb_impl,
    inspect_blend_impl,
    render_preview_impl,
    run_blender_script_impl,
)
from blender_mcp.runner import (
    JSON_SENTINEL,
    SERVER_NAME,
    build_blender_command,
    collect_blender_info,
    find_blender_binary,
)
from blender_mcp.runner import extract_script_json as _extract_script_json
from blender_mcp.runner import extract_sentinel_json as _extract_sentinel_json
from blender_mcp.runner import parse_version_output as _parse_version_output

# Re-exported for callers and tests that address helpers through the server module.
__all__ = [
    "JSON_SENTINEL",
    "_extract_script_json",
    "_extract_sentinel_json",
    "_parse_version_output",
    "build_blender_command",
    "find_blender_binary",
]

logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
logger = logging.getLogger(SERVER_NAME)

mcp = FastMCP(SERVER_NAME)


@mcp.tool()
def health(probe_engines: bool = False) -> dict[str, Any]:
    """Check Blender MCP server health, located Blender binary, version, and tools.

    Args:
        probe_engines: If True, also launch Blender headless to probe EEVEE/Cycles/GPU devices.
    """
    return collect_blender_info(probe_engines=probe_engines)


@mcp.tool()
def blender_info(probe_engines: bool = True) -> dict[str, Any]:
    """Locate Blender binary, report version, build metadata, and GPU/EEVEE/Cycles info.

    Args:
        probe_engines: Probe render engines and Cycles GPU/CPU devices via headless Blender (default True).
    """
    return collect_blender_info(probe_engines=probe_engines)


@mcp.tool()
def inspect_blend(blend_path: str, timeout: int = 60) -> dict[str, Any]:
    """Inspect a .blend file headless and return objects, meshes, armatures, materials, actions, cameras, and collections.

    Args:
        blend_path: Path to an existing ``.blend`` file.
        timeout: Maximum execution time in seconds (default 60).
    """
    return inspect_blend_impl(blend_path=blend_path, timeout=timeout)


@mcp.tool()
def export_glb(
    input_path: str,
    output_path: str,
    export_format: str = "GLB",
    apply_modifiers: bool = True,
    y_up: bool = True,
    export_animations: bool = True,
    draco_compression: bool = False,
    image_format: str = "AUTO",
    export_materials: str = "EXPORT",
    selected_objects: list[str] | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    """Export a .blend (or convert .fbx/.obj/.glb/.gltf) to Godot-friendly .glb/.gltf headless.

    Args:
        input_path: Source ``.blend``, ``.fbx``, ``.obj``, ``.glb``, or ``.gltf`` file.
        output_path: Destination ``.glb`` or ``.gltf`` path (parent directories created automatically).
        export_format: ``GLB``, ``GLTF_SEPARATE``, or ``GLTF_EMBEDDED`` (default ``GLB``).
        apply_modifiers: Apply object modifiers on export (default True).
        y_up: Convert Blender Z-up to glTF/Godot Y-up (default True).
        export_animations: Include actions/armature animations (default True).
        draco_compression: Enable Draco mesh compression (default False).
        image_format: Texture export format: ``AUTO``, ``JPEG``, ``WEBP``, or ``NONE``.
        export_materials: Material export mode: ``EXPORT``, ``PLACEHOLDER``, or ``NONE``.
        selected_objects: Optional list of object names to export exclusively.
        timeout: Maximum execution time in seconds (default 120).
    """
    return export_glb_impl(
        input_path=input_path,
        output_path=output_path,
        export_format=export_format,
        apply_modifiers=apply_modifiers,
        y_up=y_up,
        export_animations=export_animations,
        draco_compression=draco_compression,
        image_format=image_format,
        export_materials=export_materials,
        selected_objects=selected_objects,
        timeout=timeout,
    )


@mcp.tool()
def render_preview(
    input_path: str,
    output_dir: str,
    angles: int = 1,
    width: int = 512,
    height: int = 512,
    camera_type: str = "PERSP",
    transparent: bool = False,
    engine: str = "BLENDER_EEVEE",
    samples: int = 32,
    cycles_device: str = "CPU",
    elevation_deg: float = 20.0,
    azimuth_deg: float = 35.0,
    distance_scale: float = 2.4,
    use_existing_camera: bool = False,
    filename_prefix: str = "preview",
    timeout: int = 180,
) -> dict[str, Any]:
    """Headless render a single preview or N-angle turntable PNGs of a .blend/.glb/.fbx/.obj model.

    Args:
        input_path: Path to ``.blend``, ``.glb``, ``.gltf``, ``.fbx``, or ``.obj``.
        output_dir: Directory where rendered PNG(s) will be saved.
        angles: Number of turntable angles (1..36; default 1).
        width: Output width in pixels (16..4096; default 512).
        height: Output height in pixels (16..4096; default 512).
        camera_type: ``PERSP`` or ``ORTHO`` (default ``PERSP``).
        transparent: Render with transparent RGBA background (default False).
        engine: ``BLENDER_EEVEE``, ``CYCLES``, or ``BLENDER_WORKBENCH`` (default ``BLENDER_EEVEE``).
        samples: Render samples (default 32).
        cycles_device: ``CPU`` (default, avoids GPU contention) or ``GPU`` when engine is ``CYCLES``.
        elevation_deg: Camera elevation in degrees (default 20.0).
        azimuth_deg: Starting azimuth in degrees (default 35.0).
        distance_scale: Camera distance multiplier relative to model bounding radius (default 2.4).
        use_existing_camera: If True and ``angles == 1``, reuse scene's active camera if present.
        filename_prefix: Output PNG filename prefix (default ``preview``).
        timeout: Maximum execution time in seconds (default 180).
    """
    return render_preview_impl(
        input_path=input_path,
        output_dir=output_dir,
        angles=angles,
        width=width,
        height=height,
        camera_type=camera_type,
        transparent=transparent,
        engine=engine,
        samples=samples,
        cycles_device=cycles_device,
        elevation_deg=elevation_deg,
        azimuth_deg=azimuth_deg,
        distance_scale=distance_scale,
        use_existing_camera=use_existing_camera,
        filename_prefix=filename_prefix,
        timeout=timeout,
    )


@mcp.tool()
def run_blender_script(
    script: str | None = None,
    script_path: str | None = None,
    blend_path: str | None = None,
    args: list[str] | None = None,
    factory_startup: bool = True,
    timeout: int = 120,
) -> dict[str, Any]:
    """Execute a Blender Python script headless against an optional .blend file with JSON capture and timeout.

    Provide exactly one of ``script`` (inline Python source) or ``script_path`` (path to a ``.py`` file).
    To return structured JSON, print ``JSON_OUTPUT:<json>`` or emit a JSON object on the final stdout line.

    Args:
        script: Inline Python source code to execute inside Blender.
        script_path: Path to an existing Python script file.
        blend_path: Optional ``.blend`` file to open before running the script.
        args: Optional CLI arguments passed to the script after ``--``.
        factory_startup: Pass ``--factory-startup`` to ignore user addons/prefs (default True).
        timeout: Maximum execution time in seconds (default 120).
    """
    return run_blender_script_impl(
        script=script,
        script_path=script_path,
        blend_path=blend_path,
        args=args,
        factory_startup=factory_startup,
        timeout=timeout,
    )


@mcp.tool()
def create_primitive_scene(
    output_path: str,
    primitive: str = "cube",
    size: float = 2.0,
    add_ground: bool = False,
    three_point_lighting: bool = True,
    camera_type: str = "PERSP",
    reference_image: str | None = None,
    engine: str = "BLENDER_EEVEE",
    timeout: int = 60,
) -> dict[str, Any]:
    """Create a starter .blend scene with camera, 3-point lighting, optional primitive mesh, and optional reference image.

    Args:
        output_path: Destination ``.blend`` file path.
        primitive: Mesh to spawn: ``cube``, ``uv_sphere``, ``ico_sphere``, ``cylinder``, ``cone``, ``torus``, ``monkey``, ``plane``, or ``none``.
        size: Primitive scale in Blender units (default 2.0).
        add_ground: Add a ground plane at Z=0 (default False).
        three_point_lighting: Add Key, Fill, and Rim area lights aimed at the subject (default True).
        camera_type: ``PERSP`` or ``ORTHO`` (default ``PERSP``).
        reference_image: Optional path to an image file to add as a backdrop Reference Image Empty.
        engine: ``BLENDER_EEVEE``, ``CYCLES``, or ``BLENDER_WORKBENCH`` (default ``BLENDER_EEVEE``).
        timeout: Maximum execution time in seconds (default 60).
    """
    return create_primitive_scene_impl(
        output_path=output_path,
        primitive=primitive,
        size=size,
        add_ground=add_ground,
        three_point_lighting=three_point_lighting,
        camera_type=camera_type,
        reference_image=reference_image,
        engine=engine,
        timeout=timeout,
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
