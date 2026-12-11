"""Asset roots, path classification and the single-use preflight token.

Ported from Rust ``crates/mcp/clipstudio/src/policy.rs`` (unix behaviour).
Every refusal is a ``PolicyError`` whose text is the Rust error string.
"""

from __future__ import annotations

import hashlib
import os
import stat
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from mcp_bridge import serde_text

from constants import TOKEN_TTL_SECS

INPUT, WORKING, EXPORTS = "input", "working", "exports"


class PolicyError(Exception):
    """A refused request; ``str(exc)`` is the tool error text."""


@dataclass(frozen=True)
class Config:
    input: Path
    working: Path
    exports: Path
    commands: list[str] = field(default_factory=list)
    auto_actions: list[str] = field(default_factory=list)

    def roots(self) -> list[tuple[str, Path]]:
        return [(INPUT, self.input), (WORKING, self.working), (EXPORTS, self.exports)]


_FIELDS = (INPUT, WORKING, EXPORTS, "commands", "auto_actions")


class _Object(dict):
    """A parsed JSON object that remembers which keys it saw twice."""

    duplicates: list[str]


def _pairs(pairs: list[tuple[str, Any]]) -> _Object:
    obj = _Object()
    obj.duplicates = []
    for key, value in pairs:
        if key in obj:
            obj.duplicates.append(key)
        obj[key] = value
    return obj


def _string_list(raw: dict[str, Any], key: str) -> list[str]:
    value = raw.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise PolicyError(f"config json: invalid type for `{key}`, expected a sequence of strings")
    return list(value)


def load_config(path: str) -> Config:
    """Read the roots file; each root must be an existing, separate directory."""
    try:
        text = Path(path).read_bytes().decode("utf-8")
    except OSError as exc:
        raise PolicyError(f"read {serde_text.lossy(path)}: {serde_text.io_error(exc)}") from None
    except UnicodeDecodeError:
        raise PolicyError(f"read {serde_text.lossy(path)}: stream did not contain valid UTF-8") from None
    try:
        # Unknown fields are skipped unread by derive(Deserialize), so only
        # the known ones get serde's value checks.
        raw = serde_text.loads(text, object_pairs_hook=_pairs, checked=False)
        if isinstance(raw, dict):
            for key in _FIELDS:
                serde_text.check(raw.get(key))
    except ValueError as exc:
        raise PolicyError(f"config json: {exc}") from None
    if not isinstance(raw, dict):
        raise PolicyError("config json: invalid type, expected struct RawConfig")
    # derive(Deserialize) refuses a repeated field.
    for key in raw.duplicates:
        if key in _FIELDS:
            raise PolicyError(f"config json: duplicate field `{key}`")
    for key in (INPUT, WORKING, EXPORTS):
        if key not in raw:
            raise PolicyError(f"config json: missing field `{key}`")
        if not isinstance(raw[key], str):
            raise PolicyError(f"config json: invalid type for `{key}`, expected a string")
    commands = _string_list(raw, "commands")
    auto_actions = _string_list(raw, "auto_actions")
    input_root = _require_dir(INPUT, raw[INPUT])
    working = _require_dir(WORKING, raw[WORKING])
    exports = _require_dir(EXPORTS, raw[EXPORTS])
    for left, right in ((input_root, working), (input_root, exports), (working, exports)):
        if left.is_relative_to(right) or right.is_relative_to(left):
            raise PolicyError("asset roots must be separate directories")
    return Config(input_root, working, exports, commands, auto_actions)


def _require_dir(label: str, raw: str) -> Path:
    reject_syntax(raw)
    text = serde_text.trim(raw)
    if not text.startswith("/"):
        raise PolicyError(f"{label} root must be absolute")
    if ".." in PurePosixPath(text).parts:
        raise PolicyError(f"{label} root rejects parent segments")
    try:
        meta = os.lstat(text)
    except (OSError, ValueError) as exc:
        raise PolicyError(f"{label} root: {serde_text.io_error(exc)}") from None
    if stat.S_ISLNK(meta.st_mode):
        raise PolicyError(f"{label} root rejects reparse points")
    if not stat.S_ISDIR(meta.st_mode):
        raise PolicyError(f"{label} root must be a directory")
    try:
        return Path(text).resolve(strict=True)
    except OSError as exc:
        raise PolicyError(f"{label} root: {serde_text.io_error(exc)}") from None


def reject_syntax(raw: str) -> None:
    trimmed = serde_text.trim(raw)
    if not trimmed:
        raise PolicyError("path is empty")
    if trimmed.startswith("\\\\") or trimmed.startswith("//"):
        raise PolicyError("UNC paths are rejected")
    if "*" in trimmed or "?" in trimmed:
        raise PolicyError("wildcards are rejected")
    if _has_extra_colon(trimmed):
        raise PolicyError("alternate data streams are rejected")


