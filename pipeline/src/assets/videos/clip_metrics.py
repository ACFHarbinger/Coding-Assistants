#!/usr/bin/env python3
"""Clip take metrics harness (#113, Kimi T79/T89).

Turns ``docs/planning/roadmap-proposals/thresholds.md`` into a runnable,
GPU-free checker for any engine ``.ogv`` — not only sheet takes. It samples
the file the player loads, reuses the stills checks from ``frame_metrics.py``,
and reports the thresholds.md columns:

- gates: flicker median, p95 (floor rank, the method the published numbers
  used), and max; the smeared flag; the worst smear-cell count.
- advisory: drift vs the source still (median/p95/max) and the recolour /
  desaturate cell counts (medians), reported for shape comparison only.

Sampling per thresholds.md §4: 2 fps up to 13 frames is the overnight net
(default); ``--final`` is the pre-eye pass at 12 fps. The owner still watches
every frame — this harness is the fail-fast net under the eye pass, and the
metric values it compares against (``PROPOSED_GATES``) are the T79 proposal,
not owner-approved gates.

The prop-stability probe (``--probe-box``, fractions of the picture) tracks
foreground extent and edge energy inside a box per frame. It exists because
the #99 pilot's real failure was a prop changing length; a growing prop drifts
its extent series. It is a review trigger, not a gate: character motion,
camera motion, and flat cel regions all move the same numbers.

T102 additions for action beats:

- ``--action`` scores drift against ``PROPOSED_ACTION_DRIFT_BAND`` (9-14)
  instead of the near-still band 5-7, which whole-body beats trip by design.
- ``--motion-track`` prints the start-pose-referenced progress proxy: travel
  (start-to-peak changed-pixel fraction), loop (last frame vs first), and
  hold (end stillness). It cannot say what moved — dagger or whole body —
  and nothing in a 2D diff can say whether the motion "reads as an attack"
  (no intent, no depth).
- Hand/prop contact was tried and skipped: a connected-components check on
  the fist+dagger box reads fully connected (cohesion 1.00) on every
  measured-cut take, including the ones the owner read as floating or
  clipping. Geometry cannot see contact; catching those cases needs the
  first/last-frame route (pinned end pose), not a metric.

T132 texture-noise probe (the "point cloud" verdict, T131 diagnosis):

- ``texture_energy`` is the share of body-region pixels that are local
  extrema along BOTH axes with amplitude >= ``TEXTURE_DELTA`` grey levels —
  the signature of a 2-3 px periodic stipple lattice, which every pixel of
  the 4-step branch's uncollapsed latent grid hits while cel line art is a
  monotonic ramp (an extremum along one axis at most) and flat fills never
  qualify. A pixel-level probe must compare like with like, so the still is
  resized to the frame size before measuring (864x1152 still, 480x640 takes).
- The energy is measured per sampled frame inside the fitted body region
  (the still-joints bounding box) and reported as a ratio to the locked
  still's own energy on the same region. Calibration on the measured-cut
  takes (12 fps final sampling): rejected fast fun-slash 2.31, other 4-step
  fast takes 1.88-2.00, clean 20-step 1.50 — gate at 1.7 flags the 4-step
  branch as a class (the T131 root cause), not only the extreme frames.
"""

from __future__ import annotations

import argparse
import itertools
import json
import statistics
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from PIL import Image  # noqa: E402

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.images import frame_metrics  # noqa: E402
from pipeline.src.assets.videos import clip_sheet  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR
REPO_ROOT = _paths.REPO_ROOT

NET_FPS = 2.0
NET_MAX_FRAMES = 13
FINAL_FPS = 12.0
FINAL_MAX_FRAMES = 240  # 20 s at 12 fps; longer takes are capped, not refused

# thresholds.md §3 proposed starting gates. Advisory only until the owner
# approves #113; the #99 pilot recalibrates them.
PROPOSED_FLICKER_MEDIAN = 2.5
PROPOSED_FLICKER_P95 = 5.0
PROPOSED_SMEAR_CELLS = 4
PROPOSED_DRIFT_BAND = (5.0, 7.0)  # mean LAB; outside → human look, not auto-fail
# T95 proposed floor for the amount-of-motion metric, calibrated on the five
# measured-cut takes 2026-11-22 at 12 fps (agent bus): the takes that actually
# move read 0.86-1.09, the barely-moving prop-lock/tight/20-step take reads
# 0.54-0.60. A take under the floor passes flicker for the wrong reason.
# At 2 fps all takes read inflated (1.8-4.1 LAB), so judge motion on the 12 fps
# final pass only. Proposed, not owner-approved.
PROPOSED_MOTION_FLOOR = 0.7
# T102 proposed drift band for action beats (the body is supposed to leave the
# source still), calibrated 2026-11-22 on the measured-cut takes at 12 fps
# (agent bus T102): arm-only beats read 4.6-7.3 median drift, committed
# whole-body action reads 11.6-12.7 (body 12.05, feint 11.64, lunge 12.69),
# and the one chaotic take that invented a second figure read 15.10. Outside
# the band in either direction earns a human look, not an auto-fail: under =
# the body never moved on a beat that should; over = chaos/added figures.
# Proposed, not owner-approved; n=4 action takes.
PROPOSED_ACTION_DRIFT_BAND = (9.0, 14.0)

