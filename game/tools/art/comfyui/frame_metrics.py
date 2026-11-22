"""Stills colour and detail checks, shared with clip scoring (#133).

`character_sheet.py` re-exports these names so a stills render calls the same
functions a clip compare does. Defaults stay as they were: moving the code
must not change a stills regress result.

Clip flicker is the mean CIELAB difference between consecutive sampled frames
on the same 27x36 grid as `colour_drift` (`docs/planning/roadmap-proposals/thresholds.md`).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


def _pixels(image):
    """Pixel values of a PIL image (getdata is deprecated from Pillow 13)."""
    getter = getattr(image, "get_flattened_data", None) or image.getdata
    return list(getter())


def _lab_cells(path, grid):
    """CIELAB values (L 0-255, a, b) of the image reduced to a coarse grid, row by row."""
    from PIL import Image, ImageCms

    to_lab = ImageCms.buildTransformFromOpenProfiles(
        ImageCms.createProfile("sRGB"), ImageCms.createProfile("LAB"), "RGB", "LAB"
    )
    image = Image.open(path).convert("RGB").resize(grid, Image.Resampling.BOX)
    lab = ImageCms.applyTransform(image, to_lab)
    assert lab is not None  # only None when applyTransform is given an in-place target
    return _pixels(lab)


def colour_cells(lock_path, render_path, grid=(27, 36)):
    """CIELAB difference per cell of a coarse grid, as {(column, row): difference}."""
    pairs = zip(_lab_cells(lock_path, grid), _lab_cells(render_path, grid), strict=True)
    diffs = [
        (((a[0] - b[0]) * 100 / 255) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
        for a, b in pairs
    ]
    return {(i % grid[0], i // grid[0]): d for i, d in enumerate(diffs)}


def colour_drift(lock_path, render_path, ignore=None):
    """Mean CIELAB difference between two images over a coarse 27x36 grid.

    `ignore` (boxes as for `colour_patches`) leaves those cells out of the mean.
    """
    cells = colour_cells(lock_path, render_path)
    kept = [d for cell, d in cells.items() if not _ignored(cell, (27, 36), ignore)]
    diffs = kept or list(cells.values())
    return sum(diffs) / len(diffs)


def _ignored(cell, grid, ignore):
    """Whether a grid cell touches one of the boxes (picture fractions) that may change."""
    if ignore and isinstance(ignore[0], int | float):
        ignore = [ignore]
    return any(
        (cell[0] + 1) / grid[0] > box[0]
        and cell[0] / grid[0] < box[2]
        and (cell[1] + 1) / grid[1] > box[1]
        and cell[1] / grid[1] < box[3]
        for box in ignore or []
    )


def _solid_blocks(cells):
    """The cells that belong to a solid 2x2 block of `cells`, sorted."""
    cells = set(cells)
    blocks = [{(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)} for x, y in cells]
    return sorted(set().union(*(b for b in blocks if b <= cells)))


def colour_patches(lock_path, render_path, threshold=15.0, ignore=None, grid=(27, 36)):
    """Cells of a solid 2x2 block whose colour moved more than `threshold` from the lock.

    The mean drift hides a recoloured prop (a flask); a block this large and this far
    off is a real recolour. `ignore` is one box or a list of boxes (left, top, right, bottom
    as picture fractions) that are meant to change, such as the repainted arm of a pose.
    """
    far = [
        cell
        for cell, d in colour_cells(lock_path, render_path, grid).items()
        if d > threshold and not _ignored(cell, grid, ignore)
    ]
    return _solid_blocks(far)


def chroma_patches(lock_path, render_path, floor=30.0, ratio=0.6, ignore=None, grid=(54, 72)):
    """Cells of a solid 2x2 block where a vivid colour lost its saturation.

    Boots going from deep red to muted brown keep their hue and barely move in overall
    CIELAB distance, so `colour_patches` misses them. Here a cell counts when the lock's
    chroma is at least `floor` and the render keeps under `ratio` of it, on a finer grid.
    `ignore` is as for `colour_patches`.

    `ratio` 0.6 is the measured separator (#131, 2026-11-22). The rejected boss-2
    `defeated` seed 7 boot fade forms a solid block at 0.565 of lock chroma, so it
    fails at 0.6 and would pass at 0.55. No kept file in the 2026-11-21-final roster
    forms a block under 0.6; the closest kept row is character-3 `defeated` seed 7
    at 0.611. Raising the ratio to 0.65 would fail the kept boss-2 `smile` seed 7
    (block 0.632). The ratio stays 0.6. See `docs/design/image_gen/comfyui-sheets.md`.
    """
    lock, render = _lab_cells(lock_path, grid), _lab_cells(render_path, grid)
    lost = []
    for i, (a, b) in enumerate(zip(lock, render, strict=True)):
        before = math.hypot(a[1] - 128, a[2] - 128)
        after = math.hypot(b[1] - 128, b[2] - 128)
        cell = (i % grid[0], i // grid[0])
        if before >= floor and after < ratio * before and not _ignored(cell, grid, ignore):
            lost.append(cell)
    return _solid_blocks(lost)


def soft_cells(lock_path, render_path, grid=(12, 16), ratio=0.3, floor=1.5, region=None):
    """Cells of a coarse grid where the render has lost most of the lock's fine detail.

    The colour drift averages over the whole picture, so a smeared face scores like a good
    render. Here each cell's detail (mean absolute neighbour difference in grey) is compared
    with the same cell of the lock; a cell counts when the lock had detail (above `floor`)
    and the render kept under `ratio` of it. Returns the flagged (column, row) cells.
    `region` (left, top, right, bottom as picture fractions) limits the check to cells that
    touch it, so props elsewhere that the refine pass redraws more cleanly are not flagged.
    """
    from PIL import Image

    size = (grid[0] * 24, grid[1] * 24)

    def detail(path):
        grey = Image.open(path).convert("L").resize(size, Image.Resampling.BOX)
        pixels = _pixels(grey)
        w, h = size
        cw, ch = w // grid[0], h // grid[1]
        out = {}
        for gy in range(grid[1]):
            for gx in range(grid[0]):
                total = 0
                for y in range(gy * ch, (gy + 1) * ch - 1):
                    row = y * w
                    for x in range(gx * cw, (gx + 1) * cw - 1):
                        v = pixels[row + x]
                        total += abs(v - pixels[row + x + 1]) + abs(v - pixels[row + w + x])
                out[(gx, gy)] = total / (cw * ch)
        return out

    lock, render = detail(lock_path), detail(render_path)

    def inside(cell):
        if region is None:
            return True
        gx, gy = cell
        return (
            (gx + 1) / grid[0] > region[0]
            and gx / grid[0] < region[2]
            and (gy + 1) / grid[1] > region[1]
            and gy / grid[1] < region[3]
        )

    return [c for c, d in lock.items() if d >= floor and render[c] < ratio * d and inside(c)]


def smeared(cells):
    """True when the flagged cells include a solid 2x2 block: a lost patch, not scattered noise."""
    flagged = set(cells)
    return any({(x + 1, y), (x, y + 1), (x + 1, y + 1)} <= flagged for x, y in flagged)


def percentile(values: Sequence[float], pct: float) -> float:
    """Linear percentile. Rank is ``(n - 1) * pct / 100`` between sorted samples."""
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile needs at least one value")
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (len(ordered) - 1) * pct / 100.0
    lo = int(rank)
    hi = min(lo + 1, len(ordered) - 1)
    frac = rank - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


@dataclass(frozen=True)
class FrameScore:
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


def score_frames(still: Path, frames: Sequence[Path]) -> FrameScore:
    """Score sampled frames of one take against `still`.

    Flicker is `colour_drift` between consecutive frames (no pair when a take has
    one frame). Smear, drift, recolour, and desat use the stills functions on each
    frame against `still`: smear cells are the max, drift is median/p95/max, and
    recolour and desat cell counts are the median.
    """
    if not frames:
        raise ValueError("score_frames needs at least one frame")
    flickers = [colour_drift(frames[i], frames[i + 1]) for i in range(len(frames) - 1)]
    smear_flags: list[bool] = []
    smear_counts: list[int] = []
    drifts: list[float] = []
    recolours: list[int] = []
    desats: list[int] = []
    for frame in frames:
        cells = soft_cells(still, frame)
        smear_counts.append(len(cells))
        smear_flags.append(smeared(cells))
        drifts.append(colour_drift(still, frame))
        recolours.append(len(colour_patches(still, frame)))
        desats.append(len(chroma_patches(still, frame)))
    return FrameScore(
        frames=len(frames),
        flicker_median=None if not flickers else float(statistics.median(flickers)),
        flicker_p95=None if not flickers else percentile(flickers, 95),
        flicker_max=None if not flickers else max(flickers),
        smeared=any(smear_flags),
        smear_cells=max(smear_counts),
        drift_median=float(statistics.median(drifts)),
        drift_p95=percentile(drifts, 95),
        drift_max=max(drifts),
        recolour_cells=float(statistics.median(recolours)),
        desat_cells=float(statistics.median(desats)),
    )
