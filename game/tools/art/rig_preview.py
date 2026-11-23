#!/usr/bin/env python3
"""Render a 2D cut-out rig to a PNG sequence, a contact strip, and an ogv (T138).

``--check-rest PARTS`` renders frame 0 with zero keys and diffs it against the
still named by ``source`` (T142). Mean absolute RGB difference over 1.5 fails.
Per-part ``feather`` (px) softens the alpha edge and ``pad`` (px) adds a
transparent margin so rotation does not clamp the crop. A keys file
``painter_order`` (or a key's ``order``) re-seats those parts, back to front,
into the slots they already occupy, and holds until the next override.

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

``--check-rest`` and ``--loop-check`` are the gates for attack keys: both must
print ``0.0000``. ``--check-artefacts`` is a near-rest cut-out debugging tool,
not an attack gate (T171): it flags the bright smear/impact-flash pixels on
the fx frames as stray bright regions by design, and any real sweep moves
figure pixels outside the rest figure mask, so even the fx-free
``attack.v2.json`` fails ~90/96 frames on small dark/bright strays (verified
2026-11-23, see ``test_artefact_check_clean_and_detects_stray_dark_bright_and_off_canvas``).
``--fx-only`` (T181) renders the background plate + fx overlays with no part
posing, for still-plate FX timing previews.
"""

from __future__ import annotations

import argparse
import colorsys
import itertools
import json
import math
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter

COMFY_DIR = Path(__file__).resolve().parent / "comfyui"
if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))

import ogv_encode  # noqa: E402

PLATE = (32, 32, 36)
STRIP_COUNT = 8
REST_THRESHOLD = 1.5
ARTEFACT_DIFF_THRESHOLD = 24
ARTEFACT_DARK_LUMA = 35
ARTEFACT_BRIGHT_LUMA = 220
ARTEFACT_MIN_PIXELS = 4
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
    feather: float = 0.0
    pad: int = 0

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
    source: Path | None = None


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
    order_overrides: dict[int, tuple[str, ...]]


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
        feather = 0.0
        if "feather" in part:
            feather = _number(part["feather"], f"{name} feather")
            if feather < 0:
                raise ValueError(f"{path}: {name} feather must be >= 0")
        pad = 0
        if "pad" in part:
            pad = _int(part["pad"], f"{name} pad")
            if pad < 0:
                raise ValueError(f"{path}: {name} pad must be >= 0")
        parts[name] = PartDef(name, path.parent / file_name, box, hinge, parent, feather, pad)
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
    source = None
    raw_source = data.get("source")
    if isinstance(raw_source, str) and raw_source:
        repo = Path(__file__).resolve().parents[3]
        source = _resolve(raw_source, path.parent, Path.cwd(), repo)
    return RigParts((width, height), background, order, parts, path, source)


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


def _order_names(raw: object, label: str) -> tuple[str, ...]:
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{label} must be a list of part names")
    names: list[str] = []
    for name in raw:
        if not isinstance(name, str) or not name:
            raise ValueError(f"{label} must be a list of part names")
        names.append(name)
    if len(set(names)) != len(names):
        raise ValueError(f"{label} repeats a part")
    return tuple(names)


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
    order_overrides: dict[int, tuple[str, ...]] = {}
    for frame, names in _frame_map(data.get("painter_order"), "painter_order", frames).items():
        order_overrides[frame] = _order_names(names, f"{path} painter_order[{frame}]")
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
        if "order" in key:
            order_overrides[frame] = _order_names(key["order"], f"{path} keyframe {frame} order")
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
    return RigKeys(fps, frames, loop, parts_path, tuple(keys), hide, fx, path, order_overrides)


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


def apply_order(base: tuple[str, ...], override: tuple[str, ...]) -> tuple[str, ...]:
    """Re-seat the named parts, back to front, into the slots they already occupy."""
    missing = [name for name in override if name not in base]
    if missing:
        raise ValueError(f"painter_order names unknown parts {missing}")
    slots = sorted(base.index(name) for name in override)
    ordered = list(base)
    for slot, name in zip(slots, override, strict=True):
        ordered[slot] = name
    return tuple(ordered)


def order_at(overrides: dict[int, tuple[str, ...]], index: int) -> tuple[str, ...] | None:
    """The painter-order override in effect at ``index``. Later keys replace earlier ones."""
    current = None
    for frame in sorted(overrides):
        if frame > index:
            break
        current = overrides[frame]
    return current