# T132 texture-noise gate (the T131 "point cloud" diagnosis): per-frame
# body-region stipple fraction, as a ratio to the locked still's own
# fraction on the same region at the frame size. Calibrated 2026-11-23 on
# the measured-cut takes at the 12 fps final sampling (agent bus T132):
# the owner-rejected 4-step fun-slash fast takes read 2.31 (seeds 7 and 23),
# the other 4-step fast takes read 1.88-2.00 (body/feint/lunge — the same
# 4-step texture excess per the T131 root cause), and the clean 20-step
# take reads 1.50. The gate flags the 4-step branch as a class, not only
# the extreme; n=6 takes. Proposed, not owner-approved.
PROPOSED_TEXTURE_RATIO = 1.7

EXTENT_BG_DELTA = 24  # grey levels from the border median that count as foreground
TEXTURE_DELTA = 12  # extremum amplitude (grey levels) that marks a pixel as stippled

# Default fitted body region: the measured-cut lock's OpenPose-18 joints.
# Any rp-still-joints@1 file works via ``body_box_from_joints``.
DEFAULT_TEXTURE_JOINTS = TOOLS_DIR / "clips" / "motions" / "measured_cut-locked.joints.json"


def p95_floor(values: Sequence[float]) -> float:
    """Nearest-rank (floor) p95: ``sorted[n]`` at ``n = int(0.95 * (len - 1))``.

    This is the percentile method behind the published thresholds.md numbers.
    ``frame_metrics.percentile`` interpolates linearly instead and can differ
    by ~0.1 on a 12-frame sample; keep one method per consumer.
    """
    ordered = sorted(values)
    if not ordered:
        raise ValueError("p95_floor needs at least one value")
    return float(ordered[int(0.95 * (len(ordered) - 1))])


@dataclass(frozen=True)
class ClipScore:
    """One take scored with the stills checks plus frame-to-frame flicker."""

    frames: int
    flicker_median: float | None
    flicker_p95: float | None
    flicker_max: float | None
    smeared: bool
    smear_cells: int
    drift_median: float
    drift_p95: float
    drift_max: float
    recolour_cells: float
    desat_cells: float
    flicker_series: tuple[float, ...]
    drift_series: tuple[float, ...]
    # T127: when a blade box is known (guide wrist track), smear cells split
    # into the blade region (fast swing / dissolve around the weapon hand)
    # and everything else (body/face). None when no box was given.
    smear_cells_blade: int | None = None
    smear_cells_body: int | None = None
    # T132 texture noise: textured-pixel fraction of the locked still inside
    # the fitted body region, and the per-frame ratio to it (p95 and max).
    # None when no texture box was given. Near 1.0 = the take's line-art
    # texture matches the still; far above = uncollapsed stipple ("point
    # cloud" per the T131 diagnosis).
    texture_still: float | None = None
    texture_ratio_p95: float | None = None
    texture_ratio_max: float | None = None

    @property
    def motion_median(self) -> float | None:
        """Amount of motion: median frame-to-frame mean-LAB change.

        The same consecutive-frame series as flicker, read the other way:
        flicker gates defect variance on an accepted take; motion floors a
        take that barely moves and would pass flicker for the wrong reason.
        """
        return self.flicker_median

    def to_dict(self) -> dict[str, Any]:
        return {
            "frames": self.frames,
            "motion_median": self.motion_median,
            "flicker_median": self.flicker_median,
            "flicker_p95": self.flicker_p95,
            "flicker_max": self.flicker_max,
            "smeared": self.smeared,
            "smear_cells": self.smear_cells,
            "smear_cells_blade": self.smear_cells_blade,
            "smear_cells_body": self.smear_cells_body,
            "texture_still": self.texture_still,
            "texture_ratio_p95": self.texture_ratio_p95,
            "texture_ratio_max": self.texture_ratio_max,
            "drift_median": self.drift_median,
            "drift_p95": self.drift_p95,
            "drift_max": self.drift_max,
            "recolour_cells": self.recolour_cells,
            "desat_cells": self.desat_cells,
            "flicker_series": list(self.flicker_series),
            "drift_series": list(self.drift_series),
        }


