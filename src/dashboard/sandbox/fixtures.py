"""Sandbox paths and the synthetic PNG fixtures it seeds.

Part of :mod:`src.dashboard.sandbox` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

_SANDBOX_DIRNAME = "sandbox"
_SEED_MANIFEST = ".sandbox_seeded.json"
_SPARE_PORT_START = 18877
_SPARE_PORT_END = 18940


def repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def real_data_root() -> Path:
    return (Path.home() / "RoguePlay-Data").resolve()


def default_sandbox_root() -> Path:
    return (real_data_root() / _SANDBOX_DIRNAME).resolve()


def validate_sandbox_root(path: Path) -> Path:
    """Refuse to use or delete the real data root, $HOME, /, or the repo checkout."""
    resolved = path.expanduser().resolve()
    forbidden = {
        Path("/").resolve(),
        Path.home().resolve(),
        real_data_root(),
        repo_root().resolve(),
    }
    if resolved in forbidden:
        raise ValueError(f"refusing to use protected path as sandbox root: {resolved}")
    if repo_root().resolve() in resolved.parents:
        raise ValueError(f"sandbox root must live outside the repository: {resolved}")
    if resolved.name != _SANDBOX_DIRNAME and default_sandbox_root() not in resolved.parents:
        # Allow explicit temp paths under /tmp (e.g. pytest tmp_path) only when named sandbox*.
        if not resolved.name.startswith(_SANDBOX_DIRNAME):
            raise ValueError(
                f"sandbox root must be named 'sandbox' (or under ~/RoguePlay-Data/sandbox/): {resolved}"
            )
    return resolved


# ---------------------------------------------------------------------------
# Stdlib-only SFW placeholder PNG generators (no models, no downloaded art)
# ---------------------------------------------------------------------------


def _encode_png_rgb(width: int, height: int, rows: list[bytes]) -> bytes:
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, level=6))
        + chunk(b"IEND", b"")
    )


def make_gradient_png(
    width: int,
    height: int,
    top_left: tuple[int, int, int],
    bottom_right: tuple[int, int, int],
    accent: tuple[int, int, int],
) -> bytes:
    """Generate a smooth SFW gradient PNG with a geometric border & center emblem."""
    r0, g0, b0 = top_left
    r1, g1, b1 = bottom_right
    ar, ag, ab = accent
    cx, cy = width // 2, height // 2
    rad = max(8, min(width, height) // 5)
    rows: list[bytes] = []
    w_denom = max(1, width - 1)
    h_denom = max(1, height - 1)
    for y in range(height):
        ty = y / h_denom
        row = bytearray(width * 3)
        dy = abs(y - cy)
        border_y = y < 4 or y >= height - 4
        for x in range(width):
            tx = x / w_denom
            t = 0.5 * (tx + ty)
            r = int(r0 + (r1 - r0) * t)
            g = int(g0 + (g1 - g0) * t)
            b = int(b0 + (b1 - b0) * t)
            if border_y or x < 4 or x >= width - 4:
                r, g, b = ar, ag, ab
            elif abs(x - cx) + dy <= rad:
                r = (r + ar * 2) // 3
                g = (g + ag * 2) // 3
                b = (b + ab * 2) // 3
            idx = x * 3
            row[idx] = r
            row[idx + 1] = g
            row[idx + 2] = b
        rows.append(bytes(row))
    return _encode_png_rgb(width, height, rows)


def make_pair_png(
    width: int,
    height: int,
    left_colors: tuple[tuple[int, int, int], tuple[int, int, int]],
    right_colors: tuple[tuple[int, int, int], tuple[int, int, int]],
) -> bytes:
    """Generate a side-by-side SFW gradient comparison PNG for blind review packs."""
    half = width // 2
    lr0, lg0, lb0 = left_colors[0]
    lr1, lg1, lb1 = left_colors[1]
    rr0, rg0, rb0 = right_colors[0]
    rr1, rg1, rb1 = right_colors[1]
    rows: list[bytes] = []
    h_denom = max(1, height - 1)
    half_denom = max(1, half - 1)
    for y in range(height):
        ty = y / h_denom
        row = bytearray(width * 3)
        for x in range(width):
            idx = x * 3
            if abs(x - half) <= 2:
                row[idx] = 24
                row[idx + 1] = 20
                row[idx + 2] = 24
            elif x < half:
                tx = x / half_denom
                t = 0.6 * tx + 0.4 * ty
                row[idx] = int(lr0 + (lr1 - lr0) * t)
                row[idx + 1] = int(lg0 + (lg1 - lg0) * t)
                row[idx + 2] = int(lb0 + (lb1 - lb0) * t)
            else:
                tx = (x - half) / half_denom
                t = 0.6 * tx + 0.4 * ty
                row[idx] = int(rr0 + (rr1 - rr0) * t)
                row[idx + 1] = int(rg0 + (rg1 - rg0) * t)
                row[idx + 2] = int(rb0 + (rb1 - rb0) * t)
        rows.append(bytes(row))
    return _encode_png_rgb(width, height, rows)


def make_pan_frame_png(width: int, height: int, world_x_offset: int, scene_width: int = 360) -> bytes:
    """Crop one frame from a deterministic non-periodic geometric gradient panorama.

    Aperiodic world-space landmarks (hash-placed color blocks + horizon stripe)
    give ASP phase correlation unambiguous zero-aliasing overlap lock.
    """
    rows: list[bytes] = []
    h_denom = max(1, height - 1)
    s_denom = max(1, scene_width - 1)
    horizon_y = int(height * 0.62)
    for y in range(height):
        ty = y / h_denom
        by = y // 12
        row = bytearray(width * 3)
        horizon = abs(y - horizon_y) <= 1
        for x in range(width):
            wx = x + world_x_offset
            tx = min(1.0, max(0.0, wx / s_denom))
            r = int(28 + 160 * tx)
            g = int(42 + 120 * ty)
            b = int(175 - 110 * tx + 35 * ty)
            if horizon:
                r, g, b = 235, 210, 175
            else:
                bx = wx // 12
                # Deterministic aperiodic 32-bit mix per 12x12 world cell.
                h = ((bx * 374761393) ^ (by * 668265263)) & 0xFFFFFFFF
                h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
                tag = (h >> 24) & 0xFF
                if tag < 46:
                    r = min(255, r + 68)
                    g = max(0, g - 28)
                    b = max(0, b - 24)
                elif tag > 212:
                    r = max(0, r - 36)
                    g = min(255, g + 58)
                    b = min(255, b + 48)
            idx = x * 3
            row[idx] = max(0, min(255, r))
            row[idx + 1] = max(0, min(255, g))
            row[idx + 2] = max(0, min(255, b))
        rows.append(bytes(row))
    return _encode_png_rgb(width, height, rows)
