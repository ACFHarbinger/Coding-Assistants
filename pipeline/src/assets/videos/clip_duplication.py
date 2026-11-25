#!/usr/bin/env python3
"""M3 non-periodic duplication scan for clip frames (Q12 metric M3, failure S1).

Detects the owner's duplicated-limb / duplicated-torso class ("2 arms, 1 made
of skin and 1 made of energy", "duplicated torso collage" in the old stitcher)
plus the clip variant "a second figure spawns". Design:
``docs/planning/research/anime-stitcher-extractor/round-2-research-claude-q12.md``
(row 3); results: ``docs/planning/metric-m3-duplication-scan.md``. Our own
code, numpy + Pillow only (no OpenCV, no scipy).

Method
------
Per sampled frame:
1. Edge map (Sobel magnitude on luma), optionally restricted to a body mask
   (``--joints`` gives the Rsho/Relb/Rwr/Lwr chain box grown to a search
   region; without joints the whole frame is searched).
2. FFT autocorrelation of the edge map: every integer shift's edge-weighted
   NCC in one transform. Periodic backgrounds (shoji grids, star tiles) light
   up at their lattice shifts — that is the known false-positive class.
3. Peak filtering, three guards (all three must pass to report):
   (a) scale guard: shift magnitude inside ``[SHIFT_MIN_PX, SHIFT_MAX_PX]``
       (limb/torso duplication scales, not 1 px registration noise);
   (b) strength guard: NCC at the peak >= ``NCC_MIN``;
   (c) overlap-consistency guard (the decisive one): an image that is TRULY
       periodic at shift s satisfies frame[O] ~= frame[O - s] inside the
       overlap O = box ∩ box_s (a tiled background shifted by its own
       lattice step reproduces itself — there is nothing to detect). A
       duplicated OBJECT violates that: the copy overwrote whatever was
       there, so the local zero-mean NCC of frame[O] against its shifted
       source stays LOW. We report the peak only when the overlap is big
       enough to test (>= 16 px each side) and its consistency is BELOW
       ``CONSISTENCY_MAX``. When the copy does not overlap the original at
       all (a second figure at frame edge), there is no periodic ambiguity
       and the peak is reported directly.
4. ``peaks`` = ``{frame, dx, dy, ncc, overlap_consistency}`` per detection;
   ``status`` is ``ok``/``check`` (advisory, never a gate).

Limits (honest list in the doc): translucent energy ghosts that blend into
the same background they cover can score high overlap consistency and be
rejected (under-detection, the safe direction); perfectly symmetric frontal
poses can self-match at the symmetry axis (the scale guard usually excludes
the trivial half-width shift, but check ``peaks`` visually); edge-poor flat
fills give little signal, so detection is edge-weighted throughout.

    python3 pipeline/src/assets/videos/clip_duplication.py KEEPER.ogv \
        --joints pipeline/data/comfyui/clips/motions/measured_cut-locked.joints.json \
        --json out.json --sample-every 2
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

JOINTS_FORMAT = "rp-still-joints@1"

# ---- thresholds (named; calibration source in docs/planning/metric-m3-duplication-scan.md)
# Starting points calibrated on the owner-rejected warp/ghost attack clips
# (positive) and the 24 idle-roster keeps (negative); see the doc.
SHIFT_MIN_PX = (
    36  # below this it's texture self-similarity/smudges, not a duplicated limb (design; doc §3)
)
SHIFT_MAX_PX = 260  # above this it's a second full figure at frame edge (design)
NCC_MIN = (
    0.20  # absolute edge-NCC floor; a measured ink-rich pair on a real keeper reads 0.234 (doc §3)
)
NCC_REL = (
    1.8  # and the peak must beat 1.8x the annulus median; the bg-ratio guard carries texture duty
)
BG_RATIO_MIN = 1.4  # frame peak must be >= 1.4x the background plate's peak at that shift (doc §3)
CONSISTENCY_MAX = (
    0.85  # overlap NCC at/above this = periodic background, reject (calibrated; doc §3)
)
RING_OC_MIN = 0.30  # ring+interior combo: interiors must match at least this much (doc §3)
TOP_PEAKS = 6  # peaks reported per frame, strongest first


def load_joints(path: Path) -> dict[str, list[float]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if str(data.get("format")) != JOINTS_FORMAT:
        raise ValueError(f"{path}: format must be {JOINTS_FORMAT!r}")
    return {k: [float(v[0]), float(v[1])] for k, v in data["joints"].items()}


def search_box(
    joints: dict[str, list[float]], size: tuple[int, int], grow: float = 0.35
) -> tuple[int, int, int, int]:
    """Body search box: union of arm joints grown by ``grow`` fraction, clamped."""
    width, height = size
    names = [n for n in ("Rsho", "Relb", "Rwr", "Lsho", "Lelb", "Lwr", "neck") if n in joints]
    if not names:
        return (0, 0, width, height)
    xs = [joints[n][0] * width for n in names]
    ys = [joints[n][1] * height for n in names]
    w = max(xs) - min(xs)
    h = max(ys) - min(ys)
    left = max(0, int(min(xs) - grow * w))
    top = max(0, int(min(ys) - grow * h))
    right = min(width, int(max(xs) + grow * w) + 1)
    bottom = min(height, int(max(ys) + grow * h) + 1)
    return (left, top, right, bottom)


def to_gray(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 3:
        return (0.299 * frame[..., 0] + 0.587 * frame[..., 1] + 0.114 * frame[..., 2]).astype(
            np.float64
        )
    return frame.astype(np.float64)


def sobel_mag(gray: np.ndarray) -> np.ndarray:
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:-1] = (gray[:, 2:] - gray[:, :-2]) * 0.5
    gy[1:-1, :] = (gray[2:, :] - gray[:-2, :]) * 0.5
    return np.hypot(gx, gy)


def edge_ncc_autocorr(edge: np.ndarray) -> tuple[np.ndarray, float]:
    """Normalized autocorrelation of the edge map at every shift via FFT.

    Returns ``(ncc, energy)`` where ``ncc[dy, dx]`` (fft-ordered shifts, i.e.
    index s means shift s - N for s > N//2) is the zero-mean cosine similarity
    of the edge map with itself shifted by (dy, dx).
    """
    h, w = edge.shape
    e = edge - edge.mean()
    fft = np.fft.rfft2(e)
    corr = np.fft.irfft2(fft * np.conj(fft), s=(h, w))
    energy = float((e * e).sum())
    denom = energy  # same map, so symmetric
    ncc = corr / max(denom, 1e-9)
    return ncc, energy


def overlap_consistency(
    gray: np.ndarray,
    dx: int,
    dy: int,
    box: tuple[int, int, int, int],
) -> float | None:
    """Interior test: does the overlap of the two boxes match its shifted
    source? HIGH means the image already looked like that before the "copy"
    (a lattice period); LOW means the copy replaced different content."""
    _h, _w = gray.shape
    left, top, right, bottom = box
    x0, x1 = max(left, left + dx), min(right, right + dx)
    y0, y1 = max(top, top + dy), min(bottom, bottom + dy)
    if x1 - x0 < 16 or y1 - y0 < 16:
        return None
    a = gray[y0:y1, x0:x1].astype(np.float64)
    b = gray[y0 - dy : y1 - dy, x0 - dx : x1 - dx].astype(np.float64)
    if a.shape != b.shape or a.size < 256:
        return None
    az, bz = a - a.mean(), b - b.mean()
    denom = float(az.std() * bz.std()) * a.size + 1e-9
    return float((az * bz).sum() / denom)


def _is_periodic(
    gray: np.ndarray,
    dx: int,
    dy: int,
    box: tuple[int, int, int, int],
    overlap_max: float = CONSISTENCY_MAX,
) -> bool:
    """A peak at shift (dy, dx) is periodic background, not a duplicated object.

    Interior test: the overlap of the two boxes matches its shifted source
    (>= ``overlap_max``) — the image already looked like that before the
    "copy". Ring test: the surroundings of both boxes match (>= 0.85) while
    the interiors mostly match (>= ``RING_OC_MIN``) — the pattern continues
    past the boxes. A real duplicated object fails both: its interior replaced
    different content and its neighbourhood no longer matches the original's.
    Known limitation (doc): a copy placed ON an identical lattice can satisfy
    the ring combo (under-detection, the safe direction for an advisory).
    """
    oc = overlap_consistency(gray, dx, dy, box)
    if oc is not None and oc >= overlap_max:
        return True
    rc = ring_consistency(gray, dx, dy, box)
    if rc is None:
        # Autocorrelation is symmetric: a peak at -s describes the same pair
        # mirrored, so when this direction's rings clip at the frame edge,
        # test the mirror direction (which has room on the other side).
        rc = ring_consistency(gray, -dx, -dy, box)
    return bool(rc is not None and rc >= 0.85 and oc is not None and oc >= RING_OC_MIN)


def ring_consistency(
    gray: np.ndarray,
    dx: int,
    dy: int,
    box: tuple[int, int, int, int],
    ring: int = 8,
) -> float | None:
    """Do the SURROUNDINGS of the two copies match (periodic) or differ
    (duplicated object)?

    Compares an ``ring``-px-wide ring just outside ``box`` with the same ring
    around the shifted box. A periodic background continues its pattern into
    both rings (high consistency); a duplicated object overwrote its
    neighbourhood, so the rings show different background (low consistency).
    ``None`` when the rings are too small/clipped to judge (near frame edges)
    — the candidate is then reported without the periodicity guard.
    """
    h, w = gray.shape
    left, top, right, bottom = box
    o_left, o_top = max(0, left - ring), max(0, top - ring)
    o_right, o_bottom = min(w, right + ring), min(h, bottom + ring)
    s_left, s_top = o_left + dx, o_top + dy
    s_right, s_bottom = o_right + dx, o_bottom + dy
    if s_left < 0 or s_top < 0 or s_right > w or s_bottom > h:
        return None
    a_ring = np.ones((o_bottom - o_top, o_right - o_left), dtype=bool)
    a_ring[top - o_top : bottom - o_top, left - o_left : right - o_left] = False
    b_ring = np.ones_like(a_ring)
    b_ring[top + dy - s_top : bottom + dy - s_top, left + dx - s_left : right + dx - s_left] = False
    a = gray[o_top:o_bottom, o_left:o_right][a_ring].astype(np.float64)
    b = gray[s_top:s_bottom, s_left:s_right][b_ring].astype(np.float64)
    if a.size < 200 or b.size < 200:
        return None
    az, bz = a - a.mean(), b - b.mean()
    if az.std() < 1e-6 or bz.std() < 1e-6:
        return None  # degenerate (flat) ring: no information to judge
    denom = float(az.std() * bz.std()) * a.size + 1e-9
    return float((az * bz).sum() / denom)


def _annulus_median(
    ncc: np.ndarray, shape: tuple[int, int], shift_min_px: int, shift_max_px: int
) -> float:
    """Median |NCC| over the shift annulus: the per-frame noise floor."""
    h, w = shape
    vals = []
    dy_max = min(shift_max_px, h // 2 - 1)
    dx_max = min(shift_max_px, w // 2 - 1)
    for dy in range(-dy_max, dy_max + 1, 3):
        for dx in range(-dx_max, dx_max + 1, 3):
            if dx * dx + dy * dy < shift_min_px * shift_min_px:
                continue
            vals.append(abs(float(ncc[dy % h, dx % w])))
    return float(np.median(vals)) if vals else 0.0


def _lattice_basis(best: list[tuple[float, int, int]], floor: float) -> dict[str, int]:
    """Axis-aligned lattice detector: does the strong-peak set contain a comb
    of near-multiples on the x or y axis (3+ members)? Real duplicated objects
    produce one shift (two mirrored); a background lattice produces its period
    at every multiple. Returns the detected base period per axis."""
    basis: dict[str, int] = {}
    for axis in ("x", "y"):
        mags = sorted(
            abs(dx if axis == "x" else dy)
            for v, dy, dx in best
            if (abs(dy) <= 2 if axis == "x" else abs(dx) <= 2) and v >= floor * 0.8
        )
        if len(mags) < 3:
            continue
        base = mags[0]
        if base <= 0:
            continue
        members = 1
        for k in range(2, 7):
            if any(abs(m - k * base) <= max(6, 0.12 * k * base) for m in mags):
                members += 1
        if members >= 3:
            basis[axis] = base
    return basis


def _on_lattice(dx: int, dy: int, basis: dict[str, int]) -> bool:
    """Shift is a near-multiple combination of the lattice basis (diagonal
    shifts included: a 2D lattice repeats at (k*bx, m*by))."""
    if not basis:
        return False
    bx = basis.get("x")
    by = basis.get("y")
    tx = max(4, int(0.12 * bx)) if bx else 0
    ty = max(4, int(0.12 * by)) if by else 0
    if bx and by:
        kx = round(dx / bx)
        my = round(dy / by)
        if (kx != 0 or my != 0) and abs(dx - kx * bx) <= tx and abs(dy - my * by) <= ty:
            return True
    if bx and not by:
        kx = round(dx / bx)
        return kx != 0 and abs(dy) <= 4 and abs(dx - kx * bx) <= tx
    if by and not bx:
        my = round(dy / by)
        return my != 0 and abs(dx) <= 4 and abs(dy - my * by) <= ty
    return False


def find_peaks(
    ncc: np.ndarray,
    shape: tuple[int, int],
    box: tuple[int, int, int, int],
    gray: np.ndarray,
    bg_ncc: np.ndarray | None = None,
    *,
    shift_min_px: int = SHIFT_MIN_PX,
    shift_max_px: int = SHIFT_MAX_PX,
    ncc_min: float = NCC_MIN,
    ncc_rel: float = NCC_REL,
    consistency_max: float = CONSISTENCY_MAX,
    top_peaks: int = TOP_PEAKS,
) -> list[dict]:
    """Candidate peaks of the FFT autocorrelation that pass all guards."""
    h, w = shape
    dy_max = min(shift_max_px, h // 2 - 1)
    dx_max = min(shift_max_px, w // 2 - 1)
    floor = max(ncc_min, ncc_rel * _annulus_median(ncc, shape, shift_min_px, shift_max_px))
    cache: dict[tuple[int, int], bool] = {}

    def periodic(px: int, py: int) -> bool:
        key = (px, py)
        if key not in cache:
            cache[key] = _is_periodic(gray, px, py, box, overlap_max=consistency_max)
        return cache[key]

    def passes(px: int, py: int, v: float) -> bool:
        if v < floor:
            return False
        if bg_ncc is not None and 0 <= py % h < h and 0 <= px % w < w:
            bg_v = float(bg_ncc[py % h, px % w])
            if bg_v > 0.05 and v < BG_RATIO_MIN * bg_v:
                return False  # the background plate already peaks here: static texture
        return True

    best: list[tuple[float, int, int]] = []
    for dy in range(-dy_max, dy_max + 1):
        iy = dy % h
        for dx in range(-dx_max, dx_max + 1):
            ix = dx % w
            mag = (dx * dx + dy * dy) ** 0.5
            if mag < shift_min_px:
                continue
            v = float(ncc[iy, ix])
            if passes(dx, dy, v):
                best.append((v, dy, dx))
    best.sort(reverse=True)
    basis = _lattice_basis(best, floor)
    peaks: list[dict] = []
    for v, dy, dx in best:
        if _on_lattice(dx, dy, basis):
            continue  # lattice-dominated frame: every basis multiple is a period or lobe
        if any(
            abs(dx - p["dx"]) < SHIFT_MIN_PX and abs(dy - p["dy"]) < SHIFT_MIN_PX for p in peaks
        ):
            continue  # non-maximum suppression over a SHIFT_MIN_PX neighbourhood
        if periodic(dx, dy):
            continue  # periodic background at this shift; not a duplicated object
        if _near_periodic(periodic, dx, dy):
            continue  # a true period within 20 px explains this lobe
        if _lobe_of_stronger_period(ncc, shape, periodic, dx, dy, v):
            continue  # a stronger nearby autocorr peak realigns: this is its lobe
        if _harmonic_is_periodic(periodic, dx, dy, shift_max_px):
            continue  # a multiple of this shift realigns: lattice family, not an object
        peaks.append(
            {
                "dy": dy,
                "dx": dx,
                "ncc": round(v, 3),
            }
        )
        if len(peaks) >= top_peaks:
            break
    return peaks


def _near_periodic(periodic, dx: int, dy: int, radius: int = 20) -> bool:
    """Lobes stay within half a period of a true period and slide outward as
    inner lobes are suppressed (20 -> 22 -> 25 -> 27). Rather than chasing
    them, reject the candidate when ANY shift within ``radius`` px is itself
    periodic - the invariant is that a real duplicated object has no periodic
    shift anywhere near its own. (Copy placed ON an identical lattice within
    ``radius`` of a period: documented under-detection, doc §4.)"""
    for oy in range(-radius, radius + 1):
        for ox in range(-radius, radius + 1):
            if ox == 0 and oy == 0:
                continue
            if periodic(dx + ox, dy + oy):
                return True
    return False


def _lobe_of_stronger_period(
    ncc: np.ndarray,
    shape: tuple[int, int],
    periodic,
    dx: int,
    dy: int,
    value: float,
    radius: int = 12,
) -> bool:
    """Lattice lobes sit up to ~half a period off the true period (68 vs 60/80)
    and never exceed the parent peak. If a strictly stronger shift within
    ``radius`` px is periodic, this candidate is that lattice's lobe. A real
    duplicated object is the strongest peak in its own neighbourhood."""
    h, w = shape
    for oy in range(-radius, radius + 1):
        for ox in range(-radius, radius + 1):
            if ox == 0 and oy == 0:
                continue
            nx, ny = dx + ox, dy + oy
            if float(ncc[ny % h, nx % w]) <= value:
                continue
            if periodic(nx, ny):
                return True
    return False


def _harmonic_is_periodic(periodic, dx: int, dy: int, shift_max_px: int) -> bool:
    """Reject a peak whose shift family is periodic (lattice) rather than an object.

    A real background lattice repeats at every multiple of its base period, so
    for a lattice peak at ``s`` at least one harmonic ``2s``/``3s`` realigns.
    A duplicated limb has exactly two copies: the harmonic shifts land on
    empty background and score low.
    """
    for k in (2, 3):
        hdx, hdy = k * dx, k * dy
        if hdx * hdx + hdy * hdy > shift_max_px * shift_max_px:
            continue
        if periodic(hdx, hdy):
            return True
    return False


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    out = mask.copy()
    for _ in range(radius):
        grown = out.copy()
        grown[1:, :] |= out[:-1, :]
        grown[:-1, :] |= out[1:, :]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        out = grown
    return out


def foreground_mask(gray: np.ndarray, bg: np.ndarray, tol: float = 12.0) -> np.ndarray:
    """Pixels that differ from the background estimate (the figure + FX)."""
    return _dilate(np.abs(gray - bg) > tol, 2)


def analyze_frame(
    frame: np.ndarray,
    joints: dict[str, list[float]] | None = None,
    bg: np.ndarray | None = None,
    bg_ncc: np.ndarray | None = None,
) -> dict:
    gray = to_gray(frame)
    sobel_mag(gray)
    box = (
        search_box(joints, frame.shape[1::-1]) if joints else (0, 0, frame.shape[1], frame.shape[0])
    )
    left, top, right, bottom = box
    # Frame-edge domain, cropped to the search box as a standalone array (no
    # zero-fill: a zero-padded crop adds rectangle border edges that
    # self-correlate at box-dimension shifts). This is the translation-
    # invariant domain: a duplicated structure and its copy are pixel-
    # identical there. Absolute-value residuals were tried and REJECTED —
    # the |frame - bg| fold against different backgrounds destroys the pair
    # identity (measured ncc 0.04 for two identical patches); the bg-ratio
    # guard below separates genuine new structure from static texture instead.
    crop = gray[top:bottom, left:right]
    masked = sobel_mag(crop)
    if float(masked.sum()) < 1e-6:
        return {"peaks": [], "edge_energy": 0.0, "box": list(box)}
    # Texture self-similarity (hair strands, cloth folds repeating every
    # ~25-35 px) fires every frame at fixed shifts even in the control. The
    # background plate has the same signature: require the frame's peak to be
    # a clear MULTIPLE of the plate's peak at that shift, i.e. genuinely NEW
    # duplicated structure, not static texture rhythm.
    if bg is not None:
        if bg_ncc is None:
            bg_ncc, _ = edge_ncc_autocorr(sobel_mag(bg[top:bottom, left:right]))
    else:
        bg_ncc = None
    ncc, energy = edge_ncc_autocorr(masked)
    peaks = find_peaks(ncc, masked.shape, box, gray, bg_ncc=bg_ncc)
    return {"peaks": peaks, "edge_energy": round(energy, 1), "box": list(box)}


def decode_frames(ogv: Path, tmp: Path) -> list[np.ndarray]:
    pattern = str(tmp / "frame_%05d.png")
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(ogv), "-f", "image2", pattern, "-y"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {ogv}: {proc.stderr.strip()}")
    frames = [np.asarray(Image.open(p).convert("RGB")) for p in sorted(tmp.glob("frame_*.png"))]
    if len(frames) < 1:
        raise RuntimeError(f"{ogv}: decoded 0 frames")
    return frames


def analyze_clip(ogv: Path, joints: Path | None = None, sample_every: int = 1) -> dict:
    joint_data = load_joints(joints) if joints else None
    with tempfile.TemporaryDirectory(prefix="clip_duplication_") as td:
        frames = decode_frames(ogv, Path(td))
    sampled = frames[:: max(1, sample_every)]
    step = max(1, len(sampled) // 7)
    bg = np.median(np.stack([to_gray(f) for f in sampled[::step][:7]]), axis=0)
    results = [analyze_frame(f, joint_data, bg) for f in sampled]
    flagged = [
        {"frame": i * max(1, sample_every), **r} for i, r in enumerate(results) if r["peaks"]
    ]
    return {
        "take": ogv.name,
        "frames": len(frames),
        "sampled": len(sampled),
        "flagged_frames": len(flagged),
        "status": "check" if flagged else "ok",
        "flags": (
            [
                f"duplication_peak f{item['frame']} dx={p['dx']} dy={p['dy']} ncc={p['ncc']}"
                for item in flagged
                for p in item["peaks"]
            ]
        ),
        "detections": flagged,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ogv", type=Path)
    parser.add_argument("--joints", type=Path, help="rp-still-joints@1 file for the search box")
    parser.add_argument("--json", type=Path, help="write the report as JSON")
    parser.add_argument("--sample-every", type=int, default=1, help="analyse every Nth frame")
    args = parser.parse_args(argv)
    result = analyze_clip(args.ogv, args.joints, args.sample_every)
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    flagged = f"{result['flagged_frames']}/{result['sampled']}"
    print(f"{result['take']}: {result['status']} ({flagged} frames flagged)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
