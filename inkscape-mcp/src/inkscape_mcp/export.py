"""SVG export and multi-size icon batching operations via Inkscape CLI."""

from __future__ import annotations

from typing import Any

from mcp_common import error_response, ok_response

from .constants import DEFAULT_ICON_SIZES, SUPPORTED_EXPORT_FORMATS
from .runner import (
    read_png_dimensions,
    resolve_path,
    run_inkscape,
    sanitize_filename_token,
)
from .svg_inspect import parse_svg_document


def validate_area_arg(area: str | None) -> tuple[list[str], str | None]:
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
            return (
                [],
                f"Invalid area '{area}': expected 'page', 'drawing', or 'x0:y0:x1:y1'.",
            )
        if coords[2] <= coords[0] or coords[3] <= coords[1]:
            return [], f"Invalid area '{area}': x1 must be > x0 and y1 must be > y0."
        return [f"--export-area={area.strip()}"], None
    return [], f"Invalid area '{area}': expected 'page', 'drawing', or 'x0:y0:x1:y1'."


def export_svg_impl(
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
    in_path = resolve_path(svg_path)
    out_path = resolve_path(output_path)

    if not in_path.exists() or not in_path.is_file():
        return error_response(f"Input SVG file not found: {in_path}")

    if out_path.exists() and not overwrite:
        return error_response(
            f"Output file already exists and overwrite=False: {out_path}"
        )

    fmt = (export_type or out_path.suffix.lstrip(".")).strip().lower()
    if not fmt:
        return error_response(
            "Could not determine export_type; pass export_type or include a file extension."
        )
    if fmt not in SUPPORTED_EXPORT_FORMATS:
        return error_response(
            f"Unsupported export_type '{fmt}'. "
            f"Supported: {', '.join(SUPPORTED_EXPORT_FORMATS)}."
        )

    if width is not None and width <= 0:
        return error_response("width must be a positive integer.")
    if height is not None and height <= 0:
        return error_response("height must be a positive integer.")
    if dpi is not None and dpi <= 0:
        return error_response("dpi must be positive.")
    if background_opacity is not None and not (0.0 <= background_opacity <= 1.0):
        return error_response("background_opacity must be between 0.0 and 1.0.")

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
        area_flags, area_err = validate_area_arg(area)
        if area_err:
            return error_response(area_err)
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
    ok, res = run_inkscape(args, timeout_seconds=timeout_seconds)
    if not ok:
        return res

    if not out_path.exists():
        return error_response(
            f"Inkscape succeeded but output file was not created: {out_path}",
            command=res["command"],
            stderr_tail=res["stderr_tail"],
        )

    file_size = out_path.stat().st_size
    payload = ok_response(
        svg_path=str(in_path),
        output_path=str(out_path),
        export_type=fmt,
        file_size_bytes=file_size,
        command=res["command"],
    )
    if fmt == "png":
        pixel_w, pixel_h = read_png_dimensions(out_path)
        payload["pixel_width"] = pixel_w
        payload["pixel_height"] = pixel_h
    if res["stderr_tail"]:
        payload["stderr_tail"] = res["stderr_tail"]
    return payload


def batch_export_icons_impl(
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
    in_path = resolve_path(svg_path)
    out_dir = resolve_path(output_dir)

    if not in_path.exists() or not in_path.is_file():
        return error_response(f"Input SVG file not found: {in_path}")

    target_sizes = list(DEFAULT_ICON_SIZES if sizes is None else sizes)
    if not target_sizes:
        return error_response("sizes must contain at least one pixel size.")
    for size in target_sizes:
        if not isinstance(size, int) or size <= 0 or size > 16384:
            return error_response(
                f"Invalid icon size '{size}': must be an integer between 1 and 16384."
            )

    targets: list[tuple[str | None, str]] = []
    skipped_hidden_layers: list[str] = []
    base_prefix = sanitize_filename_token(prefix if prefix else in_path.stem)

    if export_ids is not None:
        if not export_ids:
            return error_response("export_ids was provided but is empty.")
        for obj_id in export_ids:
            token = sanitize_filename_token(obj_id)
            targets.append((obj_id, f"{base_prefix}_{token}"))
    elif all_layers:
        parsed = parse_svg_document(in_path)
        if not parsed.get("ok"):
            return parsed
        for layer in parsed.get("layers", []):
            layer_id = layer.get("id")
            if not layer_id:
                continue
            if not layer.get("visible", True):
                skipped_hidden_layers.append(layer_id)
                continue
            label_token = sanitize_filename_token(layer.get("label") or layer_id)
            targets.append((layer_id, f"{base_prefix}_{label_token}"))
        if not targets:
            return error_response(
                "all_layers=True requested, but no visible Inkscape layers with IDs were found.",
                skipped_hidden_layers=skipped_hidden_layers,
            )
    else:
        targets.append((None, base_prefix))

    out_dir.mkdir(parents=True, exist_ok=True)
    exported: list[dict[str, Any]] = []
    failed_count = 0

    for target_id, name_stem in targets:
        for size in target_sizes:
            out_file = out_dir / f"{name_stem}_{size}.png"
            result = export_svg_impl(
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
