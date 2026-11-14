"""Retention planning and root-contained execution (§3.2).

``plan(dry_run=True)`` inspects the configured hot/cold roots (plus optional
flagged paths or retired dataset versions) and returns a :class:`RetentionPlan`
without creating, moving, or deleting any files. Deletes and demotions never
operate outside the configured ``hot`` and ``cold`` roots.
"""

from __future__ import annotations

import os
import shutil
import time
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

from rogue_play_pipeline.storage.tiers import (
    IMMEDIATE_DELETE_CLASSES,
    StoragePathError,
    assert_within_any_root,
    assert_within_root,
    resolve_storage,
)

SECONDS_PER_DAY = 86400.0


@dataclass(frozen=True)
class RetentionAction:
    """One planned or executed retention operation."""

    action: str  # "delete" | "demote"
    tier: str
    path: Path
    reason: str
    policy_key: str
    dest: Path | None = None
    size_bytes: int = 0
    age_days: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "tier": self.tier,
            "path": str(self.path),
            "dest": str(self.dest) if self.dest is not None else None,
            "reason": self.reason,
            "policy_key": self.policy_key,
            "size_bytes": self.size_bytes,
            "age_days": self.age_days,
        }


@dataclass(frozen=True)
class RetentionPlan:
    """Result of :func:`plan`."""

    dry_run: bool
    actions: tuple[RetentionAction, ...]
    executed: bool = False
    reclaimed_hot_bytes: int = 0
    reclaimed_cold_bytes: int = 0
    demoted_bytes: int = 0

    def __len__(self) -> int:
        return len(self.actions)

    def __iter__(self) -> Iterator[RetentionAction]:
        return iter(self.actions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "executed": self.executed,
            "action_count": len(self.actions),
            "reclaimed_hot_bytes": self.reclaimed_hot_bytes,
            "reclaimed_cold_bytes": self.reclaimed_cold_bytes,
            "demoted_bytes": self.demoted_bytes,
            "actions": [a.to_dict() for a in self.actions],
        }


def _now_epoch(now: float | datetime | None) -> float:
    if now is None:
        return time.time()
    if isinstance(now, datetime):
        return now.timestamp()
    return float(now)


def _entry_size_bytes(target: Path) -> int:
    if target.is_symlink():
        return 0
    if target.is_file():
        try:
            return target.lstat().st_size
        except OSError:
            return 0
    if target.is_dir():
        total = 0
        for root, dirs, files in os.walk(target, followlinks=False):
            root_path = Path(root)
            dirs[:] = [d for d in dirs if not (root_path / d).is_symlink()]
            for fname in files:
                fpath = root_path / fname
                if not fpath.is_symlink() and fpath.is_file():
                    try:
                        total += fpath.lstat().st_size
                    except OSError:
                        pass
        return total
    return 0


def _normalize_pinned(pinned: Iterable[Path | str], roots: Mapping[str, Path]) -> set[Path]:
    out: set[Path] = set()
    for item in pinned:
        p = Path(item)
        if p.is_absolute():
            _, resolved = assert_within_any_root(p, roots, allow_root=False)
            out.add(resolved)
        else:
            raise StoragePathError(f"pinned path must be absolute: {item!s}")
    return out


def _validate_dataset_version(version: str) -> str:
    if not isinstance(version, str) or not version.strip() or "\\" in version:
        raise StoragePathError(f"invalid dataset version name: {version!r}")
    rel = PurePosixPath(version)
    if rel.is_absolute() or len(rel.parts) != 1 or rel.parts[0] in (".", ".."):
        raise StoragePathError(f"dataset version must be a single safe name: {version!r}")
    return rel.parts[0]


def _walk_regular_files(base: Path, root: Path) -> Iterator[Path]:
    if not base.is_dir() or base.is_symlink():
        return
    assert_within_root(base, root, allow_root=False)
    for walk_root, dirs, files in os.walk(base, followlinks=False):
        walk_path = Path(walk_root)
        dirs[:] = sorted(d for d in dirs if not (walk_path / d).is_symlink())
        for fname in sorted(files):
            fpath = walk_path / fname
            if fpath.is_symlink():
                # Never follow symlinks; verify any symlink target doesn't escape.
                assert_within_root(fpath, root, allow_root=False)
                continue
            if fpath.is_file():
                yield assert_within_root(fpath, root, allow_root=False)


