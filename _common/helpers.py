"""Shared binary discovery, safe path handling, subprocess, and response helpers.

Follows AGENTS.md §6 (globbed tool discovery under ~/Downloads/Apps, never
hardcoding tool version numbers) and the shared MCP contract in
`mcp/README.md`.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

APPS_DIR_DEFAULT = Path.home() / "Downloads" / "Apps"

# Tool discovery table matching AGENTS.md §6 and `.agent/tools/find-tool.sh`.
# Entries with "glob" search APPS_DIR_DEFAULT; entries with "which" search PATH.
TOOL_SPECS: dict[str, dict[str, str]] = {
    "blender": {
        "kind": "glob",
        "pattern": "blender-*-linux-x64/blender",
        "env": "BLENDER_BIN",
    },
    "krita": {
        "kind": "glob",
        "pattern": "krita-*-x86_64.appimage",
        "env": "KRITA_BIN",
    },
    "godot": {
        "kind": "glob",
        "pattern": "Godot_v*-stable_linux.x86_64",
        "env": "GODOT_BIN",
    },
    "comfyui-desktop": {
        "kind": "glob",
        "pattern": "comfyui-desktop-*-x86_64.AppImage",
        "env": "COMFYUI_DESKTOP_BIN",
    },
    "inkscape": {
        "kind": "which",
        "binary": "inkscape",
        "env": "INKSCAPE_BIN",
    },
    "ffmpeg": {
        "kind": "which",
        "binary": "ffmpeg",
        "env": "FFMPEG_BIN",
    },
    "ffprobe": {
        "kind": "which",
        "binary": "ffprobe",
        "env": "FFPROBE_BIN",
    },
    "gimp": {
        "kind": "which",
        "binary": "gimp",
        "env": "GIMP_BIN",
    },
    "flatpak": {
        "kind": "which",
        "binary": "flatpak",
        "env": "FLATPAK_BIN",
    },
}

_VERSION_CHUNK_RE = re.compile(r"(\d+)")


def version_sort_key(path: Path | str) -> list[tuple[int, int | str]]:
    """Natural version sort key matching `sort -V` behavior for file paths."""
    text = str(path)
    parts: list[tuple[int, int | str]] = []
    for chunk in _VERSION_CHUNK_RE.split(text):
        if not chunk:
            continue
        if chunk.isdigit():
            parts.append((0, int(chunk)))
        else:
            parts.append((1, chunk.lower()))
    return parts


def find_app_glob(
    pattern: str,
    *,
    env_var: str | None = None,
    apps_dir: Path | None = None,
) -> Path | None:
    """Locate a binary under `~/Downloads/Apps` using a glob pattern.

    If `env_var` is set in the environment and points to an existing file,
    that path takes precedence. Otherwise, matches are sorted by natural
    version order and the latest existing file is returned.
    """
    if env_var:
        override = os.environ.get(env_var, "").strip()
        if override:
            candidate = Path(override).expanduser()
            if candidate.is_file():
                return candidate.resolve()

    base = apps_dir if apps_dir is not None else APPS_DIR_DEFAULT
    if not base.is_dir():
        return None

    matches = [p for p in base.glob(pattern) if p.is_file()]
    if not matches:
        return None

    matches.sort(key=version_sort_key)
    return matches[-1].resolve()


def find_system_binary(
    name: str,
    *,
    env_var: str | None = None,
) -> Path | None:
    """Locate a system binary on `PATH` with an optional env-var override."""
    if env_var:
        override = os.environ.get(env_var, "").strip()
        if override:
            candidate = Path(override).expanduser()
            if candidate.is_file():
                return candidate.resolve()

    found = shutil.which(name)
    if not found:
        return None
    return Path(found).resolve()


def find_tool(
    tool_name: str,
    *,
    apps_dir: Path | None = None,
) -> Path | None:
    """Resolve a known Rogue Play toolchain binary by canonical name."""
    spec = TOOL_SPECS.get(tool_name)
    if spec is None:
        raise ValueError(f"Unknown tool name: {tool_name!r}")

    if spec["kind"] == "glob":
        return find_app_glob(
            spec["pattern"],
            env_var=spec.get("env"),
            apps_dir=apps_dir,
        )
    return find_system_binary(spec["binary"], env_var=spec.get("env"))


def safe_path(
    raw_path: str | Path,
    *,
    must_exist: bool = False,
    create_parent: bool = False,
) -> Path:
    """Validate and resolve a user-supplied filesystem path.

    Rejects empty strings and embedded null bytes, expands `~`, resolves
    symlinks/relative segments, and optionally checks existence or creates
    the parent directory.
    """
    text = str(raw_path).strip()
    if not text:
        raise ValueError("Path must not be empty.")
    if "\x00" in text:
        raise ValueError("Path must not contain null bytes.")

    resolved = Path(text).expanduser().resolve()
    if must_exist and not resolved.exists():
        raise FileNotFoundError(f"Path does not exist: {resolved}")
    if create_parent:
        resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved


def truncate_text(text: str, max_chars: int = 8000) -> str:
    """Keep the tail of a long stdout/stderr string within MCP payload limits."""
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    prefix = f"... [truncated {len(text) - max_chars} chars] ...\n"
    return prefix + text[-max_chars:]


def run_subprocess(
    cmd: list[str],
    *,
    timeout: float = 60.0,
    cwd: Path | str | None = None,
    env: dict[str, str] | None = None,
    max_output_chars: int = 8000,
) -> dict[str, Any]:
    """Run an external command safely (no shell=True) with structured capture."""
    if not cmd:
        return error_response("Command argument list must not be empty.")

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(cwd) if cwd is not None else None,
            env=env,
            shell=False,
            check=False,
        )
    except FileNotFoundError:
        return error_response(f"Executable not found: {cmd[0]}", command=cmd)
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return error_response(
            f"Command timed out after {timeout}s: {cmd[0]}",
            command=cmd,
            timed_out=True,
            stdout=truncate_text(stdout, max_output_chars),
            stderr=truncate_text(stderr, max_output_chars),
        )
    except OSError as exc:
        return error_response(f"Failed to execute {cmd[0]}: {exc}", command=cmd)

    result: dict[str, Any] = {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "command": cmd,
        "stdout": truncate_text(proc.stdout or "", max_output_chars),
        "stderr": truncate_text(proc.stderr or "", max_output_chars),
    }
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        first_line = detail.splitlines()[-1] if detail else f"exit code {proc.returncode}"
        result["error"] = f"{cmd[0]} failed (exit {proc.returncode}): {first_line}"
    return result


def ok_response(**data: Any) -> dict[str, Any]:
    """Build a uniform success payload for MCP tools."""
    payload: dict[str, Any] = {"ok": True}
    payload.update(data)
    return payload


def error_response(message: str, **extra: Any) -> dict[str, Any]:
    """Build a uniform failure payload for MCP tools."""
    payload: dict[str, Any] = {"ok": False, "error": str(message)}
    payload.update(extra)
    return payload
