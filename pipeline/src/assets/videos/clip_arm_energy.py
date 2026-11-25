#!/usr/bin/env python3
"""Arm-region motion energy for idle takes from the lock's joints (T201).

Per-take companion to ``docs/planning/idle-stiffness.md`` (T167): instead of
rig ``parts.json`` boxes (measured-cut only), the anatomical regions here come
from an ``rp-still-joints@1`` joint file eyeballed from the character's locked
still — ``Rsho``/``Relb``/``Rwr`` and the left-arm trio give the right/left
arm boxes, ``neck``/``Rhip``/``Lhip`` the torso box. Fractions are scaled to
each take's frame size and padded, so one joints file serves every take of
that character. The character in the take frame 0 matches its lock closely
(img2video anchoring), which makes the mapping approximate but usable — see
the caveats in ``docs/planning/idle-arm-energy.md``.

Regions and aggregates deliberately reuse the T167 metric vocabulary so the
numbers drop straight into the T173 two-sided idle-gate hints
(``clip_lessons.py``: floor too-still / ceiling stiff):

- ``step median / p95 / max`` — per-frame mean abs RGB diff inside the region;
- ``f0max`` — worst frame-vs-frame-0 mean abs diff inside the region;
- ``std`` — std of the per-frame mean RGB intensity inside the region;
- ``jerkR`` — ``mean(|step[i+1] - step[i]|) / mean(step)`` (1.0 = steady
  motion, higher = pumping/snapping).

GPU-free. Run from the repo root (one invocation per character):

    python3 pipeline/src/assets/videos/clip_arm_energy.py temp/renders/clips/strike \
        --joints pipeline/data/comfyui/clips/motions/strike-locked.joints.json \
        --json temp/renders/clips/arm-energy-strike.json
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

JOINTS_FORMAT = "rp-still-joints@1"
REGION_PAD_FRAC = 0.05  # of min(take width, take height), each side
JOINTS_REQUIRED = ("Rsho", "Relb", "Rwr", "Lsho", "Lelb", "Lwr", "neck", "Rhip", "Lhip")

REGION_JOINTS: dict[str, tuple[str, ...]] = {
    "arm_R": ("Rsho", "Relb", "Rwr"),
    "arm_L": ("Lsho", "Lelb", "Lwr"),
    "arm_all": ("Rsho", "Relb", "Rwr", "Lsho", "Lelb", "Lwr"),
    "torso": ("neck", "Rhip", "Lhip"),
}


@dataclass(frozen=True)
class RegionBox:
    """Integer pixel box (left, top, right, bottom) inside a take frame."""

    left: int
    top: int
    right: int
    bottom: int

    def crop(self, frame: Image.Image) -> Image.Image:
        return frame.crop((self.left, self.top, self.right, self.bottom))


def load_joints(path: Path) -> dict[str, list[float]]:
    """An ``rp-still-joints@1`` joint table (name -> [fx, fy] fractions)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if str(data.get("format")) != JOINTS_FORMAT:
        raise ValueError(f"{path}: format must be {JOINTS_FORMAT!r}")
    joints = data.get("joints")
    if not isinstance(joints, dict):
        raise ValueError(f"{path}: missing 'joints' table")
    missing = [name for name in JOINTS_REQUIRED if name not in joints]
    if missing:
        raise ValueError(f"{path}: joints missing {missing}")
    out: dict[str, list[float]] = {}
    for name, xy in joints.items():
        if (
            not isinstance(xy, list)
            or len(xy) != 2
            or not all(isinstance(v, (int, float)) for v in xy)
        ):
            raise ValueError(f"{path}: joint {name!r} must be [fx, fy]")
        out[str(name)] = [float(xy[0]), float(xy[1])]
    return out


def region_box(joints: dict[str, list[float]], size: tuple[int, int], region: str) -> RegionBox:
    """Padded integer box for one region, scaled from lock fractions."""
    width, height = size
    names = REGION_JOINTS[region]
    xs = [joints[name][0] * width for name in names]
    ys = [joints[name][1] * height for name in names]
    pad = REGION_PAD_FRAC * min(width, height)
    left = max(0, int(min(xs) - pad))
    top = max(0, int(min(ys) - pad))
    right = min(width, int(max(xs) + pad) + 1)
    bottom = min(height, int(max(ys) + pad) + 1)
    if right - left < 2 or bottom - top < 2:
        raise ValueError(f"region {region!r} box degenerate at {size}")
    return RegionBox(left, top, right, bottom)


def decode_frames(ogv: Path, tmp: Path) -> list[Image.Image]:
    """Decode every frame of an .ogv to RGB PIL images via ffmpeg."""
    pattern = str(tmp / "frame_%05d.png")
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(ogv), "-f", "image2", pattern, "-y"],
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
    return float(sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3.0)


