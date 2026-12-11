"""What the creative and external registries share: the per-workspace enabled-set file, the
apply step over the workspace clients, and the Tauri layer's small helpers.

The enabled set lives at ``<servers dir>/<workspace server name>.<suffix>.json`` as
``{"enabled": [sorted keys], "workspace": "<path>"}``. A file that is missing, unreadable or not
that shape reads as "nothing enabled"; keys no longer in the catalog are dropped.

Workspace paths stay strings, as Rust's ``PathBuf`` keeps them: a trailing slash or a doubled
separator is echoed back unchanged.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TypeVar

from src.agents import mcp_config
from src.agents.mcp_config import McpServerEntry, seams
from src.agents.providers.deps import path_which
from src.agents.secret import typed_json
from src.agents.secret.file_backend import io_text
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_fixture_text
from src.agents.store.text import is_absolute
from src.shared.errors import JobError

T = TypeVar("T")


def require_absolute(workspace: str) -> str:
    """The Tauri commands' check, before anything is opened."""
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    return workspace


def store_call(work: Callable[[], T]) -> T:
    """Run ``work``; a store error becomes the request's error (as ``with_hub`` does)."""
    try:
        return work()
    except StoreError as err:
        raise err.job_error() from err


def resolve_binary(name: str) -> Path | None:
    """``resolve_binary``: the first ``PATH`` entry holding a regular file of that name. Rust
    also looks beside its own executable first; the control server is Python, so only ``PATH``."""
    return path_which(os.environ)(name)


def state_path(hub: Hub, workspace: str, suffix: str) -> Path:
    return seams.servers_dir(hub) / f"{seams.workspace_server_name(workspace)}.{suffix}.json"


def enabled_keys(hub: Hub, workspace: str, suffix: str, known: Callable[[str], bool]) -> list[str]:
    """The enabled keys, sorted and de-duplicated, catalog keys only."""
    path = state_path(hub, workspace, suffix)
    try:
        raw = path.read_bytes().decode("utf-8")
        found = typed_json.fields(typed_json.pairs(raw), ("enabled", "workspace"))
        keys = typed_json.string_list(found["enabled"], "enabled") if "enabled" in found else []
        if found.get("workspace") is not None:
            typed_json.string(found["workspace"], "workspace")
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    return sorted({key for key in keys if known(key)}, key=lambda k: k.encode("utf-8"))


def set_enabled_keys(hub: Hub, workspace: str, suffix: str, keys: Iterable[str]) -> None:
    """Rewrite the registry file (not the client configs)."""
    directory = seams.servers_dir(hub)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        state = {"enabled": sorted(set(keys), key=lambda k: k.encode("utf-8")), "workspace": workspace}
        state_path(hub, workspace, suffix).write_bytes(to_fixture_text(state).encode("utf-8"))
    except OSError as err:
        raise StoreError("io", io_text(err)) from None


def _read_text(path: str) -> str:
    try:
        with open(path, "rb") as handle:
            return handle.read().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def apply_to_workspace(workspace: str, entries: list[McpServerEntry], owned: list[str],
                       relative_error: str) -> list[str]:
    """Make ``entries`` the registry's servers in every workspace client config; returns the
    files written. A missing config is created only when there is something to write, and a
    file whose content would not change is not rewritten."""
    if not is_absolute(workspace):
        raise StoreError("invalid", relative_error)
    written: list[str] = []
    for client in mcp_config.WORKSPACE_CLIENTS:
        path = os.path.join(workspace, mcp_config.workspace_relative_config_path(client))
        existed = os.path.exists(path)
        existing = _read_text(path)
        if not existed and not entries:
            continue
        rendered = mcp_config.render_replacing(client, owned, entries, existing)
        if existed and rendered == existing:
            continue
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(rendered.encode("utf-8"))
        except OSError as err:
            raise StoreError("io", io_text(err)) from None
        written.append(path)
    return written