def score_sampled(
    still: Path,
    frames: Sequence[Path],
    *,
    blade_box: tuple[float, float, float, float] | None = None,
    texture_box: tuple[float, float, float, float] | None = None,
) -> ClipScore:
    """Score already-sampled frames against the source still.

    Flicker is ``colour_drift`` between consecutive sampled frames; smear,
    drift, recolour, and desat use the stills functions on each frame against
    the still. Smear cells are the per-frame max, drift/recolour/desat are
    medians (p95 floor-rank for drift, as published). With ``blade_box``
    (left, top, right, bottom fractions), smear cells are also split into
    blade-region and body counts so a fast swing at the weapon hand does not
    hide a smeared face. With ``texture_box``, each frame's
    ``texture_energy`` inside the box is measured and reported as a ratio to
    the still's own energy on the same box (T132).
    """
    if not frames:
        raise ValueError("score_sampled needs at least one frame")
    flickers = [
        frame_metrics.colour_drift(frames[i], frames[i + 1]) for i in range(len(frames) - 1)
    ]
    smear_counts: list[int] = []
    blade_counts: list[int] = []
    body_counts: list[int] = []
    smear_flags: list[bool] = []
    drifts: list[float] = []
    recolours: list[int] = []
    desats: list[int] = []
    for frame in frames:
        cells = frame_metrics.soft_cells(still, frame)
        smear_counts.append(len(cells))
        if blade_box is not None:
            blade, body = split_smear_cells(cells, blade_box)
            blade_counts.append(len(blade))
            body_counts.append(len(body))
        smear_flags.append(frame_metrics.smeared(cells))
        drifts.append(frame_metrics.colour_drift(still, frame))
        recolours.append(len(frame_metrics.colour_patches(still, frame)))
        desats.append(len(frame_metrics.chroma_patches(still, frame)))
    texture_still: float | None = None
    texture_ratios: list[float] = []
    if texture_box is not None:
        from PIL import Image

        with Image.open(frames[0]) as probe:
            frame_size = probe.size
        # the still keeps its own resolution; the probe compares like with like
        texture_still = texture_energy(still, texture_box, size=frame_size)
        floor = max(texture_still, 1e-9)  # a flat synthetic still has no stipple
        texture_ratios = [texture_energy(frame, texture_box) / floor for frame in frames]
    return ClipScore(
        frames=len(frames),
        flicker_median=None if not flickers else float(statistics.median(flickers)),
        flicker_p95=None if not flickers else p95_floor(flickers),
        flicker_max=None if not flickers else max(flickers),
        smeared=any(smear_flags),
        smear_cells=max(smear_counts),
        smear_cells_blade=max(blade_counts) if blade_box is not None else None,
        smear_cells_body=max(body_counts) if blade_box is not None else None,
        drift_median=float(statistics.median(drifts)),
        drift_p95=p95_floor(drifts),
        drift_max=max(drifts),
        recolour_cells=float(statistics.median(recolours)),
        desat_cells=float(statistics.median(desats)),
        flicker_series=tuple(flickers),
        drift_series=tuple(drifts),
        texture_still=texture_still,
        texture_ratio_p95=p95_floor(texture_ratios) if texture_ratios else None,
        texture_ratio_max=max(texture_ratios) if texture_ratios else None,
    )


def texture_energy(
    path: Path,
    box: tuple[float, float, float, float],
    *,
    size: tuple[int, int] | None = None,
) -> float:
    """Stipple-pixel fraction inside ``box`` (picture fractions).

    A pixel counts as stippled when it is a local extremum along BOTH axes
    with amplitude at least ``TEXTURE_DELTA`` grey levels: both horizontal
    neighbours at least ``TEXTURE_DELTA`` above (or below) it, and both
    vertical neighbours likewise. That is exactly what a 2-3 px periodic
    stipple lattice does to every pixel, while cel line art is a monotonic
    ramp across its edge — an extremum along one axis at most. Flat fills
    qualify nowhere. The T131 "point cloud" is that lattice; this probe is
    built to catch it and ignore line art.

    ``size`` resizes the crop before measuring: the locked still is 864x1152
    while takes are 480x640, and a pixel-level probe must compare like with
    like (``score_sampled`` passes the first frame's size for the still).
    GPU-free, pure PIL.
    """
    crop = _grey_crop(path, box)
    if size is not None and crop.size != size:
        crop = crop.resize(size, Image.Resampling.BILINEAR)
    pixels = frame_metrics._pixels(crop)
    width, height = crop.size
    stippled = 0
    for y in range(1, height - 1):
        row = y * width
        for x in range(1, width - 1):
            value = pixels[row + x]
            osc_x = (
                pixels[row + x - 1] >= value + TEXTURE_DELTA
                and pixels[row + x + 1] >= value + TEXTURE_DELTA
            ) or (
                pixels[row + x - 1] <= value - TEXTURE_DELTA
                and pixels[row + x + 1] <= value - TEXTURE_DELTA
            )
            if not osc_x:
                continue
            osc_y = (
                pixels[row - width + x] >= value + TEXTURE_DELTA
                and pixels[row + width + x] >= value + TEXTURE_DELTA
            ) or (
                pixels[row - width + x] <= value - TEXTURE_DELTA
                and pixels[row + width + x] <= value - TEXTURE_DELTA
            )
            if osc_y:
                stippled += 1
    return stippled / ((width - 2) * (height - 2))


