#!/usr/bin/env python3
"""Reference-motion generator for pose-guided clip routes (T107).

Turns a small keyframe file (``clips/motions/<name>.json``: OpenPose-style
2D joints per keyframe in picture fractions, frame timing, easing) into the
reference inputs a motion-guide route feeds the model:

- a **skeleton PNG sequence** — the ControlNet/OpenPose-DWPose convention:
  18 named body joints, 19 coloured limbs on black, the annotator palette;
- a **silhouette PNG sequence** — the same pose as a flat white-on-black
  body mask (no depth shading), a stand-in when a depth or mask control is
  wanted instead of joints;
- a **GIF** of the skeleton sequence and a labelled **contact strip** PNG,
  both sized for the owner to approve the motion shape before any GPU work.

Pillow only, deterministic (same JSON -> same bytes), GPU-free, no model
runs. The output is a *reference*: the joints are authored by eye from the
source still and the sprint storyboard, so frame 0 approximates the still's
pose and the peak frames approximate the storyboard poses. The dagger is not
a joint — it rides the right forearm line and must be pinned by prompt or
FLF end still (see ``clips/motions/README.md``).

Usage:

    python3 pose_motion.py clips/motions/upright-slash.json \
        --out-dir temp/renders/clips/motions/upright-slash
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# OpenPose-18 body model, the names and limb wiring the ControlNet annotators
# use (annotator/openpose body.py). Bones are 1-indexed pairs into KEYPOINTS.
KEYPOINTS = [
    "nose",
    "neck",
    "Rsho",
    "Relb",
    "Rwr",
    "Lsho",
    "Lelb",
    "Lwr",
    "Rhip",
    "Rknee",
    "Rank",
    "Lhip",
    "Lknee",
    "Lank",
    "Leye",
    "Reye",
    "Lear",
    "Rear",
]
BONES = [
    (2, 3),
    (2, 6),
    (3, 4),
    (4, 5),
    (6, 7),
    (7, 8),
    (2, 9),
    (9, 10),
    (10, 11),
    (2, 12),
    (12, 13),
    (13, 14),
    (2, 1),
    (1, 15),
    (15, 17),
    (1, 16),
    (16, 18),
    (3, 17),
    (6, 18),
]
# The 18-colour annotator palette (bone i uses colors[min(i, 17)]; the 19th
# limb reuses the last colour, as in the original annotator code).
BONE_COLORS = [
    (255, 0, 0),
    (255, 85, 0),
    (255, 170, 0),
    (255, 255, 0),
    (170, 255, 0),
    (85, 255, 0),
    (0, 255, 0),
    (0, 255, 85),
    (0, 255, 170),
    (0, 255, 255),
    (0, 170, 255),
    (0, 85, 255),
    (0, 0, 255),
    (85, 0, 255),
    (170, 0, 255),
    (255, 0, 255),
    (255, 0, 170),
    (255, 0, 85),
]

EASINGS = ("linear", "ease_in", "ease_out", "ease_in_out")

STROKE_DIVISOR = 72  # stick width = min(w, h) // this (6 px at 480x640)
STRIP_COLS = 5


def ease(kind: str, u: float) -> float:
    """Easing on u in [0, 1] for the segment starting at a keyframe."""
    if kind == "linear":
        return u
    if kind == "ease_in":
        return u * u
    if kind == "ease_out":
        return 1.0 - (1.0 - u) * (1.0 - u)
    if kind == "ease_in_out":
        return u * u * (3.0 - 2.0 * u)
    raise ValueError(f"unknown easing {kind!r}")


@dataclass(frozen=True)
class Keyframe:
    """One keyframe: full 18-joint pose (fractions), frame index, easing."""

    frame: int
    easing: str
    joints: dict[str, tuple[float, float]]


@dataclass(frozen=True)
class Motion:
    """A parsed motion file (rp-motion@1)."""

    path: Path
    motion_id: str
    width: int
    height: int
    fps: float
    frames: int
    keyframes: tuple[Keyframe, ...]
    notes: str

    def joints_at(self, frame: int) -> dict[str, tuple[float, float]]:
        """Interpolated pose at ``frame`` (each joint lerped with the eased u)."""
        keys = self.keyframes
        if frame <= keys[0].frame:
            return dict(keys[0].joints)
        if frame >= keys[-1].frame:
            return dict(keys[-1].joints)
        for a, b in itertools.pairwise(keys):
            if a.frame <= frame <= b.frame:
                span = b.frame - a.frame
                u = ease(a.easing, (frame - a.frame) / span if span else 1.0)
                return {
                    name: (
                        a.joints[name][0] + (b.joints[name][0] - a.joints[name][0]) * u,
                        a.joints[name][1] + (b.joints[name][1] - a.joints[name][1]) * u,
                    )
                    for name in KEYPOINTS
                }
        raise AssertionError("unreachable: keyframes are sorted")


def load_motion(path: Path) -> Motion:
    """Parse and validate a motion JSON; later keyframes may override joints."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("format") != "rp-motion@1":
        raise ValueError(f"{path}: not an rp-motion@1 file")
    width, height = int(raw["width"]), int(raw["height"])
    frames = int(raw["frames"])
    if width < 16 or height < 16 or frames < 2:
        raise ValueError(f"{path}: width/height/frames out of range")

    raw_keys = raw.get("keyframes")
    if not isinstance(raw_keys, list) or len(raw_keys) < 2:
        raise ValueError(f"{path}: need at least two keyframes")

    merged: dict[str, tuple[float, float]] = {}
    keyframes: list[Keyframe] = []
    for index, item in enumerate(raw_keys):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: keyframe {index} is not an object")
        frame = int(item.get("frame", -1))
        easing = str(item.get("easing", "linear"))
        if easing not in EASINGS:
            raise ValueError(f"{path}: keyframe {index}: unknown easing {easing!r}")
        joints = item.get("joints")
        if not isinstance(joints, dict):
            raise ValueError(f"{path}: keyframe {index}: joints must be an object")
        for name, value in joints.items():
            if name not in KEYPOINTS:
                raise ValueError(f"{path}: keyframe {index}: unknown joint {name!r}")
            if not isinstance(value, list | tuple) or len(value) != 2:
                raise ValueError(f"{path}: keyframe {index}: joint {name} needs [x, y]")
            x, y = float(value[0]), float(value[1])
            if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
                raise ValueError(f"{path}: keyframe {index}: joint {name} out of [0, 1]")
            merged[name] = (x, y)
        if index == 0 and set(merged) != set(KEYPOINTS):
            missing = sorted(set(KEYPOINTS) - set(merged))
            raise ValueError(f"{path}: first keyframe must define all joints, missing {missing}")
        if index > 0 and frame <= keyframes[-1].frame:
            raise ValueError(f"{path}: keyframe frames must increase")
        if index == len(raw_keys) - 1 and frame > frames - 1:
            raise ValueError(f"{path}: last keyframe beyond frame {frames - 1}")
        keyframes.append(Keyframe(frame=frame, easing=easing, joints=dict(merged)))

    return Motion(
        path=path,
        motion_id=str(raw.get("id") or path.stem),
        width=width,
        height=height,
        fps=float(raw["fps"]),
        frames=frames,
        keyframes=tuple(keyframes),
        notes=str(raw.get("notes") or ""),
    )


