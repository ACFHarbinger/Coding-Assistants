"""``ca tool`` (``command/tool.rs``): run, approve and list OS-tool requests."""

from __future__ import annotations

import os
from pathlib import Path

from src.agents import os_tool
from src.agents.cli.errors import CliError, os_error_text
from src.agents.cli.helpers import path_join
from src.agents.cli.output import lossy, print_pretty
from src.agents.settings import SettingsStore
from src.agents.store import audit


def abs_dir(path: str, cwd: Path) -> Path:
    """Absolute, canonical and a directory (``abs_dir``)."""
    joined = path_join(cwd, path)  # current_dir().join(path), shown as given
    try:
        real = Path(os.path.realpath(joined, strict=True))
    except OSError as err:
        raise CliError(f"directory not found: {joined}", os_error_text(err)) from None
    if not real.is_dir():
        raise CliError(f"not a directory: {real}")
    return real


def run(hub, home, action, io) -> None:
    name, m = action
    if name == "run":
        cwd = abs_dir(m.get("cwd") if m.get("cwd") is not None else str(io.cwd), io.cwd)
        workspace = abs_dir(m.get("workspace"), io.cwd) if m.get("workspace") is not None else cwd
        workspace_str = lossy(str(workspace))  # to_string_lossy, as Rust builds the request
        strictness = SettingsStore.open(Path(home) / "settings.toml").effective(
            workspace_str).orchestration.sandbox_strictness
        request = {"program": m.get("program"), "args": list(m.get("args") or []), "cwd": lossy(str(cwd)),
                   "workspace": workspace_str}
        result = os_tool.submit(hub, request, strictness, os_tool.DEFAULT_TIMEOUT)
        print_pretty(io.stdout, result)
        if result["status"] == "denied":
            raise CliError("os tool denied")
    elif name == "approve":
        print_pretty(io.stdout, os_tool.approve(hub, m.get("id"), os_tool.DEFAULT_TIMEOUT))
    elif name == "pending":
        print_pretty(io.stdout, [e for e in audit.list_audit_events(hub.conn, True)
                                 if e["operation"] == "os_tool.proposed"])