def flat_fill_hf(crop: Image.Image, reference: Image.Image | None = None, tol: int = 4) -> float:
    """High-frequency energy inside FLAT-FILL pixels (M2 recalibration, Q12 row 2).

    The flat-fill mask comes from the REFERENCE (the locked still or a clean
    frame): pixels whose 3x3 neighbourhood range is below ``tol`` — cel
    colour fills, skies, walls. The energy is the mean |frame pixel - 3x3
    median| over that mask: where the reference says "this should be flat",
    any residual (compression noise, uncollapsed-latent stipple, the T131
    point cloud) is pure artefact — real line art never lands on the mask.
    When ``reference`` is None the crop itself defines the mask (single-image
    mode). Complement to ``texture_energy``: the stipple probe catches
    lattice extrema anywhere, this one catches whatever pollutes smooth fills
    relative to what the art should look like.
    """
    from pipeline.src.assets.images import frame_metrics as fm

    ref = reference if reference is not None else crop
    ref_pixels = fm._pixels(ref)
    pixels = fm._pixels(crop)
    width, height = crop.size
    flat = bytearray(width * height)
    n_flat = 0
    for y in range(1, height - 1):
        row = y * width
        for x in range(1, width - 1):
            i = row + x
            lo = hi = ref_pixels[i]
            for dy in (-width, 0, width):
                for dx in (-1, 0, 1):
                    v = ref_pixels[i + dy + dx]
                    if v < lo:
                        lo = v
                    elif v > hi:
                        hi = v
            if hi - lo < tol:
                flat[i] = 1
                n_flat += 1
    if n_flat == 0:
        return 0.0
    total = 0.0
    for y in range(1, height - 1):
        row = y * width
        for x in range(1, width - 1):
            i = row + x
            if not flat[i]:
                continue
            neighbourhood = [pixels[i + dy + dx] for dy in (-width, 0, width) for dx in (-1, 0, 1)]
            neighbourhood.sort()
            total += abs(pixels[i] - neighbourhood[4])
    return total / n_flat


