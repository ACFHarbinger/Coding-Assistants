"""OpenToonz MCP server (stdio via FastMCP).

Provides headless 2D frame-by-frame animation tooling backed by Flatpak
OpenToonz (`io.github.OpenToonz` / `tcomposer`) and pure-Python XML/level
inspection for `.tnz` scenes and `.tpl` palettes.
"""

from __future__ import annotations

import configparser
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

SERVER_NAME = "opentoonz-mcp"
DEFAULT_FLATPAK_ID = "io.github.OpenToonz"
MAX_OUTPUT_CHARS = 4000
MAX_LIST_ITEMS = 200

TOOLS = [
    "health",
    "opentoonz_info",
    "inspect_tnz",
    "list_scenes_and_levels",
    "render_scene",
    "create_level_from_frames",
    "inspect_palette",
]

RASTER_EXTENSIONS = {".png", ".tif", ".tiff", ".tga", ".jpg", ".jpeg", ".bmp", ".exr"}
LEVEL_VECTOR_EXTENSIONS = {".pli"}
LEVEL_TOONZ_RASTER_EXTENSIONS = {".tlv"}

_SEQ_RE = re.compile(r"^(?P<prefix>.+?)(?P<sep>[._-])(?P<frame>\d{2,6})$")
_NATURAL_RE = re.compile(r"(\d+)")

mcp = FastMCP(SERVER_NAME)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _log(msg: str) -> None:
    """Write diagnostic messages to stderr only (never stdout)."""
    print(f"[{SERVER_NAME}] {msg}", file=sys.stderr, flush=True)


def _resolve_path(path_str: str) -> Path:
    return Path(path_str).expanduser().resolve()


def _truncate_tail(text: str, limit: int = MAX_OUTPUT_CHARS) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    return text[-limit:], True


def _natural_sort_key(text: str) -> list[Any]:
    return [int(part) if part.isdigit() else part.lower() for part in _NATURAL_RE.split(text)]


def _strip_quotes(text: str) -> str:
    cleaned = text.strip()
    if len(cleaned) >= 2 and cleaned[0] == '"' and cleaned[-1] == '"':
        return cleaned[1:-1]
    return cleaned


def _parse_ints(text: str | None) -> list[int]:
    if not text:
        return []
    out: list[int] = []
    for tok in text.strip().split():
        try:
            out.append(int(tok))
        except ValueError:
            pass
    return out


def _parse_floats(text: str | None) -> list[float]:
    if not text:
        return []
    out: list[float] = []
    for tok in text.strip().split():
        try:
            out.append(float(tok))
        except ValueError:
            pass
    return out


def _read_png_dimensions(png_path: Path) -> tuple[int, int] | None:
    """Read width and height from a PNG IHDR chunk using stdlib only."""
    try:
        with png_path.open("rb") as fh:
            header = fh.read(24)
        if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
            return None
        width, height = struct.unpack(">II", header[16:24])
        if width > 0 and height > 0:
            return int(width), int(height)
    except OSError:
        return None
    return None


def _find_flatpak_binary() -> str | None:
    override = os.environ.get("FLATPAK_BIN")
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate.resolve())
        found = shutil.which(override)
        if found:
            return found
    return shutil.which("flatpak")


def _flatpak_app_id() -> str:
    return os.environ.get("OPENTOONZ_FLATPAK_ID", DEFAULT_FLATPAK_ID).strip() or DEFAULT_FLATPAK_ID


