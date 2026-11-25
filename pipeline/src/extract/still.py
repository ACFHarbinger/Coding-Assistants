"""Single-frame JPEG stills and image thumbnails (desk scrub preview + gallery).

``still``: one frame at ``t_ms`` via input-side ``-ss`` (a seek, not a decode
from the start), scaled to ``width`` px, written as JPEG. Fast preview mode
(default) seeks to the nearest keyframe and decodes forward to the exact frame
(ffmpeg's accurate seek), with a downscale in the decoder-side filter chain and
no colour-managed conversion; ``--fast`` (``accurate=False``) snaps to the
keyframe (``-noaccurate_seek``) for sub-100 ms scrubbing at the cost of up to a
GOP of time error. ``thumb``: any image (png/jpg/webp/gif first frame) resized
to a max width as JPEG. Both are cached by the caller, never upscale, and write
only to the given output path (checked against the forbidden trees).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .desk import DeskExtractError, _check_out_dir, _check_source
from .ffmpeg_decode import _require_bin, _run_capture_stderr


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) from a JPEG's SOFn marker; None when not found."""
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seglen = int.from_bytes(data[i + 2 : i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7 : i + 9], "big"), int.from_bytes(data[i + 5 : i + 7], "big")
        i += 2 + seglen
    return None


def _prep_out(out: Path | str) -> Path:
    out_path = Path(out).expanduser()
    _check_out_dir(out_path.parent)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    return out_path


def _result(out_path: Path, **extra: Any) -> dict[str, Any]:
    if not out_path.is_file() or out_path.stat().st_size == 0:
        raise DeskExtractError(f"ffmpeg produced no image at {out_path}")
    dims = jpeg_size(out_path.read_bytes()) or (0, 0)
    return {"path": str(out_path), "width": dims[0], "height": dims[1],
            "size_bytes": out_path.stat().st_size, **extra}


def still_frame(
    source: Path | str,
    t_ms: int,
    out: Path | str,
    *,
    width: int = 640,
    quality: int = 5,
    accurate: bool = True,
) -> dict[str, Any]:
    """Write one JPEG frame at ``t_ms`` -> ``{path, t_ms, width, height, size_bytes}``."""
    src = _check_source(Path(source))
    if src.is_dir():
        raise DeskExtractError("still needs a video file, not a folder")
    if t_ms < 0:
        raise DeskExtractError("t_ms must be >= 0")
    if not 16 <= width <= 7680:
        raise DeskExtractError("width must be in 16..7680")
    out_path = _prep_out(out)
    cmd = [
        _require_bin("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{t_ms / 1000:.3f}",
        *([] if accurate else ["-noaccurate_seek"]),
        "-i", str(src), "-map", "0:v:0", "-frames:v", "1", "-an", "-sn", "-dn",
        "-vf", f"scale='min({int(width)},iw)':-2:flags=fast_bilinear,format=yuvj420p",
        "-q:v", str(int(quality)), "-f", "image2", str(out_path),
    ]
    _run_capture_stderr(cmd, check=True)
    clamped = False
    if not out_path.is_file() or out_path.stat().st_size == 0:
        # t_ms is past the end of the file: fall back to the last frames.
        i = cmd.index("-ss")
        cmd[i : i + 2] = ["-sseof", "-0.3"]
        _run_capture_stderr(cmd, check=True)
        clamped = True
    return _result(out_path, t_ms=int(t_ms), clamped=clamped)


def thumb_image(source: Path | str, out: Path | str, *, width: int = 240, quality: int = 4) -> dict[str, Any]:
    """Resize any image (first frame for gif) to at most ``width`` px wide as JPEG."""
    src = _check_source(Path(source))
    if src.is_dir():
        raise DeskExtractError("thumb needs an image file, not a folder")
    if not 8 <= width <= 7680:
        raise DeskExtractError("width must be in 8..7680")
    out_path = _prep_out(out)
    cmd = [
        _require_bin("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(src), "-frames:v", "1", "-an",
        "-vf", f"scale='min({int(width)},iw)':-2:flags=lanczos,format=yuvj420p",
        "-q:v", str(int(quality)), "-f", "image2", str(out_path),
    ]
    _run_capture_stderr(cmd, check=True)
    return _result(out_path)
