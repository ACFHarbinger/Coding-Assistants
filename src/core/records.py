"""Shared small utilities ported in Wave 1 lane 1g (dark-star port plan, section 6).

Two follow-ups from the deferred list, in one module:

- :func:`open_in_bundle`: open a file only if it resolves inside a given bundle root —
  no ``..`` escapes, no symlinked component, regular files only, no check-then-open
  race (walked with ``dir_fd`` + ``O_NOFOLLOW``).
- :class:`MetricRecord`: a metric value that is either ``ok`` with a finite number or
  ``unavailable``/``unsupported``/``error`` with a reason — never a silent 0 or NaN.

Ported from Project-Dark-Star at commit ``7d720ab4850d3f13c17e525282077900db25e16c``
(read-only): ``control/src/viewport/catalog.py`` (``open_in_bundle``, ``NotServable``)
and ``control/src/scoring/records.py`` (``MetricSpec`` / ``MetricRecord`` and the
``ok`` / ``unavailable`` / ``unsupported`` / ``error`` constructors). Dark Star's
L0-specific constants (``METHOD_LICENCE``, ``METHOD_MODEL_ID``, the quality-gate note)
are not ported; the spec carries ``model_id`` and ``licence`` instead.
"""

from __future__ import annotations

import math
import os
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any


# ----------------------------------------------------------------- safe bundle open

class NotServable(LookupError):
    """The bundle or the requested file does not allow opening. Always answered as 404."""


def open_in_bundle(bundle: Path, relative_path: str) -> int:
    """Open a regular file inside ``bundle`` without following any symlink.

    Walks from the bundle directory one component at a time with ``dir_fd`` and
    ``O_NOFOLLOW``, so a symlinked parent directory or file never leads out of the
    bundle (no check-then-open race). Returns a read-only descriptor the caller must
    close. Raises :class:`NotServable` otherwise.
    """
    pure = PurePosixPath(relative_path)
    parts = pure.parts
    # Reject absolute paths too: on Linux ``os.open`` with ``dir_fd`` ignores the
    # fd for absolute names, so ``/etc/passwd`` would escape the bundle (the source
    # util relied on callers never passing one; the port rejects it outright).
    if pure.is_absolute() or not parts or any(part in {"", ".", ".."} for part in parts):
        raise NotServable("file not found")
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    directory = getattr(os, "O_DIRECTORY", 0)
    try:
        current = os.open(bundle, os.O_RDONLY | directory | nofollow)
    except OSError as exc:
        raise NotServable("file not found") from exc
    try:
        for part in parts[:-1]:
            following = os.open(part, os.O_RDONLY | directory | nofollow, dir_fd=current)
            os.close(current)
            current = following
        fd = os.open(
            parts[-1], os.O_RDONLY | nofollow | getattr(os, "O_NONBLOCK", 0), dir_fd=current
        )
    except OSError as exc:
        raise NotServable("file not found") from exc
    finally:
        os.close(current)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise NotServable("file not found")
    return fd


def read_bundle_file(bundle: Path, relative_path: str) -> bytes:
    """Read one file inside ``bundle`` via :func:`open_in_bundle` (closes the fd)."""
    fd = open_in_bundle(bundle, relative_path)
    try:
        chunks = []
        while True:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


# -------------------------------------------------------------------- metric record

DIRECTIONS = ("higher_is_better", "lower_is_better", "neutral")
STATUSES = ("ok", "unavailable", "unsupported", "error")


@dataclass(frozen=True)
class MetricSpec:
    """What a metric measures, before it has a value.

    Attributes:
        name: Stable metric name, e.g. ``spearman_rho``.
        unit: Unit of the value (``ratio``, ``deg``, ``cosine``...).
        direction: One of :data:`DIRECTIONS`. A heuristic hint for charts, never a threshold.
        version: Metric version; bump it when the formula changes.
        model_id: The model or method that computes it.
        licence: Licence of that model or method.
    """

    name: str
    unit: str
    direction: str
    version: str
    model_id: str
    licence: str

    def __post_init__(self) -> None:
        if self.direction not in DIRECTIONS:
            raise ValueError(f"direction must be one of {DIRECTIONS}")


@dataclass(frozen=True)
class MetricRecord:
    """One diagnostic score with its provenance.

    ``value`` is a finite float only when ``status`` is ``ok``; otherwise it is
    ``None`` and ``reason`` says why.
    """

    name: str
    value: float | None
    unit: str
    direction: str
    roi: str
    metric_version: str
    model_id: str
    weights_sha256: str | None
    licence: str
    status: str
    reason: str | None = None
    diagnostic: bool = True

    def to_json(self) -> dict[str, Any]:
        """The record as it appears in a scores JSON (every key present)."""
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "direction": self.direction,
            "roi": self.roi,
            "metric_version": self.metric_version,
            "model_id": self.model_id,
            "weights_sha256": self.weights_sha256,
            "licence": self.licence,
            "status": self.status,
            "reason": self.reason,
            "diagnostic": True,
        }


RECORD_KEYS = frozenset(
    MetricRecord("x", None, "", "neutral", "", "", "", None, "", "ok").to_json()
)


def ok(spec: MetricSpec, value: float, roi: str, weights_sha256: str | None = None) -> MetricRecord:
    """A computed value. A non-finite value becomes an ``error`` record instead."""
    number = float(value)
    if not math.isfinite(number):
        return error(spec, roi, "value is not finite", weights_sha256)
    return _record(spec, round(number, 6), roi, weights_sha256, "ok", None)


def unavailable(
    spec: MetricSpec, roi: str, reason: str, weights_sha256: str | None = None
) -> MetricRecord:
    """The metric could run in principle, but a model, input or face is missing."""
    return _record(spec, None, roi, weights_sha256, "unavailable", reason)


def unsupported(spec: MetricSpec, roi: str, reason: str) -> MetricRecord:
    """The metric cannot be computed honestly from what we have (never faked)."""
    return _record(spec, None, roi, None, "unsupported", reason)


def error(
    spec: MetricSpec, roi: str, reason: str, weights_sha256: str | None = None
) -> MetricRecord:
    """Computing the metric failed. ``reason`` names the failure, never pixel data."""
    return _record(spec, None, roi, weights_sha256, "error", reason)


def _record(
    spec: MetricSpec,
    value: float | None,
    roi: str,
    weights_sha256: str | None,
    status: str,
    reason: str | None,
) -> MetricRecord:
    return MetricRecord(
        name=spec.name,
        value=value,
        unit=spec.unit,
        direction=spec.direction,
        roi=roi,
        metric_version=spec.version,
        model_id=spec.model_id,
        weights_sha256=weights_sha256,
        licence=spec.licence,
        status=status,
        reason=reason,
    )


def valid_record(row: Mapping[str, Any]) -> bool:
    """True when ``row`` has every record key, a known status and ``diagnostic`` True."""
    if set(row) != RECORD_KEYS or row.get("diagnostic") is not True:
        return False
    if row.get("status") not in STATUSES or row.get("direction") not in DIRECTIONS:
        return False
    value = row.get("value")
    if row["status"] == "ok":
        return isinstance(value, int | float) and math.isfinite(float(value))
    return value is None