def _run_cmd(cmd: list[str], timeout: int = 15) -> dict[str, Any]:
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        elapsed = round(time.monotonic() - start, 3)
        stdout, stdout_trunc = _truncate_tail(proc.stdout or "")
        stderr, stderr_trunc = _truncate_tail(proc.stderr or "")
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_truncated": stdout_trunc,
            "stderr_truncated": stderr_trunc,
            "elapsed_seconds": elapsed,
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        elapsed = round(time.monotonic() - start, 3)
        stdout_raw = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr_raw = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        stdout, stdout_trunc = _truncate_tail(stdout_raw)
        stderr, stderr_trunc = _truncate_tail(stderr_raw)
        return {
            "ok": False,
            "returncode": None,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_truncated": stdout_trunc,
            "stderr_truncated": stderr_trunc,
            "elapsed_seconds": elapsed,
            "timed_out": True,
            "error": f"Command timed out after {timeout}s",
        }
    except OSError as exc:
        return {
            "ok": False,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "stdout_truncated": False,
            "stderr_truncated": False,
            "elapsed_seconds": round(time.monotonic() - start, 3),
            "timed_out": False,
            "error": str(exc),
        }


def _discover_opentoonz_directories() -> dict[str, Any]:
    """Locate OpenToonz stuff, projects, and palette directories from SystemVar.ini or defaults."""
    home = Path.home()
    config_candidates = [
        home / ".config" / "OpenToonz" / "SystemVar.ini",
        home / ".var" / "app" / _flatpak_app_id() / "config" / "OpenToonz" / "SystemVar.ini",
    ]
    system_var_path: Path | None = None
    parsed_vars: dict[str, str] = {}

    for candidate in config_candidates:
        if candidate.is_file():
            system_var_path = candidate
            parser = configparser.ConfigParser()
            try:
                parser.read(candidate, encoding="utf-8")
                if "General" in parser:
                    for key, val in parser["General"].items():
                        parsed_vars[key.upper()] = _strip_quotes(val)
            except (configparser.Error, OSError):
                pass
            break

    stuff_candidates = [
        Path(parsed_vars["TOONZROOT"]) if "TOONZROOT" in parsed_vars else None,
        Path(parsed_vars["OPENTOONZROOT"]) if "OPENTOONZROOT" in parsed_vars else None,
        home / ".config" / "OpenToonz" / "stuff",
        home / ".var" / "app" / _flatpak_app_id() / "data" / "OpenToonz" / "stuff",
        home / ".local" / "share" / "OpenToonz" / "stuff",
    ]
    stuff_dir = next((p for p in stuff_candidates if p is not None and p.is_dir()), None)

    projects_candidates = [
        Path(parsed_vars["TOONZPROJECTS"]) if "TOONZPROJECTS" in parsed_vars else None,
        stuff_dir / "projects" if stuff_dir else None,
    ]
    projects_dir = next((p for p in projects_candidates if p is not None and p.is_dir()), None)

    palette_candidates = [
        Path(parsed_vars["TOONZSTUDIOPALETTE"]) if "TOONZSTUDIOPALETTE" in parsed_vars else None,
        stuff_dir / "studiopalette" if stuff_dir else None,
    ]
    studio_palette_dir = next((p for p in palette_candidates if p is not None and p.is_dir()), None)

    sandbox_dir = stuff_dir / "sandbox" if stuff_dir and (stuff_dir / "sandbox").is_dir() else None

    return {
        "system_var_ini": str(system_var_path) if system_var_path else None,
        "stuff_dir": str(stuff_dir) if stuff_dir else None,
        "projects_dir": str(projects_dir) if projects_dir else None,
        "sandbox_dir": str(sandbox_dir) if sandbox_dir else None,
        "studio_palette_dir": str(studio_palette_dir) if studio_palette_dir else None,
    }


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
    fb = flatpak_bin or _find_flatpak_binary() or "flatpak"
    aid = app_id or _flatpak_app_id()
    cmd = [fb, "run", "--command=tcomposer", aid, str(scene_path)]

    if output_path is not None:
        cmd.extend(["-o", str(output_path)])

    if start_frame is not None and end_frame is not None:
        if start_frame < 1 or end_frame < start_frame:
            raise ValueError(f"Invalid frame range: start_frame={start_frame}, end_frame={end_frame}")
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


