"""``helpers/mod.rs``: checks shared by several commands."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

from src.agents.cli.errors import CliError
from src.agents.store.messages import get_message


def path_join(base: os.PathLike | str, *parts: str) -> str:
    """``Path::join`` on the text as given: ``./h/`` + ``x`` is ``./h/x``, ``h//`` + ``x`` is
    ``h//x``; an absolute part replaces the path. ``pathlib`` would normalise both."""
    out = os.fspath(base)
    for part in parts:
        if part.startswith("/") or not out:
            out = part
        elif out.endswith("/"):
            out += part
        else:
            out += "/" + part
    return out


def tagged_dispatch_workspace(dispatch: bool, workspace: str | None) -> str | None:
    """``--dispatch`` needs an absolute ``--workspace``; without ``--dispatch`` nothing is dispatched."""
    if not dispatch:
        return None
    if workspace is None:
        raise CliError("--dispatch requires --workspace")
    if not Path(workspace).is_absolute():
        raise CliError("--dispatch requires an absolute --workspace path")
    return workspace


def require_human_authored(hub, from_agent: str, message_id: str) -> None:
    """CA-106/CA-109: only Harbinger (``human``) edits or deletes a chat message."""
    if from_agent != "human":
        raise CliError("only Harbinger (--from human) may edit or delete a chat message")
    message = get_message(hub, message_id)
    if message is None:
        raise CliError(f"message not found: {message_id}")
    if message["from_agent"] != "human":
        raise CliError("only Harbinger may edit or delete a chat message")


def audit_file_hash(path: Path) -> str | None:
    """SHA-256 hex of a file's bytes, or ``None`` when it cannot be read."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def audit_process_context(argv: list[str]) -> str:
    """``audit_process_context``: who observed the change (json!: keys sorted, compact)."""
    return json.dumps({
        "attribution": "observer_process; originating_writer_not_available_in_user_space_notify",
        "cmdline": argv,
        "exe": os.path.realpath(sys.executable),
        "pid": os.getpid(),
    }, ensure_ascii=False, separators=(",", ":"))
