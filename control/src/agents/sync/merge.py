"""Three-way tree reconcile and the journal append merge (``merge.rs``, ``journal.rs``).

Independent paths and proven journal/markdown appends apply on their own. Everything else is
staged under ``sync/conflicts/<slug>/`` (``reason.txt``, ``path.txt``, ``created_at.txt`` and
the ``base``/``local``/``remote`` copies that exist). Live ``hub.db`` is never replaced.
``fixtures/golden/sync/merge_cases.json`` records every rule.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from src.agents.store.clock import now_rfc3339
from src.agents.sync.errors import invalid, io_error
from src.agents.sync.types import (
    SyncResult, classify, default_policy, is_live_db, is_unsafe_relative, may_upload, path_sort_key,
    read_optional, sha256_hex, walk_files, write_file,
)

LIVE_DB_WARNING = "live hub.db was not replaced"


def append_merge(base: bytes, local: bytes, remote: bytes) -> bytes | None:
    """Both sides must still start with the ancestor; then local, then remote's new tail."""
    if not local.startswith(base) or not remote.startswith(base):
        return None
    local_tail, remote_tail = local[len(base):], remote[len(base):]
    if local_tail == remote_tail:
        return local
    return local + remote_tail


def skip_merge(relative: str) -> bool:
    if relative in ("hub.db-wal", "hub.db-shm"):
        return True
    return not may_upload(default_policy(classify(relative)))


def collect_mergeable(root: Path) -> list[str]:
    """Every mergeable file under ``root``, in ``PathBuf`` order."""
    files = {relative for relative in walk_files(Path(root)) if not skip_merge(relative)}
    return sorted(files, key=path_sort_key)


def remember_base(home: Path) -> None:
    """Copy the mergeable files of ``home`` to ``sync/staging/base`` (the next merge's base)."""
    home = Path(home)
    dest = home / "sync" / "staging" / "base"
    if dest.exists():
        try:
            shutil.rmtree(dest)
        except OSError as error:
            raise io_error(error) from error
    for relative in collect_mergeable(home):
        copy_file(home, dest, relative)


def copy_file(source: Path, dest: Path, relative: str) -> None:
    src = source / relative
    if not src.is_file():
        return
    try:
        data = src.read_bytes()
    except OSError as error:
        raise io_error(error) from error
    write_relative(dest, relative, data)


def write_relative(root: Path, relative: str, data: bytes) -> None:
    if is_unsafe_relative(relative):
        raise invalid("merge path is not relative")
    path = root / relative
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise io_error(error) from error
    write_file(path, data)


def _decide(relative: str, local: Path, base: Path, remote: Path) -> tuple[str, object]:
    """``(action, detail)``: keep, apply-remote, write (merged bytes) or conflict (reason)."""
    if is_live_db(relative):
        local_bytes, remote_bytes = read_optional(local / relative), read_optional(remote / relative)
        local_hash = sha256_hex(local_bytes) if local_bytes is not None else None
        remote_hash = sha256_hex(remote_bytes) if remote_bytes is not None else None
        if local_hash != remote_hash and remote_hash is not None:
            return "conflict", "hub-db-divergence"
        return "keep", None
    base_b = read_optional(base / relative)
    local_b = read_optional(local / relative)
    remote_b = read_optional(remote / relative)
    if local_b == remote_b:
        return "keep", None
    if (local_b is None) != (remote_b is None) and base_b is not None:
        return "conflict", "delete-confirm"
    if local_b is None and remote_b is not None:
        return "apply-remote", None
    if base_b is not None and local_b is not None and remote_b is not None:
        if local_b == base_b and remote_b != base_b:
            return "apply-remote", None
        if remote_b == base_b and local_b != base_b:
            return "keep", None
        if local_b != remote_b:
            if classify(relative) in ("private_journal", "markdown_export"):
                merged = append_merge(base_b, local_b, remote_b)
                return ("write", merged) if merged is not None else ("conflict", "journal-rewrite")
            return "conflict", "same-path-edit"
    return "keep", None


def stage_conflict(local: Path, base: Path, remote: Path, relative: str, reason: str) -> None:
    """Write the conflict directory. Files already there and not rewritten are left as they are."""
    slug = relative.replace("/", "__").replace("\\", "__")
    dest = local / "sync" / "conflicts" / slug
    try:
        dest.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise io_error(error) from error
    write_file(dest / "reason.txt", reason.encode("utf-8"))
    write_file(dest / "path.txt", relative.encode("utf-8"))
    write_file(dest / "created_at.txt", now_rfc3339().encode("utf-8"))
    for side, root in (("base", base), ("local", local), ("remote", remote)):
        data = read_optional(root / relative)
        if data is not None:
            write_file(dest / side, data)


def reconcile(local: Path, base: Path, remote: Path) -> SyncResult:
    """Three-way merge of ``remote`` into ``local`` against ``base``."""
    local, base, remote = Path(local), Path(base), Path(remote)
    paths = set(collect_mergeable(local)) | set(collect_mergeable(base)) | set(collect_mergeable(remote))
    result = SyncResult()
    for relative in sorted(paths, key=path_sort_key):
        action, detail = _decide(relative, local, base, remote)
        if action == "apply-remote":
            copy_file(remote, local, relative)
            result.downloaded += 1
        elif action == "write":
            write_relative(local, relative, detail)
            result.downloaded += 1
        elif action == "conflict":
            stage_conflict(local, base, remote, relative, detail)
            result.conflicts += 1
    result.warnings.append(LIVE_DB_WARNING)
    return result
