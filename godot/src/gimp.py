"""Headless GIMP batch conversion runner for the godot MCP server."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from string import Template
from typing import Any

from mcp_common import error_response, load_text_asset

from toolchain import (
    cap_text,
    find_gimp_binary,
    parse_gimp_major_version,
    resolve_path,
    run_version_cmd,
)


def _build_gimp_env(
    src: Path,
    dst: Path,
    width: int | None,
    height: int | None,
    flatten: bool,
) -> dict[str, str]:
    env = os.environ.copy()
    # Scrub uv/virtualenv overrides so GIMP's system python-fu plug-in finds system python3 + gi.
    venv_dir = env.pop("VIRTUAL_ENV", None)
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    if venv_dir and "PATH" in env:
        venv_bin = str(Path(venv_dir) / "bin")
        env["PATH"] = os.pathsep.join(
            p for p in env["PATH"].split(os.pathsep) if p != venv_bin
        )
    env["GIMP_MCP_INPUT"] = str(src)
    env["GIMP_MCP_OUTPUT"] = str(dst)
    env["GIMP_MCP_WIDTH"] = str(width or 0)
    env["GIMP_MCP_HEIGHT"] = str(height or 0)
    env["GIMP_MCP_FLATTEN"] = "1" if flatten else "0"
    return env


def gimp_convert_impl(
    input_path: str,
    output_path: str,
    width: int | None = None,
    height: int | None = None,
    flatten: bool = False,
    timeout: int = 60,
) -> dict[str, Any]:
    """Run headless GIMP batch convert/export (e.g. .xcf to .png, optional resize/flatten)."""
    src = resolve_path(input_path)
    if not src.is_file():
        return error_response(f"Input file not found: {src}")
    if (width is not None and width <= 0) or (height is not None and height <= 0):
        return error_response("width and height must be > 0 when specified.")

    gimp_bin = find_gimp_binary()
    if not gimp_bin:
        return error_response(
            "GIMP binary not found (checked GIMP_BIN, GIMP, PATH, /usr/bin/gimp)."
        )

    dst = resolve_path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    gimp_ver = run_version_cmd([gimp_bin, "--version"])
    major = parse_gimp_major_version(gimp_ver) or 3
    env = _build_gimp_env(src, dst, width, height, flatten)

    if major >= 3:
        py_script = load_text_asset(__file__, "scripts", "gimp3_convert.py")
        cmd = [
            gimp_bin,
            "-i",
            "-d",
            "-f",
            "--batch-interpreter=python-fu-eval",
            "-b",
            py_script,
            "--quit",
        ]
    else:
        src_esc = str(src).replace("\\", "\\\\").replace('"', '\\"')
        dst_esc = str(dst).replace("\\", "\\\\").replace('"', '\\"')
        scm_template = Template(
            load_text_asset(__file__, "scripts", "gimp2_convert.scm")
        )
        sf_script = scm_template.substitute(
            src_esc=src_esc,
            dst_esc=dst_esc,
            width=width or 0,
            height=height or 0,
            flatten=1 if flatten else 0,
        )
        cmd = [gimp_bin, "-i", "-d", "-f", "-b", sf_script, "-b", "(gimp-quit 0)"]

    try:
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return error_response(
            f"GIMP conversion timed out after {timeout}s.", gimp_binary=gimp_bin
        )
    except OSError as exc:
        return error_response(f"Failed to launch GIMP: {exc}", gimp_binary=gimp_bin)

    exists = dst.is_file()
    ok = proc.returncode == 0 and exists
    result: dict[str, Any] = {
        "ok": ok,
        "input_path": str(src),
        "output_path": str(dst),
        "gimp_binary": gimp_bin,
        "gimp_version": gimp_ver,
        "returncode": proc.returncode,
        "output_size_bytes": dst.stat().st_size if exists else 0,
        "stdout": cap_text(proc.stdout),
        "stderr": cap_text(proc.stderr),
    }
    if not ok:
        result["error"] = (
            f"GIMP exited with code {proc.returncode}"
            if proc.returncode != 0
            else "GIMP exited 0 but output file was not created."
        )
    return result
