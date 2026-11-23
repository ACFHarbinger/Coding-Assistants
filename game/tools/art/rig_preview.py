#!/usr/bin/env python3
"""Render a 2D cut-out rig to a PNG sequence, a contact strip, and an ogv (T138).

CPU only. Reads ``rp-rig-parts@1`` (part PNG, bbox, canvas pivot) and
``rp-rig-keys@1`` (sparse keyframes of rotation, offset and scale, plus an
easing on the way out of each key). Parent chains hinge on the pivots:
a child's rest pivot orbits its parent's pivot, and rotations add. Clockwise
degrees are positive, matching the measured-cut keyframe spec. ``y`` is down.

A part with no ``parent`` field uses the measured-cut chain (torso → upper arm
→ forearm → hand → dagger, and the left arm, legs, hair and skirts). ``root``
``dx``/``dy`` shift the whole figure in canvas pixels. A parentless part's own
``dx``/``dy`` are canvas pixels; a child's are in the parent's rotated frame.
Scale is local to that part and does not move its children.

``hide_parts`` and ``fx_overlays`` apply to that frame only. The raw ``.ogv``
is the Theora file from ``ogv_encode``. No Godot scene is edited.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

COMFY_DIR = Path(__file__).resolve().parent / "comfyui"
if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))

import ogv_encode  # noqa: E402

PLATE = (32, 32, 36)
STRIP_COUNT = 8
EASINGS = ("linear", "ease_in", "ease_out", "ease_in_out")

# Measured-cut chain from the T137 keyframe spec. A parts.json ``parent``
# field replaces the entry for that part. Missing names hang off the root.
DEFAULT_PARENTS: dict[str, str | None] = {
    "torso": None,
    "skirt_front": None,
    "skirt_back": None,
    "leg_R": None,
    "leg_L": None,
    "boot_R": "leg_R",
    "boot_L": "leg_L",
    "head_face": "torso",
    "hair_front": "head_face",
    "hair_back": "head_face",
    "upper_arm_R": "torso",
    "forearm_R": "upper_arm_R",
    "hand_R": "forearm_R",
    "dagger": "hand_R",
    "upper_arm_L": "torso",
    "forearm_L": "upper_arm_L",
    "hand_L": "forearm_L",
    "blazer_tail_R": "torso",
    "blazer_tail_L": "torso",
}


@dataclass(frozen=True)
class PartPose:
    rot: float = 0.0
    dx: float = 0.0
    dy: float = 0.0
    scale: float = 1.0


@dataclass(frozen=True)
class PartDelta:
    """Sparse key. None means hold the previous value."""

    rot: float | None = None
    dx: float | None = None
    dy: float | None = None
    scale: float | None = None


@dataclass(frozen=True)
class PartDef:
    name: str
    file: Path
    bbox: tuple[int, int, int, int]
    pivot: tuple[float, float]
    parent: str | None

    @property
    def local_pivot(self) -> tuple[float, float]:
        return (self.pivot[0] - self.bbox[0], self.pivot[1] - self.bbox[1])


@dataclass(frozen=True)
class RigParts:
    size: tuple[int, int]
    background: Path | None
    order: tuple[str, ...]
    parts: dict[str, PartDef]
    path: Path


@dataclass(frozen=True)
class Keyframe:
    frame: int
    easing: str
    root_dx: float | None
    root_dy: float | None
    parts: dict[str, PartDelta]


@dataclass(frozen=True)
class ExpandedKey:
    frame: int
    easing: str
    root: tuple[float, float]
    parts: dict[str, PartPose]


@dataclass(frozen=True)
class RigKeys:
    fps: float
    frames: int
    loop: bool
    parts_path: Path
    keyframes: tuple[Keyframe, ...]
    hide: dict[int, frozenset[str]]
    fx: dict[int, Path]
    path: Path


def rotate_cw(x: float, y: float, degrees: float) -> tuple[float, float]:
    """Clockwise rotation in a y-down canvas."""
    rad = math.radians(degrees)
    cos = math.cos(rad)
    sin = math.sin(rad)
    return (x * cos - y * sin, x * sin + y * cos)


def ease(name: str, t: float) -> float:
    """Easing on the way out of a key. ``t`` is 0 at that key and 1 at the next."""
    if name == "linear":
        return t
    if name == "ease_in":
        return t * t
    if name == "ease_out":
        return 1.0 - (1.0 - t) ** 2
    if name == "ease_in_out":
        return t * t * (3.0 - 2.0 * t)
    raise ValueError(f"easing must be one of {', '.join(EASINGS)}, got {name!r}")


def _obj(value: object, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def _int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    return value


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number")
    return float(value)


def _resolve(raw: str, *bases: Path) -> Path:
    candidate = Path(raw)
    if candidate.is_file():
        return candidate
    for base in bases:
        beside = base / raw
        if beside.is_file():
            return beside
    raise FileNotFoundError(f"not found: {raw}")


def load_parts(path: Path) -> RigParts:
    """Load ``rp-rig-parts@1``. Paths are relative to the JSON file."""
    data = _obj(json.loads(path.read_text(encoding="utf-8")), str(path))
    if data.get("format") != "rp-rig-parts@1":
        raise ValueError(f"{path}: format must be rp-rig-parts@1")
    size = data.get("size")
    if not isinstance(size, list) or len(size) != 2:
        raise ValueError(f"{path}: size must be [width, height]")
    width, height = _int(size[0], "size width"), _int(size[1], "size height")
    if width < 1 or height < 1:
        raise ValueError(f"{path}: size must be positive")
    raw_parts = data.get("parts")
    if not isinstance(raw_parts, list) or not raw_parts:
        raise ValueError(f"{path}: parts must be a non-empty list")
    parts: dict[str, PartDef] = {}
    for item in raw_parts:
        part = _obj(item, "part")
        name = part.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError(f"{path}: part needs a name")
        if name in parts:
            raise ValueError(f"{path}: duplicate part {name}")
        file_name = part.get("file")
        if not isinstance(file_name, str) or not file_name:
            raise ValueError(f"{path}: {name} needs a file")
        bbox = part.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            raise ValueError(f"{path}: {name} bbox must be [x0, y0, x1, y1]")
        box = (
            _int(bbox[0], f"{name} bbox"),
            _int(bbox[1], f"{name} bbox"),
            _int(bbox[2], f"{name} bbox"),
            _int(bbox[3], f"{name} bbox"),
        )
        pivot = part.get("pivot")
        if not isinstance(pivot, list) or len(pivot) != 2:
            raise ValueError(f"{path}: {name} pivot must be [x, y]")
        hinge = (_number(pivot[0], f"{name} pivot"), _number(pivot[1], f"{name} pivot"))
        parent: str | None
        if "parent" in part:
            raw_parent = part.get("parent")
            if raw_parent is None:
                parent = None
            elif isinstance(raw_parent, str) and raw_parent:
                parent = raw_parent
            else:
                raise ValueError(f"{path}: {name} parent must be a part name or null")
        else:
            parent = DEFAULT_PARENTS.get(name)
        parts[name] = PartDef(name, path.parent / file_name, box, hinge, parent)
    for defn in parts.values():
        if defn.parent is not None and defn.parent not in parts:
            raise ValueError(f"{path}: {defn.name} parent {defn.parent} is not a part")
        if not defn.file.is_file():
            raise FileNotFoundError(f"{path}: missing {defn.file}")
    _check_cycles(parts)
    order_raw = data.get("painter_order")
    if order_raw is None:
        order = tuple(parts)
    else:
        if not isinstance(order_raw, list):
            raise ValueError(f"{path}: painter_order must be a list of part names")
        names = [n for n in order_raw if isinstance(n, str) and n]
        if len(names) != len(order_raw):
            raise ValueError(f"{path}: painter_order must be a list of part names")
        unknown = [n for n in names if n not in parts]
        if unknown:
            raise ValueError(f"{path}: painter_order names unknown parts {unknown}")
        rest = [name for name in parts if name not in names]
        order = (*names, *rest)
    background = None
    raw_bg = data.get("background")
    if isinstance(raw_bg, str) and raw_bg:
        background = path.parent / raw_bg
        if not background.is_file():
            raise FileNotFoundError(f"{path}: missing background {background}")
    return RigParts((width, height), background, order, parts, path)


def _check_cycles(parts: dict[str, PartDef]) -> None:
    for name in parts:
        seen: list[str] = []
        current: str | None = name
        while current is not None:
            if current in seen:
                raise ValueError(f"parent cycle at {current}")
            seen.append(current)
            current = parts[current].parent


def _delta(raw: object, label: str) -> PartDelta:
    data = _obj(raw, label)
    rot = dx = dy = scale = None
    if "rot" in data:
        rot = _number(data["rot"], f"{label} rot")
    if "dx" in data:
        dx = _number(data["dx"], f"{label} dx")
    if "dy" in data:
        dy = _number(data["dy"], f"{label} dy")
    if "scale" in data:
        scale = _number(data["scale"], f"{label} scale")
        if scale <= 0:
            raise ValueError(f"{label} scale must be positive")
    return PartDelta(rot, dx, dy, scale)


def _frame_map(raw: object, label: str, frames: int) -> dict[int, object]:
    if raw is None:
        return {}
    data = _obj(raw, label)
    out: dict[int, object] = {}
    for key, value in data.items():
        if not isinstance(key, str) or not key.isdigit():
            raise ValueError(f"{label} keys must be frame numbers, got {key!r}")
        frame = int(key)
        if frame < 0 or frame >= frames:
            raise ValueError(f"{label} frame {frame} is outside 0..{frames - 1}")
        out[frame] = value
    return out


def load_keys(path: Path) -> RigKeys:
    """Load ``rp-rig-keys@1``. The parts path is beside this file, or repo-relative."""
    data = _obj(json.loads(path.read_text(encoding="utf-8")), str(path))
    if data.get("format") != "rp-rig-keys@1":
        raise ValueError(f"{path}: format must be rp-rig-keys@1")
    frames = _int(data.get("frames"), f"{path} frames")
    if frames < 1:
        raise ValueError(f"{path}: frames must be positive")
    fps = _number(data.get("fps"), f"{path} fps")
    if fps <= 0:
        raise ValueError(f"{path}: fps must be positive")
    loop = data.get("loop")
    if not isinstance(loop, bool):
        raise ValueError(f"{path}: loop must be true or false")
    parts_raw = data.get("parts")
    if not isinstance(parts_raw, str) or not parts_raw:
        raise ValueError(f"{path}: parts must be the parts.json path")
    repo = Path(__file__).resolve().parents[3]
    parts_path = _resolve(parts_raw, path.parent, Path.cwd(), repo)
    raw_keys = data.get("keyframes")
    if not isinstance(raw_keys, list) or not raw_keys:
        raise ValueError(f"{path}: keyframes must be a non-empty list")
    keys: list[Keyframe] = []
    seen: set[int] = set()
    for item in raw_keys:
        key = _obj(item, "keyframe")
        frame = _int(key.get("frame"), "keyframe frame")
        if frame < 0 or frame >= frames:
            raise ValueError(f"{path}: keyframe frame {frame} is outside 0..{frames - 1}")
        if frame in seen:
            raise ValueError(f"{path}: two keyframes on frame {frame}")
        seen.add(frame)
        easing = key.get("easing", "linear")
        if not isinstance(easing, str):
            raise ValueError(f"{path}: easing must be a string")
        ease(easing, 0.0)
        root_dx = root_dy = None
        if "root" in key:
            root = _obj(key["root"], "root")
            if "dx" in root:
                root_dx = _number(root["dx"], "root dx")
            if "dy" in root:
                root_dy = _number(root["dy"], "root dy")
        part_raw = key.get("parts", {})
        part_obj = _obj(part_raw, "keyframe parts")
        deltas = {name: _delta(pose, name) for name, pose in part_obj.items()}
        keys.append(Keyframe(frame, easing, root_dx, root_dy, deltas))
    hide: dict[int, frozenset[str]] = {}
    for frame, names in _frame_map(data.get("hide_parts"), "hide_parts", frames).items():
        if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names):
            raise ValueError(f"{path}: hide_parts[{frame}] must be a list of part names")
        hide[frame] = frozenset(names)
    fx: dict[int, Path] = {}
    for frame, rel in _frame_map(data.get("fx_overlays"), "fx_overlays", frames).items():
        if not isinstance(rel, str) or not rel:
            raise ValueError(f"{path}: fx_overlays[{frame}] must be a PNG path")
        fx[frame] = _resolve(rel, path.parent, Path.cwd(), repo)
    return RigKeys(fps, frames, loop, parts_path, tuple(keys), hide, fx, path)


def expand_keys(keys: RigKeys, names: list[str]) -> list[ExpandedKey]:
    """Fill omitted channels from the previous key. Missing at the start is rest."""
    running = {name: PartPose() for name in names}
    root = (0.0, 0.0)
    expanded: list[ExpandedKey] = []
    for key in sorted(keys.keyframes, key=lambda item: item.frame):
        if key.root_dx is not None:
            root = (key.root_dx, root[1])
        if key.root_dy is not None:
            root = (root[0], key.root_dy)
        for name, delta in key.parts.items():
            if name not in running:
                raise ValueError(f"unknown part {name} in {keys.path}")
            prev = running[name]
            running[name] = PartPose(
                prev.rot if delta.rot is None else delta.rot,
                prev.dx if delta.dx is None else delta.dx,
                prev.dy if delta.dy is None else delta.dy,
                prev.scale if delta.scale is None else delta.scale,
            )
        expanded.append(ExpandedKey(key.frame, key.easing, root, dict(running)))
    return expanded


def pose_at(
    expanded: list[ExpandedKey], frames: int, loop: bool, index: int
) -> tuple[tuple[float, float], dict[str, PartPose]]:
    """Interpolated root offset and per-part pose. ``index`` is inside 0..frames-1."""
    if not expanded:
        raise ValueError("no keyframes")
    points = list(expanded)
    if loop:
        first = points[0]
        points.append(ExpandedKey(frames, points[-1].easing, first.root, first.parts))
    if index <= points[0].frame:
        return points[0].root, points[0].parts
    if index >= points[-1].frame:
        return points[-1].root, points[-1].parts
    for left, right in itertools.pairwise(points):
        if left.frame <= index <= right.frame:
            span = right.frame - left.frame
            t = 0.0 if span == 0 else (index - left.frame) / span
            u = ease(left.easing, t)
            root = (
                left.root[0] + (right.root[0] - left.root[0]) * u,
                left.root[1] + (right.root[1] - left.root[1]) * u,
            )
            poses = {
                name: PartPose(
                    left.parts[name].rot + (right.parts[name].rot - left.parts[name].rot) * u,
                    left.parts[name].dx + (right.parts[name].dx - left.parts[name].dx) * u,
                    left.parts[name].dy + (right.parts[name].dy - left.parts[name].dy) * u,
                    left.parts[name].scale + (right.parts[name].scale - left.parts[name].scale) * u,
                )
                for name in left.parts
            }
            return root, poses
    raise ValueError(f"frame {index} is outside the keyframe span")


def world_pivots(
    parts: RigParts, poses: dict[str, PartPose], root: tuple[float, float]
) -> dict[str, tuple[tuple[float, float], float]]:
    """Canvas pivot and cumulative clockwise degrees for every part."""
    cache: dict[str, tuple[tuple[float, float], float]] = {}

    def walk(name: str, stack: tuple[str, ...]) -> tuple[tuple[float, float], float]:
        if name in cache:
            return cache[name]
        if name in stack:
            raise ValueError(f"parent cycle at {name}")
        part = parts.parts[name]
        pose = poses[name]
        if part.parent is None:
            world = (part.pivot[0] + root[0] + pose.dx, part.pivot[1] + root[1] + pose.dy)
            found = (world, pose.rot)
        else:
            parent_world, parent_rot = walk(part.parent, (*stack, name))
            parent = parts.parts[part.parent]
            vx, vy = rotate_cw(
                part.pivot[0] - parent.pivot[0], part.pivot[1] - parent.pivot[1], parent_rot
            )
            ox, oy = rotate_cw(pose.dx, pose.dy, parent_rot)
            world = (parent_world[0] + vx + ox, parent_world[1] + vy + oy)
            found = (world, parent_rot + pose.rot)
        cache[name] = found
        return found

    for name in parts.parts:
        walk(name, ())
    return cache


def _paste_part(
    canvas: Image.Image,
    image: Image.Image,
    part: PartDef,
    world: tuple[float, float],
    rot: float,
    scale: float,
) -> None:
    cos = math.cos(math.radians(rot)) / scale
    sin = math.sin(math.radians(rot)) / scale
    local_x, local_y = part.local_pivot
    px, py = world
    data = (
        cos,
        sin,
        local_x - cos * px - sin * py,
        -sin,
        cos,
        local_y + sin * px - cos * py,
    )
    warped = image.transform(
        canvas.size,
        Image.Transform.AFFINE,
        data,
        resample=Image.Resampling.BICUBIC,
        fillcolor=(0, 0, 0, 0),
    )
    canvas.alpha_composite(warped)


def render_frame(
    parts: RigParts,
    images: dict[str, Image.Image],
    poses: dict[str, PartPose],
    root: tuple[float, float],
    *,
    hide: frozenset[str] = frozenset(),
    fx: Image.Image | None = None,
    background: Image.Image | None = None,
) -> Image.Image:
    """One RGB frame. Hidden parts are skipped. The fx image is composited last."""
    canvas = Image.new("RGBA", parts.size, (*PLATE, 255))
    if background is not None:
        canvas.alpha_composite(background)
    placed = world_pivots(parts, poses, root)
    for name in parts.order:
        if name in hide:
            continue
        world, rot = placed[name]
        _paste_part(canvas, images[name], parts.parts[name], world, rot, poses[name].scale)
    if fx is not None:
        canvas.alpha_composite(fx)
    return canvas.convert("RGB")


def _strip(paths: list[Path], indices: list[int], out: Path) -> None:
    thumbs = 96
    pad = 4
    label = 14
    with Image.open(paths[0]) as first:
        scale = thumbs / first.height
        cell_w = max(1, round(first.width * scale))
    sheet = Image.new(
        "RGB",
        (pad + len(indices) * (cell_w + pad), pad + thumbs + label + pad),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(sheet)
    for col, index in enumerate(indices):
        left = pad + col * (cell_w + pad)
        with Image.open(paths[index]) as image:
            thumb = image.resize((cell_w, thumbs), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (left, pad + label))
        draw.text((left + 2, pad), f"f{index}", fill=(230, 230, 230))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def _write_ogv(frame_dir: Path, ogv: Path, fps: float) -> None:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not on PATH; pass --no-ogv to skip the encode")
    ogv.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        mp4 = Path(tmp) / "clip.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-framerate",
                str(fps),
                "-i",
                str(frame_dir / "frame_%04d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(mp4),
            ],
            check=True,
        )
        ogv_encode.convert_mp4_to_ogv(mp4, ogv)


def render_rig(
    keys_path: Path, out_dir: Path, *, ogv: bool = True, strip_count: int = STRIP_COUNT
) -> list[Path]:
    """Write ``frames/frame_NNNN.png``, ``strip.png``, and ``<stem>.ogv``."""
    keys = load_keys(keys_path)
    parts = load_parts(keys.parts_path)
    for names in keys.hide.values():
        unknown = sorted(name for name in names if name not in parts.parts)
        if unknown:
            raise ValueError(f"hide_parts names unknown parts {unknown}")
    expanded = expand_keys(keys, list(parts.parts))
    images = {name: Image.open(part.file).convert("RGBA") for name, part in parts.parts.items()}
    background = None
    if parts.background is not None:
        background = Image.open(parts.background).convert("RGBA")
        if background.size != parts.size:
            raise ValueError(
                f"background {parts.background} is {background.size}, rig is {parts.size}"
            )
    fx_cache = {frame: Image.open(path).convert("RGBA") for frame, path in keys.fx.items()}
    frame_dir = out_dir / "frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    try:
        for index in range(keys.frames):
            root, poses = pose_at(expanded, keys.frames, keys.loop, index)
            frame = render_frame(
                parts,
                images,
                poses,
                root,
                hide=keys.hide.get(index, frozenset()),
                fx=fx_cache.get(index),
                background=background,
            )
            path = frame_dir / f"frame_{index:04d}.png"
            frame.save(path)
            written.append(path)
    finally:
        for image in images.values():
            image.close()
        if background is not None:
            background.close()
        for image in fx_cache.values():
            image.close()
    last = keys.frames - 1
    count = max(1, min(strip_count, keys.frames))
    indices = sorted({round(i * last / (count - 1)) for i in range(count)} if count > 1 else {0})
    strip = out_dir / "strip.png"
    _strip(written, indices, strip)
    outputs = [*written, strip]
    if ogv:
        ogv_path = out_dir / f"{keys_path.stem}.ogv"
        _write_ogv(frame_dir, ogv_path, keys.fps)
        outputs.append(ogv_path)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", type=Path, help="rp-rig-keys@1 JSON")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="output directory (default temp/renders/rigs/<stem>)",
    )
    parser.add_argument("--no-ogv", action="store_true", help="skip the Theora encode")
    parser.add_argument("--strip-count", type=int, default=STRIP_COUNT)
    args = parser.parse_args(argv)
    out = args.out
    if out is None:
        out = Path(__file__).resolve().parents[3] / "temp" / "renders" / "rigs" / args.keys.stem
    try:
        written = render_rig(args.keys, out, ogv=not args.no_ogv, strip_count=args.strip_count)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"rig-preview: {exc}", file=sys.stderr)
        return 1
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