def _pad_image(
    image: Image.Image, pad: int, pivot: tuple[float, float]
) -> tuple[Image.Image, tuple[float, float]]:
    """Transparent margin so a rotated crop is not clamped at the bbox edge."""
    if pad <= 0:
        return image, pivot
    width, height = image.size
    padded = Image.new("RGBA", (width + 2 * pad, height + 2 * pad), (0, 0, 0, 0))
    padded.paste(image, (pad, pad))
    return padded, (pivot[0] + pad, pivot[1] + pad)


def _feather_image(image: Image.Image, radius: float) -> Image.Image:
    """Soften the alpha edge. ``radius`` 0 leaves the mask untouched."""
    if radius <= 0:
        return image
    alpha = image.getchannel("A").filter(ImageFilter.GaussianBlur(radius))
    softened = image.copy()
    softened.putalpha(alpha)
    return softened


def prepare_part(
    image: Image.Image, part: PartDef
) -> tuple[Image.Image, tuple[float, float], bool]:
    """Pad, then feather. The bool is true when the result is a new image to close."""
    padded, pivot = _pad_image(image, part.pad, part.local_pivot)
    softened = _feather_image(padded, part.feather)
    owned = softened is not image
    if padded is not image and padded is not softened:
        padded.close()
    return softened, pivot, owned


def _paste_part(
    canvas: Image.Image,
    image: Image.Image,
    local_pivot: tuple[float, float],
    world: tuple[float, float],
    rot: float,
    scale: float,
) -> None:
    left = world[0] - local_pivot[0]
    top = world[1] - local_pivot[1]
    aligned = abs(rot) < 1e-3 and abs(scale - 1.0) < 1e-3
    if aligned and abs(left - round(left)) < 1e-3 and abs(top - round(top)) < 1e-3:
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(image, (round(left), round(top)), image)
        canvas.alpha_composite(layer)
        layer.close()
        return
    cos = math.cos(math.radians(rot)) / scale
    sin = math.sin(math.radians(rot)) / scale
    local_x, local_y = local_pivot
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
    warped.close()


def render_frame(
    parts: RigParts,
    images: dict[str, Image.Image],
    poses: dict[str, PartPose],
    root: tuple[float, float],
    *,
    hide: frozenset[str] = frozenset(),
    fx: Image.Image | None = None,
    background: Image.Image | None = None,
    order: tuple[str, ...] | None = None,
    prepared: dict[str, tuple[Image.Image, tuple[float, float]]] | None = None,
) -> Image.Image:
    """One RGB frame. Hidden parts are skipped. The fx image is composited last.

    An unrotated, unscaled part is pasted on whole pixels. Bicubic is only used
    once a part actually turns, which is what streaked the rest pose.
    """
    canvas = Image.new("RGBA", parts.size, (*PLATE, 255))
    if background is not None:
        canvas.alpha_composite(background)
    placed = world_pivots(parts, poses, root)
    names = apply_order(parts.order, order) if order else parts.order
    for name in names:
        if name in hide:
            continue
        world, rot = placed[name]
        owned = False
        if prepared is not None and name in prepared:
            image, pivot = prepared[name]
        else:
            image, pivot, owned = prepare_part(images[name], parts.parts[name])
        _paste_part(canvas, image, pivot, world, rot, poses[name].scale)
        if owned:
            image.close()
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


def _part_tint_colors(order: tuple[str, ...]) -> dict[str, tuple[int, int, int]]:
    """Deterministic distinct RGB tints for ``--debug-parts``."""
    count = max(1, len(order))
    colors: dict[str, tuple[int, int, int]] = {}
    for index, name in enumerate(order):
        r, g, b = colorsys.hsv_to_rgb(index / count, 0.85, 0.95)
        colors[name] = (round(r * 255), round(g * 255), round(b * 255))
    return colors


def _tint_part(
    image: Image.Image, tint: tuple[int, int, int], strength: float = 0.55
) -> Image.Image:
    """Blend a part's RGB toward ``tint`` while preserving its alpha channel."""
    rgb = image.convert("RGB")
    solid = Image.new("RGB", image.size, tint)
    blended = Image.blend(rgb, solid, strength)
    blended.putalpha(image.getchannel("A"))
    rgb.close()
    solid.close()
    return blended