def temporal_hf(
    paths: Sequence[Path],
    box: tuple[float, float, float, float],
    *,
    reference: Path | None = None,
    size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Per-frame flat-fill HF energy series for decoded frames + its variance.

    The variance over time is the M2 signal: a clean clip holds steady, a
    stipple burst (the T131 point cloud) spikes the flat-fill energy on the
    frames it touches. ``reference`` (the locked still) defines the flat-fill
    mask; when None each frame defines its own. ``paths`` are decoded PNG
    frame files; ``box`` is in picture fractions like ``texture_energy``.
    """
    series = []
    ref_crop = _grey_crop(Path(reference), box) if reference is not None else None
    if ref_crop is not None and size is not None and ref_crop.size != size:
        ref_crop = ref_crop.resize(size, Image.Resampling.BILINEAR)
    for path in paths:
        crop = _grey_crop(Path(path), box)
        if size is not None and crop.size != size:
            crop = crop.resize(size, Image.Resampling.BILINEAR)
        series.append(round(flat_fill_hf(crop, ref_crop), 3))
    return {
        "series": series,
        "mean": round(statistics.fmean(series), 3) if series else 0.0,
        "max": max(series) if series else 0.0,
        "variance": round(statistics.pvariance(series), 4) if len(series) > 1 else 0.0,
    }


def body_box_from_joints(
    joints_path: Path = DEFAULT_TEXTURE_JOINTS,
    *,
    pad: float = 0.06,
) -> tuple[float, float, float, float]:
    """Padded picture-fraction box around every joint in an rp-still-joints@1 file.

    This is the "fitted body region" the texture probe measures: it tracks
    the figure, so background motion and border noise stay outside the box.
    """
    raw = json.loads(joints_path.read_text(encoding="utf-8"))
    if raw.get("format") != "rp-still-joints@1" or not isinstance(raw.get("joints"), dict):
        raise ValueError(f"{joints_path}: not an rp-still-joints@1 file")
    xs = [float(xy[0]) for xy in raw["joints"].values()]
    ys = [float(xy[1]) for xy in raw["joints"].values()]
    if not xs:
        raise ValueError(f"{joints_path}: no joints")
    return (
        max(0.0, min(xs) - pad),
        max(0.0, min(ys) - pad),
        min(1.0, max(xs) + pad),
        min(1.0, max(ys) + pad),
    )


def split_smear_cells(
    cells: Sequence[tuple[int, int]],
    blade_box: tuple[float, float, float, float],
    grid: tuple[int, int] = (12, 16),
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Partition flagged smear cells into the blade region and the rest.

    The box is picture fractions; a cell counts as blade when it touches the
    box, same semantics as ``frame_metrics.soft_cells``' ``region``.
    """
    blade: list[tuple[int, int]] = []
    body: list[tuple[int, int]] = []
    for gx, gy in cells:
        inside = (
            (gx + 1) / grid[0] > blade_box[0]
            and gx / grid[0] < blade_box[2]
            and (gy + 1) / grid[1] > blade_box[1]
            and gy / grid[1] < blade_box[3]
        )
        (blade if inside else body).append((gx, gy))
    return blade, body


def blade_box_from_wrists(
    wrist_track: Sequence[Sequence[float]],
    *,
    pad: float = 0.10,
) -> tuple[float, float, float, float]:
    """Fraction box around the weapon-hand track, padded on every side."""
    if not wrist_track:
        raise ValueError("wrist track is empty")
    xs = [float(p[0]) for p in wrist_track]
    ys = [float(p[1]) for p in wrist_track]
    return (
        max(0.0, min(xs) - pad),
        max(0.0, min(ys) - pad),
        min(1.0, max(xs) + pad),
        min(1.0, max(ys) + pad),
    )


def blade_box_from_guide(
    guide: Path,
    *,
    pad: float = 0.10,
) -> tuple[float, float, float, float] | None:
    """Blade box from a ``guide.json`` wrist track; None when absent."""
    raw = json.loads(guide.read_text(encoding="utf-8"))
    track = raw.get("wrist_track", {}).get("Rwr") if isinstance(raw, dict) else None
    if not track:
        return None
    return blade_box_from_wrists(track, pad=pad)


@dataclass(frozen=True)
class PropProbe:
    """Foreground-extent and edge-energy track inside one picture-fraction box."""

    box: tuple[float, float, float, float]
    extent_series: tuple[float, ...]
    edge_series: tuple[float, ...]

    @staticmethod
    def _consecutive_deltas(series: Sequence[float]) -> list[float]:
        return [abs(b - a) for a, b in itertools.pairwise(series)]

    @property
    def extent_span(self) -> float:
        """Max minus min foreground fraction across the sampled frames."""
        return max(self.extent_series) - min(self.extent_series)

    @property
    def extent_net(self) -> float:
        """First-to-last change; a steadily growing prop drifts this monotonically."""
        return self.extent_series[-1] - self.extent_series[0]

    @property
    def mean_extent_step(self) -> float:
        """Mean frame-to-frame |Δ| extent; motion in the box shows up here."""
        deltas = self._consecutive_deltas(self.extent_series)
        return sum(deltas) / len(deltas) if deltas else 0.0

    @property
    def changing_extent(self) -> bool:
        """Cheap review trigger: extent span or net drift past arbitrary cutoffs."""
        return self.extent_span > 0.15 or abs(self.extent_net) > 0.10

    def to_dict(self) -> dict[str, Any]:
        return {
            "box": list(self.box),
            "extent_series": list(self.extent_series),
            "edge_series": list(self.edge_series),
            "extent_span": self.extent_span,
            "extent_net": self.extent_net,
            "mean_extent_step": self.mean_extent_step,
            "changing_extent": self.changing_extent,
        }


def _grey_crop(frame: Path, box: tuple[float, float, float, float]):
    from PIL import Image

    with Image.open(frame) as image:
        grey = image.convert("L")
        width, height = grey.size
        left = max(0, min(width - 1, int(box[0] * width)))
        top = max(0, min(height - 1, int(box[1] * height)))
        right = max(left + 1, min(width, int(box[2] * width)))
        bottom = max(top + 1, min(height, int(box[3] * height)))
        return grey.crop((left, top, right, bottom))


def probe_prop(frames: Sequence[Path], box: tuple[float, float, float, float]) -> PropProbe:
    """Track foreground extent and edge energy inside ``box`` (picture fractions).

    Foreground is grey levels at least ``EXTENT_BG_DELTA`` from the crop's
    border median; edge energy is the mean absolute forward difference. Both
    are cheap and motion-agnostic, which is also their weakness — see the
    module docstring.
    """
    if len(box) != 4 or not all(0.0 <= part <= 1.0 for part in box):
        raise ValueError(f"probe box must be four fractions in [0, 1], got {box!r}")
    if not frames:
        raise ValueError("probe_prop needs at least one frame")
    box4 = (box[0], box[1], box[2], box[3])
    extents: list[float] = []
    edges: list[float] = []
    for frame in frames:
        crop = _grey_crop(frame, box4)
        pixels = frame_metrics._pixels(crop)
        width, height = crop.size
        border = [pixels[y * width + x] for y in range(height) for x in (0, width - 1)]
        border += [pixels[y * width + x] for y in (0, height - 1) for x in range(width)]
        background = statistics.median(border)
        foreground = [p for p in pixels if abs(p - background) >= EXTENT_BG_DELTA]
        extents.append(len(foreground) / len(pixels))
        total = 0
        for y in range(height - 1):
            row = y * width
            for x in range(width - 1):
                value = pixels[row + x]
                total += abs(value - pixels[row + x + 1]) + abs(value - pixels[row + width + x])
        edges.append(total / (2 * width * height))
    return PropProbe(box=box4, extent_series=tuple(extents), edge_series=tuple(edges))


@dataclass(frozen=True)
class MotionTrack:
    """Start-pose-referenced change track: an intent/progress proxy (T102).

    Each sampled frame is compared to the first sampled frame (the start
    pose); ``changed_fraction`` is the share of pixels at least
    ``EXTENT_BG_DELTA`` grey levels away. It answers three review questions
    without object detection: how much of the picture the motion committed
    (travel), whether the end pose returns to the start (loop closure), and
    whether the take settles at the end (hold). It cannot say what moved —
    the dagger alone and the whole body both change pixels — and it cannot
    say whether she "attacks": no intent, and no depth ("toward the viewer"
    is not visible in a 2D clip). Values are sampling-dependent; compare
    only numbers taken at the same fps and frame cap.
    """

    changed_series: tuple[float, ...]  # fraction of pixels changed vs the first frame

    @property
    def travel(self) -> float:
        """Max changed fraction vs the start pose: start-to-peak displacement."""
        return max(self.changed_series)

    @property
    def peak_index(self) -> int:
        """Index of the frame most changed from the first (the committed pose)."""
        return max(range(len(self.changed_series)), key=lambda i: self.changed_series[i])

    @property
    def peak_fraction(self) -> float:
        """Where in the clip the peak happens, 0-1 (0.5 = mid-clip)."""
        if len(self.changed_series) < 2:
            return 0.0
        return self.peak_index / (len(self.changed_series) - 1)

    @property
    def loop_gap(self) -> float:
        """Changed fraction in the last frame: loop closure (0 = back at start)."""
        return self.changed_series[-1]

    @property
    def closes_loop(self) -> bool:
        """Heuristic: the take returns near the start pose and really moved."""
        return self.travel >= 0.05 and self.loop_gap <= 0.4 * self.travel

    @property
    def hold_step(self) -> float:
        """Mean frame-to-frame changed-fraction step over the final 20%.

        Near zero means the take stops changing at the end (held end pose or
        a settled loop); high means it is still travelling when it cuts.
        """
        count = max(2, len(self.changed_series) // 5)
        tail = self.changed_series[-count:]
        steps = [abs(b - a) for a, b in itertools.pairwise(tail)]
        return sum(steps) / len(steps) if steps else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "changed_series": list(self.changed_series),
            "travel": self.travel,
            "loop_gap": self.loop_gap,
            "closes_loop": self.closes_loop,
            "hold_step": self.hold_step,
            "peak_fraction": self.peak_fraction,
        }


def track_motion(frames: Sequence[Path]) -> MotionTrack:
    """Changed-pixel fraction of each frame vs the first frame.

    The first sampled frame is the start pose (I2V/FLF takes start on the
    source still), so the series begins at exactly 0.0. GPU-free; values are
    only comparable to other tracks taken at the same sampling.
    """
    from PIL import Image

    if not frames:
        raise ValueError("track_motion needs at least one frame")
    reference: list[int] | None = None
    size: tuple[int, int] = (0, 0)
    changed: list[float] = []
    for frame in frames:
        with Image.open(frame) as image:
            grey = image.convert("L")
            size = grey.size
            pixels = frame_metrics._pixels(grey)
        if reference is None:
            reference = pixels
            changed.append(0.0)
            continue
        width, height = size
        different = sum(
            1 for i in range(width * height) if abs(pixels[i] - reference[i]) >= EXTENT_BG_DELTA
        )
        changed.append(different / (width * height))
    return MotionTrack(changed_series=tuple(changed))


def evaluate_proposed(score: ClipScore, *, action: bool = False) -> list[str]:
    """Verdict lines against the thresholds.md §3 proposal (not owner-approved).

    With ``action=True`` the drift line uses ``PROPOSED_ACTION_DRIFT_BAND``
    (T102, whole-body beats) instead of the near-still band; every other
    verdict is unchanged.
    """
    lines: list[str] = []
    if score.flicker_median is not None:
        med_ok = score.flicker_median <= PROPOSED_FLICKER_MEDIAN
        lines.append(
            f"proposed gate flicker median {score.flicker_median:.2f} "
            f"{'<=' if med_ok else '>'} {PROPOSED_FLICKER_MEDIAN:g}  {'pass' if med_ok else 'FAIL'}"
        )
    if score.motion_median is not None:
        moving = score.motion_median >= PROPOSED_MOTION_FLOOR
        lines.append(
            f"proposed floor motion {score.motion_median:.2f} "
            f"{'>=' if moving else '<'} {PROPOSED_MOTION_FLOOR:g}  "
            f"{'pass' if moving else 'STATIC — barely moves, flicker pass is meaningless'}"
        )
    if score.flicker_p95 is not None:
        p95_ok = score.flicker_p95 <= PROPOSED_FLICKER_P95
        lines.append(
            f"proposed gate flicker p95 {score.flicker_p95:.2f} "
            f"{'<=' if p95_ok else '>'} {PROPOSED_FLICKER_P95:g}  {'pass' if p95_ok else 'FAIL'}"
        )
    smear_ok = not score.smeared
    lines.append(f"proposed gate smeared {score.smeared}  {'pass' if smear_ok else 'FAIL'}")
    cells_ok = score.smear_cells <= PROPOSED_SMEAR_CELLS
    lines.append(
        f"proposed gate smear cells {score.smear_cells} "
        f"{'<=' if cells_ok else '>'} {PROPOSED_SMEAR_CELLS}  {'pass' if cells_ok else 'FAIL'}"
    )
    if score.texture_ratio_p95 is not None:
        tex_ok = score.texture_ratio_p95 <= PROPOSED_TEXTURE_RATIO
        lines.append(
            f"proposed gate texture ratio p95 {score.texture_ratio_p95:.2f} "
            f"{'<=' if tex_ok else '>'} {PROPOSED_TEXTURE_RATIO:g}  "
            f"{'pass' if tex_ok else 'FAIL — point-cloud stipple'}"
        )
    low, high = PROPOSED_ACTION_DRIFT_BAND if action else PROPOSED_DRIFT_BAND
    label = "action drift" if action else "advisory drift"
    if score.drift_median < low:
        lines.append(f"{label} {score.drift_median:.2f} under band {low:g}-{high:g} — human look")
    elif score.drift_median > high:
        lines.append(f"{label} {score.drift_median:.2f} over band {low:g}-{high:g} — human look")
    else:
        lines.append(f"{label} {score.drift_median:.2f} in band {low:g}-{high:g}")
    return lines


def format_report(
    name: str,
    score: ClipScore,
    probes: Sequence[PropProbe] = (),
    *,
    proposed: bool = True,
    action: bool = False,
    track: MotionTrack | None = None,
) -> str:
    """The thresholds.md columns for one take, one block per probe."""
    flicker = (
        f"flicker med={score.flicker_median:.2f} p95={score.flicker_p95:.2f} "
        f"max={score.flicker_max:.2f}"
        if score.flicker_median is not None
        else "flicker (single frame)"
    )
    motion = (
        f"motion med={score.motion_median:.2f} (floor {PROPOSED_MOTION_FLOOR:g} proposed)"
        if score.motion_median is not None
        else "motion (single frame)"
    )
    lines = [
        f"== {name}  frames={score.frames}",
        f"  {flicker}",
        f"  {motion}",
        f"  smeared={score.smeared}  smear_cells={score.smear_cells}",
        f"  drift med={score.drift_median:.2f} p95={score.drift_p95:.2f} max={score.drift_max:.2f}",
        f"  recolour med={score.recolour_cells:.0f}  desat med={score.desat_cells:.0f}",
    ]
    if score.smear_cells_blade is not None:
        lines.append(f"  smear cells blade={score.smear_cells_blade} body={score.smear_cells_body}")
    if score.texture_ratio_p95 is not None:
        lines.append(
            f"  texture body-region: still={score.texture_still:.3f} "
            f"ratio p95={score.texture_ratio_p95:.2f} max={score.texture_ratio_max:.2f} "
            f"(gate {PROPOSED_TEXTURE_RATIO:g} proposed)"
        )
    if proposed:
        lines.extend(f"  {line}" for line in evaluate_proposed(score, action=action))
    if track is not None:
        lines.append(
            f"  progress travel={track.travel:.3f} loop={track.loop_gap:.3f} "
            f"hold={track.hold_step:.4f} peak@{track.peak_fraction:.0%} "
            f"changed-pixel fraction vs first frame; cannot read intent or depth"
        )
    for probe in probes:
        lines.append(
            f"  probe {probe.box}: extent net={probe.extent_net:+.3f} "
            f"span={probe.extent_span:.3f} step={probe.mean_extent_step:.3f} "
            f"{'CHANGING — inspect' if probe.changing_extent else 'steady'}"
        )
    return "\n".join(lines)


def score_take_tracked(
    ogv: Path,
    still: Path,
    *,
    fps: float = NET_FPS,
    max_frames: int = NET_MAX_FRAMES,
    probe_boxes: Sequence[tuple[float, float, float, float]] = (),
    blade_box: tuple[float, float, float, float] | None = None,
    texture_box: tuple[float, float, float, float] | None = None,
    texture_auto: bool = True,
) -> tuple[ClipScore, list[PropProbe], MotionTrack]:
    """Sample ``ogv`` once; score it, probe boxes, and the centroid track.

    With ``texture_auto`` (default) and no explicit ``texture_box``, the
    texture probe's body region is derived only when ``still`` is the still
    the fitted joints belong to (name match against the joints' recorded
    source) — the box tracks that figure, so applying it to another cell's
    still would measure the wrong region. Other stills need an explicit
    ``--texture-box``.
    """
    if not ogv.is_file():
        raise FileNotFoundError(f"take not found: {ogv}")
    if not still.is_file():
        raise FileNotFoundError(f"source still not found: {still}")
    if texture_box is None and texture_auto:
        texture_box = _auto_texture_box(still)
    with tempfile.TemporaryDirectory() as raw:
        frames = clip_sheet.sample_ogv(ogv, Path(raw), fps=fps, max_frames=max_frames)
        score = score_sampled(still, frames, blade_box=blade_box, texture_box=texture_box)
        probes = [probe_prop(frames, box) for box in probe_boxes]
        track = track_motion(frames)
    return score, probes, track


def _auto_texture_box(still: Path) -> tuple[float, float, float, float] | None:
    """Fitted body box for the still the default joints belong to, else None.

    The joints' recorded source is a repo-relative path; only the file name
    is compared so any checkout's copy of the lock still matches. A still
    with another name gets no box: the fitted region would cover whatever
    happens to sit there in a different picture.
    """
    try:
        raw = json.loads(DEFAULT_TEXTURE_JOINTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    source = raw.get("source")
    if not isinstance(source, str) or Path(source).name != still.name:
        return None
    return body_box_from_joints(DEFAULT_TEXTURE_JOINTS)


def score_take(
    ogv: Path,
    still: Path,
    *,
    fps: float = NET_FPS,
    max_frames: int = NET_MAX_FRAMES,
    probe_boxes: Sequence[tuple[float, float, float, float]] = (),
    texture_box: tuple[float, float, float, float] | None = None,
    texture_auto: bool = True,
) -> tuple[ClipScore, list[PropProbe]]:
    """Score ``ogv`` against ``still``. GPU-free."""
    score, probes, _ = score_take_tracked(
        ogv,
        still,
        fps=fps,
        max_frames=max_frames,
        probe_boxes=probe_boxes,
        texture_box=texture_box,
        texture_auto=texture_auto,
    )
    return score, probes


def _box(text: str) -> tuple[float, float, float, float]:
    parts = [float(part) for part in text.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("box is left,top,right,bottom fractions")
    return (parts[0], parts[1], parts[2], parts[3])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("ogv", type=Path, help="engine .ogv take to score")
    parser.add_argument(
        "--still", type=Path, required=True, help="source still (the sheet's still)"
    )
    parser.add_argument(
        "--fps", type=float, default=None, help="sampling fps (default 2, or 12 with --final)"
    )
    parser.add_argument(
        "--max-frames", type=int, default=None, help="sample cap (default 13, or 240 with --final)"
    )
    parser.add_argument(
        "--final",
        action="store_true",
        help="pre-eye pass sampling at 12 fps (thresholds.md §4); overrides --fps/--max-frames",
    )
    parser.add_argument(
        "--probe-box",
        type=_box,
        action="append",
        default=[],
        metavar="L,T,R,B",
        help="prop-stability probe box as picture fractions (repeatable)",
    )
    parser.add_argument("--json", type=Path, default=None, help="also write the score as JSON")
    parser.add_argument(
        "--no-proposed",
        action="store_true",
        help="skip the proposed-gate verdict lines (values are not owner-approved)",
    )
    parser.add_argument(
        "--action",
        action="store_true",
        help="score a whole-body action beat: drift verdicts use the T102 action band",
    )
    parser.add_argument(
        "--motion-track",
        action="store_true",
        help="also print the T102 centroid track (travel/loop/hold progress proxy)",
    )
    parser.add_argument(
        "--guide",
        type=Path,
        default=None,
        help="guide.json with a wrist track: split smear cells into blade vs body",
    )
    parser.add_argument(
        "--blade-box",
        type=_box,
        default=None,
        metavar="L,T,R,B",
        help="blade region as picture fractions (overrides --guide)",
    )
    parser.add_argument(
        "--texture-box",
        type=_box,
        default=None,
        metavar="L,T,R,B",
        help="texture-probe body region as picture fractions (default: the still joints)",
    )
    parser.add_argument(
        "--no-texture",
        action="store_true",
        help="skip the T132 texture-noise probe",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    fps = args.fps
    max_frames = args.max_frames
    if args.final:
        fps = fps if fps is not None else FINAL_FPS
        max_frames = max_frames if max_frames is not None else FINAL_MAX_FRAMES
    fps = NET_FPS if fps is None else fps
    max_frames = NET_MAX_FRAMES if max_frames is None else max_frames

    blade_box = args.blade_box
    if blade_box is None and args.guide is not None:
        try:
            blade_box = blade_box_from_guide(args.guide)
        except (OSError, ValueError) as exc:
            print(f"clip_metrics: {exc}", file=sys.stderr)
            return 2
        if blade_box is None:
            print(f"clip_metrics: {args.guide} has no wrist_track.Rwr", file=sys.stderr)
            return 2
    try:
        score, probes, track = score_take_tracked(
            args.ogv,
            args.still,
            fps=fps,
            max_frames=max_frames,
            probe_boxes=args.probe_box,
            blade_box=blade_box,
            texture_box=args.texture_box,
            texture_auto=not args.no_texture,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"clip_metrics: {exc}", file=sys.stderr)
        return 2
    print(
        format_report(
            str(args.ogv),
            score,
            probes,
            proposed=not args.no_proposed,
            action=args.action,
            track=track if args.motion_track else None,
        )
    )
    if args.json is not None:
        payload: dict[str, Any] = {
            "ogv": str(args.ogv),
            "still": str(args.still),
            "fps": fps,
            "max_frames": max_frames,
            "score": score.to_dict(),
            "probes": [probe.to_dict() for probe in probes],
        }
        if args.motion_track:
            payload["motion_track"] = track.to_dict()
        args.json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