def parse_tnz_xml(xml_text: str, source_path: str = "<memory>") -> dict[str, Any]:
    """Parse OpenToonz `.tnz` XML content into a structured dictionary."""
    root = ET.fromstring(xml_text)
    if root.tag != "tnz":
        raise ValueError(f"Expected root tag <tnz>, found <{root.tag}>")

    framecount_attr = root.attrib.get("framecount")
    frame_count = int(framecount_attr) if framecount_attr and framecount_attr.lstrip("-").isdigit() else 0
    tnz_version = root.attrib.get("version")

    gen_el = root.find("generator")
    generator = _strip_quotes(gen_el.text) if gen_el is not None and gen_el.text else None

    # Properties: cameras, outputs, bgColor
    props = root.find("properties")
    cameras: list[dict[str, Any]] = []
    outputs: list[dict[str, Any]] = []
    bg_color: list[int] | None = None
    fps: float | None = None

    if props is not None:
        for cam in props.findall("./cameras/camera"):
            size = _parse_floats(cam.findtext("cameraSize"))
            res = _parse_ints(cam.findtext("cameraRes"))
            x_prev = _parse_ints(cam.findtext("cameraXPrevalence"))
            cameras.append(
                {
                    "size": size if len(size) == 2 else None,
                    "resolution": res if len(res) == 2 else None,
                    "x_prevalence": x_prev[0] if x_prev else None,
                }
            )

        for out in props.findall("./outputs/output"):
            out_name = out.attrib.get("name", "unnamed")
            out_fps_list = _parse_floats(out.findtext("fps"))
            out_fps = out_fps_list[0] if out_fps_list else None
            out_range = _parse_ints(out.findtext("range"))
            out_step = _parse_ints(out.findtext("step"))
            out_shrink = _parse_ints(out.findtext("shrink"))
            out_bpp = _parse_ints(out.findtext("bpp"))
            raw_path = out.findtext("path")
            out_entry = {
                "name": out_name,
                "fps": out_fps,
                "range": out_range if len(out_range) == 2 else None,
                "step": out_step[0] if out_step else None,
                "shrink": out_shrink[0] if out_shrink else None,
                "bpp": out_bpp[0] if out_bpp else None,
                "path": _strip_quotes(raw_path) if raw_path else None,
            }
            outputs.append(out_entry)
            if out_name == "main" and out_fps is not None:
                fps = out_fps

        if fps is None:
            for out_entry in outputs:
                if out_entry["fps"] is not None:
                    fps = out_entry["fps"]
                    break

        bg_vals = _parse_ints(props.findtext("bgColor"))
        if len(bg_vals) == 4:
            bg_color = bg_vals

    # Level set
    levels: list[dict[str, Any]] = []
    levels_parent = root.find("./levelSet/levels")
    if levels_parent is not None:
        for lvl in levels_parent:
            lvl_id = lvl.attrib.get("id")
            lvl_name = _strip_quotes(lvl.text or "")
            raw_path = lvl.findtext("path")
            lvl_path = _strip_quotes(raw_path) if raw_path else None
            info_el = lvl.find("info")
            dpi_type = info_el.attrib.get("dpiType") if info_el is not None else None
            levels.append(
                {
                    "id": lvl_id,
                    "kind": lvl.tag,
                    "name": lvl_name,
                    "path": lvl_path,
                    "dpi_type": dpi_type,
                }
            )

    # Xsheet columns
    columns: list[dict[str, Any]] = []
    max_cell_frame = 0
    cols_parent = root.find("./xsheet/columns")
    if cols_parent is not None:
        for idx, col in enumerate(cols_parent, start=1):
            col_id = col.attrib.get("id")
            status_vals = _parse_ints(col.findtext("status"))
            cells_parsed: list[dict[str, Any]] = []
            cells_el = col.find("cells")
            if cells_el is not None:
                for cell in cells_el.findall("cell"):
                    lead_ints = _parse_ints(cell.text)
                    row_start = lead_ints[0] if len(lead_ints) >= 1 else None
                    length = lead_ints[1] if len(lead_ints) >= 2 else None
                    ref_level = None
                    frame_id = None
                    increment = None
                    lvl_ref_el = cell.find("level")
                    if lvl_ref_el is not None:
                        ref_level = lvl_ref_el.attrib.get("id")
                        tail_tokens = (lvl_ref_el.tail or "").strip().split()
                        if len(tail_tokens) >= 1:
                            frame_id = tail_tokens[0]
                        if len(tail_tokens) >= 2:
                            try:
                                increment = int(tail_tokens[1])
                            except ValueError:
                                pass
                    if row_start is not None and length is not None:
                        max_cell_frame = max(max_cell_frame, row_start + length)
                    cells_parsed.append(
                        {
                            "row": row_start,
                            "length": length,
                            "level_id": ref_level,
                            "frame_id": frame_id,
                            "increment": increment,
                        }
                    )
            columns.append(
                {
                    "index": idx,
                    "id": col_id,
                    "kind": col.tag,
                    "status": status_vals[0] if status_vals else None,
                    "cell_count": len(cells_parsed),
                    "cells": cells_parsed[:50],
                    "cells_truncated": len(cells_parsed) > 50,
                }
            )

    camera_resolution = cameras[0]["resolution"] if cameras and cameras[0]["resolution"] else None

    return {
        "ok": True,
        "path": source_path,
        "tnz_version": tnz_version,
        "generator": generator,
        "frame_count": frame_count if frame_count > 0 else max_cell_frame,
        "xsheet_max_frame": max_cell_frame,
        "fps": fps,
        "camera_resolution": camera_resolution,
        "cameras": cameras,
        "bg_color": bg_color,
        "outputs": outputs,
        "level_count": len(levels),
        "levels": levels,
        "column_count": len(columns),
        "columns": columns,
    }


