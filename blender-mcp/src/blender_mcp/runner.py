"""Blender binary discovery, command building, output parsing, and headless script execution."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from mcp_common import (
    APPS_DIR_DEFAULT,
    error_response,
    load_text_asset,
    safe_path,
    truncate_text,
    version_sort_key,
)

_CONSTANTS: dict[str, Any] = json.loads(
    load_text_asset(__file__, "data", "constants.json")
)

SERVER_NAME: str = _CONSTANTS["server_name"]
JSON_SENTINEL: str = _CONSTANTS["json_sentinel"]
MAX_OUTPUT_TAIL: int = int(_CONSTANTS["max_output_tail"])

VALID_ENGINES: tuple[str, ...] = tuple(_CONSTANTS["valid_engines"])
VALID_EXPORT_FORMATS: tuple[str, ...] = tuple(_CONSTANTS["valid_export_formats"])
VALID_IMAGE_FORMATS: tuple[str, ...] = tuple(_CONSTANTS["valid_image_formats"])
VALID_EXPORT_MATERIALS: tuple[str, ...] = tuple(_CONSTANTS["valid_export_materials"])
VALID_CAMERA_TYPES: tuple[str, ...] = tuple(_CONSTANTS["valid_camera_types"])
VALID_CYCLES_DEVICES: tuple[str, ...] = tuple(_CONSTANTS["valid_cycles_devices"])
VALID_PRIMITIVES: tuple[str, ...] = tuple(_CONSTANTS["valid_primitives"])
SUPPORTED_IMPORT_EXTS: tuple[str, ...] = tuple(_CONSTANTS["supported_import_exts"])
TOOL_NAMES: list[str] = list(_CONSTANTS["tool_names"])
CAPABILITIES: list[str] = list(_CONSTANTS["capabilities"])

SCRIPTS_DIR: Path = Path(__file__).resolve().parent / "scripts"

MISSING_BINARY_ERROR = (
    "Blender binary not found. Install Blender under ~/Downloads/Apps/blender-*-linux-x64/blender "
    "or set BLENDER_BIN."
)


def find_blender_binary(
    apps_dir: Path | None = None,
    env_override: str | None = None,
) -> str | None:
    """Locate the Blender executable without hardcoding version numbers.

    Resolution order:
    1. ``env_override`` or ``BLENDER_BIN`` environment variable.
    2. Latest version matching ``~/Downloads/Apps/blender-*-linux-x64/blender``.
    3. ``blender`` on ``PATH`` via ``shutil.which``.
    """
    override = (
        env_override if env_override is not None else os.environ.get("BLENDER_BIN")
    )
    if override:
        candidate = Path(override).expanduser().resolve()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
        return None

    base = apps_dir if apps_dir is not None else APPS_DIR_DEFAULT
    if base.is_dir():
        matches = [
            p
            for p in base.glob("blender-*-linux-x64/blender")
            if p.is_file() and os.access(p, os.X_OK)
        ]
        if matches:
            matches.sort(key=version_sort_key)
            return str(matches[-1].resolve())

    on_path = shutil.which("blender")
    if on_path:
        return str(Path(on_path).resolve())
    return None


def tail_text(text: str | None, limit: int = MAX_OUTPUT_TAIL) -> str:
    if not text:
        return ""
    return truncate_text(text, max_chars=limit)


def resolve_path(raw: str) -> Path:
    return safe_path(raw)


def parse_version_output(stdout: str) -> dict[str, Any]:
    """Parse ``blender --version`` stdout into structured fields."""
    info: dict[str, Any] = {"version": None, "build": {}}
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^Blender\s+([^\s(]+)", stripped)
        if m and info["version"] is None:
            info["version"] = m.group(1)
            continue
        for field in (
            "build date",
            "build time",
            "build hash",
            "build branch",
            "build platform",
            "build type",
        ):
            prefix = f"{field}:"
            if stripped.startswith(prefix):
                key = field.replace("build ", "")
                info["build"][key] = stripped[len(prefix) :].strip()
                break
    return info


def extract_sentinel_json(
    stdout: str, sentinel: str = JSON_SENTINEL
) -> dict[str, Any] | None:
    """Extract the last JSON object emitted after ``sentinel`` in stdout."""
    found: dict[str, Any] | None = None
    for line in stdout.splitlines():
        if sentinel in line:
            payload = line.split(sentinel, 1)[1].strip()
            try:
                parsed = json.loads(payload)
                if isinstance(parsed, dict):
                    found = parsed
            except json.JSONDecodeError:
                continue
    return found


def extract_script_json(stdout: str) -> Any | None:
    """Extract JSON from a user script's stdout.

    Checks ``__BLENDER_MCP_JSON__:`` or ``JSON_OUTPUT:`` prefixes first, then
    falls back to parsing the last non-empty line if it looks like JSON.
    """
    for prefix in (JSON_SENTINEL, "JSON_OUTPUT:"):
        for line in reversed(stdout.splitlines()):
            if prefix in line:
                payload = line.split(prefix, 1)[1].strip()
                try:
                    return json.loads(payload)
                except json.JSONDecodeError:
                    pass

    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped or stripped == "Blender quit":
            continue
        if stripped.startswith(("{", "[")):
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                return None
        break
    return None


def build_blender_command(
    blender_bin: str,
    script_path: str | Path,
    *,
    blend_path: str | Path | None = None,
    args: list[str] | None = None,
    factory_startup: bool = True,
) -> list[str]:
    """Build a safe argv list for headless Blender script execution."""
    cmd: list[str] = [str(blender_bin), "-b"]
    if factory_startup:
        cmd.append("--factory-startup")
    if blend_path is not None:
        cmd.append(str(blend_path))
    cmd.extend(["--python", str(script_path)])
    if args:
        cmd.append("--")
        cmd.extend(str(a) for a in args)
    return cmd


def run_blender_task_script(
    script_name: str,
    *,
    blend_path: Path | None = None,
    config: dict[str, Any] | None = None,
    factory_startup: bool = True,
    timeout: int = 120,
) -> dict[str, Any]:
    """Execute one of ``src/blender_mcp/scripts/*.py`` headless inside Blender."""
    blender_bin = find_blender_binary()
    if not blender_bin:
        return error_response(MISSING_BINARY_ERROR)

    script_file = (SCRIPTS_DIR / script_name).resolve()
    if not script_file.is_file():
        return error_response(f"Internal Blender script not found: {script_file}")

    env = dict(os.environ)
    env["BLENDER_MCP_SENTINEL"] = JSON_SENTINEL

    with tempfile.TemporaryDirectory(prefix="blender_mcp_") as tmpdir:
        args: list[str] = []
        if config is not None:
            cfg_file = Path(tmpdir) / "config.json"
            cfg_file.write_text(json.dumps(config), encoding="utf-8")
            args.append(str(cfg_file))

        cmd = build_blender_command(
            blender_bin,
            script_file,
            blend_path=blend_path,
            args=args,
            factory_startup=factory_startup,
        )

        started = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                env=env,
                timeout=max(1, int(timeout)),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            return error_response(
                f"Blender timed out after {timeout}s",
                timed_out=True,
                stdout_tail=tail_text(
                    exc.stdout if isinstance(exc.stdout, str) else ""
                ),
                stderr_tail=tail_text(
                    exc.stderr if isinstance(exc.stderr, str) else ""
                ),
            )
        except OSError as exc:
            return error_response(f"Failed to launch Blender: {exc}")

        duration = round(time.monotonic() - started, 3)
        payload = extract_sentinel_json(proc.stdout)
        if payload is not None:
            payload.setdefault("duration_sec", duration)
            if not payload.get("ok", False):
                payload.setdefault("returncode", proc.returncode)
                payload.setdefault("stderr_tail", tail_text(proc.stderr))
            return payload

        return error_response(
            f"Blender exited with code {proc.returncode} without producing structured JSON output.",
            returncode=proc.returncode,
            duration_sec=duration,
            stdout_tail=tail_text(proc.stdout),
            stderr_tail=tail_text(proc.stderr),
        )


def collect_blender_info(
    probe_engines: bool = False, timeout: int = 30
) -> dict[str, Any]:
    """Build the shared payload for ``health`` and ``blender_info``."""
    blender_bin = find_blender_binary()
    base: dict[str, Any] = {
        "ok": False,
        "server": SERVER_NAME,
        "binary": blender_bin,
        "version": None,
        "capabilities": list(CAPABILITIES),
        "tools": list(TOOL_NAMES),
    }
    if not blender_bin:
        base["error"] = MISSING_BINARY_ERROR
        return base

    try:
        proc = subprocess.run(
            [blender_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=max(1, int(timeout)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        base["error"] = f"blender --version timed out after {timeout}s"
        return base
    except OSError as exc:
        base["error"] = f"Failed to execute Blender: {exc}"
        return base

    if proc.returncode != 0:
        base["error"] = f"blender --version exited with code {proc.returncode}"
        base["stderr_tail"] = tail_text(proc.stderr)
        return base

    parsed = parse_version_output(proc.stdout)
    base["ok"] = True
    base["version"] = parsed["version"]
    base["build"] = parsed["build"]

    if probe_engines:
        probe = run_blender_task_script("probe_info.py", timeout=timeout)
        if probe.get("ok"):
            base["engines"] = probe.get("engines", [])
            base["cycles_available"] = probe.get("cycles_available", False)
            base["cycles_devices"] = probe.get("cycles_devices", [])
        else:
            base["probe_warning"] = probe.get("error", "Engine probe failed")

    return base