def _transformed_bbox(
    image: Image.Image,
    local_pivot: tuple[float, float],
    world: tuple[float, float],
    rot: float,
    scale: float,
) -> tuple[float, float, float, float] | None:
    """Canvas-space axis-aligned bounds of a part's non-transparent alpha bbox."""
    box = image.getbbox()
    if box is None:
        return None
    x0, y0, x1, y1 = box
    lx, ly = local_pivot
    xs: list[float] = []
    ys: list[float] = []
    for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        rx, ry = rotate_cw((cx - lx) * scale, (cy - ly) * scale, rot)
        xs.append(world[0] + rx)
        ys.append(world[1] + ry)
    return (min(xs), min(ys), max(xs), max(ys))


def _part_leaves_canvas(
    image: Image.Image,
    local_pivot: tuple[float, float],
    world: tuple[float, float],
    rot: float,
    scale: float,
    canvas_size: tuple[int, int],
) -> bool:
    bounds = _transformed_bbox(image, local_pivot, world, rot, scale)
    if bounds is None:
        return False
    min_x, min_y, max_x, max_y = bounds
    width, height = canvas_size
    return min_x < -0.5 or min_y < -0.5 or max_x > width + 0.5 or max_y > height + 0.5


def render_debug_frame(
    parts: RigParts,
    images: dict[str, Image.Image],
    poses: dict[str, PartPose],
    root: tuple[float, float],
    *,
    hide: frozenset[str] = frozenset(),
    background: Image.Image | None = None,
    order: tuple[str, ...] | None = None,
    prepared: dict[str, tuple[Image.Image, tuple[float, float]]] | None = None,
) -> Image.Image:
    """Render one RGB debug frame with every part tinted and labelled with its name."""
    canvas = Image.new("RGBA", parts.size, (*PLATE, 255))
    if background is not None:
        canvas.alpha_composite(background)
    placed = world_pivots(parts, poses, root)
    names = apply_order(parts.order, order) if order else parts.order
    tints = _part_tint_colors(parts.order)
    labels: list[tuple[str, tuple[int, int], tuple[int, int, int]]] = []
    for name in names:
        if name in hide:
            continue
        world, rot = placed[name]
        owned = False
        if prepared is not None and name in prepared:
            image, pivot = prepared[name]
        else:
            image, pivot, owned = prepare_part(images[name], parts.parts[name])
        tint = tints[name]
        tinted = _tint_part(image, tint)
        _paste_part(canvas, tinted, pivot, world, rot, poses[name].scale)
        bounds = _transformed_bbox(image, pivot, world, rot, poses[name].scale)
        if bounds is not None:
            cx = round((bounds[0] + bounds[2]) * 0.5)
            cy = round((bounds[1] + bounds[3]) * 0.5)
            clamped = (
                max(2, min(parts.size[0] - 4, cx)),
                max(2, min(parts.size[1] - 12, cy)),
            )
            labels.append((name, clamped, tint))
        tinted.close()
        if owned:
            image.close()
    rgb = canvas.convert("RGB")
    canvas.close()
    draw = ImageDraw.Draw(rgb)
    for name, (lx, ly), tint in labels:
        text_box = draw.textbbox((lx, ly), name)
        pad_box = (
            max(0, text_box[0] - 2),
            max(0, text_box[1] - 1),
            min(parts.size[0] - 1, text_box[2] + 2),
            min(parts.size[1] - 1, text_box[3] + 1),
        )
        draw.rectangle(pad_box, fill=(16, 16, 20), outline=tint)
        draw.text((lx, ly), name, fill=(245, 245, 245))
    return rgb


