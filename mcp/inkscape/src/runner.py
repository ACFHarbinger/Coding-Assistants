"""Inkscape binary discovery, subprocess runner, and shared file helpers."""

from __future__ import annotations

import os
import re
import shutil
import struct
from pathlib import Path
from typing import Any

from runtime import error_response, run_subprocess, safe_path
from tool_discovery import find_system_binary

from constants import (
    CAPABILITIES,
    MAX_STDERR_CHARS,
    MAX_STDOUT_CHARS,
    SERVER_NAME,
    SUPPORTED_EXPORT_FORMATS,
    TOOL_NAMES,
)


def tail(text: str | None, limit: int = MAX_STDERR_CHARS) -> str:
    if not text:
        return ""
    stripped = text.strip()
    if len(stripped) <= limit:
        return stripped
    return "..." + stripped[-limit:]


def resolve_path(path_str: str) -> Path:
    return safe_path(path_str)


def sanitize_filename_token(token: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", token.strip())
    cleaned = cleaned.strip("._-")
    return cleaned or "object"


def read_png_dimensions(png_path: Path) -> tuple[int | None, int | None]:
    """Read (width, height) from a PNG IHDR chunk without external dependencies."""
    try:
        with png_path.open("rb") as fh:
            header = fh.read(24)
        if (
            len(header) == 24
            and header[:8] == b"\x89PNG\r\n\x1a\n"
            and header[12:16] == b"IHDR"
        ):
            width, height = struct.unpack(">II", header[16:24])
            return int(width), int(height)
    except OSError:
        pass
    return None, None


def find_inkscape_binary() -> str | None:
    """Locate the Inkscape binary via INKSCAPE_BIN override or PATH."""
    override = os.environ.get("INKSCAPE_BIN", "").strip()
    if override:
        override_path = Path(override).expanduser()
        if override_path.is_file() and os.access(override_path, os.X_OK):
            return str(override_path.resolve())
        resolved = shutil.which(override)
        if resolved:
            return resolved
        return None

    found = find_system_binary("inkscape")
    if found and os.access(found, os.X_OK):
        return str(found)

    fallback = Path("/usr/bin/inkscape")
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return str(fallback)
    return None


def get_inkscape_version(binary: str, timeout_seconds: int = 15) -> str | None:
    res = run_subprocess(
        [binary, "--version"], timeout=float(timeout_seconds), max_output_chars=0
    )
    if not res.get("ok"):
        return None
    output = (res.get("stdout") or res.get("stderr") or "").strip()
    if not output:
        return None
    return output.splitlines()[0].strip()


def run_inkscape(
    args: list[str],
    timeout_seconds: int = 120,
) -> tuple[bool, dict[str, Any]]:
    """Run Inkscape with the given arguments (never shell=True)."""
    binary = find_inkscape_binary()
    if not binary:
        return False, error_response(
            "Inkscape binary not found. Install Inkscape or set INKSCAPE_BIN "
            "to the executable path."
        )

    cmd = [binary, *args]
    res = run_subprocess(
        cmd, timeout=float(max(1, int(timeout_seconds))), max_output_chars=0
    )
    if res.get("timed_out"):
        return False, error_response(
            f"Inkscape command timed out after {timeout_seconds}s.",
            command=cmd,
        )
    if not res.get("ok"):
        if "returncode" in res:
            return False, error_response(
                f"Inkscape exited with status {res['returncode']}.",
                returncode=res["returncode"],
                command=cmd,
                stdout_tail=tail(res.get("stdout"), MAX_STDOUT_CHARS),
                stderr_tail=tail(res.get("stderr"), MAX_STDERR_CHARS),
            )
        return False, error_response(
            f"Failed to execute Inkscape: {res.get('error', 'unknown error')}",
            command=cmd,
        )

    return True, {
        "command": cmd,
        "stdout": res.get("stdout", ""),
        "stderr_tail": tail(res.get("stderr"), MAX_STDERR_CHARS),
    }


def build_info_payload() -> dict[str, Any]:
    binary = find_inkscape_binary()
    if not binary:
        return error_response(
            "Inkscape binary not found on PATH or INKSCAPE_BIN.",
            server=SERVER_NAME,
            binary=None,
            version=None,
            capabilities=list(CAPABILITIES),
            tools=list(TOOL_NAMES),
            supported_export_formats=list(SUPPORTED_EXPORT_FORMATS),
        )

    version = get_inkscape_version(binary)
    payload: dict[str, Any] = {
        "ok": version is not None,
        "server": SERVER_NAME,
        "binary": binary,
        "version": version,
        "capabilities": list(CAPABILITIES),
        "tools": list(TOOL_NAMES),
        "supported_export_formats": list(SUPPORTED_EXPORT_FORMATS),
    }
    if version is None:
        payload["error"] = f"Inkscape binary at {binary} did not report a version."
    return payload