def _has_extra_colon(raw: str) -> bool:
    drive = len(raw) >= 3 and raw[0].isascii() and raw[0].isalpha() and raw[1] == ":" and raw[2] in "\\/"
    return ":" in (raw[3:] if drive else raw)


def _is_symlink(path: Path | str) -> bool:
    try:
        return stat.S_ISLNK(os.lstat(path).st_mode)
    except (OSError, ValueError):  # ValueError: a NUL byte, which Rust also reads as "no"
        return False


def classify(config: Config, raw: str, write: bool) -> tuple[str, Path]:
    """Which root ``raw`` is in, and its resolved path, or ``PolicyError``."""
    reject_syntax(raw)
    text = serde_text.trim(raw)
    if not text.startswith("/"):
        raise PolicyError("path must be absolute")
    path = PurePosixPath(text)
    if ".." in path.parts:
        raise PolicyError("parent segments are rejected")
    # Resolving would hide directory symlinks, so check the given chain
    # first, but only inside a root: a symlinked ancestor of the roots is fine.
    _reject_symlink_components(config, path)
    resolved = _canonical_candidate(path)
    for kind, root in config.roots():
        if resolved.is_relative_to(root):
            break
    else:
        raise PolicyError("path is outside the configured asset roots")
    if write and kind == INPUT:
        raise PolicyError("the input root is read-only")
    _reject_symlinks(root, resolved)
    _ensure_not_hard_linked(resolved)
    return kind, resolved


def _reject_symlink_components(config: Config, path: PurePosixPath) -> None:
    roots = [root for _, root in config.roots()]
    cur = PurePosixPath("/")
    for part in path.parts[1:]:
        cur = cur / part
        if not any(cur.is_relative_to(root) for root in roots):
            continue
        if _is_symlink(cur):
            raise PolicyError("reparse points are rejected")


def _canonical_candidate(path: PurePosixPath) -> Path:
    if os.path.exists(path):
        try:
            meta = os.lstat(path)
        except (OSError, ValueError) as exc:
            raise PolicyError(f"path: {serde_text.io_error(exc)}") from None
        if stat.S_ISLNK(meta.st_mode):
            raise PolicyError("reparse points are rejected")
        try:
            return Path(path).resolve(strict=True)
        except (OSError, ValueError) as exc:
            raise PolicyError(f"path: {serde_text.io_error(exc)}") from None
    if len(path.parts) <= 1:
        raise PolicyError("path has no parent")
    if not path.name:
        raise PolicyError("path has no file name")
    try:
        parent = Path(path.parent).resolve(strict=True)
    except (OSError, ValueError) as exc:
        raise PolicyError(f"path: {serde_text.io_error(exc)}") from None
    return parent / path.name


def _reject_symlinks(root: Path, start: Path) -> None:
    cur = start
    while True:
        if _is_symlink(cur):
            raise PolicyError("reparse points are rejected")
        if cur == root or cur.parent == cur:
            break
        cur = cur.parent


def _ensure_not_hard_linked(path: Path) -> None:
    if not path.is_file():
        return
    try:
        links = os.stat(path).st_nlink
    except OSError as exc:
        raise PolicyError(f"hard link check: {serde_text.io_error(exc)}") from None
    if links > 1:
        raise PolicyError("hard links are rejected")


@dataclass
class _Ticket:
    tool: str
    params: str
    expires: float


class Tokens:
    """Single-use preflight tokens, each bound to one tool and its exact parameters."""

    def __init__(self, clock: Any = time.monotonic) -> None:
        self._next = 0
        self._live: dict[str, _Ticket] = {}
        self._lock = threading.Lock()
        self._clock = clock

    def issue(self, tool: str, params: Any) -> str:
        with self._lock:
            self._next += 1
            seed = f"{time.time_ns()}:{self._next}:{tool}"
            token = hashlib.sha256(seed.encode("utf-8")).hexdigest()
            self._live[token] = _Ticket(
                tool, serde_text.canonical(params), self._clock() + TOKEN_TTL_SECS
            )
            return token

    def take(self, token: str, tool: str, params: Any) -> None:
        """Consume ``token``; a mismatch still consumes it."""
        with self._lock:
            ticket = self._live.pop(token, None)
        if ticket is None:
            raise PolicyError("confirmToken was not issued")
        if self._clock() > ticket.expires:
            raise PolicyError("confirmToken expired")
        if ticket.tool != tool or ticket.params != serde_text.canonical(params):
            raise PolicyError("confirmToken does not match this call")


def business_params(args: Any) -> dict[str, Any]:
    """The call's arguments without ``captureId`` and ``confirmToken``."""
    if not isinstance(args, dict):
        raise PolicyError("arguments must be an object")
    return {k: v for k, v in args.items() if k not in ("captureId", "confirmToken")}