def render_rig(
    keys_path: Path,
    out_dir: Path,
    *,
    ogv: bool = True,
    strip_count: int = STRIP_COUNT,
    debug_parts: bool = False,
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
    prepared: dict[str, tuple[Image.Image, tuple[float, float]]] = {}
    owned_images: list[Image.Image] = []
    for name, image in images.items():
        baked, pivot, owned = prepare_part(image, parts.parts[name])
        prepared[name] = (baked, pivot)
        if owned:
            owned_images.append(baked)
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
    debug_dir = out_dir / "debug_frames"
    if debug_parts:
        debug_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    debug_written: list[Path] = []
    try:
        for index in range(keys.frames):
            root, poses = pose_at(expanded, keys.frames, keys.loop, index)
            hide = keys.hide.get(index, frozenset())
            frame_order = order_at(keys.order_overrides, index)
            frame = render_frame(
                parts,
                images,
                poses,
                root,
                hide=hide,
                fx=fx_cache.get(index),
                background=background,
                order=frame_order,
                prepared=prepared,
            )
            path = frame_dir / f"frame_{index:04d}.png"
            frame.save(path)
            written.append(path)
            if debug_parts:
                debug_frame = render_debug_frame(
                    parts,
                    images,
                    poses,
                    root,
                    hide=hide,
                    background=background,
                    order=frame_order,
                    prepared=prepared,
                )
                debug_path = debug_dir / f"frame_{index:04d}.png"
                debug_frame.save(debug_path)
                debug_frame.close()
                debug_written.append(debug_path)
    finally:
        for image in images.values():
            image.close()
        if background is not None:
            background.close()
        for image in fx_cache.values():
            image.close()
        for image in owned_images:
            image.close()
    last = keys.frames - 1
    count = max(1, min(strip_count, keys.frames))
    indices = sorted({round(i * last / (count - 1)) for i in range(count)} if count > 1 else {0})
    strip = out_dir / "strip.png"
    _strip(written, indices, strip)
    outputs = [*written, strip]
    if debug_parts and debug_written:
        debug_strip = out_dir / "debug_strip.png"
        _strip(debug_written, indices, debug_strip)
        outputs.extend([*debug_written, debug_strip])
    if ogv:
        ogv_path = out_dir / f"{keys_path.stem}.ogv"
        _write_ogv(frame_dir, ogv_path, keys.fps)
        outputs.append(ogv_path)
    return outputs


def render_fx_only(
    keys_path: Path,
    out_dir: Path,
    *,
    ogv: bool = True,
    strip_count: int = STRIP_COUNT,
) -> list[Path]:
    """Write plate + ``fx_overlays`` frames only (T181): no part posing.

    Every frame is the parts background plate (or the flat plate colour when
    the rig has no background) with that frame's fx overlay composited. This
    is the retired rig's remaining job — a still-plate timing preview for
    smear/impact overlay stacks (the T175 fx-over-idle route), reusing an
    ``rp-rig-keys@1`` file's ``frames``/``fps``/``fx_overlays`` timing as-is.
    """
    keys = load_keys(keys_path)
    parts = load_parts(keys.parts_path)
    fx_cache = {frame: Image.open(path).convert("RGBA") for frame, path in keys.fx.items()}
    background = None
    frame_dir = out_dir / "frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    try:
        if parts.background is not None:
            background = Image.open(parts.background).convert("RGBA")
            if background.size != parts.size:
                raise ValueError(
                    f"background {parts.background} is {background.size}, rig is {parts.size}"
                )
        for index in range(keys.frames):
            canvas = Image.new("RGBA", parts.size, (*PLATE, 255))
            if background is not None:
                canvas.alpha_composite(background)
            fx = fx_cache.get(index)
            if fx is not None:
                canvas.alpha_composite(fx)
            path = frame_dir / f"frame_{index:04d}.png"
            canvas.convert("RGB").save(path)
            canvas.close()
            written.append(path)
    finally:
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
        ogv_path = out_dir / f"{keys_path.stem}.fx-only.ogv"
        _write_ogv(frame_dir, ogv_path, keys.fps)
        outputs.append(ogv_path)
    return outputs


@dataclass(frozen=True)
class Overlap:
    a: str
    b: str
    pixels: int


@dataclass(frozen=True)
class RestReport:
    mean_abs: float
    max_abs: int
    threshold: float
    diff_path: Path
    overlaps: tuple[Overlap, ...]
    overlap_path: Path

    @property
    def ok(self) -> bool:
        return self.mean_abs <= self.threshold


def _channel_diff(frame: Image.Image, still: Image.Image) -> tuple[float, int, Image.Image]:
    """Mean and max absolute RGB difference, plus a diff image amplified 16x."""
    if frame.size != still.size:
        raise ValueError(f"still is {still.size}, rig is {frame.size}")
    left = frame.tobytes()
    right = still.convert("RGB").tobytes()
    total = 0
    peak = 0
    out = bytearray(len(left))
    for index, (sample, reference) in enumerate(zip(left, right, strict=True)):
        delta = abs(sample - reference)
        total += delta
        peak = max(peak, delta)
        out[index] = min(255, delta * 16)
    mean = total / len(left) if left else 0.0
    return mean, peak, Image.frombytes("RGB", frame.size, bytes(out))


def overlap_map(
    parts: RigParts, images: dict[str, Image.Image]
) -> tuple[list[Overlap], Image.Image]:
    """Rest-pose pixels where two parts both have alpha, and a magenta map of them."""
    masks: dict[str, Image.Image] = {}
    for name, part in parts.parts.items():
        mask = Image.new("L", parts.size, 0)
        mask.paste(images[name].getchannel("A"), (part.bbox[0], part.bbox[1]))
        masks[name] = mask
    overlay = Image.new("RGB", parts.size, (0, 0, 0))
    pairs: list[Overlap] = []
    names = list(parts.order)
    opaque = [0] + [255] * 255
    for index, left_name in enumerate(names):
        box_a = parts.parts[left_name].bbox
        for right_name in names[index + 1 :]:
            box_b = parts.parts[right_name].bbox
            x0 = max(box_a[0], box_b[0], 0)
            y0 = max(box_a[1], box_b[1], 0)
            x1 = min(box_a[2], box_b[2], parts.size[0])
            y1 = min(box_a[3], box_b[3], parts.size[1])
            if x0 >= x1 or y0 >= y1:
                continue
            box = (x0, y0, x1, y1)
            left = masks[left_name].crop(box).point(opaque)
            right = masks[right_name].crop(box).point(opaque)
            both = ImageChops.multiply(left, right)
            count = both.histogram()[255]
            if count:
                overlay.paste((255, 0, 255), (x0, y0), both)
                first, second = sorted((left_name, right_name))
                pairs.append(Overlap(first, second, count))
    pairs.sort(key=lambda item: (-item.pixels, item.a, item.b))
    return pairs, overlay


def check_rest(parts_path: Path, out_dir: Path, *, threshold: float = REST_THRESHOLD) -> RestReport:
    """Render a zero-key frame 0 and compare it to ``parts.json`` ``source``.

    Also writes the overlapping-alpha map. ``mean_abs`` is the average absolute
    RGB difference, 0..255. The report fails when that average is over ``threshold``.
    """
    parts = load_parts(parts_path)
    if parts.source is None:
        raise ValueError(f"{parts_path}: needs a source still for --check-rest")
    images = {name: Image.open(part.file).convert("RGBA") for name, part in parts.parts.items()}
    prepared: dict[str, tuple[Image.Image, tuple[float, float]]] = {}
    owned: list[Image.Image] = []
    background = None
    try:
        for name, image in images.items():
            baked, pivot, keep = prepare_part(image, parts.parts[name])
            prepared[name] = (baked, pivot)
            if keep:
                owned.append(baked)
        if parts.background is not None:
            background = Image.open(parts.background).convert("RGBA")
            if background.size != parts.size:
                raise ValueError(
                    f"background {parts.background} is {background.size}, rig is {parts.size}"
                )
        poses = {name: PartPose() for name in parts.parts}
        frame = render_frame(
            parts, images, poses, (0.0, 0.0), background=background, prepared=prepared
        )
        with Image.open(parts.source) as still:
            mean, peak, diff = _channel_diff(frame, still)
        pairs, overlay = overlap_map(parts, images)
    finally:
        for image in images.values():
            image.close()
        for image in owned:
            image.close()
        if background is not None:
            background.close()
    out_dir.mkdir(parents=True, exist_ok=True)
    diff_path = out_dir / "rest_diff.png"
    overlap_path = out_dir / "overlaps.png"
    diff.save(diff_path)
    overlay.save(overlap_path)
    return RestReport(mean, peak, threshold, diff_path, tuple(pairs), overlap_path)


@dataclass(frozen=True)
class StrayRegion:
    kind: str
    pixels: int
    bbox: tuple[int, int, int, int]


@dataclass(frozen=True)
class FrameArtefacts:
    frame: int
    stray_regions: tuple[StrayRegion, ...]
    off_canvas: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.stray_regions and not self.off_canvas


@dataclass(frozen=True)
class ArtefactReport:
    frames: tuple[FrameArtefacts, ...]

    @property
    def ok(self) -> bool:
        return all(item.ok for item in self.frames)

    @property
    def failing_frames(self) -> tuple[FrameArtefacts, ...]:
        return tuple(item for item in self.frames if not item.ok)


@dataclass(frozen=True)
class LoopReport:
    mean_abs: float
    max_abs: int
    threshold: float
    diff_path: Path
    frame_count: int

    @property
    def ok(self) -> bool:
        return self.mean_abs <= self.threshold


def _rest_figure_mask(
    parts: RigParts, images: dict[str, Image.Image], *, mask_path: Path | None = None
) -> Image.Image:
    """Binary-ish figure mask: explicit file, sibling ``figure_mask.png``, or rest part alpha."""
    candidate = mask_path
    if candidate is None:
        sibling = parts.path.parent / "figure_mask.png"
        if sibling.is_file():
            candidate = sibling
    if candidate is not None:
        with Image.open(candidate) as opened:
            mask = opened.convert("L")
        if mask.size != parts.size:
            mask.close()
            raise ValueError(f"figure mask {candidate} is {mask.size}, rig is {parts.size}")
        return mask
    mask = Image.new("L", parts.size, 0)
    for name, part in parts.parts.items():
        layer = Image.new("L", parts.size, 0)
        layer.paste(images[name].getchannel("A"), (part.bbox[0], part.bbox[1]))
        merged = ImageChops.lighter(mask, layer)
        mask.close()
        layer.close()
        mask = merged
    return mask


def _connected_regions(
    flags: bytearray, width: int, height: int, kind: str, min_pixels: int
) -> list[StrayRegion]:
    """8-connected components on a flat 0/1 flag buffer."""
    regions: list[StrayRegion] = []
    for start_y in range(height):
        row_offset = start_y * width
        for start_x in range(width):
            start_idx = row_offset + start_x
            if not flags[start_idx]:
                continue
            flags[start_idx] = 0
            queue: deque[tuple[int, int]] = deque([(start_x, start_y)])
            count = 0
            min_x = max_x = start_x
            min_y = max_y = start_y
            while queue:
                x, y = queue.popleft()
                count += 1
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, y)
                max_y = max(max_y, y)
                for dy in (-1, 0, 1):
                    ny = y + dy
                    if ny < 0 or ny >= height:
                        continue
                    nrow = ny * width
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nx = x + dx
                        if nx < 0 or nx >= width:
                            continue
                        nidx = nrow + nx
                        if flags[nidx]:
                            flags[nidx] = 0
                            queue.append((nx, ny))
            if count >= min_pixels:
                regions.append(StrayRegion(kind, count, (min_x, min_y, max_x + 1, max_y + 1)))
    regions.sort(key=lambda item: (-item.pixels, item.bbox))
    return regions


