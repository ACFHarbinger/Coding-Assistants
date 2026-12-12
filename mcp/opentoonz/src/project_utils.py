"""Shared low-level helpers for the opentoonz MCP server."""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from runtime import safe_path
from tool_discovery import find_system_binary

from project_constants import DEFAULT_FLATPAK_ID, MAX_OUTPUT_CHARS, NATURAL_RE, SERVER_NAME


def log(msg: str) -> None:
    """Write diagnostic messages to stderr only (never stdout)."""
    print(f"[{SERVER_NAME}] {msg}", file=sys.stderr, flush=True)


def resolve_path(path_str: str) -> Path:
    return safe_path(path_str)


def truncate_tail(text: str, limit: int = MAX_OUTPUT_CHARS) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    return text[-limit:], True


def natural_sort_key(text: str) -> list[Any]:
    return [
        int(part) if part.isdigit() else part.lower() for part in NATURAL_RE.split(text)
    ]


def strip_quotes(text: str) -> str:
    cleaned = text.strip()
    if len(cleaned) >= 2 and cleaned[0] == '"' and cleaned[-1] == '"':
        return cleaned[1:-1]
    return cleaned


def parse_ints(text: str | None) -> list[int]:
    if not text:
        return []
    out: list[int] = []
    for tok in text.strip().split():
        try:
            out.append(int(tok))
        except ValueError:
            pass
    return out


def parse_floats(text: str | None) -> list[float]:
    if not text:
        return []
    out: list[float] = []
    for tok in text.strip().split():
        try:
            out.append(float(tok))
        except ValueError:
            pass
    return out


def read_png_dimensions(png_path: Path) -> tuple[int, int] | None:
    """Read width and height from a PNG IHDR chunk using stdlib only."""
    try:
        with png_path.open("rb") as fh:
            header = fh.read(24)
        if (
            len(header) < 24
            or header[:8] != b"\x89PNG\r\n\x1a\n"
            or header[12:16] != b"IHDR"
        ):
            return None
        width, height = struct.unpack(">II", header[16:24])
        if width > 0 and height > 0:
            return int(width), int(height)
    except OSError:
        return None
    return None


def find_flatpak_binary() -> str | None:
    override = os.environ.get("FLATPAK_BIN")
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate.resolve())
        found = shutil.which(override)
        if found:
            return found
    resolved = find_system_binary("flatpak")
    return str(resolved) if resolved else None


def flatpak_app_id() -> str:
    return (
        os.environ.get("OPENTOONZ_FLATPAK_ID", DEFAULT_FLATPAK_ID).strip()
        or DEFAULT_FLATPAK_ID
    )


def run_cmd(cmd: list[str], timeout: int = 15) -> dict[str, Any]:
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
        stdout, stdout_trunc = truncate_tail(proc.stdout or "")
        stderr, stderr_trunc = truncate_tail(proc.stderr or "")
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
        stdout_raw = (
            exc.stdout.decode("utf-8", errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        stderr_raw = (
            exc.stderr.decode("utf-8", errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
        stdout, stdout_trunc = truncate_tail(stdout_raw)
        stderr, stderr_trunc = truncate_tail(stderr_raw)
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