def _execute_action(action: RetentionAction, roots: Mapping[str, Path]) -> None:
    """Execute one action after re-verifying root containment."""
    tier, resolved_src = assert_within_any_root(action.path, roots, allow_root=False)
    if tier != action.tier:
        raise StoragePathError(
            f"action tier mismatch: {resolved_src} belongs to {tier}, expected {action.tier}"
        )
    if action.action == "delete":
        if resolved_src.is_dir() and not resolved_src.is_symlink():
            for child in list(resolved_src.rglob("*")):
                if child.is_symlink():
                    raise StoragePathError(f"refusing to delete tree containing symlink: {child}")
                assert_within_root(child, roots[tier], allow_root=False)
            shutil.rmtree(resolved_src)
        elif resolved_src.exists() or resolved_src.is_symlink():
            resolved_src.unlink()
        return

    if action.action == "demote":
        if action.dest is None:
            raise StoragePathError(f"demote action missing destination for {resolved_src}")
        if action.dest.exists() or action.dest.is_symlink():
            raise StoragePathError(f"demotion destination already exists: {action.dest}")
        resolved_dest = assert_within_root(action.dest, roots["cold"], allow_root=False)
        resolved_dest.parent.mkdir(parents=True, exist_ok=True)
        # Hot and cold may be different filesystems. Exclusive creation prevents
        # clobbering an archive entry even if it appears after the check above.
        try:
            destination = resolved_dest.open("xb")
        except FileExistsError as exc:
            raise StoragePathError(f"demotion destination already exists: {resolved_dest}") from exc
        try:
            with destination, resolved_src.open("rb") as source:
                shutil.copyfileobj(source, destination)
                destination.flush()
                os.fsync(destination.fileno())
            shutil.copystat(resolved_src, resolved_dest)
        except BaseException:
            resolved_dest.unlink()
            raise
        resolved_src.unlink()
        return

    raise StoragePathError(f"unknown retention action {action.action!r}")