def check_frame_artefacts(
    frame: Image.Image,
    rest_composite: Image.Image,
    figure_mask: Image.Image,
    *,
    diff_threshold: int = ARTEFACT_DIFF_THRESHOLD,
    dark_luma: int = ARTEFACT_DARK_LUMA,
    bright_luma: int = ARTEFACT_BRIGHT_LUMA,
    min_pixels: int = ARTEFACT_MIN_PIXELS,
) -> tuple[StrayRegion, ...]:
    """Find stray dark or bright connected regions outside ``figure_mask`` not in rest."""
    if frame.size != rest_composite.size or frame.size != figure_mask.size:
        raise ValueError(
            f"artefact check size mismatch: frame={frame.size} "
            f"rest={rest_composite.size} mask={figure_mask.size}"
        )
    width, height = frame.size
    frame_rgb = frame.convert("RGB").tobytes()
    rest_rgb = rest_composite.convert("RGB").tobytes()
    mask_bytes = figure_mask.convert("L").tobytes()
    dark_flags = bytearray(width * height)
    bright_flags = bytearray(width * height)
    for idx, mask_val in enumerate(mask_bytes):
        if mask_val:
            continue
        base = idx * 3
        rf, gf, bf = frame_rgb[base], frame_rgb[base + 1], frame_rgb[base + 2]
        rr, gr, br = rest_rgb[base], rest_rgb[base + 1], rest_rgb[base + 2]
        if max(abs(rf - rr), abs(gf - gr), abs(bf - br)) < diff_threshold:
            continue
        luma = (299 * rf + 587 * gf + 114 * bf) // 1000
        if luma <= dark_luma:
            dark_flags[idx] = 1
        elif luma >= bright_luma:
            bright_flags[idx] = 1
    found = [
        *_connected_regions(dark_flags, width, height, "dark", min_pixels),
        *_connected_regions(bright_flags, width, height, "bright", min_pixels),
    ]
    found.sort(key=lambda item: (-item.pixels, item.kind, item.bbox))
    return tuple(found)


