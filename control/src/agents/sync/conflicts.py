"""Helpers ``review.rs`` and ``tombstone.rs`` both define: slugs, conflict paths, hashes."""

from __future__ import annotations

from pathlib import Path

from src.agents.store.text import trim
from src.agents.sync.errors import invalid
from src.agents.sync.types import components, read_optional, sha256_hex


def conflicts_root(home: Path) -> Path:
    return Path(home) / "sync" / "conflicts"


def tombstones_root(home: Path) -> Path:
    return Path(home) / "sync" / "tombstones"


def validate_slug(slug: str) -> None:
    if not slug or slug == "." or ".." in slug or "/" in slug or "\\" in slug:
        raise invalid("invalid conflict slug")


def is_valid_slug(slug: str) -> bool:
    return bool(slug) and slug != "." and ".." not in slug and "/" not in slug and "\\" not in slug


def read_text(path: Path) -> str | None:
    """``fs::read_to_string(..).ok()``: None when unreadable or not UTF-8."""
    data = read_optional(path)
    if data is None:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def resolve_path(directory: Path, slug: str) -> str:
    """The live path a conflict is about: ``path.txt`` (trimmed), else the slug with ``__`` -> ``/``."""
    raw = read_text(directory / "path.txt")
    raw = trim(raw) if raw is not None else ""
    if not raw:
        raw = slug.replace("__", "/")
    if not raw or raw.startswith("/") or ".." in components(raw):
        raise invalid("invalid conflict path")
    return raw


def hash_file(path: Path) -> str | None:
    data = read_optional(path)
    return sha256_hex(data) if data is not None else None


def side_hashes(directory: Path) -> tuple[str | None, str | None, str | None]:
    """``(local, remote, base)`` hashes of the staged copies."""
    return hash_file(directory / "local"), hash_file(directory / "remote"), hash_file(directory / "base")
