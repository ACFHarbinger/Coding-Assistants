"""Validation and headless Blender tool implementations."""

from __future__ import annotations

import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from mcp_common import error_response

from blender_mcp import runner


def inspect_blend_impl(blend_path: str, timeout: int = 60) -> dict[str, Any]:
    resolved = runner.resolve_path(blend_path)
    if not resolved.is_file():
        return error_response(f"Blend file not found: {resolved}")
    if resolved.suffix.lower() != ".blend":
        return error_response(f"Expected a .blend file, got: {resolved.name}")

    res = runner.run_blender_task_script(
        "inspect_blend.py", blend_path=resolved, timeout=timeout
    )
    if res.get("ok"):
        res["path"] = str(resolved)
    return res


def export_glb_impl(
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
    in_resolved = runner.resolve_path(input_path)
    if not in_resolved.is_file():
        return error_response(f"Input file not found: {in_resolved}")
    if in_resolved.suffix.lower() not in runner.SUPPORTED_IMPORT_EXTS:
        return error_response(
            f"Unsupported input extension '{in_resolved.suffix}'. Supported: {list(runner.SUPPORTED_IMPORT_EXTS)}"
        )

    fmt = export_format.upper()
    if fmt not in runner.VALID_EXPORT_FORMATS:
        return error_response(
            f"Invalid export_format '{export_format}'. Choose from {list(runner.VALID_EXPORT_FORMATS)}"
        )

    img_fmt = image_format.upper()
    if img_fmt not in runner.VALID_IMAGE_FORMATS:
        return error_response(
            f"Invalid image_format '{image_format}'. Choose from {list(runner.VALID_IMAGE_FORMATS)}"
        )

    mat_mode = export_materials.upper()
    if mat_mode not in runner.VALID_EXPORT_MATERIALS:
        return error_response(
            f"Invalid export_materials '{export_materials}'. Choose from {list(runner.VALID_EXPORT_MATERIALS)}"
        )

    out_resolved = runner.resolve_path(output_path)
    out_resolved.parent.mkdir(parents=True, exist_ok=True)

    cfg = {
        "input_path": str(in_resolved),
        "output_path": str(out_resolved),
        "export_format": fmt,
        "apply_modifiers": bool(apply_modifiers),
        "y_up": bool(y_up),
        "export_animations": bool(export_animations),
        "draco_compression": bool(draco_compression),
        "image_format": img_fmt,
        "export_materials": mat_mode,
        "selected_objects": list(selected_objects) if selected_objects else None,
    }
    return runner.run_blender_task_script("export_glb.py", config=cfg, timeout=timeout)


def render_preview_impl(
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
    in_resolved = runner.resolve_path(input_path)
    if not in_resolved.is_file():
        return error_response(f"Input file not found: {in_resolved}")
    if in_resolved.suffix.lower() not in runner.SUPPORTED_IMPORT_EXTS:
        return error_response(
            f"Unsupported input extension '{in_resolved.suffix}'. Supported: {list(runner.SUPPORTED_IMPORT_EXTS)}"
        )

    if not (1 <= angles <= 36):
        return error_response("angles must be between 1 and 36")
    if not (16 <= width <= 4096 and 16 <= height <= 4096):
        return error_response("width and height must be between 16 and 4096")
    if samples < 1 or samples > 4096:
        return error_response("samples must be between 1 and 4096")

    cam_type = camera_type.upper()
    if cam_type not in runner.VALID_CAMERA_TYPES:
        return error_response(
            f"Invalid camera_type '{camera_type}'. Choose from {list(runner.VALID_CAMERA_TYPES)}"
        )

    eng = engine.upper()
    if eng not in runner.VALID_ENGINES:
        return error_response(
            f"Invalid engine '{engine}'. Choose from {list(runner.VALID_ENGINES)}"
        )

    cdev = cycles_device.upper()
    if cdev not in runner.VALID_CYCLES_DEVICES:
        return error_response(
            f"Invalid cycles_device '{cycles_device}'. Choose from {list(runner.VALID_CYCLES_DEVICES)}"
        )

    safe_prefix = (
        re.sub(r"[^A-Za-z0-9._-]+", "_", filename_prefix).strip("._") or "preview"
    )
    out_resolved = runner.resolve_path(output_dir)
    out_resolved.mkdir(parents=True, exist_ok=True)

    cfg = {
        "input_path": str(in_resolved),
        "output_dir": str(out_resolved),
        "angles": int(angles),
        "width": int(width),
        "height": int(height),
        "camera_type": cam_type,
        "transparent": bool(transparent),
        "engine": eng,
        "samples": int(samples),
        "cycles_device": cdev,
        "elevation_deg": float(elevation_deg),
        "azimuth_deg": float(azimuth_deg),
        "distance_scale": float(distance_scale),
        "use_existing_camera": bool(use_existing_camera),
        "filename_prefix": safe_prefix,
    }
    return runner.run_blender_task_script(
        "render_preview.py", config=cfg, timeout=timeout
    )


def run_blender_script_impl(
    script: str | None = None,
    script_path: str | None = None,
    blend_path: str | None = None,
    args: list[str] | None = None,
    factory_startup: bool = True,
    timeout: int = 120,
) -> dict[str, Any]:
    if bool(script) == bool(script_path):
        return error_response("Provide exactly one of 'script' or 'script_path'.")

    blender_bin = runner.find_blender_binary()
    if not blender_bin:
        return error_response(runner.MISSING_BINARY_ERROR)

    resolved_blend: Path | None = None
    if blend_path:
        resolved_blend = runner.resolve_path(blend_path)
        if not resolved_blend.is_file():
            return error_response(f"Blend file not found: {resolved_blend}")

    with tempfile.TemporaryDirectory(prefix="blender_mcp_script_") as tmpdir:
        if script_path:
            resolved_script = runner.resolve_path(script_path)
            if not resolved_script.is_file():
                return error_response(f"Script file not found: {resolved_script}")
        else:
            resolved_script = Path(tmpdir) / "inline_script.py"
            resolved_script.write_text(script or "", encoding="utf-8")

        cmd = runner.build_blender_command(
            blender_bin,
            resolved_script,
            blend_path=resolved_blend,
            args=args,
            factory_startup=factory_startup,
        )

        started = time.monotonic()
        try:
            proc = runner.subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=max(1, int(timeout)),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            return error_response(
                f"Blender script timed out after {timeout}s",
                timed_out=True,
                stdout_tail=runner.tail_text(
                    exc.stdout if isinstance(exc.stdout, str) else ""
                ),
                stderr_tail=runner.tail_text(
                    exc.stderr if isinstance(exc.stderr, str) else ""
                ),
            )
        except OSError as exc:
            return error_response(f"Failed to launch Blender: {exc}")

        duration = round(time.monotonic() - started, 3)
        has_traceback = "Traceback (most recent call last):" in (
            proc.stderr + "\n" + proc.stdout
        )
        parsed_json = runner.extract_script_json(proc.stdout)
        ok = proc.returncode == 0 and not has_traceback

        result: dict[str, Any] = {
            "ok": ok,
            "returncode": proc.returncode,
            "has_traceback": has_traceback,
            "duration_sec": duration,
            "json_output": parsed_json,
            "stdout_tail": runner.tail_text(proc.stdout),
            "stderr_tail": runner.tail_text(proc.stderr),
        }
        if not ok:
            if has_traceback:
                result["error"] = (
                    "Blender script raised a Python traceback (check stderr_tail/stdout_tail)."
                )
            else:
                result["error"] = f"Blender script exited with code {proc.returncode}."
        return result


def create_primitive_scene_impl(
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
    prim = primitive.lower()
    if prim not in runner.VALID_PRIMITIVES:
        return error_response(
            f"Invalid primitive '{primitive}'. Choose from {list(runner.VALID_PRIMITIVES)}"
        )
    if size <= 0:
        return error_response("size must be positive")

    cam_type = camera_type.upper()
    if cam_type not in runner.VALID_CAMERA_TYPES:
        return error_response(
            f"Invalid camera_type '{camera_type}'. Choose from {list(runner.VALID_CAMERA_TYPES)}"
        )

    eng = engine.upper()
    if eng not in runner.VALID_ENGINES:
        return error_response(
            f"Invalid engine '{engine}'. Choose from {list(runner.VALID_ENGINES)}"
        )

    ref_resolved: str | None = None
    if reference_image:
        ref_path = runner.resolve_path(reference_image)
        if not ref_path.is_file():
            return error_response(f"Reference image not found: {ref_path}")
        ref_resolved = str(ref_path)

    out_resolved = runner.resolve_path(output_path)
    if out_resolved.suffix.lower() != ".blend":
        return error_response(
            f"output_path must end with .blend, got: {out_resolved.name}"
        )
    out_resolved.parent.mkdir(parents=True, exist_ok=True)

    cfg = {
        "output_path": str(out_resolved),
        "primitive": prim,
        "size": float(size),
        "add_ground": bool(add_ground),
        "three_point_lighting": bool(three_point_lighting),
        "camera_type": cam_type,
        "reference_image": ref_resolved,
        "engine": eng,
    }
    return runner.run_blender_task_script(
        "create_primitive_scene.py", config=cfg, timeout=timeout
    )