def check_artefacts(
    keys_path: Path,
    *,
    figure_mask: Path | None = None,
    diff_threshold: int = ARTEFACT_DIFF_THRESHOLD,
    dark_luma: int = ARTEFACT_DARK_LUMA,
    bright_luma: int = ARTEFACT_BRIGHT_LUMA,
    min_pixels: int = ARTEFACT_MIN_PIXELS,
) -> ArtefactReport:
    """Check frames for stray dark/bright regions outside the figure mask and off-canvas parts."""
    keys = load_keys(keys_path)
    parts = load_parts(keys.parts_path)
    expanded = expand_keys(keys, list(parts.parts))
    images = {name: Image.open(part.file).convert("RGBA") for name, part in parts.parts.items()}
    prepared: dict[str, tuple[Image.Image, tuple[float, float]]] = {}
    owned_images: list[Image.Image] = []
    background = None
    fx_cache: dict[int, Image.Image] = {}
    mask: Image.Image | None = None
    rest_composite: Image.Image | None = None
    results: list[FrameArtefacts] = []
    try:
        for name, image in images.items():
            baked, pivot, owned = prepare_part(image, parts.parts[name])
            prepared[name] = (baked, pivot)
            if owned:
                owned_images.append(baked)
        if parts.background is not None:
            background = Image.open(parts.background).convert("RGBA")
            if background.size != parts.size:
                raise ValueError(
                    f"background {parts.background} is {background.size}, rig is {parts.size}"
                )
        fx_cache = {frame: Image.open(path).convert("RGBA") for frame, path in keys.fx.items()}
        rest_poses = {name: PartPose() for name in parts.parts}
        rest_composite = render_frame(
            parts, images, rest_poses, (0.0, 0.0), background=background, prepared=prepared
        )
        mask = _rest_figure_mask(parts, images, mask_path=figure_mask)
        for index in range(keys.frames):
            root, poses = pose_at(expanded, keys.frames, keys.loop, index)
            hide = keys.hide.get(index, frozenset())
            placed = world_pivots(parts, poses, root)
            off_canvas = tuple(
                name
                for name in parts.order
                if name not in hide
                and _part_leaves_canvas(
                    prepared[name][0],
                    prepared[name][1],
                    placed[name][0],
                    placed[name][1],
                    poses[name].scale,
                    parts.size,
                )
            )
            frame = render_frame(
                parts,
                images,
                poses,
                root,
                hide=hide,
                fx=fx_cache.get(index),
                background=background,
                order=order_at(keys.order_overrides, index),
                prepared=prepared,
            )
            stray = check_frame_artefacts(
                frame,
                rest_composite,
                mask,
                diff_threshold=diff_threshold,
                dark_luma=dark_luma,
                bright_luma=bright_luma,
                min_pixels=min_pixels,
            )
            frame.close()
            results.append(FrameArtefacts(index, stray, off_canvas))
    finally:
        for image in images.values():
            image.close()
        for image in owned_images:
            image.close()
        if background is not None:
            background.close()
        for image in fx_cache.values():
            image.close()
        if mask is not None:
            mask.close()
        if rest_composite is not None:
            rest_composite.close()
    return ArtefactReport(tuple(results))


