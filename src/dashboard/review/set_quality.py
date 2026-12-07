# Ported from Project-Dark-Star control/src/datasets/warn.py, control/src/datasets/diversity.py, control/src/datasets/agent_api.py and control/src/datasets/frames.py at 7d720ab; adapted for Rogue Play.
"""Helpers for curation sets: sharpness, aspect buckets, revision stamps, frame plans.

Stdlib only. The measures are pure. ``listing`` and ``local_path`` only ``lstat``;
nothing here reads file contents, writes, moves, deletes, or runs a process.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path

# Dark Star's cutoff. Flat images measure 0; one hard edge on a 1024px frame sits just above.
LAPLACIAN_VARIANCE_MIN = 50.0
DEFAULT_FRAMES = 24
MAX_FRAMES = 40

# The container line is indented and starts the line, so a comment or the input
# path that holds the same words is not read as the length of the file.
_DURATION_RE = re.compile(r"^\s*Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)", re.MULTILINE)
# pathlib stores ``ftp://host/a`` as ``ftp:/host/a``. Any scheme, not only http.
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:/")


def gray_rows(width: int, bpp: int, rows: list[bytearray]) -> list[list[int]]:
    """8-bit luma per pixel, the same integer formula Pillow uses for ``convert("L")``."""
    out = []
    for row in rows:
        reds = row[0 : width * bpp : bpp]
        greens = row[1 : width * bpp : bpp]
        blues = row[2 : width * bpp : bpp]
        out.append(
            [
                (r * 19595 + g * 38470 + b * 7471 + 0x8000) >> 16
                for r, g, b in zip(reds, greens, blues)
            ]
        )
    return out


def laplacian_variance(width: int, height: int, bpp: int, rows: list[bytearray]) -> float:
    """Variance of a 3x3 Laplacian over the interior of the luma image.

    Matches Dark Star's Pillow ``ImageFilter.Kernel`` pass: results are clipped to
    0..255 as an 8-bit filter does, and the one-pixel border is ignored. Under 3x3
    returns 0.0.
    """
    if width < 3 or height < 3:
        return 0.0
    gray = gray_rows(width, bpp, rows)
    count = 0
    total = 0
    squares = 0
    for y in range(1, height - 1):
        up, mid, down = gray[y - 1], gray[y], gray[y + 1]
        for a, b, left, right, centre in zip(up[1:-1], down[1:-1], mid[:-2], mid[2:], mid[1:-1]):
            value = a + b + left + right - 4 * centre
            value = 0 if value < 0 else min(value, 255)
            total += value
            squares += value * value
            count += 1
    mean = total / count
    return float(squares / count - mean * mean)


def is_soft(variance: float) -> bool:
    return variance < LAPLACIAN_VARIANCE_MIN


def aspect_bucket(width: object, height: object) -> str | None:
    """``square``, ``portrait`` or ``landscape``. Unknown sizes return None."""
    if isinstance(width, bool) or isinstance(height, bool):
        return None
    if not isinstance(width, int) or not isinstance(height, int) or width < 1 or height < 1:
        return None
    if width == height:
        return "square"
    return "portrait" if height > width else "landscape"


def revision_stamp(lines: list[tuple[str, int, int]]) -> str:
    """Hex sha256 of ``(relative posix path, size, mtime_ns)`` rows, order-free.

    File bytes are not part of the digest. A move changes a path, and a caption or
    image write changes a size or an mtime, so each changes the stamp.
    """
    text = "".join(f"{path}\t{size}\t{mtime}\n" for path, size, mtime in sorted(lines))
    return hashlib.sha256(text.encode("utf-8", "surrogateescape")).hexdigest()


def listing(root: Path) -> list[tuple[str, int, int]]:
    """``(relative path, size, mtime_ns)`` per regular file under ``root``. Symlinks are skipped."""
    rows = []
    pending = [root]
    while pending:
        current = pending.pop()
        try:
            with os.scandir(current) as scanned:
                entries = list(scanned)
        except OSError:
            continue
        for entry in entries:
            try:
                info = os.lstat(entry.path)
            except OSError:
                continue
            if stat.S_ISDIR(info.st_mode):
                pending.append(Path(entry.path))
            elif stat.S_ISREG(info.st_mode):
                relative = Path(entry.path).relative_to(root).as_posix()
                rows.append((relative, info.st_size, info.st_mtime_ns))
    return rows


def looks_like_url(text: str) -> bool:
    """True for ``scheme://...`` and for the collapsed ``scheme:/...`` pathlib form."""
    return "://" in text or _SCHEME_RE.match(text.lower()) is not None


class PathRefused(ValueError):
    """A path that is a URL, a symlink, or missing. ``status`` is 400 or 404."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def local_path(raw: object, kind: str) -> Path:
    """An absolute local path that is not a symlink. A URL is refused before ``lstat``.

    ``abspath`` folds ``..`` without walking a directory symlink, so when the folded
    path names a different file than the given one it is refused as a symlink.
    """
    text = os.fspath(raw) if isinstance(raw, (str, os.PathLike)) else ""
    if not isinstance(text, str) or not text:
        raise PathRefused(f"{kind} must be a local path")
    expanded = os.path.expanduser(text)
    if looks_like_url(text) or looks_like_url(expanded):
        raise PathRefused(f"{kind} must be a local path, not a URL")
    path = Path(os.path.abspath(expanded))
    try:
        info = os.lstat(expanded)
        folded = os.lstat(path)
    except OSError as exc:
        raise PathRefused(f"{kind} is missing", 404) from exc
    if stat.S_ISLNK(info.st_mode) or stat.S_ISLNK(folded.st_mode):
        raise PathRefused(f"{kind} is a symlink")
    if (info.st_dev, info.st_ino) != (folded.st_dev, folded.st_ino):
        raise PathRefused(f"{kind} is a symlink")
    return path


def still_command(ffmpeg: str, video: Path, at: float, dest: Path) -> list[str]:
    """argv for one rgb24 PNG at ``at`` seconds. ``-ss`` before ``-i`` seeks; no audio, no hwaccel."""
    return [
        ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-ss", f"{at:.6f}",
        "-i", os.fspath(video), "-frames:v", "1", "-an", "-sn",
        "-pix_fmt", "rgb24", "-f", "image2", "-c:v", "png", os.fspath(dest),
    ]  # fmt: skip


def parse_duration(stderr: str) -> float | None:
    """Seconds from ``ffmpeg -i`` output, or None when no positive duration is there."""
    match = _DURATION_RE.search(stderr)
    if match is None:
        return None
    total = int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))
    return total if total > 0 else None


def frame_times(duration: float, count: int) -> list[float]:
    """Midpoint of each of ``count`` equal slices, so the last seek stays inside the file."""
    return [duration * (index - 0.5) / count for index in range(1, count + 1)]


def frame_names(stem: str, count: int) -> list[str]:
    """``<slug>-01.png`` upward. The slug is lowercase ``[a-z0-9-]``, at most 40 characters."""
    slug = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")[:40].strip("-") or "frame"
    return [f"{slug}-{index:02d}.png" for index in range(1, count + 1)]


def check_frame_count(count: object) -> int:
    """``count`` as an int from 1 to ``MAX_FRAMES``; raises ValueError otherwise."""
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_FRAMES:
        raise ValueError(f"count must be from 1 to {MAX_FRAMES}")
    return count
