"""Allowlisted file exchange under the three configured roots (Rust ``files.rs``)."""

from __future__ import annotations

import hashlib
import os
import stat
import time
from pathlib import Path
from typing import Any, Callable

from mcp_bridge import serde_text

from checked_file import CheckedFile
from constants import HASH_LIMIT, LIST_LIMIT, WAIT_DEFAULT_MS, WAIT_MAX_MS, WAIT_POLL_SECS
from policy import EXPORTS, INPUT, WORKING, Config, PolicyError, classify

Sample = tuple[int, int]  # (size, mtime in ns)


def _required_str(args: Any, key: str) -> str:
    value = serde_text.as_str(serde_text.get(args, key))
    text = serde_text.trim(value) if value is not None else ""
    if not text:
        raise PolicyError(f"{key} is required")
    return text


def validate(config: Config, args: Any) -> dict[str, Any]:
    path = _required_str(args, "path")
    intent = _required_str(args, "intent")
    if intent not in ("read", "write", "overwrite"):
        raise PolicyError("intent must be read, write, or overwrite")
    kind, resolved = classify(config, path, intent != "read")
    if intent == "read" and not resolved.is_file():
        raise PolicyError("read intent requires an existing file")
    if intent == "write" and resolved.exists():
        raise PolicyError("write intent refuses an existing file; use overwrite")
    if intent == "overwrite" and resolved.is_dir():
        raise PolicyError("overwrite intent requires a file path")
    return {"ok": True, "root": kind, "path": _display(resolved), "exists": resolved.exists()}


def list_assets(config: Config, args: Any) -> dict[str, Any]:
    root_name = _required_str(args, "root")
    roots = {INPUT: config.input, WORKING: config.working, EXPORTS: config.exports}
    if root_name not in roots:
        raise PolicyError("root must be input, working, or exports")
    root = roots[root_name]
    files: list[str] = []
    _collect(root, root, files)
    files.sort()
    return {"root": root_name, "files": files[:LIST_LIMIT], "truncated": len(files) > LIST_LIMIT}


def _collect(root: Path, directory: Path, out: list[str]) -> None:
    """Regular files under ``directory`` in ``readdir`` order; symlinks skipped."""
    try:
        names = os.listdir(directory)
    except OSError as exc:
        raise PolicyError(f"list {serde_text.lossy(str(directory))}: {serde_text.io_error(exc)}") from None
    for name in names:
        entry = directory / name
        try:
            meta = os.lstat(entry)
        except OSError as exc:
            raise PolicyError(serde_text.io_error(exc)) from None
        if stat.S_ISLNK(meta.st_mode):
            continue
        if stat.S_ISDIR(meta.st_mode):
            _collect(root, entry, out)
        elif stat.S_ISREG(meta.st_mode):
            out.append(serde_text.lossy(str(entry.relative_to(root))))


def file_info(config: Config, args: Any) -> dict[str, Any]:
    path = _required_str(args, "path")
    opened = CheckedFile.open(config, path, False)
    if opened is None:
        raise PolicyError("path is not a file")
    kind, resolved, handle = opened
    with handle:
        return _info_json(config, path, False, kind, resolved, handle, _sample(handle))


def scan_exports(config: Config, args: Any) -> dict[str, Any]:
    since = serde_text.as_u64(serde_text.get(args, "since_unix")) or 0
    files: list[str] = []
    _collect(config.exports, config.exports, files)
    recent = []
    for rel in files:
        kind, resolved = classify(config, str(config.exports / rel), False)
        try:
            modified = _unix_secs(os.stat(resolved).st_mtime_ns)
        except OSError as exc:
            raise PolicyError(serde_text.io_error(exc)) from None
        if modified >= since:
            recent.append({"root": kind, "path": _display(resolved), "modified_unix": modified})
    return {"files": recent}


def wait_for_file(
    config: Config, args: Any, before_poll: Callable[[], None] = lambda: None
) -> dict[str, Any]:
    """Wait for a non-empty working/exports file whose size and mtime hold still."""
    path = _required_str(args, "path")
    timeout_ms = serde_text.as_u64(serde_text.get(args, "timeout_ms"))
    timeout_ms = min(WAIT_DEFAULT_MS if timeout_ms is None else timeout_ms, WAIT_MAX_MS)
    kind, _ = classify(config, path, True)
    if kind == INPUT:
        raise PolicyError("wait_for_file does not watch the input root")
    deadline = time.monotonic() + timeout_ms / 1000
    previous: Sample | None = None
    while True:
        before_poll()
        # Reclassify the caller's path on every poll, including when a
        # missing output first appears. Never reopen it to hash.
        opened = CheckedFile.open(config, path, True)
        if opened is not None:
            kind, resolved, handle = opened
            with handle:
                sample = _sample(handle)
                if sample[0] > 0 and previous == sample:
                    body = _info_json(config, path, True, kind, resolved, handle, sample)
                    return {**body, "stable": True}
                if timeout_ms == 0 and sample[0] > 0:
                    body = _info_json(config, path, True, kind, resolved, handle, sample)
                    return {**body, "stable": False}
            previous = sample
        else:
            previous = None
        if time.monotonic() >= deadline:
            raise PolicyError("file was not a stable non-empty output before timeout")
        time.sleep(WAIT_POLL_SECS)


def open_document(config: Config, args: Any) -> dict[str, Any]:
    path = _required_str(args, "path")
    kind, resolved = classify(config, path, False)
    if kind != INPUT or not resolved.is_file():
        raise PolicyError("csp_open_document only accepts an existing file in the input root")
    return {
        "dispatched": False,
        "path": _display(resolved),
        "reason": "no attested CLIPStudioPaint.exe; dispatch was not attempted",
    }


def _info_json(
    config: Config,
    raw: str,
    write: bool,
    kind: str,
    path: Path,
    opened: CheckedFile,
    expected: Sample,
) -> dict[str, Any]:
    opened.revalidate(config, raw, write)
    before = _sample(opened)
    if before != expected:
        raise PolicyError("file changed before hashing")
    if before[0] > HASH_LIMIT:
        raise PolicyError("file exceeds the 64 MiB hash limit")
    # Bound reads even if an exporter grows the file after the size check.
    digest = hashlib.sha256()
    count = 0
    while True:
        try:
            chunk = os.read(opened.fd, 8192)
        except OSError as exc:
            raise PolicyError(serde_text.io_error(exc)) from None
        if not chunk:
            break
        count += len(chunk)
        if count > HASH_LIMIT:
            raise PolicyError("file exceeds the 64 MiB hash limit")
        digest.update(chunk)
    opened.revalidate(config, raw, write)
    if _sample(opened) != before or count != before[0]:
        raise PolicyError("file changed while hashing")
    return {
        "root": kind,
        "path": _display(path),
        "bytes": count,
        "modified_unix": _unix_secs(before[1]),
        "sha256": digest.hexdigest(),
    }


def _display(path: Path) -> str:
    """``Path::display``: lossy for non-UTF-8 names."""
    return serde_text.lossy(str(path))


def _sample(opened: CheckedFile) -> Sample:
    meta = os.fstat(opened.fd)
    return meta.st_size, meta.st_mtime_ns


def _unix_secs(mtime_ns: int) -> int:
    return mtime_ns // 1_000_000_000 if mtime_ns >= 0 else 0
