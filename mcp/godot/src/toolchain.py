"""Toolchain binary discovery and status reporting for the godot MCP server."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from runtime import safe_path, truncate_text
from tool_discovery import find_system_binary, version_sort_key
from PIL import Image

from project_constants import CAPABILITIES, MAX_TEXT_CHARS, SERVER_NAME, TOOL_NAMES


def resolve_path(path_str: str) -> Path:
    return safe_path(path_str)


def cap_text(text: str | None, limit: int = MAX_TEXT_CHARS) -> str:
    if not text:
        return ""
    return truncate_text(text, max_chars=limit)


def run_version_cmd(cmd: list[str], timeout: int = 10) -> str | None:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = (proc.stdout or proc.stderr or "").strip()
    if not out:
        return None
    return out.splitlines()[0].strip()


def find_godot_binary() -> str | None:
    """Locate Godot binary dynamically per AGENTS.md §6 (never hardcode version numbers)."""
    for env_key in ("GODOT_BIN", "GODOT"):
        env_val = os.environ.get(env_key)
        if env_val:
            candidate = Path(env_val).expanduser()
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate.resolve())

    apps_dir = Path("~/Downloads/Apps").expanduser()
    if apps_dir.is_dir():
        matches = [
            p
            for p in apps_dir.glob("Godot_v*-stable_linux.x86_64")
            if p.is_file() and os.access(p, os.X_OK)
        ]
        if matches:
            matches.sort(key=version_sort_key, reverse=True)
            return str(matches[0].resolve())

    for name in ("godot4", "godot"):
        found = find_system_binary(name)
        if found:
            return str(found)
    return None


def find_gimp_binary() -> str | None:
    """Locate GIMP binary via GIMP_BIN/GIMP env, PATH, or /usr/bin/gimp."""
    for env_key in ("GIMP_BIN", "GIMP"):
        env_val = os.environ.get(env_key)
        if env_val:
            candidate = Path(env_val).expanduser()
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate.resolve())

    found = find_system_binary("gimp")
    if found:
        return str(found)

    default_path = Path("/usr/bin/gimp")
    if default_path.is_file() and os.access(default_path, os.X_OK):
        return str(default_path)
    return None


def find_imagemagick_binary() -> str | None:
    """Locate ImageMagick (`magick` or `convert`) if installed."""
    for name in ("magick", "convert"):
        found = shutil.which(name)
        if found:
            return str(Path(found).resolve())
    return None


def parse_gimp_major_version(version_str: str | None) -> int | None:
    if not version_str:
        return None
    m = re.search(r"(\d+)\.(\d+)", version_str)
    if not m:
        return None
    return int(m.group(1))


def collect_toolchain_info() -> dict[str, Any]:
    """Collect Godot, GIMP, Pillow, and ImageMagick availability and versions."""
    godot_bin = find_godot_binary()
    godot_ver = run_version_cmd([godot_bin, "--version"]) if godot_bin else None

    gimp_bin = find_gimp_binary()
    gimp_ver = run_version_cmd([gimp_bin, "--version"]) if gimp_bin else None
    gimp_major = parse_gimp_major_version(gimp_ver)

    im_bin = find_imagemagick_binary()
    im_ver = run_version_cmd([im_bin, "--version"]) if im_bin else None

    pillow_ver = getattr(Image, "__version__", None)
    if pillow_ver is None:
        import PIL

        pillow_ver = getattr(PIL, "__version__", "unknown")

    return {
        "ok": True,
        "server": SERVER_NAME,
        "binary": godot_bin or gimp_bin,
        "version": godot_ver or gimp_ver,
        "capabilities": list(CAPABILITIES),
        "tools": list(TOOL_NAMES),
        "toolchain": {
            "godot": {
                "available": godot_bin is not None,
                "binary": godot_bin,
                "version": godot_ver,
            },
            "gimp": {
                "available": gimp_bin is not None,
                "binary": gimp_bin,
                "version": gimp_ver,
                "major_version": gimp_major,
            },
            "pillow": {
                "available": True,
                "version": str(pillow_ver),
            },
            "imagemagick": {
                "available": im_bin is not None,
                "binary": im_bin,
                "version": im_ver,
            },
        },
    }