def plan(
    cfg: Mapping[str, Any] | None = None,
    *,
    dry_run: bool = True,
    now: float | datetime | None = None,
    pinned: Iterable[Path | str] = (),
    retired_datasets: Iterable[str] = (),
    flagged_paths: Iterable[Path | str | tuple[Path | str, str]] = (),
    prune_rejected: bool = False,
    path: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> RetentionPlan:
    """Plan (and optionally apply when ``dry_run=False``) storage retention actions.

    When ``dry_run=True`` (the default), no files or directories are created,
    moved, or deleted. Paths outside the configured ``hot`` and ``cold`` roots
    are always rejected with :class:`StoragePathError`.
    """
    resolved_cfg = resolve_storage(cfg, path=path, env=env)
    roots = resolved_cfg["roots"]
    retention_cfg = resolved_cfg.get("retention") or {}
    now_ts = _now_epoch(now)
    pinned_set = _normalize_pinned(pinned, roots)

    actions: list[RetentionAction] = []
    seen_sources: set[Path] = set()

    # 1. Immediate-delete safety hits (§10.2, §10.3, §10.4, adult_review_failed).
    for item in flagged_paths:
        if isinstance(item, tuple):
            raw_path, policy_key = item
        else:
            raw_path, policy_key = item, "hard_deny_hits"
        if policy_key not in IMMEDIATE_DELETE_CLASSES and policy_key != "rejected_prune_days":
            raise StoragePathError(f"unknown retention policy key {policy_key!r}")
        if policy_key in IMMEDIATE_DELETE_CLASSES:
            mode = retention_cfg.get(policy_key, "delete")
            if mode != "delete":
                raise StoragePathError(
                    f"retention.{policy_key} must be 'delete', got {mode!r}"
                )
        tier, resolved = assert_within_any_root(raw_path, roots, allow_root=False)
        if resolved in seen_sources or not (resolved.exists() or resolved.is_symlink()):
            continue
        seen_sources.add(resolved)
        actions.append(
            RetentionAction(
                action="delete",
                tier=tier,
                path=resolved,
                reason=f"immediate delete per retention.{policy_key}",
                policy_key=policy_key,
                size_bytes=_entry_size_bytes(resolved),
            )
        )

    # 2. Retired dataset caches on hot SSD (latents and text_encoder).
    hot_root = roots["hot"]
    cold_root = roots["cold"]
    for version in retired_datasets:
        safe_ver = _validate_dataset_version(version)
        for cache_kind in ("latents", "text_encoder"):
            cache_dir = hot_root / "caches" / cache_kind / safe_ver
            resolved = assert_within_root(cache_dir, hot_root, allow_root=False)
            if resolved in seen_sources or not resolved.exists():
                continue
            seen_sources.add(resolved)
            actions.append(
                RetentionAction(
                    action="delete",
                    tier="hot",
                    path=resolved,
                    reason=f"retired dataset {safe_ver} {cache_kind} cache",
                    policy_key="retired_dataset_caches",
                    size_bytes=_entry_size_bytes(resolved),
                )
            )

    # 3. Hot checkpoints older than checkpoint_demote_days -> demote to cold.
    demote_days = retention_cfg.get("checkpoint_demote_days", 7)
    runs_dir = hot_root / "runs"
    if demote_days is not None and runs_dir.is_dir() and not runs_dir.is_symlink():
        for run_dir in sorted(runs_dir.iterdir()):
            if not run_dir.is_dir() or run_dir.is_symlink():
                continue
            ckpt_root = run_dir / "checkpoints"
            if not ckpt_root.is_dir() or ckpt_root.is_symlink():
                continue
            for fpath in _walk_regular_files(ckpt_root, hot_root):
                if fpath in pinned_set or fpath in seen_sources:
                    continue
                age_days = max(0.0, (now_ts - fpath.lstat().st_mtime) / SECONDS_PER_DAY)
                if age_days >= float(demote_days):
                    rel = fpath.relative_to(ckpt_root.resolve())
                    dest = cold_root / "archive" / "checkpoints" / run_dir.name / rel
                    if dest.exists() or dest.is_symlink():
                        raise StoragePathError(f"demotion destination already exists: {dest}")
                    dest = assert_within_root(dest, cold_root, allow_root=False)
                    seen_sources.add(fpath)
                    actions.append(
                        RetentionAction(
                            action="demote",
                            tier="hot",
                            path=fpath,
                            dest=dest,
                            reason=(
                                f"checkpoint age {age_days:.1f}d >= "
                                f"{float(demote_days):.1f}d demote threshold"
                            ),
                            policy_key="checkpoint_demote_days",
                            size_bytes=_entry_size_bytes(fpath),
                            age_days=round(age_days, 4),
                        )
                    )

    # 4. Cold demoted checkpoints older than checkpoint_delete_days -> delete.
    delete_days = retention_cfg.get("checkpoint_delete_days", 30)
    cold_ckpt_dir = cold_root / "archive" / "checkpoints"
    if delete_days is not None and cold_ckpt_dir.is_dir() and not cold_ckpt_dir.is_symlink():
        for fpath in _walk_regular_files(cold_ckpt_dir, cold_root):
            if fpath in pinned_set or fpath in seen_sources:
                continue
            age_days = max(0.0, (now_ts - fpath.lstat().st_mtime) / SECONDS_PER_DAY)
            if age_days >= float(delete_days):
                seen_sources.add(fpath)
                actions.append(
                    RetentionAction(
                        action="delete",
                        tier="cold",
                        path=fpath,
                        reason=(
                            f"demoted checkpoint age {age_days:.1f}d >= "
                            f"{float(delete_days):.1f}d delete threshold"
                        ),
                        policy_key="checkpoint_delete_days",
                        size_bytes=_entry_size_bytes(fpath),
                        age_days=round(age_days, 4),
                    )
                )

    # 5. Optional owner-enabled rejected archive prune.
    rejected_days = retention_cfg.get("rejected_prune_days")
    rejected_dir = cold_root / "archive" / "rejected"
    if (
        prune_rejected
        and rejected_days is not None
        and rejected_dir.is_dir()
        and not rejected_dir.is_symlink()
    ):
        for fpath in _walk_regular_files(rejected_dir, cold_root):
            if fpath in seen_sources:
                continue
            age_days = max(0.0, (now_ts - fpath.lstat().st_mtime) / SECONDS_PER_DAY)
            if age_days >= float(rejected_days):
                seen_sources.add(fpath)
                actions.append(
                    RetentionAction(
                        action="delete",
                        tier="cold",
                        path=fpath,
                        reason=(
                            f"rejected item age {age_days:.1f}d >= "
                            f"{float(rejected_days):.1f}d prune threshold"
                        ),
                        policy_key="rejected_prune_days",
                        size_bytes=_entry_size_bytes(fpath),
                        age_days=round(age_days, 4),
                    )
                )

    actions.sort(key=lambda a: (a.action, a.tier, str(a.path)))

    reclaimed_hot = sum(a.size_bytes for a in actions if a.tier == "hot" and a.action == "delete")
    reclaimed_cold = sum(a.size_bytes for a in actions if a.tier == "cold" and a.action == "delete")
    demoted = sum(a.size_bytes for a in actions if a.action == "demote")

    executed = False
    if not dry_run:
        for act in actions:
            _execute_action(act, roots)
        executed = True

    return RetentionPlan(
        dry_run=bool(dry_run),
        actions=tuple(actions),
        executed=executed,
        reclaimed_hot_bytes=reclaimed_hot,
        reclaimed_cold_bytes=reclaimed_cold,
        demoted_bytes=demoted,
    )
