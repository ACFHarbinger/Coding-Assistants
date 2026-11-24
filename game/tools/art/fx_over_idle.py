#!/usr/bin/env python3
"""Composite cel smear arcs + impact flash over a kept idle `.ogv` (T175).

Produces an "attack read without body motion" ~1 s Ogg Theora clip on CPU
(Pillow + ffmpeg/ogv_encode), using the owner-kept idle clip as a clean base
and compositing RGBA FX overlays from ``fx/`` timed across the strike beat.

CPU only. No GPU, no Godot scene edits.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

COMFY_DIR = Path(__file__).resolve().parent / "comfyui"
if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))

import ogv_encode  # noqa: E402

DEFAULT_IDLE = Path("game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv")
DEFAULT_FX_DIR = Path("game/art/concepts/cards/measured_cut-rig/fx")
DEFAULT_OUT = Path("temp/renders/clips/measured-cut/measured-cut_attack-fx_idle-alert_seed7.ogv")

# 16 frames @ 16 fps = 1.00 s attack beat:
#   f00..f04: poised idle anticipation (f03..f04 subtle steel glint on blade)
#   f05..f07: 3-frame razor-thin Bezier slash crescent (fx_smear_01..03)
#   f08:      tangent-aligned impact slash-cross + subtle (-3, +2) camera punch
#   f09:      clean recoil settle (+1, -1) with zero ghost echo
#   f10..f15: clean living idle follow-through
DEFAULT_TIMELINE: dict[int, tuple[str, float]] = {
    5: ("fx_smear_01.png", 1.0),
    6: ("fx_smear_02.png", 1.0),
    7: ("fx_smear_03.png", 1.0),
    8: ("fx_impact_flash.png", 1.0),
}

DEFAULT_SHAKE: dict[int, tuple[int, int]] = {
    8: (-3, 2),
    9: (1, -1),
}


def decode_frames(clip: Path, out_dir: Path, max_frames: int) -> list[Path]:
    """Decode the first ``max_frames`` frames of ``clip`` to PNGs via ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH")
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = out_dir / "src_%04d.png"
    cmd = [
        ffmpeg,
        "-y",
        "-v",
        "error",
        "-i",
        str(clip),
        "-frames:v",
        str(max_frames),
        "-start_number",
        "0",
        str(pattern),
    ]
    subprocess.run(cmd, check=True)
    frames = sorted(out_dir.glob("src_*.png"))
    if len(frames) < max_frames:
        raise RuntimeError(f"decoded only {len(frames)} frames from {clip} (needed {max_frames})")
    return frames


def shift_clamp(image: Image.Image, dx: int, dy: int) -> Image.Image:
    """Shift an RGB/RGBA image by (dx, dy) clamping border pixels so no black edges appear."""
    if dx == 0 and dy == 0:
        return image
    w, h = image.size
    out = image.copy()
    # Paste shifted copy, then fill exposed 1-3px strips by edge replication.
    shifted = ImageChops.offset(image, dx, dy)
    out.paste(shifted, (0, 0))
    if dx < 0:
        strip = image.crop((w - 1, 0, w, h)).resize((-dx, h), Image.Resampling.NEAREST)
        out.paste(strip, (w + dx, 0))
    elif dx > 0:
        strip = image.crop((0, 0, 1, h)).resize((dx, h), Image.Resampling.NEAREST)
        out.paste(strip, (0, 0))
    if dy < 0:
        strip = out.crop((0, h - 1, w, h)).resize((w, -dy), Image.Resampling.NEAREST)
        out.paste(strip, (0, h + dy))
    elif dy > 0:
        strip = out.crop((0, 0, w, 1)).resize((w, dy), Image.Resampling.NEAREST)
        out.paste(strip, (0, 0))
    return out


def scale_alpha(overlay: Image.Image, factor: float) -> Image.Image:
    """Scale the alpha channel of an RGBA overlay by ``factor`` in [0, 1]."""
    if factor >= 0.999:
        return overlay
    r, g, b, a = overlay.split()
    a = a.point(lambda v: max(0, min(255, round(v * factor))))
    return Image.merge("RGBA", (r, g, b, a))


