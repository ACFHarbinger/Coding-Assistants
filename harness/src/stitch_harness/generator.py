"""Synthetic sequences with known camera and foreground truth.

The cases CI always generates are procedural. They are not the owner's frozen
evaluation clips. Those stay on the owner's machine; see :mod:`stitch_harness.frozen`.

Geometry is fixed by the case id. ``seed`` is reserved so a later texture
variant can vary without changing the ground-truth poses. The same case id
and seed always produce the same pixels.
"""

from __future__ import annotations

from .cases import Box, FrameTruth, Pose, SyntheticCase, SyntheticFrame
from .image import Image, blank, box_blur, fill_rect, from_buffer, put, quantize_blocks, sample

FRAME_W = 96
FRAME_H = 64
FPS = 24
FRAME_COUNT = 8
DEFAULT_SEED = 137

SAMPLING = (
    "src = center + (frame - center) / scale + (tx, ty); "
    "frame 0 is identity; content shifts left as tx grows"
)

# Screen-fixed figure. The box covers both arm drawings.
_FIG_X = 26
_FIG_Y = 8
FACE_BOX = Box(_FIG_X + 8, _FIG_Y + 1, 12, 13)
TORSO_BOX = Box(_FIG_X + 6, _FIG_Y + 14, 16, 20)
FOREGROUND_BOX = Box(_FIG_X + 6, _FIG_Y + 1, 22, 48)

_SKY = (176, 198, 206)
_HILL = (92, 122, 96)
_POLE = (36, 40, 48)
_SKIN = (232, 196, 170)
_INK = (28, 26, 34)
_JACKET = (52, 78, 128)
_STRIPE = (214, 198, 150)
_LEG = (36, 40, 58)

CASE_IDS = (
    "flat_pan",
    "zoom",
    "moving_foreground",
    "subpixel_pan",
    "compression_noise",
    "extractor_quality",
)

# Amendment kinds that must be frozen before tuning, and their synthetic stand-ins.
FROZEN_KIND_TO_CASE = {
    "flat_background_pan": "flat_pan",
    "zoom": "zoom",
    "moving_foreground": "moving_foreground",
}


def _camera(index: int, case_id: str) -> Pose:
    if case_id == "flat_pan":
        return Pose(tx=index * 0.5, ty=0.0, scale=1.0)
    if case_id == "zoom":
        return Pose(tx=0.0, ty=0.0, scale=1.0 + index * 0.04)
    if case_id == "moving_foreground":
        return Pose(tx=float(index) * 1.25, ty=0.0, scale=1.0)
    if case_id == "subpixel_pan":
        return Pose(tx=index * (1.0 / 3.0), ty=index * 0.25, scale=1.0)
    if case_id in ("compression_noise", "extractor_quality"):
        return Pose(tx=float(index), ty=0.0, scale=1.0)
    raise KeyError(case_id)


def _label(index: int, case_id: str, drawing: int, prev_drawing: int) -> tuple[str, int]:
    if index > 0 and drawing != prev_drawing:
        # Drawings change at frames 3 and 6 in moving_foreground: holds 0, 1, 2.
        hold = drawing
        return "pose_change", hold
    if case_id == "zoom":
        return "pan_static", 0
    if case_id == "moving_foreground":
        return "pan_static", drawing
    # Every other CI case has a non-zero per-frame camera step.
    return "pan_static", 0


def _drawing(index: int, case_id: str) -> int:
    if case_id != "moving_foreground":
        return 0
    if index >= 6:
        return 2
    if index >= 3:
        return 1
    return 0


