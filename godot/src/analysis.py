"""Sprite inspection and analysis helpers for the godot MCP server."""

from __future__ import annotations

from collections import Counter
from typing import Any

from mcp_common import error_response
from PIL import Image

from spritesheet import is_power_of_two, next_power_of_two
from toolchain import resolve_path


def analyze_sprite_impl(image_path: str, top_colors_limit: int = 10) -> dict[str, Any]:
    """Inspect a sprite PNG: dimensions, alpha bbox, POT/alignment checks, palette, pivots."""
    path = resolve_path(image_path)
    if not path.is_file():
        return error_response(f"Image not found: {path}")

    try:
        with Image.open(path) as raw:
            orig_mode = raw.mode
            has_alpha = "A" in raw.getbands() or "transparency" in raw.info
            im = raw.convert("RGBA")
    except Exception as exc:
        return error_response(f"Failed to open image: {exc}")

    w, h = im.size
    total_pixels = w * h
    bbox = im.getbbox()
    if bbox is not None:
        bx0, by0, bx1, by1 = bbox
        bw, bh = bx1 - bx0, by1 - by0
        alpha_bbox: dict[str, int] | None = {"x": bx0, "y": by0, "w": bw, "h": bh}
    else:
        alpha_bbox = None

    if hasattr(im, "get_flattened_data"):
        pixels = list(im.get_flattened_data())
    else:
        pixels = list(im.getdata())
    visible_rgba = [p for p in pixels if p[3] > 0]
    opaque_count = len(visible_rgba)
    transparent_count = total_pixels - opaque_count
    transparent_ratio = (
        round(transparent_count / total_pixels, 4) if total_pixels else 0.0
    )

    rgba_counts = Counter(visible_rgba)
    unique_rgb = {(r, g, b) for (r, g, b, _) in rgba_counts}
    limit = max(1, min(top_colors_limit, 32))
    top_colors = []
    for (r, g, b, a), cnt in rgba_counts.most_common(limit):
        top_colors.append(
            {
                "hex": f"#{r:02x}{g:02x}{b:02x}{a:02x}",
                "rgba": [r, g, b, a],
                "count": cnt,
                "ratio": round(cnt / opaque_count, 4) if opaque_count else 0.0,
            }
        )

    def _pivot(px: float, py: float) -> dict[str, Any]:
        return {
            "x": round(px, 2),
            "y": round(py, 2),
            "normalized": {
                "x": round(px / w, 4) if w else 0.0,
                "y": round(py / h, 4) if h else 0.0,
            },
        }

    pivots: dict[str, Any] = {
        "center": _pivot(w / 2.0, h / 2.0),
        "bottom_center": _pivot(w / 2.0, float(h)),
    }
    if alpha_bbox is not None:
        pivots["bbox_center"] = _pivot(
            alpha_bbox["x"] + alpha_bbox["w"] / 2.0,
            alpha_bbox["y"] + alpha_bbox["h"] / 2.0,
        )
        pivots["bbox_bottom_center"] = _pivot(
            alpha_bbox["x"] + alpha_bbox["w"] / 2.0,
            float(alpha_bbox["y"] + alpha_bbox["h"]),
        )

    trim_w_saved = (w - alpha_bbox["w"]) if alpha_bbox else w
    trim_h_saved = (h - alpha_bbox["h"]) if alpha_bbox else h

    return {
        "ok": True,
        "path": str(path),
        "dimensions": {"width": w, "height": h},
        "mode": orig_mode,
        "has_alpha": has_alpha,
        "alpha_bbox": alpha_bbox,
        "opaque_pixel_count": opaque_count,
        "transparent_ratio": transparent_ratio,
        "trim_savings": {
            "can_trim": (trim_w_saved > 0 or trim_h_saved > 0),
            "width_saved": trim_w_saved,
            "height_saved": trim_h_saved,
        },
        "alignment": {
            "is_power_of_two": is_power_of_two(w) and is_power_of_two(h),
            "width_pot": is_power_of_two(w),
            "height_pot": is_power_of_two(h),
            "next_pot": {"w": next_power_of_two(w), "h": next_power_of_two(h)},
            "divisible_by_4": (w % 4 == 0 and h % 4 == 0),
            "divisible_by_8": (w % 8 == 0 and h % 8 == 0),
            "divisible_by_16": (w % 16 == 0 and h % 16 == 0),
            "is_square": (w == h),
        },
        "colors": {
            "unique_rgba_count": len(rgba_counts),
            "unique_rgb_count": len(unique_rgb),
            "top_colors": top_colors,
        },
        "pivot_suggestions": pivots,
    }
