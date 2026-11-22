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

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))

import clip_sheet  # noqa: E402
import frame_metrics  # noqa: E402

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

EXTENT_BG_DELTA = 24  # grey levels from the border median that count as foreground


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
            "drift_median": self.drift_median,
            "drift_p95": self.drift_p95,
            "drift_max": self.drift_max,
            "recolour_cells": self.recolour_cells,
            "desat_cells": self.desat_cells,
            "flicker_series": list(self.flicker_series),
            "drift_series": list(self.drift_series),
        }


def score_sampled(still: Path, frames: Sequence[Path]) -> ClipScore:
    """Score already-sampled frames against the source still.

    Flicker is ``colour_drift`` between consecutive sampled frames; smear,
    drift, recolour, and desat use the stills functions on each frame against
    the still. Smear cells are the per-frame max, drift/recolour/desat are
    medians (p95 floor-rank for drift, as published).
    """
    if not frames:
        raise ValueError("score_sampled needs at least one frame")
    flickers = [
        frame_metrics.colour_drift(frames[i], frames[i + 1]) for i in range(len(frames) - 1)
    ]
    smear_counts: list[int] = []
    smear_flags: list[bool] = []
    drifts: list[float] = []
    recolours: list[int] = []
    desats: list[int] = []
    for frame in frames:
        cells = frame_metrics.soft_cells(still, frame)
        smear_counts.append(len(cells))
        smear_flags.append(frame_metrics.smeared(cells))
        drifts.append(frame_metrics.colour_drift(still, frame))
        recolours.append(len(frame_metrics.colour_patches(still, frame)))
        desats.append(len(frame_metrics.chroma_patches(still, frame)))
    return ClipScore(
        frames=len(frames),
        flicker_median=None if not flickers else float(statistics.median(flickers)),
        flicker_p95=None if not flickers else p95_floor(flickers),
        flicker_max=None if not flickers else max(flickers),
        smeared=any(smear_flags),
        smear_cells=max(smear_counts),
        drift_median=float(statistics.median(drifts)),
        drift_p95=p95_floor(drifts),
        drift_max=max(drifts),
        recolour_cells=float(statistics.median(recolours)),
        desat_cells=float(statistics.median(desats)),
        flicker_series=tuple(flickers),
        drift_series=tuple(drifts),
    )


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


def evaluate_proposed(score: ClipScore) -> list[str]:
    """Verdict lines against the thresholds.md §3 proposal (not owner-approved)."""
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
    low, high = PROPOSED_DRIFT_BAND
    if score.drift_median < low:
        lines.append(
            f"advisory drift {score.drift_median:.2f} under band {low:g}-{high:g} — human look"
        )
    elif score.drift_median > high:
        lines.append(
            f"advisory drift {score.drift_median:.2f} over band {low:g}-{high:g} — human look"
        )
    else:
        lines.append(f"advisory drift {score.drift_median:.2f} in band {low:g}-{high:g}")
    return lines


def format_report(
    name: str,
    score: ClipScore,
    probes: Sequence[PropProbe] = (),
    *,
    proposed: bool = True,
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
    if proposed:
        lines.extend(f"  {line}" for line in evaluate_proposed(score))
    for probe in probes:
        lines.append(
            f"  probe {probe.box}: extent net={probe.extent_net:+.3f} "
            f"span={probe.extent_span:.3f} step={probe.mean_extent_step:.3f} "
            f"{'CHANGING — inspect' if probe.changing_extent else 'steady'}"
        )
    return "\n".join(lines)


def score_take(
    ogv: Path,
    still: Path,
    *,
    fps: float = NET_FPS,
    max_frames: int = NET_MAX_FRAMES,
    probe_boxes: Sequence[tuple[float, float, float, float]] = (),
) -> tuple[ClipScore, list[PropProbe]]:
    """Sample ``ogv`` with ffmpeg and score it against ``still``. GPU-free."""
    if not ogv.is_file():
        raise FileNotFoundError(f"take not found: {ogv}")
    if not still.is_file():
        raise FileNotFoundError(f"source still not found: {still}")
    with tempfile.TemporaryDirectory() as raw:
        frames = clip_sheet.sample_ogv(ogv, Path(raw), fps=fps, max_frames=max_frames)
        score = score_sampled(still, frames)
        probes = [probe_prop(frames, box) for box in probe_boxes]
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
    args = parser.parse_args(list(argv) if argv is not None else None)

    fps = args.fps
    max_frames = args.max_frames
    if args.final:
        fps = fps if fps is not None else FINAL_FPS
        max_frames = max_frames if max_frames is not None else FINAL_MAX_FRAMES
    fps = NET_FPS if fps is None else fps
    max_frames = NET_MAX_FRAMES if max_frames is None else max_frames

    try:
        score, probes = score_take(
            args.ogv, args.still, fps=fps, max_frames=max_frames, probe_boxes=args.probe_box
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"clip_metrics: {exc}", file=sys.stderr)
        return 2
    print(format_report(str(args.ogv), score, probes, proposed=not args.no_proposed))
    if args.json is not None:
        payload: dict[str, Any] = {
            "ogv": str(args.ogv),
            "still": str(args.still),
            "fps": fps,
            "max_frames": max_frames,
            "score": score.to_dict(),
            "probes": [probe.to_dict() for probe in probes],
        }
        args.json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
