"""Krita binary & resource discovery, path safety guards, and health payload."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from runtime import ok_response, run_subprocess, safe_path, truncate_text
from tool_discovery import find_system_binary, version_sort_key

from project_constants import (
    MAX_OUTPUT_TAIL_CHARS,
    PIL_AVAILABLE,
    SERVER_NAME,
    SUPPORTED_EXPORT_FORMATS,
    TOOL_NAMES,
    Image,
)


def tail(text: str | None, limit: int = MAX_OUTPUT_TAIL_CHARS) -> str:
    if not text:
        return ""
    return truncate_text(text, max_chars=limit)


def resolve_path(path_str: str) -> Path:
    return safe_path(path_str)


def is_locked_path(path: Path) -> bool:
    """Guard matching .agent/skills/krita/SKILL.md: never overwrite *-locked.* by accident."""
    return "-locked." in path.name.lower() or path.stem.lower().endswith("-locked")


def get_image_dimensions(path: Path) -> tuple[int, int] | None:
    if not PIL_AVAILABLE or not path.is_file():
        return None
    try:
        with Image.open(path) as img:
            return img.size
    except Exception:
        return None


def find_krita_binary() -> tuple[str | None, str]:
    """Locate the Krita binary without hardcoding version numbers (AGENTS.md §6).

    Order:
    1. KRITA_BIN environment variable
    2. ~/Downloads/Apps/krita-*-x86_64.appimage (case-insensitive AppImage fallback), latest version
    3. `krita` on PATH
    """
    env_bin = os.environ.get("KRITA_BIN", "").strip()
    if env_bin:
        candidate = resolve_path(env_bin)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate), "env:KRITA_BIN"

    apps_dir = Path.home() / "Downloads" / "Apps"
    if apps_dir.is_dir():
        matches = list(apps_dir.glob("krita-*-x86_64.appimage"))
        if not matches:
            matches = list(apps_dir.glob("krita-*-x86_64.AppImage"))
        executables = [p for p in matches if p.is_file() and os.access(p, os.X_OK)]
        if executables:
            executables.sort(key=version_sort_key)
            return str(executables[-1].resolve()), "glob:~/Downloads/Apps"

    which_bin = find_system_binary("krita")
    if which_bin:
        return str(which_bin), "PATH"

    return None, "not_found"


def find_krita_resource_dir() -> Path | None:
    """Locate Krita's user resource directory."""
    env_dir = os.environ.get("KRITA_RESOURCE_DIR", "").strip()
    if env_dir:
        p = resolve_path(env_dir)
        if p.is_dir():
            return p

    xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
    candidates = []
    if xdg_data:
        candidates.append(Path(xdg_data).expanduser() / "krita")
    candidates.append(Path.home() / ".local" / "share" / "krita")
    for c in candidates:
        if c.is_dir():
            return c.resolve()
    return None


def get_krita_version(binary: str, timeout_seconds: int = 15) -> str | None:
    """Run `<krita> --version` and return the parsed version line."""
    res = run_subprocess(
        [binary, "--version"],
        timeout=float(timeout_seconds),
        max_output_chars=0,
    )
    if res.get("timed_out") or "returncode" not in res:
        return None

    combined = (res.get("stdout") or "") + "\n" + (res.get("stderr") or "")
    for line in combined.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("krita"):
            return stripped
    first = combined.strip().splitlines()
    return first[0].strip() if first else None


def build_health_payload(
    *,
    find_binary: Callable[[], tuple[str | None, str]] = find_krita_binary,
    get_version: Callable[[str], str | None] = get_krita_version,
) -> dict[str, Any]:
    binary, source = find_binary()
    version = get_version(binary) if binary else None
    resource_dir = find_krita_resource_dir()

    capabilities = ["pure_python_kra_inspect"]
    if PIL_AVAILABLE:
        capabilities.extend(["pure_python_kra_assemble", "zip_mergedimage_extract"])
    if binary:
        capabilities.append("headless_cli_export")
    if resource_dir:
        capabilities.append("resource_preset_discovery")

    return ok_response(
        server=SERVER_NAME,
        binary=binary,
        binary_source=source,
        version=version,
        pillow_available=PIL_AVAILABLE,
        resource_dir=str(resource_dir) if resource_dir else None,
        supported_export_formats=list(SUPPORTED_EXPORT_FORMATS),
        capabilities=capabilities,
        tools=list(TOOL_NAMES),
    )
