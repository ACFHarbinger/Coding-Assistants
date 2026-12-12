"""Nous Research Hermes Agent CLI argv (``crates/hub/src/harness/hermes_spawn.rs``).

Headless runs: ``[--resume <id>] [-m <model>] --in <workspace> --usage-file <path> -z <prompt>``.
Every run writes its usage report under ``<data root>/hermes-usage/`` for the quota adapter. The
auto-approve flags (``--accept-hooks``, ``--yolo``) are never passed.
"""

from __future__ import annotations

import time
from pathlib import Path

from src.agents import paths
from src.agents.harness.spawn import check_spawn
from src.agents.store.errors import invalid
from src.agents.store.text import opt_trimmed, trim


def hermes_usage_dir() -> Path:
    """``<data root>/hermes-usage``: never the workspace or the CLI's own home."""
    return paths.data_root() / "hermes-usage"


def resolve_hermes_path() -> str:
    """``hermes`` on PATH. Rust probes ``hermes --version`` first but answers ``hermes`` either
    way, so the probe is not run here."""
    return "hermes"


def hermes_disk_session_id(session_id: str) -> str | None:
    """The id Hermes files its usage under: ``managed-`` stripped; blank and ``pending`` are None."""
    trimmed = trim(session_id)
    if not trimmed or trimmed == "pending":
        return None
    ident = trimmed.removeprefix("managed-")
    return ident or None


def usage_file_name(session_id: str | None) -> str:
    """``<id>.json`` with only ASCII letters, digits, ``_`` and ``-`` kept, else ``oneshot-<ms>.json``."""
    ident = hermes_disk_session_id(session_id) if session_id is not None else None
    if ident is not None:
        safe = "".join(c for c in ident if (c.isascii() and c.isalnum()) or c in "_-")
        if safe:
            return f"{safe}.json"
    return f"oneshot-{time.time_ns() // 1_000_000}.json"


def hermes_usage_file(session_id: str | None) -> Path:
    """The usage-file path for one spawn; the directory is created (the CLI will not)."""
    directory = hermes_usage_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        raise invalid(f"cannot create hermes usage dir: {err.strerror} (os error {err.errno})") from None
    return directory / usage_file_name(session_id)


def hermes_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    return hermes_managed_spawn_args(workspace, prompt, None, model, effort)


def hermes_managed_spawn_args(workspace: str, prompt: str, session_id: str | None, model: str | None,
                              effort: str | None) -> list[str]:
    del effort
    check_spawn("Hermes", workspace, prompt)
    args: list[str] = []
    if session_id is not None and (ident := hermes_disk_session_id(session_id)) is not None:
        args += ["--resume", ident]
    if (m := opt_trimmed(model)) is not None:
        args += ["-m", m]
    args += ["--in", workspace, "--usage-file", str(hermes_usage_file(session_id))]
    return [*args, "-z", prompt]
