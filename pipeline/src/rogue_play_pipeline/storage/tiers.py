"""Storage roots, layout creation, free-space guards, and usage reporting (§3.2)."""

from __future__ import annotations

import math
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

from rogue_play_pipeline import config

BYTES_PER_GB = 1024**3
TIERS = ("hot", "cold")
IMMEDIATE_DELETE_CLASSES = (
    "hard_deny_hits",
    "adult_review_failed",
    "style_artist_hits",
    "character_block_hits",
)


class StorageError(Exception):
    """Base error for storage configuration, path safety, or guard failures."""


class StoragePathError(StorageError, ValueError):
    """A configured root, layout entry, or target path violates containment."""


class StorageGuardError(StorageError, RuntimeError):
    """Available disk space or project quota is below the required threshold."""


def _is_positive_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(float(value))
        and float(value) > 0.0
    )


def _is_non_negative_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(float(value))
        and float(value) >= 0.0
    )


def _validate_root(raw: Any, tier: str) -> Path:
    if not raw:
        raise StoragePathError(f"roots.{tier} is required")
    resolved = Path(raw) if isinstance(raw, Path) else Path(config.expand(str(raw)))
    if not resolved.is_absolute():
        raise StoragePathError(f"roots.{tier} must resolve to an absolute path: {resolved}")
    if resolved == Path(resolved.anchor) or resolved.parent == resolved:
        raise StoragePathError(f"roots.{tier} may not be a filesystem root: {resolved}")
    return resolved


def _validate_relative_subdir(entry: Any, tier: str) -> PurePosixPath:
    if not isinstance(entry, str) or not entry.strip():
        raise StoragePathError(f"layout.{tier}: subdirectory entry must be a non-empty string")
    if "\\" in entry:
        raise StoragePathError(f"layout.{tier}: backslashes are not allowed in {entry!r}")
    rel = PurePosixPath(entry)
    if rel.is_absolute():
        raise StoragePathError(f"layout.{tier}: absolute path not allowed: {entry!r}")
    if not rel.parts or any(part in ("", ".", "..") for part in rel.parts):
        raise StoragePathError(f"layout.{tier}: unsafe relative path {entry!r}")
    return rel


def _validate_quota(quota: Any) -> None:
    if quota is None:
        return
    if isinstance(quota, Mapping):
        for key, val in quota.items():
            if key not in TIERS:
                raise StoragePathError(f"guards.quota_gb: unknown tier {key!r}")
            if val is not None and not _is_positive_number(val):
                raise StoragePathError(
                    f"guards.quota_gb.{key}: must be null or a positive number"
                )
        return
    if not _is_positive_number(quota):
        raise StoragePathError("guards.quota_gb: must be null or a positive number")


def _validate_retention(retention: Any) -> None:
    if retention is None:
        return
    if not isinstance(retention, Mapping):
        raise StoragePathError("retention must be a mapping")
    for key in IMMEDIATE_DELETE_CLASSES:
        if key in retention and retention[key] != "delete":
            raise StoragePathError(
                f"retention.{key} must be 'delete' (safety hits may never be archived)"
            )
    for key in ("checkpoint_demote_days", "checkpoint_delete_days", "rejected_prune_days"):
        if (
            key in retention
            and retention[key] is not None
            and not _is_non_negative_number(retention[key])
        ):
            raise StoragePathError(f"retention.{key} must be a non-negative number")