def _to_pixels(
    joints: dict[str, tuple[float, float]], size: tuple[int, int]
) -> dict[str, tuple[float, float]]:
    width, height = size
    return {name: (x * width, y * height) for name, (x, y) in joints.items()}


def draw_skeleton(joints: dict[str, tuple[float, float]], size: tuple[int, int]):
    """Skeleton image from joint picture fractions (the rendering core)."""
    from PIL import Image, ImageDraw

    joints = _to_pixels(joints, size)
    stick = max(3, min(size) // STROKE_DIVISOR)
    image = Image.new("RGB", size, (0, 0, 0))
    draw = ImageDraw.Draw(image)
    for i, (a, b) in enumerate(BONES):
        color = BONE_COLORS[min(i, len(BONE_COLORS) - 1)]
        p_a, p_b = joints[KEYPOINTS[a - 1]], joints[KEYPOINTS[b - 1]]
        draw.line([p_a, p_b], fill=color, width=stick)
        radius = stick / 2
        for p in (p_a, p_b):
            draw.ellipse([p[0] - radius, p[1] - radius, p[0] + radius, p[1] + radius], fill=color)
    dot = max(2, stick // 2)
    for name in KEYPOINTS:
        p = joints[name]
        draw.ellipse(
            [p[0] - dot, p[1] - dot, p[0] + dot, p[1] + dot],
            fill=(255, 255, 255),
            outline=(0, 0, 0),
        )
    return image


def render_skeleton(motion: Motion, frame: int):
    """One skeleton frame of a loaded motion."""
    return draw_skeleton(motion.joints_at(frame), (motion.width, motion.height))


def draw_silhouette(joints: dict[str, tuple[float, float]], size: tuple[int, int]):
    """Silhouette image from joint picture fractions (the rendering core)."""
    from PIL import Image, ImageDraw

    joints = _to_pixels(joints, size)
    stick = max(3, min(size) // STROKE_DIVISOR)
    image = Image.new("L", size, 0)
    draw = ImageDraw.Draw(image)
    # Head: filled circle at the nose, sized off the nose-neck distance.
    nose, neck = joints["nose"], joints["neck"]
    head_r = max(stick * 2, math.dist(nose, neck) * 0.95)
    draw.ellipse([nose[0] - head_r, nose[1] - head_r, nose[0] + head_r, nose[1] + head_r], fill=255)
    # Torso: filled shoulder-hip polygon plus a thick spine line.
    draw.polygon([joints["Rsho"], joints["Lsho"], joints["Lhip"], joints["Rhip"]], fill=255)
    pelvis = (
        (joints["Rhip"][0] + joints["Lhip"][0]) / 2,
        (joints["Rhip"][1] + joints["Lhip"][1]) / 2,
    )
    draw.line([joints["neck"], pelvis], fill=255, width=stick * 4)
    # Limbs: thick rounded sticks.
    limbs = [(2, 3), (3, 4), (6, 7), (7, 8), (9, 10), (10, 11), (12, 13), (13, 14)]
    for a, b in limbs:
        p_a, p_b = joints[KEYPOINTS[a - 1]], joints[KEYPOINTS[b - 1]]
        draw.line([p_a, p_b], fill=255, width=stick * 3)
        radius = stick * 1.5
        for p in (p_a, p_b):
            draw.ellipse([p[0] - radius, p[1] - radius, p[0] + radius, p[1] + radius], fill=255)
    return image.convert("RGB")


def render_silhouette(motion: Motion, frame: int):
    """One silhouette frame of a loaded motion."""
    return draw_silhouette(motion.joints_at(frame), (motion.width, motion.height))


def _strip_frames(motion: Motion, count: int) -> list[int]:
    """``count`` frame indices, evenly spaced, first and last always in."""
    last = motion.frames - 1
    if count < 1:
        raise ValueError("strip needs at least one frame")
    return sorted({round(i * last / (count - 1)) for i in range(count)} if count > 1 else {0})


def write_strip(images: dict[int, Any], out: Path, *, thumb_height: int = 256) -> None:
    """Labelled contact strip of the picked frames (frame number per cell)."""
    from PIL import Image, ImageDraw

    frames = sorted(images)
    cols = STRIP_COLS
    rows = (len(frames) + cols - 1) // cols
    with images[frames[0]] as first:
        scale = thumb_height / first.height
    cell_w = round(first.width * scale)
    label_h = 18
    pad = 6
    sheet = Image.new(
        "RGB",
        (pad + cols * (cell_w + pad), pad + rows * (thumb_height + label_h + pad)),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(sheet)
    for index, frame in enumerate(frames):
        row, col = divmod(index, cols)
        left = pad + col * (cell_w + pad)
        top = pad + row * (thumb_height + label_h + pad)
        with images[frame] as image:
            thumb = image.resize((cell_w, thumb_height), Image.Resampling.NEAREST)
        sheet.paste(thumb, (left, top + label_h))
        draw.text((left + 2, top + 3), f"f{frame}", fill=(230, 230, 230))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def write_gif(
    pngs: Sequence[Path],
    out: Path,
    *,
    fps: float,
    half_size: tuple[int, int] | None = None,
) -> None:
    """Animated GIF from rendered frame PNGs (palette-quantized, looping)."""
    from PIL import Image

    if not pngs:
        raise ValueError("write_gif needs at least one frame")
    frames = []
    for png in pngs:
        with Image.open(png) as image:
            frame = image.convert("RGB")
            if half_size is not None:
                frame = frame.resize(half_size, Image.Resampling.NEAREST)
            frames.append(frame.convert("P", palette=Image.Palette.ADAPTIVE))
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0)


def render_motion(
    motion: Motion,
    out_dir: Path,
    *,
    kinds: Sequence[str] = ("skeleton", "silhouette"),
    gif: bool = True,
    strip: bool = True,
) -> list[Path]:
    """Render all requested outputs; returns the files written."""
    written: list[Path] = []
    out_dir.mkdir(parents=True, exist_ok=True)
    strip_pick = _strip_frames(motion, 13)
    for kind in kinds:
        render = render_skeleton if kind == "skeleton" else render_silhouette
        sub = out_dir / kind
        sub.mkdir(parents=True, exist_ok=True)
        images: dict[int, Any] = {}
        for frame in range(motion.frames):
            image = render(motion, frame)
            image.save(sub / f"f{frame:04d}.png")
            if frame in strip_pick:
                images[frame] = image
            else:
                image.close()
        written.append(sub)
        if strip:
            members = {frame: images[frame] for frame in strip_pick if frame in images}
            strip_path = out_dir / f"strip_{kind}.png"
            write_strip(members, strip_path)
            written.append(strip_path)
        if gif and kind == "skeleton":
            gif_path = out_dir / f"{motion.motion_id}.gif"
            write_gif(
                [sub / f"f{frame:04d}.png" for frame in range(motion.frames)],
                gif_path,
                fps=motion.fps,
                half_size=(motion.width // 2, motion.height // 2),
            )
            written.append(gif_path)
    return written


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("motion", type=Path, help="clips/motions/<name>.json keyframe file")
    parser.add_argument("--out-dir", type=Path, required=True, help="output directory")
    parser.add_argument(
        "--kind",
        choices=("skeleton", "silhouette", "both"),
        default="both",
        help="which variant(s) to render (default: both)",
    )
    parser.add_argument("--no-gif", action="store_true", help="skip the skeleton GIF")
    parser.add_argument("--no-strip", action="store_true", help="skip the contact strips")
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        motion = load_motion(args.motion)
        kinds = ("skeleton", "silhouette") if args.kind == "both" else (args.kind,)
        written = render_motion(
            motion, args.out_dir, kinds=kinds, gif=not args.no_gif, strip=not args.no_strip
        )
    except (OSError, ValueError, KeyError) as exc:
        print(f"pose_motion: {exc}", file=sys.stderr)
        return 2
    print(f"pose-motion {motion.motion_id}  {motion.width}x{motion.height}  {motion.frames} frames")
    for path in written:
        print(f"  wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
