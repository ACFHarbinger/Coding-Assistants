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

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from PIL import Image  # noqa: E402

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.videos import clip_metrics, clip_sheet  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR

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

# Picture fractions on a measured-cut frame: face high, dagger hand at the
# lock's right wrist, skirt low. Crops stay at native pixels (T134).
CROP_BOXES = (
    ("face", (0.30, 0.02, 0.70, 0.28)),
    ("hand", (0.12, 0.18, 0.48, 0.46)),
    ("skirt", (0.28, 0.55, 0.78, 0.95)),
)


def crop_frame(image: Image.Image, box: tuple[float, float, float, float]) -> Image.Image:
    """One full-resolution crop. ``box`` is (x0, y0, x1, y1) in picture fractions."""
    width, height = image.size
    x0, y0, x1, y1 = box
    left = max(0, min(width - 1, round(x0 * width)))
    top = max(0, min(height - 1, round(y0 * height)))
    right = max(left + 1, min(width, round(x1 * width)))
    bottom = max(top + 1, min(height, round(y1 * height)))
    return image.crop((left, top, right, bottom))


def detail_frames(frames: Sequence[Path]) -> list[Path]:
    """First, middle and last frame. Texture crops use these three."""
    if not frames:
        raise ValueError("no frames to crop")
    mid = frames[len(frames) // 2]
    return [frames[0], mid, frames[-1]]


def write_detail_crops(
    frames: Sequence[Path], dest_dir: Path, index: int
) -> list[tuple[str, Path]]:
    """Save face/hand/skirt crops for three frames. Paths are native-size PNGs."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    saved: list[tuple[str, Path]] = []
    for frame_index, frame_path in enumerate(detail_frames(list(frames))):
        with Image.open(frame_path) as image:
            rgb = image.convert("RGB")
            for name, box in CROP_BOXES:
                tile = crop_frame(rgb, box)
                path = dest_dir / f"row{index}_f{frame_index}_{name}.png"
                tile.save(path)
                saved.append((f"f{frame_index} {name}", path))
    return saved


def build_sheet(
    rows: Sequence[tuple[str, Sequence[Path], str]],
    out: Path,
    *,
    thumb_height: int = THUMB_HEIGHT,
    strips: Sequence[Path | None] | None = None,
    crops: Sequence[Sequence[tuple[str, Path]] | None] | None = None,
) -> None:
    """Compose the PNG: one row per take (optional guide strip, label, frames, metric line).

    ``crops`` is, per take, full-resolution (face, hand, skirt) tiles for three
    frames. They are pasted 1:1 beside the downscaled strip. Omit them and the
    sheet stays the thumb strip only.
    """
    from PIL import ImageDraw

    bands = list(strips) if strips is not None else [None] * len(rows)
    details = list(crops) if crops is not None else [None] * len(rows)
    if len(details) != len(rows):
        raise ValueError("crops must match rows one-to-one")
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
    loaded: list[list[tuple[str, Image.Image]]] = []
    crop_widths: list[int] = []
    crop_heights: list[int] = []
    for row_crops in details:
        tiles: list[tuple[str, Image.Image]] = []
        if not row_crops:
            loaded.append(tiles)
            crop_widths.append(0)
            crop_heights.append(0)
            continue
        width = 0
        height = 0
        for label, path in row_crops:
            with Image.open(path) as image:
                tile = image.convert("RGB")
            tiles.append((label, tile))
            width += tile.width + PAD
            height = max(height, tile.height)
        loaded.append(tiles)
        crop_widths.append(width)
        crop_heights.append(TEXT_LINE + height)
    thumb_width = sheet_width
    sheet_width = thumb_width + max(crop_widths)
    thumb_body = thumb_height + 2 * TEXT_LINE + 2 * PAD
    row_bodies = [max(thumb_body, crop_heights[index] + PAD) for index in range(len(rows))]
    bodies = sum(body + extra for body, extra in zip(row_bodies, extras, strict=True))
    sheet_height = header + bodies + PAD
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
        tile_x = thumb_width
        for tile_label, tile in loaded[row_index]:
            draw.text((tile_x, cursor), tile_label, fill=(200, 200, 210))
            sheet.paste(tile, (tile_x, cursor + TEXT_LINE))
            tile_x += tile.width + PAD
        top += row_bodies[row_index] + extras[row_index]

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
        crop_rows: list[list[tuple[str, Path]]] = []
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
            crop_rows.append(write_detail_crops(frames, tmp / "crops", index))
            lines.append(line)
        build_sheet(rows, out, thumb_height=thumb_height, strips=strips, crops=crop_rows)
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