def resolve_storage(
    cfg: Mapping[str, Any] | None = None,
    *,
    path: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Load and validate storage config via :func:`config.load_storage`."""
    if cfg is None:
        raw_cfg = (
            config.load_storage(env=env)
            if path is None
            else config.load_storage(path=path, env=env)
        )
    else:
        raw_cfg = dict(cfg)

    raw_roots = raw_cfg.get("roots")
    if not isinstance(raw_roots, Mapping):
        raise StoragePathError("storage config needs a 'roots' mapping")
    roots = {tier: _validate_root(raw_roots.get(tier), tier) for tier in TIERS}

    hot_res = roots["hot"].resolve()
    cold_res = roots["cold"].resolve()
    if hot_res == cold_res or hot_res.is_relative_to(cold_res) or cold_res.is_relative_to(hot_res):
        raise StoragePathError(
            f"roots.hot ({roots['hot']}) and roots.cold ({roots['cold']}) "
            "must be distinct non-overlapping directories"
        )

    guards = raw_cfg.get("guards")
    if not isinstance(guards, Mapping):
        raise StoragePathError("storage config needs a 'guards' mapping")
    min_free = guards.get("min_free_gb")
    if not isinstance(min_free, Mapping):
        raise StoragePathError("storage config needs guards.min_free_gb")
    for tier in TIERS:
        if not _is_positive_number(min_free.get(tier)):
            raise StoragePathError(f"guards.min_free_gb.{tier} must be a positive number")
    _validate_quota(guards.get("quota_gb"))

    layout = raw_cfg.get("layout")
    if layout is not None:
        if not isinstance(layout, Mapping):
            raise StoragePathError("storage config 'layout' must be a mapping")
        for tier, entries in layout.items():
            if tier not in TIERS:
                raise StoragePathError(f"layout: unknown tier {tier!r}")
            if not isinstance(entries, Sequence) or isinstance(entries, (str, bytes)):
                raise StoragePathError(f"layout.{tier} must be a sequence of subdirectories")
            for entry in entries:
                _validate_relative_subdir(entry, tier)

    _validate_retention(raw_cfg.get("retention"))

    out = dict(raw_cfg)
    out["roots"] = roots
    return out


def resolve_roots(
    cfg: Mapping[str, Any] | None = None,
    *,
    path: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Path]:
    """Return ``{'hot': Path, 'cold': Path}`` resolved from ``config.load_storage``."""
    return dict(resolve_storage(cfg, path=path, env=env)["roots"])


def assert_within_root(
    target: Path | str,
    root: Path | str,
    *,
    allow_root: bool = False,
) -> Path:
    """Verify ``target`` resolves inside ``root`` (never escaping via ``..`` or symlinks)."""
    root_path = Path(root).resolve()
    target_path = Path(target)
    if not target_path.is_absolute():
        target_path = root_path / target_path
    resolved = target_path.resolve()
    if not resolved.is_relative_to(root_path):
        raise StoragePathError(f"path {target!s} escapes storage root {root_path}")
    if not allow_root and resolved == root_path:
        raise StoragePathError(f"refusing to operate on storage root itself: {root_path}")
    return resolved


def assert_within_any_root(
    target: Path | str,
    roots: Mapping[str, Path],
    *,
    allow_root: bool = False,
) -> tuple[str, Path]:
    """Return ``(tier, resolved_path)`` if ``target`` is inside ``hot`` or ``cold``."""
    candidate = Path(target)
    if not candidate.is_absolute():
        raise StoragePathError(f"target path must be absolute: {target!s}")
    resolved = candidate.resolve()
    for tier in TIERS:
        root_resolved = roots[tier].resolve()
        if resolved.is_relative_to(root_resolved):
            if not allow_root and resolved == root_resolved:
                raise StoragePathError(f"refusing to operate on {tier} root itself: {root_resolved}")
            return tier, resolved
    raise StoragePathError(f"path {target!s} is outside configured storage roots")


def _validate_tiers(tiers: Iterable[str] | None) -> tuple[str, ...]:
    if tiers is None:
        return TIERS
    selected = tuple(tiers)
    if not selected:
        raise StoragePathError("at least one tier must be selected")
    for tier in selected:
        if tier not in TIERS:
            raise StoragePathError(f"unknown storage tier {tier!r}; expected one of {TIERS}")
    return selected


def ensure_layout(
    cfg: Mapping[str, Any] | None = None,
    *,
    tiers: Iterable[str] | None = None,
    path: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, list[Path]]:
    """Create the project roots and only the subdirectories listed in ``layout``."""
    resolved_cfg = resolve_storage(cfg, path=path, env=env)
    layout = resolved_cfg.get("layout")
    if not isinstance(layout, Mapping):
        raise StoragePathError("storage config needs a 'layout' mapping")
    selected = _validate_tiers(tiers)

    created: dict[str, list[Path]] = {}
    for tier in selected:
        if tier not in layout:
            raise StoragePathError(f"layout.{tier} is missing")
        root = resolved_cfg["roots"][tier]
        if root.is_symlink():
            raise StoragePathError(f"roots.{tier} may not be a symlink: {root}")
        root.mkdir(parents=True, exist_ok=True)
        root_resolved = root.resolve()

        tier_paths: list[Path] = []
        for entry in layout[tier]:
            rel = _validate_relative_subdir(entry, tier)
            target = root.joinpath(*rel.parts)
            # Check before mkdir so pre-existing symlinks cannot redirect outside root.
            assert_within_root(target, root_resolved, allow_root=False)
            target.mkdir(parents=True, exist_ok=True)
            assert_within_root(target, root_resolved, allow_root=False)
            tier_paths.append(target)
        created[tier] = tier_paths
    return created


def _statvfs_for_root(
    root: Path,
    statvfs: Callable[[Path | str], Any] | None,
) -> Any:
    if statvfs is not None:
        return statvfs(root)
    probe = root
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return os.statvfs(probe)


def _extract_statvfs_bytes(st: Any, tier: str) -> tuple[int, int]:
    block_size = getattr(st, "f_frsize", 0) or getattr(st, "f_bsize", 0)
    bavail = getattr(st, "f_bavail", None)
    blocks = getattr(st, "f_blocks", None)
    if (
        not isinstance(block_size, int)
        or block_size <= 0
        or not isinstance(bavail, int)
        or bavail < 0
        or not isinstance(blocks, int)
        or blocks < 0
    ):
        raise StorageError(f"invalid statvfs result for {tier}: {st!r}")
    return bavail * block_size, blocks * block_size


def free_gb(
    tier: str,
    cfg: Mapping[str, Any] | None = None,
    *,
    statvfs: Callable[[Path | str], Any] | None = None,
    path: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> float:
    """Return available space in GiB (``1024**3`` bytes) on ``tier`` via ``os.statvfs``."""
    if tier not in TIERS:
        raise StoragePathError(f"unknown storage tier {tier!r}; expected one of {TIERS}")
    roots = resolve_roots(cfg, path=path, env=env)
    st = _statvfs_for_root(roots[tier], statvfs)
    avail_bytes, _ = _extract_statvfs_bytes(st, tier)
    return avail_bytes / BYTES_PER_GB


def _dir_used_bytes(directory: Path) -> int:
    """Sum regular file sizes under ``directory`` without following symlinks."""
    if not directory.exists() or directory.is_symlink():
        return 0
    total = 0
    for root, dirs, files in os.walk(directory, followlinks=False):
        root_path = Path(root)
        # Skip symlinked subdirectories defensively.
        dirs[:] = [d for d in dirs if not (root_path / d).is_symlink()]
        for fname in files:
            fpath = root_path / fname
            try:
                st = fpath.lstat()
            except OSError:
                continue
            if not os.path.islink(fpath) and os.path.isfile(fpath):
                total += st.st_size
    return total


def guard(
    tier: str,
    needed_gb: float = 0.0,
    cfg: Mapping[str, Any] | None = None,
    *,
    statvfs: Callable[[Path | str], Any] | None = None,
    path: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> float:
    """Refuse a job when free space after ``needed_gb`` falls below ``min_free_gb`` (or quota)."""
    if tier not in TIERS:
        raise StoragePathError(f"unknown storage tier {tier!r}; expected one of {TIERS}")
    if not _is_non_negative_number(needed_gb):
        raise StoragePathError(f"needed_gb must be a non-negative finite number, got {needed_gb!r}")

    resolved_cfg = resolve_storage(cfg, path=path, env=env)
    avail_gb = free_gb(tier, resolved_cfg, statvfs=statvfs)
    min_free = float(resolved_cfg["guards"]["min_free_gb"][tier])
    needed = float(needed_gb)
    remaining = avail_gb - needed
    if remaining < min_free:
        raise StorageGuardError(
            f"{tier} storage guard tripped: {avail_gb:.2f} GiB free - {needed:.2f} GiB needed "
            f"= {remaining:.2f} GiB remaining < min_free_gb {min_free:.2f} GiB"
        )

    quota = resolved_cfg["guards"].get("quota_gb")
    if quota is not None:
        roots = resolved_cfg["roots"]
        if isinstance(quota, Mapping):
            tier_quota = quota.get(tier)
            if tier_quota is not None:
                used_gb = _dir_used_bytes(roots[tier]) / BYTES_PER_GB
                if used_gb + needed > float(tier_quota):
                    raise StorageGuardError(
                        f"{tier} quota guard tripped: {used_gb:.2f} GiB used + {needed:.2f} GiB "
                        f"needed > quota_gb {float(tier_quota):.2f} GiB"
                    )
        else:
            total_used_gb = (
                _dir_used_bytes(roots["hot"]) + _dir_used_bytes(roots["cold"])
            ) / BYTES_PER_GB
            if total_used_gb + needed > float(quota):
                raise StorageGuardError(
                    f"project quota guard tripped: {total_used_gb:.2f} GiB used + "
                    f"{needed:.2f} GiB needed > quota_gb {float(quota):.2f} GiB"
                )
    return remaining


def usage_report(
    cfg: Mapping[str, Any] | None = None,
    *,
    statvfs: Callable[[Path | str], Any] | None = None,
    path: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return disk free/used space and layout directory usage per tier."""
    resolved_cfg = resolve_storage(cfg, path=path, env=env)
    roots = resolved_cfg["roots"]
    guards = resolved_cfg["guards"]
    layout = resolved_cfg.get("layout") or {}

    tiers_report: dict[str, dict[str, Any]] = {}
    total_used_bytes = 0
    for tier in TIERS:
        root = roots[tier]
        st = _statvfs_for_root(root, statvfs)
        avail_bytes, total_bytes = _extract_statvfs_bytes(st, tier)
        free_val = avail_bytes / BYTES_PER_GB
        total_val = total_bytes / BYTES_PER_GB
        min_free = float(guards["min_free_gb"][tier])
        used_bytes = _dir_used_bytes(root)
        total_used_bytes += used_bytes

        subdirs: dict[str, dict[str, Any]] = {}
        for entry in layout.get(tier, ()):
            rel = _validate_relative_subdir(entry, tier)
            sub_path = root.joinpath(*rel.parts)
            subdirs[entry] = {
                "path": str(sub_path),
                "exists": sub_path.is_dir(),
                "used_bytes": _dir_used_bytes(sub_path),
            }

        tiers_report[tier] = {
            "root": str(root),
            "exists": root.is_dir(),
            "used_bytes": used_bytes,
            "used_gb": used_bytes / BYTES_PER_GB,
            "free_gb": free_val,
            "total_gb": total_val,
            "min_free_gb": min_free,
            "below_min_free": free_val < min_free,
            "subdirs": subdirs,
        }

    return {
        "tiers": tiers_report,
        "quota_gb": guards.get("quota_gb"),
        "total_used_bytes": total_used_bytes,
        "total_used_gb": total_used_bytes / BYTES_PER_GB,
    }
