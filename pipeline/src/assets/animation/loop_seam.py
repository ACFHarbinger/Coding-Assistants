#!/usr/bin/env python3
"""Loop-seam crossfade metrics for idle .ogv takes (T191).

Mirrors the `clip_player` `--crossfade N` preview exactly
(`game/scripts/dev/clip_player.gd` `crossfade_sequence` / `blend_images` /
`evaluate_crossfade_seam`): the last ``n`` frames are blended toward frame 0 with
``toward = (step + 1) / n``, so the final blended frame equals frame 0 and the
*wrap* seam is trivially zero — the real quality signal is the worst
consecutive-frame step inside the blended tail (`max_tail_step`) and how much
foreign content the fade exposes (`tail_exposure`).

For each take and each candidate ``n`` this reports:

- ``before``        — plain wrap seam, mean abs RGB diff frame 0 vs last frame
                      (the number `clip_player` shows with `--crossfade 0`);
- ``max_tail_step`` — worst consecutive mean abs diff inside the blended tail;
- ``tail_exposure`` — mean abs diff of blended tail frames against frame 0
                      (high = the fade ghosts foreign content, e.g. a terminal
                      flare smeared over the close — crossfade cannot fix it);
- ``baseline``      — median consecutive mean abs diff over the clip body
                      (the natural per-frame motion level to fade against).

``recommend`` picks the smallest candidate ``n`` whose ``max_tail_step`` is at
most ``ratio * baseline`` (absolute ``floor`` guards near-frozen clips) and
whose ``tail_exposure`` stays under ``exposure_ratio * baseline``; it returns
``None`` when no candidate qualifies (reject or re-render the take instead).

GPU-free. Run from the repo root:

    python3 pipeline/src/assets/animation/loop_seam.py \\
        temp/renders/clips/strike/*.ogv --json out.json
    python3 pipeline/src/assets/animation/loop_seam.py --roster temp/renders/clips --md table.md
"""

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

DEFAULT_CANDIDATES = (0, 2, 4, 6, 8, 10, 12, 16)
DEFAULT_RATIO = 1.5
DEFAULT_FLOOR = 0.5
DEFAULT_EXPOSURE_RATIO = 4.0


@dataclass(frozen=True)
class CrossfadeRow:
    """Metrics for one take at one candidate crossfade length."""

    crossfade: int
    before: float
    max_tail_step: float
    tail_exposure: float | None

    def to_dict(self) -> dict[str, float | int | None]:
        return {
            "crossfade": self.crossfade,
            "before": round(self.before, 3),
            "max_tail_step": round(self.max_tail_step, 3),
            "tail_exposure": None if self.tail_exposure is None else round(self.tail_exposure, 3),
        }


def decode_frames(ogv: Path, tmp: Path) -> list[Image.Image]:
    """Decode every frame of an .ogv to RGB PIL images via ffmpeg."""
    pattern = str(tmp / "frame_%05d.png")
    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(ogv),
            "-f",
            "image2",
            pattern,
            "-y",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {ogv}: {proc.stderr.strip()}")
    frames = [Image.open(p).convert("RGB") for p in sorted(tmp.glob("frame_*.png"))]
    if len(frames) < 2:
        raise RuntimeError(f"{ogv}: decoded {len(frames)} frames, need >= 2")
    return frames


def mean_abs_diff(a: Image.Image, b: Image.Image) -> float:
    """Mean absolute RGB difference on the 0..255 scale (clip_player metric)."""
    diff = ImageChops.difference(a, b)
    return float(sum(ImageStat.Stat(diff).mean) / 3.0)


def blend_toward(frame: Image.Image, opening: Image.Image, toward: float) -> Image.Image:
    """`frame` blended toward `opening` by `toward` (clip_player `blend_images`)."""
    return Image.blend(frame, opening, max(0.0, min(1.0, toward)))


def crossfade_sequence(frames: Sequence[Image.Image], n: int) -> list[Image.Image]:
    """Blend the last ``n`` frames toward frame 0 (clip_player `crossfade_sequence`)."""
    out = [frame.copy() for frame in frames]
    length = len(out)
    if length < 2 or n <= 0:
        return out
    effective_n = min(n, length - 1)
    opening = frames[0]
    for step in range(effective_n):
        toward = float(step + 1) / float(effective_n)
        idx = length - effective_n + step
        out[idx] = blend_toward(frames[idx], opening, toward)
    return out


def body_baseline(frames: Sequence[Image.Image]) -> float:
    """Median consecutive mean abs diff over the clip body (wrap step excluded)."""
    steps = [mean_abs_diff(frames[i], frames[i + 1]) for i in range(len(frames) - 2)]
    return statistics.median(steps) if steps else 0.0


