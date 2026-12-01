"""Inkscape bounding-box queries and plain SVG optimization operations."""

from __future__ import annotations

from typing import Any

from mcp_common import error_response, ok_response

from .export import validate_area_arg
from .runner import resolve_path, run_inkscape


def query_bounds_impl(
    svg_path: str,
    object_ids: list[str] | None = None,
    max_objects: int = 500,
    timeout_seconds: int = 60,
) -> dict[str, Any]:
    in_path = resolve_path(svg_path)
    if not in_path.exists() or not in_path.is_file():
        return error_response(f"Input SVG file not found: {in_path}")

    ok, res = run_inkscape(
        [str(in_path), "--query-all"], timeout_seconds=timeout_seconds
    )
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
            x, y, w, h = (
                float(parts[1]),
                float(parts[2]),
                float(parts[3]),
                float(parts[4]),
            )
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

    payload = ok_response(
        svg_path=str(in_path),
        count=len(returned),
        total_objects=len(selected),
        truncated=truncated,
        objects=returned,
    )
    if object_ids is not None:
        payload["missing_ids"] = missing_ids
    if res["stderr_tail"]:
        payload["stderr_tail"] = res["stderr_tail"]
    return payload


def optimize_plain_svg_impl(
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
    in_path = resolve_path(svg_path)
    out_path = resolve_path(output_path)

    if not in_path.exists() or not in_path.is_file():
        return error_response(f"Input SVG file not found: {in_path}")
    if out_path.exists() and not overwrite:
        return error_response(
            f"Output file already exists and overwrite=False: {out_path}"
        )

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
        area_flags, area_err = validate_area_arg(area)
        if area_err:
            return error_response(area_err)
        args.extend(area_flags)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    ok, res = run_inkscape(args, timeout_seconds=timeout_seconds)
    if not ok:
        return res

    if not out_path.exists():
        return error_response(
            f"Inkscape succeeded but plain SVG was not created: {out_path}",
            command=res["command"],
            stderr_tail=res["stderr_tail"],
        )

    output_size = out_path.stat().st_size
    bytes_saved = input_size - output_size
    percent_saved = (
        round((bytes_saved / input_size) * 100.0, 2) if input_size > 0 else 0.0
    )

    payload = ok_response(
        svg_path=str(in_path),
        output_path=str(out_path),
        text_to_path=text_to_path,
        vacuum_defs=vacuum_defs,
        input_size_bytes=input_size,
        output_size_bytes=output_size,
        bytes_saved=bytes_saved,
        percent_saved=percent_saved,
        command=res["command"],
    )
    if res["stderr_tail"]:
        payload["stderr_tail"] = res["stderr_tail"]
    return payload