def _plate(case_id: str, travel_x: float, travel_y: float) -> Image:
    margin = 4
    width = FRAME_W + int(travel_x) + margin + 2
    height = FRAME_H + int(travel_y) + margin + 2
    buf = bytearray(blank(width, height, _SKY).rgb)
    if case_id == "flat_pan":
        # Flat cel sky, one pole, one hill. Enough of an edge to measure a
        # sub-pixel pan, not a hatched texture.
        fill_rect(buf, width, height, 0, height - 16, width, 16, _HILL)
        fill_rect(buf, width, height, 40, 0, 3, height, _POLE)
    elif case_id == "zoom":
        fill_rect(buf, width, height, 8, 8, 28, 18, (186, 92, 78))
        fill_rect(buf, width, height, 48, 30, 22, 22, (64, 86, 140))
        fill_rect(buf, width, height, 20, 40, 10, 16, (220, 200, 120))
    else:
        # Hard-edged rectangles at uneven spacing so a pan is observable and
        # a flat-region matcher still has nothing periodic to lock onto.
        fill_rect(buf, width, height, 6, 10, 14, 22, (70, 90, 120))
        fill_rect(buf, width, height, 36, 18, 8, 30, (150, 96, 72))
        fill_rect(buf, width, height, 58, 8, 18, 12, (90, 130, 96))
        fill_rect(buf, width, height, 12, 44, 30, 8, (40, 44, 52))
    return from_buffer(width, height, buf)


def _paint_figure(buf: bytearray, drawing: int) -> None:
    ox, oy = _FIG_X, _FIG_Y
    fill_rect(buf, FRAME_W, FRAME_H, ox + 8, oy + 1, 12, 13, _SKIN)
    put(buf, FRAME_W, ox + 10, oy + 6, _INK)
    put(buf, FRAME_W, ox + 16, oy + 6, _INK)
    for yy in range(oy + 4, oy + 12):
        put(buf, FRAME_W, ox + 13, yy, _INK)
    fill_rect(buf, FRAME_W, FRAME_H, ox + 6, oy + 14, 16, 20, _JACKET)
    fill_rect(buf, FRAME_W, FRAME_H, ox + 12, oy + 14, 3, 20, _STRIPE)
    put(buf, FRAME_W, ox + 9, oy + 20, _INK)
    put(buf, FRAME_W, ox + 9, oy + 26, _INK)
    fill_rect(buf, FRAME_W, FRAME_H, ox + 7, oy + 34, 5, 14, _LEG)
    fill_rect(buf, FRAME_W, FRAME_H, ox + 16, oy + 34, 5, 14, _LEG)
    if drawing % 2 == 0:
        fill_rect(buf, FRAME_W, FRAME_H, ox + 22, oy + 16, 5, 12, _JACKET)
    else:
        fill_rect(buf, FRAME_W, FRAME_H, ox + 22, oy + 4, 5, 12, _JACKET)


def _render(plate: Image, camera: Pose, drawing: int | None) -> Image:
    cx = (FRAME_W - 1) / 2.0
    cy = (FRAME_H - 1) / 2.0
    buf = bytearray(FRAME_W * FRAME_H * 3)
    for y in range(FRAME_H):
        src_y = cy + (y - cy) / camera.scale + camera.ty
        for x in range(FRAME_W):
            src_x = cx + (x - cx) / camera.scale + camera.tx
            put(buf, FRAME_W, x, y, sample(plate, src_x, src_y))
    if drawing is not None:
        _paint_figure(buf, drawing)
    return from_buffer(FRAME_W, FRAME_H, buf)


def _degrade(image: Image, case_id: str, index: int) -> tuple[Image, tuple[str, ...]]:
    if case_id == "compression_noise":
        return quantize_blocks(image, 8), ()
    if case_id != "extractor_quality":
        return image, ()
    if index == 2:
        return box_blur(image, 1), ("blur",)
    if index == 4:
        buf = bytearray(image.rgb)
        fill_rect(buf, image.width, image.height, 0, 0, image.width, 8, (0, 0, 0))
        fill_rect(buf, image.width, image.height, 0, image.height - 8, image.width, 8, (0, 0, 0))
        return from_buffer(image.width, image.height, buf), ("border",)
    if index == 6:
        buf = bytearray(image.rgb)
        fill_rect(buf, image.width, image.height, 8, image.height - 16, image.width - 16, 10, (16, 16, 20))
        fill_rect(buf, image.width, image.height, 18, image.height - 13, 22, 3, (220, 220, 210))
        fill_rect(buf, image.width, image.height, 46, image.height - 13, 14, 3, (220, 220, 210))
        return from_buffer(image.width, image.height, buf), ("subtitle",)
    return image, ()