def measure_crossfade(frames: Sequence[Image.Image], n: int) -> CrossfadeRow:
    """One candidate row for a decoded frame list."""
    before = mean_abs_diff(frames[0], frames[-1])
    if n <= 0:
        return CrossfadeRow(n, before, before, None)
    blended = crossfade_sequence(frames, n)
    length = len(blended)
    effective_n = min(n, length - 1)
    start_idx = max(0, length - effective_n - 1)
    steps = [mean_abs_diff(blended[idx], blended[idx + 1]) for idx in range(start_idx, length - 1)]
    exposure_frames = [
        mean_abs_diff(blended[idx], frames[0]) for idx in range(length - effective_n, length)
    ]
    return CrossfadeRow(
        n,
        before,
        max(steps) if steps else 0.0,
        sum(exposure_frames) / len(exposure_frames) if exposure_frames else None,
    )


def recommend(
    frames: Sequence[Image.Image],
    candidates: Sequence[int] = DEFAULT_CANDIDATES,
    ratio: float = DEFAULT_RATIO,
    floor: float = DEFAULT_FLOOR,
    exposure_ratio: float = DEFAULT_EXPOSURE_RATIO,
) -> tuple[int | None, list[CrossfadeRow], float]:
    """Smallest candidate ``n`` fading the seam into the natural motion level.

    Returns ``(recommended_n, rows, baseline)``; ``recommended_n`` is ``None``
    when no candidate qualifies (the take needs a re-render, not a crossfade).
    """
    baseline = body_baseline(frames)
    step_limit = max(ratio * baseline, floor)
    exposure_limit = exposure_ratio * max(baseline, floor)
    rows = [measure_crossfade(frames, n) for n in sorted(set(candidates))]
    for row in rows:
        if row.max_tail_step <= step_limit and (
            row.tail_exposure is None or row.tail_exposure <= exposure_limit
        ):
            return row.crossfade, rows, baseline
    return None, rows, baseline


def roster_ogvs(root: Path) -> list[Path]:
    """Every roster take .ogv under ``<root>/<subject>/`` (strike/block/advance)."""
    return sorted(
        path
        for subject in ("strike", "block", "advance")
        for path in (root / subject).glob("*_fast.ogv")
    )


def evaluate_take(
    ogv: Path,
    candidates: Sequence[int] = DEFAULT_CANDIDATES,
    work_dir: Path | None = None,
) -> dict[str, object]:
    """Decode one take and return its recommendation + rows + baseline."""
    own_tmp = work_dir is None
    tmp_ctx = tempfile.TemporaryDirectory(prefix="loop_seam_") if own_tmp else None
    try:
        tmp = Path(tmp_ctx.name) if tmp_ctx is not None else work_dir  # type: ignore[arg-type]
        frames = decode_frames(ogv, tmp)
        rec, rows, baseline = recommend(frames, candidates)
        return {
            "take": ogv.name,
            "frames": len(frames),
            "size": [frames[0].width, frames[0].height],
            "recommended": rec,
            "baseline": round(baseline, 3),
            "rows": [row.to_dict() for row in rows],
        }
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def markdown_table(results: Sequence[dict[str, object]]) -> str:
    """Compact per-take table: baseline, seam at 0, and best-step per candidate."""
    header = (
        "| Take | Frames | Baseline | Seam n=0 | "
        + " | ".join(f"n={n}" for n in DEFAULT_CANDIDATES[1:])
        + " | Rec |"
    )
    divider = "|" + "---|" * (4 + len(DEFAULT_CANDIDATES) - 1 + 1)
    lines = [header, divider]
    for result in results:
        rows = {row["crossfade"]: row for row in result["rows"]}  # type: ignore[index]
        cells = []
        for n in DEFAULT_CANDIDATES[1:]:
            row = rows.get(n)
            cells.append("-" if row is None else f"{row['max_tail_step']:.2f}")
        rec = result["recommended"]
        lines.append(
            f"| `{result['take']}` | {result['frames']} | {result['baseline']:.2f} "
            f"| {rows[0]['before']:.2f} | "
            + " | ".join(cells)
            + f" | {rec if rec is not None else 'REJECT'} |"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ogvs", nargs="*", type=Path, help="take .ogv files")
    parser.add_argument(
        "--roster",
        type=Path,
        help="clips root containing <subject>/ dirs; evaluates every *_fast.ogv",
    )
    parser.add_argument("--json", type=Path, help="write full results as JSON")
    parser.add_argument("--md", type=Path, help="write the compact markdown table")
    parser.add_argument(
        "--crossfades",
        default=",".join(str(n) for n in DEFAULT_CANDIDATES),
        help="comma-separated candidate crossfade lengths",
    )
    args = parser.parse_args(argv)

    candidates = tuple(int(part) for part in args.crossfades.split(",") if part.strip())
    if not candidates:
        parser.error("--crossfades rendered no parts")

    ogvs = list(args.ogvs)
    if args.roster is not None:
        ogvs.extend(roster_ogvs(args.roster))
    if not ogvs:
        parser.error("no takes: pass .ogv files or --roster <clips root>")

    results = []
    for ogv in ogvs:
        if not ogv.is_file():
            print(f"missing take: {ogv}", file=sys.stderr)
            return 1
        result = evaluate_take(ogv, candidates)
        results.append(result)
        print(f"{ogv.name}: recommended --loop-crossfade {result['recommended']}")

    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if args.md is not None:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(markdown_table(results) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
