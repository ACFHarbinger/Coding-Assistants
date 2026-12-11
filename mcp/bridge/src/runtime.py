"""Safe path validation, bounded subprocess execution, assets, and responses."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any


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


def run_subprocess(
    cmd: list[str],
    *,
    timeout: float = 60.0,
    cwd: Path | str | None = None,
    env: dict[str, str] | None = None,
    max_output_chars: int = 8000,
    stdin: int | None = None,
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
            stdin=stdin,
            shell=False,
            check=False,
        )
    except FileNotFoundError:
        return error_response(f"Executable not found: {cmd[0]}", command=cmd)
    except subprocess.TimeoutExpired as exc:
        stdout = (
            exc.stdout.decode("utf-8", errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        stderr = (
            exc.stderr.decode("utf-8", errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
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
        first_line = (
            detail.splitlines()[-1] if detail else f"exit code {proc.returncode}"
        )
        result["error"] = f"{cmd[0]} failed (exit {proc.returncode}): {first_line}"
    return result


def load_text_asset(anchor_file: str | Path, *rel_parts: str) -> str:
    """Read a UTF-8 text template or script relative to a module file."""
    base = Path(anchor_file).resolve()
    if base.is_file():
        base = base.parent
    target = base.joinpath(*rel_parts).resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Asset not found: {target}")
    return target.read_text(encoding="utf-8")