def _parse_style_entry(raw_text: str, index: int) -> dict[str, Any]:
    """Parse a single OpenToonz `<style>` text entry.

    Handles both studio-palette global ID prefixes like
    `"|-1464902312_19169-1"black 3 0 0 0 255` and plain styles like
    `color_0 3 255 255 255 0` or `"my color" 3 10 20 30 255`.
    """
    s = raw_text.strip()
    global_id: str | None = None

    if s.startswith('"|'):
        end_quote = s.find('"', 1)
        if end_quote != -1:
            global_id = s[1:end_quote]
            s = s[end_quote + 1 :].lstrip()

    name = f"style_{index}"
    if s.startswith('"'):
        end_quote = s.find('"', 1)
        if end_quote != -1:
            name = s[1:end_quote]
            s = s[end_quote + 1 :].strip()
    else:
        parts = s.split(None, 1)
        if parts:
            name = parts[0]
            s = parts[1] if len(parts) > 1 else ""

    tokens = s.split()
    style_type: int | None = None
    rgba: list[int] | None = None
    extra_params: list[str] = []

    if tokens:
        try:
            style_type = int(tokens[0])
            rest = tokens[1:]
        except ValueError:
            rest = tokens
        if len(rest) >= 4:
            try:
                rgba = [int(rest[0]), int(rest[1]), int(rest[2]), int(rest[3])]
                extra_params = rest[4:]
            except ValueError:
                extra_params = rest
        else:
            extra_params = rest

    hex_rgb = None
    hex_rgba = None
    if rgba is not None and all(0 <= c <= 255 for c in rgba):
        hex_rgb = f"#{rgba[0]:02x}{rgba[1]:02x}{rgba[2]:02x}"
        hex_rgba = f"#{rgba[0]:02x}{rgba[1]:02x}{rgba[2]:02x}{rgba[3]:02x}"

    return {
        "index": index,
        "name": name,
        "global_id": global_id,
        "style_type": style_type,
        "rgba": rgba,
        "hex": hex_rgb,
        "hex_rgba": hex_rgba,
        "extra_params": extra_params,
    }


