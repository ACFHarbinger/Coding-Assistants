"""Toolchain binary discovery helpers for Rogue Play local MCP servers.

Follows AGENTS.md §6 (globbed tool discovery under ~/Downloads/Apps, never
hardcoding tool version numbers) and `.agent/tools/find-tool.sh`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

APPS_DIR_DEFAULT = Path.home() / "Downloads" / "Apps"

_TOOL_SPECS_PATH = Path(__file__).resolve().parent / "data" / "tool_specs.json"
TOOL_SPECS: dict[str, dict[str, str]] = json.loads(
    _TOOL_SPECS_PATH.read_text(encoding="utf-8")
)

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
    """Use an explicit binary path if configured, otherwise search `PATH`."""
    if env_var:
        override = os.environ.get(env_var, "").strip()
        if override:
            candidate = Path(override).expanduser()
            return candidate.resolve() if candidate.is_file() and os.access(candidate, os.X_OK) else None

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
