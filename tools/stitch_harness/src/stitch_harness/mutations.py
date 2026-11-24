"""Mutations applied to a rendered frame or a single-pose composite.

Each mutation returns a new image and leaves the ground-truth poses alone.
The stitcher gates then have to reject the picture even when the reported
poses match the camera. Names match the old stitcher's known-bad classes
where that class is a picture defect (duplicated torso, torn face).
"""

from __future__ import annotations

from collections.abc import Callable

from .cases import Box
from .image import Image, blend_shifted, box_blur, fill_rect, from_buffer, paste_rect, quantize_blocks, shift_rows

Mutation = Callable[[Image], Image]


def duplicate_torso(image: Image, torso: Box, *, gap: int = 6) -> Image:
    """Paste a second copy of the torso to its right. The original stays."""
    return paste_rect(image, torso.x, torso.y, torso.w, torso.h, torso.x + torso.w + gap, torso.y)


def tear_face(image: Image, face: Box, *, shift: int = 3) -> Image:
    """Shift the lower half of the face box. The nose line breaks."""
    fill = image.get(face.x, face.y)
    mid = face.y + face.h // 2
    return shift_rows(image, face.x, face.y, face.w, face.h, mid, shift, fill)


def seam_step(image: Image, *, cut: int | None = None, delta: int = 48) -> Image:
    """Raise every pixel to the right of a full-height cut."""
    x0 = image.width // 2 if cut is None else cut
    buf = bytearray(image.rgb)
    for y in range(image.height):
        for x in range(x0, image.width):
            r, g, b = image.get(x, y)
            i = (y * image.width + x) * 3
            buf[i] = min(255, r + delta)
            buf[i + 1] = min(255, g + delta)
            buf[i + 2] = min(255, b + delta)
    return from_buffer(image.width, image.height, buf)


def periodic_ghost(image: Image, *, shift: int = 28, alpha: float = 0.55) -> Image:
    """Blend a copy of the image onto itself, shifted along x."""
    return blend_shifted(image, shift, 0, alpha)


def compression_blocks(image: Image, *, block: int = 8) -> Image:
    return quantize_blocks(image, block)


def blur_frame(image: Image) -> Image:
    return box_blur(image, 1)


def letterbox(image: Image, *, bars: int = 8) -> Image:
    buf = bytearray(image.rgb)
    fill_rect(buf, image.width, image.height, 0, 0, image.width, bars, (0, 0, 0))
    fill_rect(buf, image.width, image.height, 0, image.height - bars, image.width, bars, (0, 0, 0))
    return from_buffer(image.width, image.height, buf)


def subtitle_blob(image: Image) -> Image:
    buf = bytearray(image.rgb)
    top = image.height - 16
    fill_rect(buf, image.width, image.height, 8, top, image.width - 16, 10, (16, 16, 20))
    fill_rect(buf, image.width, image.height, 18, top + 3, 22, 3, (220, 220, 210))
    fill_rect(buf, image.width, image.height, 46, top + 3, 14, 3, (220, 220, 210))
    return from_buffer(image.width, image.height, buf)


# Names a caller can list. Region-bearing mutations are functions in this
# module; the registry is the ones that need only an image.
MUTATION_IDS = (
    "duplicated_torso",
    "torn_face",
    "seam_step",
    "periodic_ghost",
    "compression_blocks",
    "box_blur",
    "letterbox",
    "subtitle_blob",
)

IMAGE_MUTATIONS: dict[str, Mutation] = {
    "seam_step": seam_step,
    "periodic_ghost": periodic_ghost,
    "compression_blocks": compression_blocks,
    "box_blur": blur_frame,
    "letterbox": letterbox,
    "subtitle_blob": subtitle_blob,
}


def apply_image_mutation(name: str, image: Image) -> Image:
    try:
        fn = IMAGE_MUTATIONS[name]
    except KeyError as exc:
        known = ", ".join(sorted(IMAGE_MUTATIONS))
        raise KeyError(f"unknown image mutation {name!r}; expected one of: {known}") from exc
    return fn(image)
