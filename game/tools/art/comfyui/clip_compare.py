#!/usr/bin/env python3
"""Side-by-side take comparison sheet (T95).

Takes N engine ``.ogv`` files and writes one PNG contact sheet: one row per
take, each row showing the same normalised sample times, with a metric line
under the row from ``clip_metrics`` (at the 12 fps final-pass sampling, so
the numbers match the motion floor; 2 fps over-reads short takes), including
the T102 centroid-track travel/loop/hold progress numbers. Built for
the owner and reviewers comparing takes of one cell at a glance — for
example fast vs 20-step, or the prop-lock variant against the sheet's
intended motion.

GPU-free: sampling is ffmpeg frame extraction; scoring is PIL.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))

import clip_metrics  # noqa: E402
import clip_sheet  # noqa: E402

SHEET_FPS = 6.0
SHEET_MAX_FRAMES = 240
DEFAULT_COLS = 4
THUMB_HEIGHT = 320
PAD = 8
TEXT_LINE = 14


def pick_row_frames(frames: Sequence[Path], cols: int) -> list[Path]:
    """``cols`` frames at evenly spaced positions; first and last always in."""
    if cols < 1:
        raise ValueError("cols must be at least 1")
    if not frames:
        raise ValueError("no frames to pick from")
    if cols == 1 or len(frames) == 1:
        return [frames[0]] * cols if len(frames) == 1 else [frames[0]]
    last = len(frames) - 1
    return [frames[round(i * last / (cols - 1))] for i in range(cols)]


def metric_line(
    name: str,
    score: clip_metrics.ClipScore,
    track: clip_metrics.MotionTrack | None = None,
) -> str:
    """One under-row metric line, same numbers as the harness report."""
    if score.motion_median is None:
        return f"{name}  single frame"
    static = ""
    if score.motion_median < clip_metrics.PROPOSED_MOTION_FLOOR:
        static = "  STATIC"
    smear = f" smeared={score.smeared}:{score.smear_cells}" if score.smeared else ""
    texture = ""
    if score.texture_ratio_p95 is not None:
        flag = ""
        if score.texture_ratio_p95 > clip_metrics.PROPOSED_TEXTURE_RATIO:
            flag = " POINT-CLOUD"
        texture = f" tex p95={score.texture_ratio_p95:.2f}{flag}"
    progress = ""
    if track is not None:
        progress = (
            f" travel={track.travel:.3f} loop={track.loop_gap:.3f} hold={track.hold_step:.4f}"
        )
    return (
        f"{name}  motion={score.motion_median:.2f}{static} "
        f"flicker med={score.flicker_median:.2f} p95={score.flicker_p95:.2f} "
        f"drift={score.drift_median:.2f}{smear}{texture}{progress}"
    )


STRIP_HEIGHT = 72


def build_sheet(
    rows: Sequence[tuple[str, Sequence[Path], str]],
    out: Path,
    *,
    thumb_height: int = THUMB_HEIGHT,
    strips: Sequence[Path | None] | None = None,
) -> None:
    """Compose the PNG: one row per take (optional guide strip, label, frames, metric line)."""
    from PIL import Image, ImageDraw

    bands = list(strips) if strips is not None else [None] * len(rows)
    if len(bands) != len(rows):
        raise ValueError("strips must match rows one-to-one")
    scaled: list[list[Image.Image]] = []
    cell_width = 1
    for _label, frames, _line in rows:
        row = []
        for frame in frames:
            with Image.open(frame) as image:
                thumb = image.convert("RGB")
                width = round(thumb.width * thumb_height / thumb.height)
                row.append(thumb.resize((width, thumb_height), Image.Resampling.LANCZOS))
        cell_width = max(cell_width, *(item.width for item in row))
        scaled.append(row)

    header = TEXT_LINE + PAD
    sheet_width = PAD + len(rows[0][1]) * (cell_width + PAD)
    prepared: list[Image.Image | None] = []
    extras: list[int] = []
    for source in bands:
        if source is None or not source.is_file():
            prepared.append(None)
            extras.append(0)
            continue
        with Image.open(source) as image:
            strip = image.convert("RGB").resize(
                (sheet_width - 2 * PAD, STRIP_HEIGHT), Image.Resampling.LANCZOS
            )
        prepared.append(strip)
        extras.append(STRIP_HEIGHT + PAD)
    row_body = thumb_height + 2 * TEXT_LINE + 2 * PAD
    sheet_height = header + sum(row_body + extra for extra in extras) + PAD
    sheet = Image.new("RGB", (sheet_width, sheet_height), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)

    cols = len(rows[0][1])
    for index in range(cols):
        fraction = index / (cols - 1) if cols > 1 else 0.0
        draw.text(
            (PAD + index * (cell_width + PAD) + 2, PAD // 2),
            f"t={fraction:.0%}",
            fill=(200, 200, 200),
        )

    top = header
    for row_index, (label, _frames, line) in enumerate(rows):
        cursor = top
        band = prepared[row_index]
        if band is not None:
            sheet.paste(band, (PAD, cursor))
            cursor += STRIP_HEIGHT + PAD
        draw.text((PAD, cursor), label, fill=(230, 230, 230))
        for col_index, thumb in enumerate(scaled[row_index]):
            left = PAD + col_index * (cell_width + PAD)
            sheet.paste(thumb, (left, cursor + TEXT_LINE))
        draw.text((PAD, cursor + TEXT_LINE + thumb_height + PAD), line, fill=(170, 220, 170))
        top += row_body + extras[row_index]

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def compare(
    takes: Sequence[Path],
    still: Path,
    out: Path,
    *,
    cols: int = DEFAULT_COLS,
    thumb_height: int = THUMB_HEIGHT,
    labels: Sequence[str] | None = None,
    strips: Sequence[Path | None] | None = None,
) -> list[str]:
    """Sample each take, score it, and write the comparison sheet.

    Returns the metric lines (also printed under each row in the PNG).
    """
    if not takes:
        raise ValueError("compare needs at least one take")
    if not still.is_file():
        raise FileNotFoundError(f"source still not found: {still}")
    names = list(labels) if labels else [path.stem for path in takes]
    if len(names) != len(takes):
        raise ValueError("labels must match takes one-to-one")

    lines: list[str] = []
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        rows: list[tuple[str, list[Path], str]] = []
        for index, take in enumerate(takes):
            if not take.is_file():
                raise FileNotFoundError(f"take not found: {take}")
            # Metrics run at the 12 fps final-pass sampling: the T95 motion
            # floor is calibrated there, and 2 fps over-reads short takes.
            # The T102 centroid track rides the same sample, so the row
            # numbers and the progress numbers describe the same frames.
            score, _, track = clip_metrics.score_take_tracked(
                take, still, fps=clip_metrics.FINAL_FPS, max_frames=clip_metrics.FINAL_MAX_FRAMES
            )
            line = metric_line(names[index], score, track)
            frames = clip_sheet.sample_ogv(
                take, tmp / f"row{index}", fps=SHEET_FPS, max_frames=SHEET_MAX_FRAMES
            )
            rows.append((names[index], pick_row_frames(frames, cols), line))
            lines.append(line)
        build_sheet(rows, out, thumb_height=thumb_height, strips=strips)
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("takes", type=Path, nargs="+", help="engine .ogv takes, row order")
    parser.add_argument("--still", type=Path, required=True, help="source still the takes share")
    parser.add_argument("--out", type=Path, required=True, help="PNG to write")
    parser.add_argument("--cols", type=int, default=DEFAULT_COLS, help="columns (default 4)")
    parser.add_argument("--thumb-height", type=int, default=THUMB_HEIGHT, help="row height in px")
    parser.add_argument(
        "--label",
        action="append",
        default=None,
        help="row label (repeatable, same order as takes; default: file stem)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        lines = compare(
            list(args.takes),
            args.still,
            args.out,
            cols=args.cols,
            thumb_height=args.thumb_height,
            labels=args.label,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"clip_compare: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(line)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