_DESCRIPTIONS = {
    "flat_pan": "Flat cel sky, one pole and a hill, panning 0.5 px per frame.",
    "zoom": "Isotropic zoom about the frame centre, scale 1.00 to 1.28, no pan.",
    "moving_foreground": (
        "Background pans 1.25 px per frame. A screen-fixed figure changes "
        "drawing at frames 3 and 6. Camera truth ignores the figure."
    ),
    "subpixel_pan": "Textured plate, camera step (1/3, 0.25) px per frame.",
    "compression_noise": (
        "1 px per frame pan whose frames are 8x8 block-averaged. "
        "Poses are the pre-quantization camera. This is not an H.264 encode."
    ),
    "extractor_quality": (
        "1 px per frame pan. Frame 2 is box-blurred, frame 4 is letterboxed, "
        "frame 6 carries a subtitle blob. Flags are ground truth for the extractor."
    ),
}


def max_travel(case_id: str) -> tuple[float, float]:
    last = _camera(FRAME_COUNT - 1, case_id)
    # Zoom samples a smaller window, so the plate does not need extra travel.
    if case_id == "zoom":
        return 2.0, 2.0
    return abs(last.tx) + 2.0, abs(last.ty) + 2.0


def generate(case_id: str, *, seed: int = DEFAULT_SEED) -> SyntheticCase:
    """Build one synthetic case. ``seed`` does not change the poses."""
    if case_id not in CASE_IDS:
        known = ", ".join(CASE_IDS)
        raise KeyError(f"unknown case {case_id!r}; expected one of: {known}")
    if seed < 0:
        raise ValueError("seed must be >= 0")
    travel_x, travel_y = max_travel(case_id)
    plate = _plate(case_id, travel_x, travel_y)
    has_figure = case_id == "moving_foreground"
    frames: list[SyntheticFrame] = []
    prev_drawing = 0
    for index in range(FRAME_COUNT):
        camera = _camera(index, case_id)
        drawing = _drawing(index, case_id)
        label, hold_id = _label(index, case_id, drawing, prev_drawing)
        prev_drawing = drawing
        image, flags = _degrade(
            _render(plate, camera, drawing if has_figure else None),
            case_id,
            index,
        )
        truth = FrameTruth(
            index=index,
            t_start=index / FPS,
            t_end=(index + 1) / FPS,
            camera=camera,
            drawing=drawing,
            label=label,
            hold_id=hold_id,
            flags=flags,
            foreground_box=FOREGROUND_BOX if has_figure else None,
        )
        frames.append(SyntheticFrame(truth=truth, image=image))
    degraded: tuple[str, ...] = ()
    notes: list[str] = []
    if case_id == "compression_noise":
        degraded = ("block_quantize_8",)
        notes.append(
            "Block averaging stands in for codec noise so CI stays free of ffmpeg. "
            "A real H.264 or HEVC pass belongs on the owner's frozen set."
        )
    if case_id == "moving_foreground":
        notes.append(
            "The figure is screen-fixed. A matcher that locks onto it reports "
            "a zero camera shift and fails translation_rmse."
        )
    return SyntheticCase(
        case_id=case_id,
        seed=seed,
        width=FRAME_W,
        height=FRAME_H,
        fps=FPS,
        anchor=0,
        parent_video_id=f"synthetic:{case_id}",
        description=_DESCRIPTIONS[case_id],
        sampling=SAMPLING,
        frames=tuple(frames),
        face_box=FACE_BOX if has_figure else None,
        torso_box=TORSO_BOX if has_figure else None,
        degraded=degraded,
        notes=tuple(notes),
    )


def generate_suite(*, seed: int = DEFAULT_SEED) -> tuple[SyntheticCase, ...]:
    return tuple(generate(case_id, seed=seed) for case_id in CASE_IDS)
