"""Local ComfyUI node and build tools over stdio."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

_COMMON_SRC = Path(__file__).resolve().parents[2] / "_common" / "src"
sys.path.insert(0, str(_COMMON_SRC))

from mcp.server.fastmcp import FastMCP
from mcp_common.runtime import error_response, run_subprocess, safe_path

mcp = FastMCP("comfyui")
_TOOLS = (
    "health",
    "init_node",
    "validate_node",
    "pack_node",
    "init_build",
    "validate_build",
)


def _run(*args: str, cwd: Path | None = None, timeout: int = 60) -> dict[str, Any]:
    binary = shutil.which(os.environ.get("COMFY_BIN") or "comfy")
    if not binary:
        return error_response(
            "comfy-cli is unavailable. Set COMFY_BIN or install the package."
        )
    return run_subprocess(
        [binary, "--where", "local", "--skip-prompt", "--no-json", *args],
        cwd=cwd,
        timeout=timeout,
        stdin=subprocess.DEVNULL,
        env={**os.environ, "COMFY_NO_TELEMETRY": "1"},
    )


def _directory(path: str) -> Path:
    directory = safe_path(path, must_exist=True)
    if not directory.is_dir():
        raise ValueError(f"Expected a directory: {directory}")
    return directory


def _check_pack(directory: Path, metadata: Path) -> None:
    with metadata.open("rb") as handle:
        config = tomllib.load(handle)
    tool = config.get("tool", {})
    comfy = tool.get("comfy", {}) if isinstance(tool, dict) else None
    if not isinstance(comfy, dict):
        raise TypeError("Expected tool.comfy to be a TOML table.")
    if comfy.get("includes"):
        raise ValueError(
            "Packaging requires tracked files and an empty tool.comfy.includes."
        )
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "--", "."],
        cwd=directory,
        capture_output=True,
        check=True,
        timeout=10,
    ).stdout
    if not tracked:
        raise ValueError("Commit or stage the node files before packaging.")
    for name in tracked.rstrip(b"\x00").split(b"\x00"):
        path = directory / os.fsdecode(name)
        if path.exists() and (
            not path.is_file() or not path.resolve().is_relative_to(directory)
        ):
            raise ValueError(
                "Tracked package files must be regular files inside the node directory."
            )


def _node(command: str, node_dir: str) -> dict[str, Any]:
    try:
        directory = _directory(node_dir)
        metadata = directory / "pyproject.toml"
        if command == "init":
            if metadata.exists() or metadata.is_symlink():
                raise ValueError("pyproject.toml already exists.")
        elif not metadata.is_file() or metadata.is_symlink():
            raise ValueError("Expected a regular pyproject.toml in the node directory.")
        archive = directory / "node.zip"
        if command == "pack":
            if archive.exists() or archive.is_symlink():
                raise ValueError(
                    "node.zip already exists. Move it before packaging again."
                )
            _check_pack(directory, metadata)
    except (OSError, RuntimeError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        return error_response(str(exc))
    result = _run("node", command, cwd=directory)
    if result["ok"] and command in {"init", "pack"}:
        output = metadata if command == "init" else archive
        if not output.is_file():
            return error_response(f"comfy-cli did not create {output.name}.")
        result["path"] = str(output)
    return result


@mcp.tool()
def health() -> dict[str, Any]:
    """Report the local comfy-cli version and available tools."""
    result = _run("--version", timeout=10)
    return {**result, "server": "comfyui", "tools": list(_TOOLS)}


@mcp.tool()
def init_node(node_dir: str) -> dict[str, Any]:
    """Create pyproject.toml metadata in an existing custom-node project directory."""
    return _node("init", node_dir)


@mcp.tool()
def validate_node(node_dir: str) -> dict[str, Any]:
    """Run comfy-cli validation on a local custom-node project."""
    return _node("validate", node_dir)


@mcp.tool()
def pack_node(node_dir: str) -> dict[str, Any]:
    """Package a custom node as node.zip using comfy-cli's tracked-file selection."""
    return _node("pack", node_dir)


def _build(command: str, name: str = "", version: str = "") -> dict[str, Any]:
    try:
        configured_root = os.environ.get("ROGUE_PLAY_COMFY_BUILD_ROOT")
        if not configured_root:
            raise ValueError(
                "Set ROGUE_PLAY_COMFY_BUILD_ROOT to a dedicated build workspace."
            )
        root = _directory(configured_root)
        models = root / "models"
        nodes = root / "custom_nodes"
        spec = root / "comfy-build.yaml"
        if not models.is_dir() or models.is_symlink():
            raise ValueError(
                "The configured build workspace needs its own models directory."
            )
        if any(path.is_symlink() for path in models.rglob("*")):
            raise ValueError(
                "Build models must be regular local files, without symlink entries."
            )
        if nodes.is_symlink() or spec.is_symlink():
            raise ValueError(
                "Build spec and custom_nodes must stay inside the build workspace."
            )
        args = [
            "build",
            command,
            str(root),
            "--models-dir",
            str(models),
            "--custom-nodes-dir",
            str(nodes),
        ]
        if command == "init":
            if not name.strip() or not version.strip():
                raise ValueError("Provide a build name and a ComfyUI version.")
            if spec.exists():
                raise ValueError("comfy-build.yaml already exists.")
            args.extend((f"--name={name}", f"--comfy-version={version}"))
        elif not spec.is_file():
            raise ValueError(
                "Expected comfy-build.yaml in the configured build workspace."
            )
    except (OSError, RuntimeError, ValueError) as exc:
        return error_response(str(exc))
    result = _run(*args, cwd=root, timeout=120)
    if result["ok"]:
        if not spec.is_file():
            return error_response("comfy-cli did not create comfy-build.yaml.")
        result["path"] = str(spec)
    return result


@mcp.tool()
def init_build(name: str, comfy_version: str) -> dict[str, Any]:
    """Create a local build spec from the operator-configured build workspace."""
    return _build("init", name, comfy_version)


@mcp.tool()
def validate_build() -> dict[str, Any]:
    """Validate the configured workspace build spec locally."""
    return _build("validate")


if __name__ == "__main__":
    mcp.run(transport="stdio")
