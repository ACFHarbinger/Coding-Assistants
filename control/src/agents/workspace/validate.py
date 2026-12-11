"""Workspace checks and ``.agent`` bootstrap (``src-tauri/src/core/workspace.rs``, #215).

``validate_workspace`` never writes. ``bootstrap_workspace`` creates the ``.agent`` skeleton,
and the workspace folder itself only when asked and only one level deep.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.agents.providers.values import io_error_text
from src.agents.store.text import is_absolute, trim
from src.agents.workspace import rustpath
from src.shared.errors import JobError

FORBIDDEN_DIRS = (
    "/", "/bin", "/boot", "/dev", "/etc", "/lib", "/lib64", "/lost+found", "/media", "/mnt",
    "/opt", "/proc", "/root", "/run", "/sbin", "/sys", "/usr", "/var",
)

MCP_CONFIG = """{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "."]
    }
  }
}"""

AGENTS_MD = """# AGENTS.md

See [.agent/AGENTS.md](.agent/AGENTS.md) — the authoritative instructions file for AI coding assistants working on this repository.
"""


def _is_forbidden(candidate: str) -> bool:
    for directory in FORBIDDEN_DIRS:
        if directory == "/":
            if rustpath.same(candidate, "/"):
                return True
        elif rustpath.starts_with(candidate, directory):
            return True
    return False


def _canonical(path: str) -> str | None:
    """``Path::canonicalize``: the real path of something that exists, else None."""
    try:
        return os.path.realpath(path, strict=True)
    except (OSError, ValueError):
        return None


def is_system_directory(path: str) -> bool:
    """A filesystem root or a path under a critical system directory (Unix rules).

    Every existing ancestor is resolved too, so ``/etc/new`` and a symlink into ``/usr`` count.
    """
    for ancestor in rustpath.ancestors(path):
        canonical = _canonical(ancestor)
        if canonical is not None and canonical != "/" and _is_forbidden(canonical):
            return True
    if _is_forbidden(path):
        return True
    check = path.rstrip("/") or "/"
    if check in FORBIDDEN_DIRS:
        return True
    return rustpath.parent(path) is None or rustpath.same(path, "/")


def _validation(path: str, error: str, **flags: bool) -> dict:
    out = {"path": path, "valid": False, "exists": False, "is_dir": False, "is_bootstrapped": False,
           "parent_exists": False, "is_system_dir": False, "error": error}
    out.update(flags)
    return out


def validate_workspace(path_str: str) -> dict:
    """``validate_workspace``: a ``WorkspaceValidation`` in struct field order."""
    root = trim(path_str)
    if not root:
        return _validation("", "Workspace path cannot be empty")
    if not is_absolute(root):
        return _validation(root, "Workspace root must be an absolute path")
    work_path = Path(root)
    if is_system_directory(root):
        return _validation(root, f"Cannot use system directory '{root}' as workspace",
                           exists=work_path.exists(), is_dir=work_path.is_dir(),
                           parent_exists=True, is_system_dir=True)
    exists = work_path.exists()
    is_dir = work_path.is_dir()
    parent = rustpath.parent(root)
    parent_exists = parent is not None and Path(parent).exists() and Path(parent).is_dir()
    if not exists:
        error: str | None = f"Workspace directory '{root}' does not exist"
    elif not is_dir:
        error = f"Workspace path '{root}' is a file, not a directory"
    else:
        error = None
    return {
        "path": root,
        "valid": exists and is_dir,
        "exists": exists,
        "is_dir": is_dir,
        "is_bootstrapped": exists and (work_path / ".agent").is_dir(),
        "parent_exists": parent_exists,
        "is_system_dir": False,
        "error": error,
    }


def _io(err: OSError) -> JobError:
    return JobError(io_error_text(err), 500)


def bootstrap_workspace(work_dir: str, create_dir: bool | None) -> None:
    """``bootstrap_workspace_core``: create ``.agent/{rules,prompts,workflows}``,
    ``mcp_config.json`` and ``AGENTS.md``. Refuses a system directory, a missing folder unless
    ``create_dir`` is true (and then only when its parent exists), and an existing ``.agent``.
    """
    root = trim(work_dir)
    if not root:
        raise JobError("Workspace path cannot be empty")
    if not is_absolute(root):
        raise JobError("Workspace root must be an absolute path")
    if is_system_directory(root):
        raise JobError(f"Cannot bootstrap workspace in system directory '{root}'")
    work_path = Path(root)
    if not work_path.exists():
        if create_dir is not True:
            raise JobError(f"Workspace directory '{root}' does not exist")
        parent = rustpath.parent(root)
        if parent is not None and not (Path(parent).exists() and Path(parent).is_dir()):
            raise JobError(f"Cannot create workspace: parent directory '{parent}' does not exist")
        try:
            work_path.mkdir(parents=True, exist_ok=True)
        except OSError as err:
            raise JobError(f"Failed to create workspace directory: {io_error_text(err)}", 500) from err
    elif not work_path.is_dir():
        raise JobError(f"Workspace path '{root}' is not a directory")
    base = work_path / ".agent"
    if base.exists():
        raise JobError("Workspace is already bootstrapped (.agent directory exists)", 409)
    try:
        for kind in ("rules", "prompts", "workflows"):
            (base / kind).mkdir(parents=True, exist_ok=True)
        (base / "mcp_config.json").write_text(MCP_CONFIG, encoding="utf-8")
        (base / "AGENTS.md").write_text(AGENTS_MD, encoding="utf-8")
    except OSError as err:
        raise _io(err) from err
