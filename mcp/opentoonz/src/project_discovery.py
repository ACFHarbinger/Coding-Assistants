"""OpenToonz Flatpak discovery and project directory scanning."""

from __future__ import annotations

import configparser
from pathlib import Path
from typing import Any

from runtime import error_response

from project_constants import (
    LEVEL_TOONZ_RASTER_EXTENSIONS,
    LEVEL_VECTOR_EXTENSIONS,
    MAX_LIST_ITEMS,
    RASTER_EXTENSIONS,
    SEQ_RE,
    SERVER_NAME,
    TOOLS,
)
from project_utils import (
    find_flatpak_binary,
    flatpak_app_id,
    resolve_path,
    run_cmd,
    strip_quotes,
)


def discover_opentoonz_directories() -> dict[str, Any]:
    """Locate OpenToonz stuff, projects, and palette directories from SystemVar.ini or defaults."""
    home = Path.home()
    config_candidates = [
        home / ".config" / "OpenToonz" / "SystemVar.ini",
        home
        / ".var"
        / "app"
        / flatpak_app_id()
        / "config"
        / "OpenToonz"
        / "SystemVar.ini",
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
                        parsed_vars[key.upper()] = strip_quotes(val)
            except (configparser.Error, OSError):
                pass
            break

    stuff_candidates = [
        Path(parsed_vars["TOONZROOT"]) if "TOONZROOT" in parsed_vars else None,
        Path(parsed_vars["OPENTOONZROOT"]) if "OPENTOONZROOT" in parsed_vars else None,
        home / ".config" / "OpenToonz" / "stuff",
        home / ".var" / "app" / flatpak_app_id() / "data" / "OpenToonz" / "stuff",
        home / ".local" / "share" / "OpenToonz" / "stuff",
    ]
    stuff_dir = next(
        (p for p in stuff_candidates if p is not None and p.is_dir()), None
    )

    projects_candidates = [
        Path(parsed_vars["TOONZPROJECTS"]) if "TOONZPROJECTS" in parsed_vars else None,
        stuff_dir / "projects" if stuff_dir else None,
    ]
    projects_dir = next(
        (p for p in projects_candidates if p is not None and p.is_dir()), None
    )

    palette_candidates = [
        Path(parsed_vars["TOONZSTUDIOPALETTE"])
        if "TOONZSTUDIOPALETTE" in parsed_vars
        else None,
        stuff_dir / "studiopalette" if stuff_dir else None,
    ]
    studio_palette_dir = next(
        (p for p in palette_candidates if p is not None and p.is_dir()), None
    )

    sandbox_dir = (
        stuff_dir / "sandbox"
        if stuff_dir and (stuff_dir / "sandbox").is_dir()
        else None
    )

    return {
        "system_var_ini": str(system_var_path) if system_var_path else None,
        "stuff_dir": str(stuff_dir) if stuff_dir else None,
        "projects_dir": str(projects_dir) if projects_dir else None,
        "sandbox_dir": str(sandbox_dir) if sandbox_dir else None,
        "studio_palette_dir": str(studio_palette_dir) if studio_palette_dir else None,
    }


def collect_opentoonz_info() -> dict[str, Any]:
    """Collect Flatpak, tcomposer, and OpenToonz directory status."""
    flatpak_bin = find_flatpak_binary()
    app_id = flatpak_app_id()
    directories = discover_opentoonz_directories()
    errors: list[str] = []

    installed = False
    version: str | None = None
    branch: str | None = None
    installation: str | None = None
    permissions_filesystems: list[str] = []

    if not flatpak_bin:
        errors.append("flatpak binary not found on PATH (set FLATPAK_BIN to override)")
    else:
        info_res = run_cmd([flatpak_bin, "info", app_id], timeout=10)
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
            perm_res = run_cmd(
                [flatpak_bin, "info", "--show-permissions", app_id], timeout=10
            )
            if perm_res["ok"]:
                for line in perm_res["stdout"].splitlines():
                    if line.strip().startswith("filesystems="):
                        raw = line.split("=", 1)[1]
                        permissions_filesystems = [p for p in raw.split(";") if p]

    tcomposer_available = False
    tcomposer_version: str | None = None
    if flatpak_bin and installed:
        tc_res = run_cmd(
            [flatpak_bin, "run", "--command=tcomposer", app_id, "-version"], timeout=15
        )
        combined = (tc_res["stdout"] or tc_res["stderr"]).strip()
        first_line = combined.splitlines()[0].strip() if combined else None
        # OpenToonz `tcomposer -version` prints "OpenToonz  vX.Y.Z" and exits with code 1.
        if first_line and (tc_res["ok"] or first_line.lower().startswith("opentoonz")):
            tcomposer_available = True
            tcomposer_version = first_line
        elif first_line:
            tcomposer_version = first_line
            errors.append(
                f"tcomposer returned exit code {tc_res['returncode']}: {first_line}"
            )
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


def scan_project_directory(
    project_dir: str,
    recursive: bool = True,
    max_items: int = MAX_LIST_ITEMS,
) -> dict[str, Any]:
    """Scan an OpenToonz project directory for scenes, levels, and palettes."""
    root = resolve_path(project_dir)
    if not root.is_dir():
        return error_response(f"Directory not found: {root}")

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
        return error_response(f"Failed to scan directory: {exc}", path=str(root))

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
                toonz_raster_levels.append(
                    {"path": rel, "size_bytes": entry.stat().st_size}
                )
        elif suffix == ".tpl":
            if len(palettes) < limit:
                palettes.append({"path": rel, "size_bytes": entry.stat().st_size})
        elif suffix in RASTER_EXTENSIONS:
            m = SEQ_RE.match(entry.stem)
            if m:
                parent_rel = str(entry.parent.relative_to(root))
                key = (parent_rel, m.group("prefix"), m.group("sep"), suffix)
                raster_sequences_map.setdefault(key, []).append(int(m.group("frame")))
            else:
                if len(standalone_rasters) < limit:
                    standalone_rasters.append(
                        {"path": rel, "size_bytes": entry.stat().st_size}
                    )

    raster_sequences: list[dict[str, Any]] = []
    for (parent_rel, prefix, sep, suffix), frames in sorted(
        raster_sequences_map.items()
    ):
        if len(raster_sequences) >= limit:
            break
        frames_sorted = sorted(frames)
        pattern_name = (
            f"{prefix}..{suffix.lstrip('.')}"
            if sep == "."
            else f"{prefix}{sep}####{suffix}"
        )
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