def parse_tpl_xml(xml_text: str, source_path: str = "<memory>") -> dict[str, Any]:
    """Parse OpenToonz `.tpl` palette XML into structured styles and pages."""
    root = ET.fromstring(xml_text)
    if root.tag != "palette":
        raise ValueError(f"Expected root tag <palette>, found <{root.tag}>")

    palette_name = root.attrib.get("name")
    version_text = root.findtext("version")
    version = version_text.strip() if version_text else None

    styles: list[dict[str, Any]] = []
    styles_el = root.find("styles")
    if styles_el is not None:
        for idx, style_el in enumerate(styles_el.findall("style")):
            styles.append(_parse_style_entry(style_el.text or "", idx))

    pages: list[dict[str, Any]] = []
    pages_el = root.find("stylepages")
    if pages_el is not None:
        for page_el in pages_el.findall("page"):
            page_name = _strip_quotes(page_el.findtext("name") or "")
            indices = _parse_ints(page_el.findtext("indices"))
            pages.append({"name": page_name, "indices": indices})

    shortcuts = _parse_ints(root.findtext("shortcuts"))

    return {
        "ok": True,
        "path": source_path,
        "palette_name": palette_name,
        "version": version,
        "style_count": len(styles),
        "styles": styles,
        "pages": pages,
        "shortcuts": shortcuts,
    }


def _collect_opentoonz_info() -> dict[str, Any]:
    flatpak_bin = _find_flatpak_binary()
    app_id = _flatpak_app_id()
    directories = _discover_opentoonz_directories()
    errors: list[str] = []

    installed = False
    version: str | None = None
    branch: str | None = None
    installation: str | None = None
    permissions_filesystems: list[str] = []

    if not flatpak_bin:
        errors.append("flatpak binary not found on PATH (set FLATPAK_BIN to override)")
    else:
        info_res = _run_cmd([flatpak_bin, "info", app_id], timeout=10)
        if info_res["ok"]:
            installed = True
            for line in info_res["stdout"].splitlines():
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                key = k.strip().lower()
                val = v.strip()
                if key == "version":
                    version = val
                elif key == "branch":
                    branch = val
                elif key == "installation":
                    installation = val
        else:
            errors.append(
                f"Flatpak app {app_id} not installed or inaccessible: "
                f"{info_res['stderr'].strip() or info_res.get('error', 'unknown error')}"
            )

        if installed:
            perm_res = _run_cmd([flatpak_bin, "info", "--show-permissions", app_id], timeout=10)
            if perm_res["ok"]:
                for line in perm_res["stdout"].splitlines():
                    if line.strip().startswith("filesystems="):
                        raw = line.split("=", 1)[1]
                        permissions_filesystems = [p for p in raw.split(";") if p]

    tcomposer_available = False
    tcomposer_version: str | None = None
    if flatpak_bin and installed:
        tc_res = _run_cmd([flatpak_bin, "run", "--command=tcomposer", app_id, "-version"], timeout=15)
        combined = (tc_res["stdout"] or tc_res["stderr"]).strip()
        first_line = combined.splitlines()[0].strip() if combined else None
        # Note: OpenToonz `tcomposer -version` prints "OpenToonz  vX.Y.Z" and exits with code 1.
        if first_line and (tc_res["ok"] or first_line.lower().startswith("opentoonz")):
            tcomposer_available = True
            tcomposer_version = first_line
        elif first_line:
            tcomposer_version = first_line
            errors.append(f"tcomposer returned exit code {tc_res['returncode']}: {first_line}")
        else:
            errors.append(tc_res.get("error") or "tcomposer check failed")

    capabilities = [
        "tnz_xml_inspect",
        "tpl_palette_inspect",
        "project_scan",
        "frame_level_packaging",
    ]
    if tcomposer_available:
        capabilities.append("headless_render_tcomposer")

    ok = bool(flatpak_bin and installed and tcomposer_available)
    result: dict[str, Any] = {
        "ok": ok,
        "server": SERVER_NAME,
        "binary": flatpak_bin,
        "version": version or tcomposer_version,
        "capabilities": capabilities,
        "tools": TOOLS,
        "flatpak_app_id": app_id,
        "installed": installed,
        "branch": branch,
        "installation": installation,
        "tcomposer": {
            "available": tcomposer_available,
            "version_output": tcomposer_version,
        },
        "directories": directories,
        "flatpak_filesystems": permissions_filesystems,
    }
    if errors:
        result["error"] = "; ".join(errors)
        result["errors"] = errors
    return result


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def health() -> dict[str, Any]:
    """Check OpenToonz Flatpak installation, tcomposer availability, and default directories."""
    return _collect_opentoonz_info()


