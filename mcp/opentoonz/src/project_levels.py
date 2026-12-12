"""Package PNG frame sequences into OpenToonz levels and `.tnz` scene scaffolds."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from string import Template
from typing import Any

from runtime import error_response, load_text_asset

from project_constants import MAX_LIST_ITEMS, SERVER_NAME
from project_utils import natural_sort_key, read_png_dimensions, resolve_path


def _render_tnz_scene(
    *,
    total_frames: int,
    cam_size_w: float,
    cam_size_h: float,
    cam_w: int,
    cam_h: int,
    fps: float,
    level_name: str,
    level_rel_path: str,
    frame_numbers: list[int],
    pad_width: int,
    hold_frames: int,
) -> str:
    cell_tpl = Template(
        load_text_asset(__file__, "templates", "xsheet_cell.xml").rstrip("\n")
    )
    scene_tpl = Template(load_text_asset(__file__, "templates", "scene_minimal.tnz"))

    cell_lines: list[str] = []
    row = 0
    for fnum in frame_numbers:
        fid = f"{fnum:0{pad_width}d}"
        cell_lines.append(
            cell_tpl.substitute(row=row, hold_frames=hold_frames, frame_id=fid)
        )
        row += hold_frames

    return scene_tpl.substitute(
        total_frames=total_frames,
        server_name=SERVER_NAME,
        cam_size_w=cam_size_w,
        cam_size_h=cam_size_h,
        cam_w=cam_w,
        cam_h=cam_h,
        fps=f"{fps:g}",
        level_name=level_name,
        level_rel_path=level_rel_path,
        cells_xml="\n".join(cell_lines),
    )


def package_level_from_frames(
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
    """Package PNG frames into an OpenToonz numbered level plus optional `.tnz` scene."""
    if not re.match(r"^[A-Za-z0-9_-]+$", level_name):
        return error_response(
            f"level_name must be alphanumeric/underscore/dash, got: {level_name!r}"
        )
    if copy_mode not in {"copy", "symlink"}:
        return error_response(
            f"copy_mode must be 'copy' or 'symlink', got: {copy_mode!r}"
        )
    if start_frame < 1 or pad_width < 1 or pad_width > 8 or hold_frames < 1 or fps <= 0:
        return error_response(
            "Invalid numeric parameter (require start_frame>=1, 1<=pad_width<=8, hold_frames>=1, fps>0)"
        )

    frames: list[Path] = []
    if source_frames:
        for raw in source_frames:
            p = resolve_path(raw)
            if not p.is_file():
                return error_response(f"Source frame not found: {p}")
            frames.append(p)
    elif source_dir:
        src_root = resolve_path(source_dir)
        if not src_root.is_dir():
            return error_response(f"Source directory not found: {src_root}")
        frames = sorted(
            [
                p
                for p in src_root.iterdir()
                if p.is_file() and p.suffix.lower() == ".png"
            ],
            key=lambda p: natural_sort_key(p.name),
        )
    else:
        return error_response("Provide either source_frames or source_dir")

    if not frames:
        return error_response("No PNG frames found to package")

    out_dir = resolve_path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    detected_dims = read_png_dimensions(frames[0])
    cam_w = width or (detected_dims[0] if detected_dims else 1920)
    cam_h = height or (detected_dims[1] if detected_dims else 1080)

    written_paths: list[str] = []
    frame_numbers: list[int] = []
    for idx, src in enumerate(frames):
        frame_num = start_frame + idx
        frame_numbers.append(frame_num)
        dst = out_dir / f"{level_name}.{frame_num:0{pad_width}d}.png"
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        if copy_mode == "symlink":
            dst.symlink_to(src)
        else:
            shutil.copy2(src, dst)
        written_paths.append(str(dst))

    level_pattern = f"{level_name}..png"
    created_tnz_path: str | None = None

    if create_tnz:
        target_tnz = (
            resolve_path(tnz_path) if tnz_path else (out_dir / f"{level_name}.tnz")
        )
        target_tnz.parent.mkdir(parents=True, exist_ok=True)
        total_frames = len(frame_numbers) * hold_frames
        cam_size_w = round(cam_w / 120.0, 5)
        cam_size_h = round(cam_h / 120.0, 5)

        try:
            rel_level_dir = os.path.relpath(out_dir, target_tnz.parent)
            level_rel_path = (
                level_pattern
                if rel_level_dir == "."
                else f"{rel_level_dir}/{level_pattern}"
            )
        except ValueError:
            level_rel_path = str(out_dir / level_pattern)

        tnz_xml = _render_tnz_scene(
            total_frames=total_frames,
            cam_size_w=cam_size_w,
            cam_size_h=cam_size_h,
            cam_w=cam_w,
            cam_h=cam_h,
            fps=fps,
            level_name=level_name,
            level_rel_path=level_rel_path,
            frame_numbers=frame_numbers,
            pad_width=pad_width,
            hold_frames=hold_frames,
        )
        target_tnz.write_text(tnz_xml, encoding="utf-8")
        created_tnz_path = str(target_tnz)

    return {
        "ok": True,
        "output_dir": str(out_dir),
        "level_name": level_name,
        "level_pattern": level_pattern,
        "copy_mode": copy_mode,
        "frame_count": len(written_paths),
        "total_xsheet_frames": len(written_paths) * hold_frames,
        "hold_frames": hold_frames,
        "fps": fps,
        "resolution": [cam_w, cam_h],
        "frames_written": written_paths[:MAX_LIST_ITEMS],
        "frames_truncated": len(written_paths) > MAX_LIST_ITEMS,
        "tnz_path": created_tnz_path,
    }
