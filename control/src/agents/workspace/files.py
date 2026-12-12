"""``.agent`` listings and file reads (``core/agent_resources.rs``, ``core/hidden_path.rs`` and
the ``get_resource_content`` / ``read_file_absolute`` wrappers in ``src-tauri/src/lib.rs``).

Errors keep Rust's text. A failed read is Rust's ``io::Error`` Display (``No such file or
directory (os error 2)``), and a file that is not UTF-8 is ``stream did not contain valid
UTF-8``, as ``read_to_string`` says.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.agents.providers.values import io_error_text
from src.agents.routes.workspaces import expand_tilde
from src.agents.store.text import is_absolute, trim
from src.shared.errors import JobError

RESOURCE_KINDS = ("prompts", "rules", "workflows", "skills")
NOT_UTF8 = "stream did not contain valid UTF-8"
NUL_IN_PATH = "file name contained an unexpected NUL byte"


def _lossy(name: str) -> str:
    """``OsStr::to_string_lossy``: undecodable bytes become U+FFFD."""
    return os.fsencode(name).decode("utf-8", errors="replace")


def _is_utf8(name: str) -> bool:
    """``OsStr::to_str`` succeeds."""
    try:
        os.fsencode(name).decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _list_files(directory: Path, prefix: str) -> list[str]:
    """Regular files (symlinks followed) directly in ``directory``; a read error is no files."""
    try:
        names = os.listdir(directory)
    except (OSError, ValueError):
        return []
    out = [f"{prefix}/{_lossy(name)}" for name in names if (directory / name).is_file()]
    return sorted(out)


def list_agent_resources(work_dir: str) -> dict:
    """``list_agent_resources``: the four ``.agent`` folders of ``work_dir``, as given."""
    base = Path(work_dir) / ".agent"
    return {kind: _list_files(base / kind, f".agent/{kind}") for kind in RESOURCE_KINDS}


def list_agent_config_files(work_dir: str) -> list[str]:
    """``list_agent_config_files``: JSON files directly in ``<work_dir>/.agent``, hidden names too."""
    root = trim(work_dir)
    if not root:
        raise JobError("Workspace path cannot be empty")
    if not is_absolute(root):
        raise JobError("Workspace root must be an absolute path")
    agent_dir = Path(root) / ".agent"
    if not agent_dir.exists():
        return []
    if not agent_dir.is_dir():
        raise JobError(".agent exists but is not a directory")
    try:
        names = os.listdir(agent_dir)
    except OSError as err:
        raise JobError(io_error_text(err), 500) from err
    out = [
        f".agent/{name}"
        for name in names
        if _is_utf8(name) and name.encode("utf-8").lower().endswith(b".json") and (agent_dir / name).is_file()
    ]
    return sorted(out)


def read_text(path: str) -> str:
    """``tokio::fs::read_to_string``: the whole file as UTF-8, or Rust's error text."""
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except FileNotFoundError as err:
        raise JobError(io_error_text(err), 404) from err
    except OSError as err:
        raise JobError(io_error_text(err)) from err
    except ValueError as err:  # an embedded NUL
        raise JobError(NUL_IN_PATH) from err
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as err:
        raise JobError(NOT_UTF8) from err


def get_resource_content(work_dir: str, path: str) -> str:
    """``get_resource_content``: ``path`` must start with ``.agent`` (a text prefix, as in Rust)."""
    full_path = os.path.join(work_dir, path)
    if not path.startswith(".agent"):
        raise JobError("Invalid path: must be within .agent directory")
    return read_text(full_path)


def read_file_absolute(path: str) -> str:
    """``read_file_absolute``: ``~`` expanded, then the whole file. No other rule, as in Rust."""
    return read_text(expand_tilde(path))