@mcp.tool()
def opentoonz_info() -> dict[str, Any]:
    """Return detailed OpenToonz Flatpak, tcomposer, and stuff/project directory status."""
    return _collect_opentoonz_info()


@mcp.tool()
def inspect_tnz(tnz_path: str) -> dict[str, Any]:
    """Parse an OpenToonz `.tnz` scene XML file and return frame count, FPS, camera, levels, columns, and outputs."""
    path = _resolve_path(tnz_path)
    if not path.is_file():
        return {"ok": False, "error": f"Scene file not found: {path}"}
    try:
        xml_text = path.read_text(encoding="utf-8", errors="replace")
        return parse_tnz_xml(xml_text, source_path=str(path))
    except (ET.ParseError, ValueError, OSError) as exc:
        return {"ok": False, "path": str(path), "error": f"Failed to parse .tnz file: {exc}"}


@mcp.tool()
def list_scenes_and_levels(project_dir: str, recursive: bool = True, max_items: int = MAX_LIST_ITEMS) -> dict[str, Any]:
    """Scan an OpenToonz project directory for `.tnz` scenes, `.tlv`/`.pli`/raster levels, and `.tpl` palettes."""
    root = _resolve_path(project_dir)
    if not root.is_dir():
        return {"ok": False, "error": f"Directory not found: {root}"}

    limit = max(1, min(max_items, 1000))
    project_files: list[str] = []
    scenes: list[dict[str, Any]] = []
    vector_levels: list[dict[str, Any]] = []
    toonz_raster_levels: list[dict[str, Any]] = []
    palettes: list[dict[str, Any]] = []
    raster_sequences_map: dict[tuple[str, str, str, str], list[int]] = {}
    standalone_rasters: list[dict[str, Any]] = []

    iterator = root.rglob("*") if recursive else root.iterdir()
    try:
        entries = sorted(iterator, key=lambda p: str(p))
    except OSError as exc:
        return {"ok": False, "path": str(root), "error": f"Failed to scan directory: {exc}"}

    for entry in entries:
        if not entry.is_file():
            continue
        rel = str(entry.relative_to(root))
        suffix = entry.suffix.lower()
        name_lower = entry.name.lower()

        if name_lower.endswith("_otprj.xml"):
            project_files.append(rel)
        elif suffix == ".tnz":
            if len(scenes) < limit:
                scenes.append({"path": rel, "size_bytes": entry.stat().st_size})
        elif suffix in LEVEL_VECTOR_EXTENSIONS:
            if len(vector_levels) < limit:
                vector_levels.append({"path": rel, "size_bytes": entry.stat().st_size})
        elif suffix in LEVEL_TOONZ_RASTER_EXTENSIONS:
            if len(toonz_raster_levels) < limit:
                toonz_raster_levels.append({"path": rel, "size_bytes": entry.stat().st_size})
        elif suffix == ".tpl":
            if len(palettes) < limit:
                palettes.append({"path": rel, "size_bytes": entry.stat().st_size})
        elif suffix in RASTER_EXTENSIONS:
            m = _SEQ_RE.match(entry.stem)
            if m:
                parent_rel = str(entry.parent.relative_to(root))
                key = (parent_rel, m.group("prefix"), m.group("sep"), suffix)
                raster_sequences_map.setdefault(key, []).append(int(m.group("frame")))
            else:
                if len(standalone_rasters) < limit:
                    standalone_rasters.append({"path": rel, "size_bytes": entry.stat().st_size})

    raster_sequences: list[dict[str, Any]] = []
    for (parent_rel, prefix, sep, suffix), frames in sorted(raster_sequences_map.items()):
        if len(raster_sequences) >= limit:
            break
        frames_sorted = sorted(frames)
        pattern_name = f"{prefix}..{suffix.lstrip('.')}" if sep == "." else f"{prefix}{sep}####{suffix}"
        rel_dir = "" if parent_rel == "." else f"{parent_rel}/"
        raster_sequences.append(
            {
                "pattern": f"{rel_dir}{pattern_name}",
                "prefix": prefix,
                "extension": suffix,
                "frame_count": len(frames_sorted),
                "first_frame": frames_sorted[0],
                "last_frame": frames_sorted[-1],
            }
        )

    return {
        "ok": True,
        "project_dir": str(root),
        "project_files": project_files,
        "counts": {
            "scenes": len(scenes),
            "vector_levels": len(vector_levels),
            "toonz_raster_levels": len(toonz_raster_levels),
            "raster_sequences": len(raster_sequences),
            "standalone_rasters": len(standalone_rasters),
            "palettes": len(palettes),
        },
        "scenes": scenes,
        "levels": {
            "vector_pli": vector_levels,
            "toonz_raster_tlv": toonz_raster_levels,
            "raster_sequences": raster_sequences,
            "standalone_rasters": standalone_rasters,
        },
        "palettes": palettes,
    }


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
    resolved_scene = _resolve_path(scene_path)
    if not resolved_scene.is_file():
        return {"ok": False, "error": f"Scene file not found: {resolved_scene}"}
    if resolved_scene.suffix.lower() != ".tnz":
        return {"ok": False, "error": f"Expected a .tnz scene file, got: {resolved_scene.name}"}

    resolved_output: Path | None = None
    if output_path is not None:
        resolved_output = _resolve_path(output_path)
        if not dry_run:
            resolved_output.parent.mkdir(parents=True, exist_ok=True)

    resolved_root = _resolve_path(toonz_root) if toonz_root else None
    if resolved_root is not None and not resolved_root.is_dir():
        return {"ok": False, "error": f"TOONZROOT directory not found: {resolved_root}"}

    flatpak_bin = _find_flatpak_binary()
    if not flatpak_bin and not dry_run:
        return {"ok": False, "error": "flatpak binary not found on PATH (set FLATPAK_BIN to override)"}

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
        return {"ok": False, "error": str(exc)}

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

    res = _run_cmd(cmd, timeout=max(1, timeout_seconds))

    created_files: list[str] = []
    if resolved_output is not None and resolved_output.parent.is_dir():
        after_files = set(resolved_output.parent.iterdir())
        diff = sorted((after_files - before_files), key=lambda p: _natural_sort_key(p.name))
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
        err_msg = res.get("error") or res["stderr"].strip() or f"tcomposer exited with code {res['returncode']}"
        out["error"] = err_msg
        out["hint"] = (
            "Ensure scene and output paths are accessible to Flatpak io.github.OpenToonz "
            "(under the repo checkout or ~; otherwise check flatpak override permissions)."
        )
    return out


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
    if not re.match(r"^[A-Za-z0-9_-]+$", level_name):
        return {"ok": False, "error": f"level_name must be alphanumeric/underscore/dash, got: {level_name!r}"}
    if copy_mode not in {"copy", "symlink"}:
        return {"ok": False, "error": f"copy_mode must be 'copy' or 'symlink', got: {copy_mode!r}"}
    if start_frame < 1 or pad_width < 1 or pad_width > 8 or hold_frames < 1 or fps <= 0:
        return {"ok": False, "error": "Invalid numeric parameter (require start_frame>=1, 1<=pad_width<=8, hold_frames>=1, fps>0)"}

    frames: list[Path] = []
    if source_frames:
        for raw in source_frames:
            p = _resolve_path(raw)
            if not p.is_file():
                return {"ok": False, "error": f"Source frame not found: {p}"}
            frames.append(p)
    elif source_dir:
        src_root = _resolve_path(source_dir)
        if not src_root.is_dir():
            return {"ok": False, "error": f"Source directory not found: {src_root}"}
        frames = sorted(
            [p for p in src_root.iterdir() if p.is_file() and p.suffix.lower() == ".png"],
            key=lambda p: _natural_sort_key(p.name),
        )
    else:
        return {"ok": False, "error": "Provide either source_frames or source_dir"}

    if not frames:
        return {"ok": False, "error": "No PNG frames found to package"}

    out_dir = _resolve_path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    detected_dims = _read_png_dimensions(frames[0])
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
        target_tnz = _resolve_path(tnz_path) if tnz_path else (out_dir / f"{level_name}.tnz")
        target_tnz.parent.mkdir(parents=True, exist_ok=True)
        total_frames = len(frame_numbers) * hold_frames
        cam_size_w = round(cam_w / 120.0, 5)
        cam_size_h = round(cam_h / 120.0, 5)

        try:
            rel_level_dir = os.path.relpath(out_dir, target_tnz.parent)
            level_rel_path = level_pattern if rel_level_dir == "." else f"{rel_level_dir}/{level_pattern}"
        except ValueError:
            level_rel_path = str(out_dir / level_pattern)

        cell_lines: list[str] = []
        row = 0
        for fnum in frame_numbers:
            fid = f"{fnum:0{pad_width}d}"
            cell_lines.append(f"          <cell>{row} {hold_frames} <level id='1'/>{fid} 0</cell>")
            row += hold_frames
        cells_xml = "\n".join(cell_lines)

        tnz_xml = f"""<tnz framecount="{total_frames}" version="71.1">
  <generator>
    "{SERVER_NAME}"
  </generator>
  <properties>
    <cameras>
      <camera>
        <cameraSize>
          {cam_size_w} {cam_size_h}
        </cameraSize>
        <cameraRes>
          {cam_w} {cam_h}
        </cameraRes>
        <cameraXPrevalence>
          1
        </cameraXPrevalence>
        <interestRect>
          0 0 -1 -1
        </interestRect>
      </camera>
    </cameras>
    <outputs>
      <output name="main">
        <range>
          0 -1
        </range>
        <step>
          1
        </step>
        <shrink>
          1
        </shrink>
        <fps>
          {fps:g}
        </fps>
        <path>
          "+outputs/.png"
        </path>
        <bpp>
          32
        </bpp>
      </output>
    </outputs>
    <bgColor>
      255 255 255 0
    </bgColor>
  </properties>
  <levelSet>
    <levels>
      <level id='1'>
        {level_name}
        <info dpiType="image"/>
        <path>
          "{level_rel_path}"
        </path>
      </level>
    </levels>
    <folder name="Cast" type="default">
      <levels>
        <level id='1'/>
      </levels>
    </folder>
  </levelSet>
  <xsheet>
    <columns>
      <levelColumn id='2'>
        <status>
          0
        </status>
        <cells>
{cells_xml}
        </cells>
      </levelColumn>
    </columns>
  </xsheet>
</tnz>
"""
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


@mcp.tool()
def inspect_palette(tpl_path: str) -> dict[str, Any]:
    """Parse an OpenToonz `.tpl` palette XML file and return style names, RGBA values, hex swatches, and pages."""
    path = _resolve_path(tpl_path)
    if not path.is_file():
        return {"ok": False, "error": f"Palette file not found: {path}"}
    try:
        xml_text = path.read_text(encoding="utf-8", errors="replace")
        return parse_tpl_xml(xml_text, source_path=str(path))
    except (ET.ParseError, ValueError, OSError) as exc:
        return {"ok": False, "path": str(path), "error": f"Failed to parse .tpl file: {exc}"}


if __name__ == "__main__":
    mcp.run(transport="stdio")