def check_loop(
    frame_paths: list[Path], out_dir: Path, *, threshold: float = REST_THRESHOLD
) -> LoopReport:
    """Diff the last rendered frame against frame 0 and write ``loop_diff.png``."""
    if not frame_paths:
        raise ValueError("no frames to loop-check")
    with Image.open(frame_paths[0]) as first, Image.open(frame_paths[-1]) as last:
        mean, peak, diff = _channel_diff(last.convert("RGB"), first.convert("RGB"))
    out_dir.mkdir(parents=True, exist_ok=True)
    diff_path = out_dir / "loop_diff.png"
    diff.save(diff_path)
    diff.close()
    return LoopReport(mean, peak, threshold, diff_path, len(frame_paths))


def _print_artefacts(report: ArtefactReport) -> None:
    failing = report.failing_frames
    print(f"artefacts: checked {len(report.frames)} frame(s); {len(failing)} failing")
    for item in failing:
        bits: list[str] = []
        if item.off_canvas:
            bits.append(f"off_canvas={','.join(item.off_canvas)}")
        if item.stray_regions:
            desc = ", ".join(f"{r.kind}:{r.pixels}px@{r.bbox}" for r in item.stray_regions)
            bits.append(f"stray=[{desc}]")
        print(f"  f{item.frame:04d} {' '.join(bits)}")
    print("artefacts: ok" if report.ok else "artefacts: FAIL")