def draw_blade_glint(
    size: tuple[int, int], *, cx: int, cy: int, radius: int, alpha: int
) -> Image.Image:
    """Small crisp cel 4-point steel glint on the poised dagger edge (anticipation)."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    r_long = radius
    r_short = max(4, round(radius * 0.55))
    w = max(2, round(radius * 0.18))
    pts = [
        (cx, cy - r_long),
        (cx + w, cy - w),
        (cx + r_short, cy),
        (cx + w, cy + w),
        (cx, cy + r_long),
        (cx - w, cy + w),
        (cx - r_short, cy),
        (cx - w, cy - w),
    ]
    draw.polygon(pts, fill=(255, 250, 238, alpha), outline=(30, 24, 36, min(255, alpha)))
    return layer


def compose_attack_clip(
    idle_ogv: Path,
    fx_dir: Path,
    out_ogv: Path,
    *,
    frames_count: int = 16,
    fps: float = 16.0,
    fx_offset: tuple[int, int] = (0, 0),
    keep_frames_dir: Path | None = None,
    crops_out: Path | None = None,
) -> Path:
    """Decode idle frames, composite cel FX overlays, and encode Godot-loadable Ogg Theora."""
    out_ogv.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rp_fx_idle_") as tmp:
        tmp_path = Path(tmp)
        src_paths = decode_frames(idle_ogv, tmp_path / "src", frames_count)
        comp_dir = keep_frames_dir if keep_frames_dir is not None else (tmp_path / "comp")
        comp_dir.mkdir(parents=True, exist_ok=True)

        with Image.open(src_paths[0]) as probe:
            frame_size = probe.size

        # Pre-load and resize FX overlays to match the idle frame resolution cleanly.
        fx_cache: dict[str, Image.Image] = {}
        for filename, _ in DEFAULT_TIMELINE.values():
            if filename in fx_cache:
                continue
            fx_path = fx_dir / filename
            if not fx_path.is_file():
                raise FileNotFoundError(f"missing FX overlay: {fx_path}")
            with Image.open(fx_path) as raw_fx:
                resized = raw_fx.convert("RGBA").resize(frame_size, Image.Resampling.LANCZOS)
                if fx_offset != (0, 0):
                    shifted = Image.new("RGBA", frame_size, (0, 0, 0, 0))
                    shifted.paste(resized, fx_offset)
                    fx_cache[filename] = shifted
                else:
                    fx_cache[filename] = resized

        # Blade anticipation glint position scaled from measured idle dagger tip (130, 320)
        gx = round(130 * frame_size[0] / 864) + fx_offset[0]
        gy = round(320 * frame_size[1] / 1152) + fx_offset[1]
        glints = {
            3: draw_blade_glint(frame_size, cx=gx, cy=gy, radius=14, alpha=215),
            4: draw_blade_glint(frame_size, cx=gx - 2, cy=gy, radius=21, alpha=250),
        }

        rendered: list[Path] = []
        for idx, src_path in enumerate(src_paths):
            with Image.open(src_path) as base_im:
                frame = base_im.convert("RGBA")
            dx, dy = DEFAULT_SHAKE.get(idx, (0, 0))
            if dx or dy:
                frame = shift_clamp(frame, dx, dy)
            if idx in glints:
                frame.alpha_composite(glints[idx])
            if idx in DEFAULT_TIMELINE:
                fname, alpha_scale = DEFAULT_TIMELINE[idx]
                ov = scale_alpha(fx_cache[fname], alpha_scale)
                frame.alpha_composite(ov)
            out_frame = comp_dir / f"frame_{idx:04d}.png"
            frame.convert("RGB").save(out_frame)
            rendered.append(out_frame)

        # Encode via pinned ogv_encode flags (libtheora -q:v 8 -an) at exact fps.
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on PATH")
        cmd = [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-framerate",
            f"{fps:g}",
            "-i",
            str(comp_dir / "frame_%04d.png"),
            "-c:v",
            "libtheora",
            "-q:v",
            str(ogv_encode.DEFAULT_QUALITY),
            "-an",
            str(out_ogv),
        ]
        subprocess.run(cmd, check=True)

        if crops_out is not None:
            build_crops_sheet(rendered, crops_out)
    return out_ogv


def build_crops_sheet(frame_paths: list[Path], out_path: Path) -> Path:
    """Save 100% native-pixel crops (4x2 grid) of key attack-beat frames for visual QA."""
    sel = [0, 4, 5, 6, 7, 8, 9, len(frame_paths) - 1]
    labels = {
        0: "f00 rest idle",
        4: "f04 blade glint",
        5: "f05 fx_smear_01",
        6: "f06 fx_smear_02",
        7: "f07 fx_smear_03",
        8: "f08 impact flash",
        9: "f09 settle echo",
        len(frame_paths) - 1: f"f{len(frame_paths) - 1:02d} idle end",
    }
    # 100% native 360x360 crop covering upper body, face, dagger arm & full slash arc on 480x640
    box = (0, 20, 360, 380)
    cw, ch = box[2] - box[0], box[3] - box[1]
    hdr = 22
    sheet = Image.new("RGB", (4 * cw, 2 * (ch + hdr)), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for i, f_idx in enumerate(sel):
        with Image.open(frame_paths[f_idx]) as im:
            crop = im.crop(box)
        x = (i % 4) * cw
        y = (i // 4) * (ch + hdr)
        sheet.paste(crop, (x, y + hdr))
        draw.text((x + 8, y + 4), labels[f_idx], fill=(240, 240, 245))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Composite cel FX overlays over a kept idle .ogv")
    parser.add_argument("--idle", type=Path, default=DEFAULT_IDLE, help="Input keeper idle .ogv")
    parser.add_argument(
        "--fx-dir", type=Path, default=DEFAULT_FX_DIR, help="Directory containing fx_*.png"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output .ogv path")
    parser.add_argument(
        "--frames", type=int, default=16, help="Number of frames to decode (~1 s at 16 fps)"
    )
    parser.add_argument("--fps", type=float, default=16.0, help="Output frame rate")
    parser.add_argument(
        "--fx-dx", type=int, default=0, help="Horizontal pixel offset for FX overlays"
    )
    parser.add_argument(
        "--fx-dy", type=int, default=0, help="Vertical pixel offset for FX overlays"
    )
    parser.add_argument(
        "--frames-dir", type=Path, default=None, help="Optional directory to save composited PNGs"
    )
    parser.add_argument(
        "--crops-out", type=Path, default=None, help="Optional 100%% native crop QA sheet PNG"
    )
    args = parser.parse_args(argv)
    out = compose_attack_clip(
        args.idle,
        args.fx_dir,
        args.out,
        frames_count=args.frames,
        fps=args.fps,
        fx_offset=(args.fx_dx, args.fx_dy),
        keep_frames_dir=args.frames_dir,
        crops_out=args.crops_out,
    )
    print(f"fx-over-idle: wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