@dataclass(frozen=True)
class RegionEnergy:
    """T167-vocabulary aggregates for one region of one take."""

    median_step: float
    p95_step: float
    max_step: float
    f0max: float
    std: float
    jerkR: float
    smoothness: float  # M1 recalibration (Q12 row 1): 1/(1+cv) of the step series

    def to_dict(self) -> dict[str, float]:
        return {
            "median_step": round(self.median_step, 3),
            "p95_step": round(self.p95_step, 3),
            "max_step": round(self.max_step, 3),
            "f0max": round(self.f0max, 3),
            "std": round(self.std, 3),
            "jerkR": round(self.jerkR, 3),
            "smoothness": round(self.smoothness, 3),
        }


def percentile(values: Sequence[float], pct: float) -> float:
    """Nearest-rank percentile (pct in 0..100), matching T167's reporting."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, min(len(ordered), int((pct / 100.0) * len(ordered) + 0.5)))
    return ordered[rank - 1]


def region_energy(frames: Sequence[Image.Image], box: RegionBox) -> RegionEnergy:
    """Aggregate arm-region motion energy over a decoded frame list."""
    crops = [box.crop(frame) for frame in frames]
    steps = [mean_abs_diff(crops[i], crops[i + 1]) for i in range(len(crops) - 1)]
    f0_steps = [mean_abs_diff(crops[i], crops[0]) for i in range(1, len(crops))]
    intensities = [float(sum(ImageStat.Stat(crop).mean) / 3.0) for crop in crops]
    mean_step = statistics.fmean(steps) if steps else 0.0
    jerk = statistics.fmean(abs(steps[i + 1] - steps[i]) for i in range(len(steps) - 1))
    step_std = statistics.pstdev(steps) if len(steps) > 1 else 0.0
    cv = (step_std / mean_step) if mean_step > 0.0 else 0.0
    return RegionEnergy(
        median_step=statistics.median(steps) if steps else 0.0,
        p95_step=percentile(steps, 95.0),
        max_step=max(steps) if steps else 0.0,
        f0max=max(f0_steps) if f0_steps else 0.0,
        std=statistics.pstdev(intensities) if len(intensities) > 1 else 0.0,
        jerkR=(jerk / mean_step) if mean_step > 0.0 else 0.0,
        smoothness=1.0 / (1.0 + cv),
    )


def evaluate_take(
    ogv: Path,
    joints: dict[str, list[float]],
    work_dir: Path | None = None,
) -> dict[str, object]:
    """Decode one take and score every region."""
    own_tmp = work_dir is None
    tmp_ctx = tempfile.TemporaryDirectory(prefix="clip_arm_energy_") if own_tmp else None
    try:
        tmp = Path(tmp_ctx.name) if tmp_ctx is not None else work_dir  # type: ignore[arg-type]
        frames = decode_frames(ogv, tmp)
        size = (frames[0].width, frames[0].height)
        boxes = {name: region_box(joints, size, name) for name in REGION_JOINTS}
        return {
            "take": ogv.name,
            "frames": len(frames),
            "size": list(size),
            "boxes": {name: [b.left, b.top, b.right, b.bottom] for name, b in boxes.items()},
            "regions": {name: region_energy(frames, box).to_dict() for name, box in boxes.items()},
        }
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def take_ogvs(clips_root: Path, subject: str) -> list[Path]:
    """Every roster take for one subject."""
    return sorted((clips_root / subject).glob("*_fast.ogv"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "clips_root",
        type=Path,
        help="temp/renders/clips root containing <subject>/ dirs",
    )
    parser.add_argument(
        "--subject",
        required=True,
        choices=("strike", "block", "advance"),
        help="which character's takes to score",
    )
    parser.add_argument(
        "--joints",
        type=Path,
        required=True,
        help="rp-still-joints@1 joint file for this character's locked still",
    )
    parser.add_argument("--json", type=Path, help="write full results as JSON")
    args = parser.parse_args(argv)

    joints = load_joints(args.joints)
    ogvs = take_ogvs(args.clips_root, args.subject)
    if not ogvs:
        print(f"no takes under {args.clips_root / args.subject}", file=sys.stderr)
        return 1

    results = [evaluate_take(ogv, joints) for ogv in ogvs]
    for result in results:
        arm_r = result["regions"]["arm_R"]  # type: ignore[index]
        print(
            f"{result['take']}: arm_R step med={arm_r['median_step']:.2f} "
            f"p95={arm_r['p95_step']:.2f} max={arm_r['max_step']:.2f} "
            f"f0max={arm_r['f0max']:.2f} jerkR={arm_r['jerkR']:.3f}"
        )
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
