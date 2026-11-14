"""Project-scoped storage tiering, free-space guards, usage reporting, and retention planning.

Implements §3.2 of ``pipeline/docs/architecture_plan.md``:

- Roots resolve from :func:`rogue_play_pipeline.config.load_storage` (``hot`` SSD
  and ``cold`` HDD), never whole disks or filesystem roots.
- :func:`ensure_layout` creates only the subdirectories listed in ``layout``.
- :func:`free_gb` queries ``os.statvfs`` (injectable for tests).
- :func:`guard` raises :class:`StorageGuardError` when free space after
  ``needed_gb`` would drop below ``min_free_gb`` (or an optional ``quota_gb``).
- :func:`usage_report` summarizes per-tier and per-subdir bytes on disk.
- :mod:`.retention` plans (``dry_run=True`` by default) or executes demotions
  and deletes strictly inside the configured roots.
"""

from __future__ import annotations

from rogue_play_pipeline.storage import retention
from rogue_play_pipeline.storage.tiers import (
    BYTES_PER_GB,
    TIERS,
    StorageError,
    StorageGuardError,
    StoragePathError,
    assert_within_any_root,
    assert_within_root,
    ensure_layout,
    free_gb,
    guard,
    resolve_roots,
    resolve_storage,
    usage_report,
)

__all__ = [
    "BYTES_PER_GB",
    "TIERS",
    "StorageError",
    "StorageGuardError",
    "StoragePathError",
    "assert_within_any_root",
    "assert_within_root",
    "ensure_layout",
    "free_gb",
    "guard",
    "resolve_roots",
    "resolve_storage",
    "retention",
    "usage_report",
]
