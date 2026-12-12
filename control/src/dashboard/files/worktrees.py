"""Allowlisted git worktrees the dashboard may read media from, and the one write target.

GET /worktrees and PUT /worktree are the API. The running checkout is the default
read set and write target. Selection is kept in memory and also under the data
dir so a restart remembers it. Nothing here changes ``repo_root()``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from pathlib import Path

from common.paths import repo_root

from src.shared.errors import JobError
from src.shared.paths import data_root

_LOCK = threading.Lock()
_GIT_TIMEOUT = 8

# In-memory selection. None means "not loaded yet; fall back to the running checkout".
_selection: dict[str, object] | None = None


def _git(*args: str, cwd: Path | None = None) -> str:
    root = cwd or repo_root()
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=_GIT_TIMEOUT,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if result.returncode != 0:
        raise JobError("could not list git worktrees", 500)
    return result.stdout


def _slug(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-._") or "worktree"
    if not slug[0].isalnum():
        slug = "w" + slug
    return slug[:80]


def _unique(base: str, used: set[str]) -> str:
    if base not in used:
        return base
    index = 2
    while f"{base}-{index}" in used:
        index += 1
    return f"{base}-{index}"


def _assign_id(path: Path, primary: Path, used: set[str]) -> str:
    if path == primary:
        return _unique("main", used)
    if path.parent.name.endswith(".worktrees"):
        return _unique(_slug(path.name), used)
    # Other linked worktrees (for example ~/.codex/worktrees/<id>/Project-Rogue-Play).
    candidate = _slug(path.parent.name)
    if candidate in used or candidate in {"main", "project-rogue-play"}:
        candidate = _slug(f"{path.parent.name}-{path.name}")
    return _unique(candidate, used)



def list_entries() -> list[dict]:
    """Every ``git worktree list`` entry that shares this repo's git-common-dir."""
    common = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()).resolve()
    primary = common.parent if common.name == ".git" else common.parent
    current = repo_root().resolve()
    raw = _git("worktree", "list", "--porcelain")
    entries: list[dict] = []
    used: set[str] = set()
    for block in raw.split("\n\n"):
        path: Path | None = None
        branch: str | None = None
        detached = False
        for line in block.splitlines():
            if line.startswith("worktree "):
                path = Path(line[len("worktree "):]).resolve()
            elif line.startswith("branch "):
                ref = line[len("branch "):]
                branch = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref
            elif line == "detached":
                detached = True
        if path is None:
            continue
        try:
            this_common = Path(
                _git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=path).strip()
            ).resolve()
        except (JobError, OSError, subprocess.TimeoutExpired):
            continue
        if this_common != common:
            continue
        ident = _assign_id(path, primary, used)
        used.add(ident)
        entries.append({
            "id": ident,
            "path": str(path),
            "branch": branch,
            "detached": detached or branch is None,
            "is_current": path == current,
        })
    return entries


def _persist_path() -> Path:
    folder = data_root() / "dashboard"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "worktree.json"


def _current_id(entries: list[dict]) -> str:
    for entry in entries:
        if entry["is_current"]:
            return str(entry["id"])
    if entries:
        return str(entries[0]["id"])
    raise JobError("could not list git worktrees", 500)


def _default(entries: list[dict]) -> dict[str, object]:
    current = _current_id(entries)
    return {"read": [current], "write": current}


def _valid_selection(raw: dict, allowed: set[str], entries: list[dict]) -> dict[str, object] | None:
    read = raw.get("read")
    write = raw.get("write")
    if not isinstance(read, list) or not read or not isinstance(write, str):
        return None
    read_ids: list[str] = []
    for item in read:
        if not isinstance(item, str) or item not in allowed or item in read_ids:
            continue
        read_ids.append(item)
    if not read_ids or write not in allowed:
        return None
    return {"read": read_ids, "write": write}


def _load_locked(entries: list[dict]) -> dict[str, object]:
    global _selection
    allowed = {str(entry["id"]) for entry in entries}
    if _selection is not None:
        valid = _valid_selection(_selection, allowed, entries)
        if valid is not None:
            return valid
        _selection = None
    path = _persist_path()
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        if isinstance(data, dict):
            valid = _valid_selection(data, allowed, entries)
            if valid is not None:
                _selection = valid
                return valid
    selection = _default(entries)
    _selection = selection
    return selection


def _save_locked(selection: dict[str, object]) -> None:
    global _selection
    _selection = selection
    path = _persist_path()
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(selection, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def reset_selection() -> None:
    """Drop the in-memory selection (tests). The persist file is left to the data dir."""
    global _selection
    with _LOCK:
        _selection = None


def state() -> dict:
    with _LOCK:
        entries = list_entries()
        selection = _load_locked(entries)
        return {
            "worktrees": entries,
            "read": list(selection["read"]),  # type: ignore[arg-type]
            "write": selection["write"],
        }


def _resolve_token(token: str, entries: list[dict]) -> str:
    if not isinstance(token, str) or not token.strip():
        raise JobError("invalid worktree")
    text = token.strip()
    if "\x00" in text or ".." in text:
        raise JobError("invalid worktree")
    by_id = {str(entry["id"]): entry for entry in entries}
    if text in by_id:
        return text
    if "/" not in text and not text.startswith("~"):
        raise JobError("unknown worktree", 404)
    resolved = Path(text).expanduser().resolve()
    # The resolved path must be exactly an allowlisted worktree (symlink-safe).
    for entry in entries:
        if Path(entry["path"]) == resolved:
            return str(entry["id"])
    raise JobError("unknown worktree", 404)


def set_state(read: object, write: object) -> dict:
    """Select a non-empty read set and one write target, both from the allowlist."""
    with _LOCK:
        entries = list_entries()
        if not isinstance(read, list) or not read:
            raise JobError("read set must be a non-empty list")
        read_ids: list[str] = []
        for item in read:
            ident = _resolve_token(str(item), entries)
            if ident not in read_ids:
                read_ids.append(ident)
        write_id = _resolve_token(str(write), entries)
        selection = {"read": read_ids, "write": write_id}
        _save_locked(selection)
        return {
            "worktrees": entries,
            "read": read_ids,
            "write": write_id,
        }


def write_path() -> Path:
    snapshot = state()
    for entry in snapshot["worktrees"]:
        if entry["id"] == snapshot["write"]:
            return Path(entry["path"])
    return repo_root().resolve()


def read_paths() -> list[tuple[str, Path]]:
    snapshot = state()
    by_id = {entry["id"]: Path(entry["path"]) for entry in snapshot["worktrees"]}
    return [(ident, by_id[ident]) for ident in snapshot["read"] if ident in by_id]


def path_for(worktree_id: str) -> Path:
    snapshot = state()
    for entry in snapshot["worktrees"]:
        if entry["id"] == worktree_id:
            return Path(entry["path"])
    raise JobError("unknown worktree", 404)


def resolve_id(token: str) -> str:
    return _resolve_token(token, list_entries())
