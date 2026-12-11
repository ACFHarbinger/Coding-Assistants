"""Flatpak OpenToonz `tcomposer` command construction and headless rendering."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from runtime import error_response

from project_constants import MAX_LIST_ITEMS
from project_utils import (
    find_flatpak_binary,
    flatpak_app_id,
    natural_sort_key,
    resolve_path,
    run_cmd,
)


def build_tcomposer_command(
    scene_path: str | Path,
    *,
    output_path: str | Path | None = None,
    start_frame: int | None = None,
    end_frame: int | None = None,
    step: int | None = None,
    shrink: int | None = None,
    nthreads: int | None = None,
    toonz_root: str | Path | None = None,
    flatpak_bin: str | None = None,
    app_id: str | None = None,
) -> list[str]:
    """Build the Flatpak `tcomposer` argv list cleanly without shell interpolation."""
    fb = flatpak_bin or find_flatpak_binary() or "flatpak"
    aid = app_id or flatpak_app_id()
    cmd = [fb, "run", "--command=tcomposer", aid, str(scene_path)]

    if output_path is not None:
        cmd.extend(["-o", str(output_path)])

    if start_frame is not None and end_frame is not None:
        if start_frame < 1 or end_frame < start_frame:
            raise ValueError(
                f"Invalid frame range: start_frame={start_frame}, end_frame={end_frame}"
            )
        cmd.extend(["-range", str(start_frame), str(end_frame)])
    elif start_frame is not None:
        if start_frame < 1:
            raise ValueError(f"start_frame must be >= 1, got {start_frame}")
        cmd.extend(["-frame", str(start_frame)])
    elif end_frame is not None:
        if end_frame < 1:
            raise ValueError(f"end_frame must be >= 1, got {end_frame}")
        cmd.extend(["-range", "1", str(end_frame)])

    if step is not None:
        if step < 1:
            raise ValueError(f"step must be >= 1, got {step}")
        cmd.extend(["-step", str(step)])

    if shrink is not None:
        if shrink < 1:
            raise ValueError(f"shrink must be >= 1, got {shrink}")
        cmd.extend(["-shrink", str(shrink)])

    if nthreads is not None:
        if nthreads < 1:
            raise ValueError(f"nthreads must be >= 1, got {nthreads}")
        cmd.extend(["-nthreads", str(nthreads)])

    if toonz_root is not None:
        cmd.extend(["-TOONZROOT", str(toonz_root)])

    return cmd


def execute_render_scene(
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
    resolved_scene = resolve_path(scene_path)
    if not resolved_scene.is_file():
        return error_response(f"Scene file not found: {resolved_scene}")
    if resolved_scene.suffix.lower() != ".tnz":
        return error_response(f"Expected a .tnz scene file, got: {resolved_scene.name}")

    resolved_output: Path | None = None
    if output_path is not None:
        resolved_output = resolve_path(output_path)
        if not dry_run:
            resolved_output.parent.mkdir(parents=True, exist_ok=True)

    resolved_root = resolve_path(toonz_root) if toonz_root else None
    if resolved_root is not None and not resolved_root.is_dir():
        return error_response(f"TOONZROOT directory not found: {resolved_root}")

    flatpak_bin = find_flatpak_binary()
    if not flatpak_bin and not dry_run:
        return error_response(
            "flatpak binary not found on PATH (set FLATPAK_BIN to override)"
        )

    try:
        cmd = build_tcomposer_command(
            resolved_scene,
            output_path=resolved_output,
            start_frame=start_frame,
            end_frame=end_frame,
            step=step,
            shrink=shrink,
            nthreads=nthreads,
            toonz_root=resolved_root,
            flatpak_bin=flatpak_bin or "flatpak",
        )
    except ValueError as exc:
        return error_response(str(exc))

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "scene_path": str(resolved_scene),
            "output_path": str(resolved_output) if resolved_output else None,
            "command": cmd,
        }

    before_files: set[Path] = set()
    if resolved_output is not None and resolved_output.parent.is_dir():
        before_files = set(resolved_output.parent.iterdir())

    res = run_cmd(cmd, timeout=max(1, timeout_seconds))

    created_files: list[str] = []
    if resolved_output is not None and resolved_output.parent.is_dir():
        after_files = set(resolved_output.parent.iterdir())
        diff = sorted(
            (after_files - before_files), key=lambda p: natural_sort_key(p.name)
        )
        if not diff and resolved_output.exists():
            diff = [resolved_output]
        created_files = [str(p) for p in diff[:MAX_LIST_ITEMS]]

    out: dict[str, Any] = {
        "ok": res["ok"],
        "scene_path": str(resolved_scene),
        "output_path": str(resolved_output) if resolved_output else None,
        "command": cmd,
        "returncode": res["returncode"],
        "elapsed_seconds": res["elapsed_seconds"],
        "timed_out": res["timed_out"],
        "stdout": res["stdout"],
        "stderr": res["stderr"],
        "stdout_truncated": res["stdout_truncated"],
        "stderr_truncated": res["stderr_truncated"],
        "created_files": created_files,
    }
    if not res["ok"]:
        err_msg = (
            res.get("error")
            or res["stderr"].strip()
            or f"tcomposer exited with code {res['returncode']}"
        )
        out["error"] = err_msg
        out["hint"] = (
            "Ensure scene and output paths are accessible to Flatpak io.github.OpenToonz "
            "(under the repo checkout or ~; otherwise check flatpak override permissions)."
        )
    return out