def _print_loop(report: LoopReport) -> None:
    print(
        f"loop-diff mean_abs={report.mean_abs:.4f} max_abs={report.max_abs} "
        f"threshold={report.threshold} frames={report.frame_count}"
    )
    print(f"loop-diff png {report.diff_path}")
    print("loop-diff: ok" if report.ok else "loop-diff: FAIL")


def _print_rest(report: RestReport) -> None:
    print(
        f"rest-diff mean_abs={report.mean_abs:.4f} max_abs={report.max_abs} "
        f"threshold={report.threshold}"
    )
    print(f"rest-diff png {report.diff_path}")
    if report.overlaps:
        for pair in report.overlaps:
            print(f"overlap {pair.a}+{pair.b} {pair.pixels} px")
    else:
        print("overlaps: none")
    print(f"overlap map {report.overlap_path}")
    print("rest-diff: ok" if report.ok else "rest-diff: FAIL")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", nargs="?", type=Path, help="rp-rig-keys@1 JSON")
    parser.add_argument(
        "--check-rest",
        type=Path,
        default=None,
        metavar="PARTS",
        help="zero-key frame 0 against parts.json source; exit 1 over --threshold",
    )
    parser.add_argument("--threshold", type=float, default=REST_THRESHOLD)
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="output directory (default temp/renders/rigs/<stem>)",
    )
    parser.add_argument("--no-ogv", action="store_true", help="skip the Theora encode")
    parser.add_argument("--strip-count", type=int, default=STRIP_COUNT)
    parser.add_argument(
        "--debug-parts",
        action="store_true",
        help="write tinted, labelled per-part debug frames and debug_strip.png",
    )
    parser.add_argument(
        "--loop-check",
        action="store_true",
        help="diff the last rendered frame against frame 0; exit 1 over --threshold",
    )
    parser.add_argument(
        "--check-artefacts",
        action="store_true",
        help="check frames for stray dark/bright regions outside figure mask and off-canvas parts",
    )
    parser.add_argument(
        "--figure-mask",
        type=Path,
        default=None,
        help="optional figure mask PNG for --check-artefacts",
    )
    parser.add_argument(
        "--fx-only",
        action="store_true",
        help="render background plate + fx_overlays only, no part posing (T181 fx testbed)",
    )
    args = parser.parse_args(argv)
    if args.fx_only and args.check_rest is not None:
        parser.error("--fx-only renders no parts; drop --check-rest")
    if args.fx_only and args.check_artefacts:
        parser.error("--fx-only renders no parts; drop --check-artefacts")
    if args.check_rest is not None:
        out = args.out
        if out is None:
            out = Path(__file__).resolve().parents[3] / "temp" / "renders" / "rigs" / "check-rest"
        try:
            report = check_rest(args.check_rest, out, threshold=args.threshold)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"rig-preview: {exc}", file=sys.stderr)
            return 1
        _print_rest(report)
        return 0 if report.ok else 1
    if args.keys is None:
        parser.error("pass a keys file, or --check-rest PARTS")
    out = args.out
    if out is None:
        out = Path(__file__).resolve().parents[3] / "temp" / "renders" / "rigs" / args.keys.stem
    try:
        if args.fx_only:
            written = render_fx_only(
                args.keys,
                out,
                ogv=not args.no_ogv,
                strip_count=args.strip_count,
            )
        else:
            written = render_rig(
                args.keys,
                out,
                ogv=not args.no_ogv,
                strip_count=args.strip_count,
                debug_parts=args.debug_parts,
            )
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"rig-preview: {exc}", file=sys.stderr)
        return 1
    for path in written:
        print(path)
    exit_code = 0
    if args.check_artefacts:
        try:
            artefacts = check_artefacts(args.keys, figure_mask=args.figure_mask)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"rig-preview: {exc}", file=sys.stderr)
            return 1
        _print_artefacts(artefacts)
        if not artefacts.ok:
            exit_code = 1
    if args.loop_check:
        frame_paths = sorted(p for p in written if p.parent.name == "frames")
        try:
            loop_report = check_loop(frame_paths, out, threshold=args.threshold)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"rig-preview: {exc}", file=sys.stderr)
            return 1
        _print_loop(loop_report)
        if not loop_report.ok:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
