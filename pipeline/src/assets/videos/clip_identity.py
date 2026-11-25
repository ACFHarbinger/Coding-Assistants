#!/usr/bin/env python3
"""M6 identity + second-figure check for a clip (Q12 metric M6, failure C4/E3).

Detects "the character drifts off-model mid-clip" (identity) and "a second
figure spawns" (person-blob count). Design:
``docs/planning/research/anime-stitcher-extractor/round-2-research-claude-q12.md``
(row 6); results: ``docs/planning/metric-m6-identity-second-figure.md``.
Our own code, numpy + Pillow only. CPU-free classic-CV proxy: the Q12 design
names DINOv2 embeddings — that upgrade needs owner-approved weight downloads;
this module is the interim advisory signal (doc §4).

Method
------
1. Body box from an ``rp-still-joints@1`` file (same convention as M4/M5),
   scaled to the take; the locked still is cropped with the same fractions.
2. Identity similarity per sampled frame, vs the still crop:
   (a) per-channel 32-bin RGB histogram intersection;
   (b) edge-map IoU (Sobel thresholded at the crop's 70th percentile);
   ``sim = 0.75*hist + 0.25*edge_iou`` (palette carries identity; edges
   forgive pose and recolour only). ``identity_drift`` fires when the
   median over frames < ``DRIFT_MED_MIN`` or the worst frame < ``DRIFT_ABS_MIN``.
3. Second figure: foreground = |frame - temporal-median plate| > ``FG_TOL``,
   dilated, connected components at quarter resolution. Person-sized blobs
   (area within [0.35, 2.5]x the still's scaled body-box area) are counted;
   ``second_figure`` fires when the count exceeds ``EXPECTED_FIGURES`` (1).

Limits (doc §4): palette drift from lighting changes (a dusk backdrop lowers
hist sim without breaking identity); a held prop crossing the box; the blob
counter merges two touching figures into one (under-detection, the safe
direction); the still's own pose difference from every frame lowers the
absolute sim — thresholds are advisory starting points.

    python3 pipeline/src/assets/videos/clip_identity.py CLIP.ogv \
        --still game/art/concepts/cards/measured_cut-locked.jpg \
        --joints pipeline/data/comfyui/clips/motions/measured_cut-locked.joints.json \
        --json out.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

JOINTS_FORMAT = "rp-still-joints@1"

# ---- thresholds (named; calibration source in docs/planning/metric-m6-identity-second-figure.md)
DRIFT_MED_MIN = 0.60  # median identity sim floor, sustained drift (keeper control: 0.78; doc §3)
DRIFT_ABS_MIN = 0.55  # worst-frame sim floor, short faults (keeper control worst: 0.76; doc §3)
FG_TOL = 24.0  # foreground residual tolerance (0-255 luma; doc §3)
PERSON_MIN_FRAC = (
    0.30  # blob area vs scaled still body-box area (a half-size second figure still counts)
)
PERSON_MAX_FRAC = 2.5
EXPECTED_FIGURES = 1


def load_joints(path: Path) -> dict[str, list[float]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if str(data.get("format")) != JOINTS_FORMAT:
        raise ValueError(f"{path}: format must be {JOINTS_FORMAT!r}")
    return {k: [float(v[0]), float(v[1])] for k, v in data["joints"].items()}


def body_box(
    joints: dict[str, list[float]], size: tuple[int, int], grow: float = 0.25
) -> tuple[int, int, int, int]:
    width, height = size
    names = [
        n
        for n in ("nose", "neck", "Rsho", "Relb", "Rwr", "Lsho", "Lelb", "Lwr", "Rhip", "Lhip")
        if n in joints
    ]
    xs = [joints[n][0] * width for n in names]
    ys = [joints[n][1] * height for n in names]
    w = max(1.0, max(xs) - min(xs))
    h = max(1.0, max(ys) - min(ys))
    pad_x, pad_y = grow * w, grow * h
    left = max(0, int(min(xs) - pad_x))
    top = max(0, int(min(ys) - pad_y))
    right = min(width, int(max(xs) + pad_x) + 1)
    bottom = min(height, int(max(ys) + pad_y) + 1)
    return (left, top, right, bottom)


def to_gray(a: np.ndarray) -> np.ndarray:
    if a.ndim == 3:
        return (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]).astype(np.float64)
    return a.astype(np.float64)


def sobel_mag(gray: np.ndarray) -> np.ndarray:
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:-1] = (gray[:, 2:] - gray[:, :-2]) * 0.5
    gy[1:-1, :] = (gray[2:, :] - gray[:-2, :]) * 0.5
    return np.hypot(gx, gy)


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


def hist_intersection(a: np.ndarray, b: np.ndarray, bins: int = 32) -> float:
    """Per-channel histogram intersection of two RGB crops, in [0, 1]."""
    total = 0.0
    for ch in range(3):
        ha, _ = np.histogram(a[..., ch], bins=bins, range=(0, 256))
        hb, _ = np.histogram(b[..., ch], bins=bins, range=(0, 256))
        ha = ha.astype(np.float64)
        hb = hb.astype(np.float64)
        denom = ha.sum() + hb.sum()
        total += (2.0 * np.minimum(ha, hb).sum() / denom) if denom else 1.0
    return total / 3.0


def edge_iou(a: np.ndarray, b: np.ndarray) -> float:
    ea = sobel_mag(to_gray(a))
    eb = sobel_mag(to_gray(b))
    ta = np.quantile(ea, 0.70)
    tb = np.quantile(eb, 0.70)
    ba = ea > ta
    bb = eb > tb
    union = (ba | bb).sum()
    return float((ba & bb).sum() / union) if union else 1.0


def identity_sim(crop: np.ndarray, still_crop: np.ndarray) -> float:
    return round(0.75 * hist_intersection(crop, still_crop) + 0.25 * edge_iou(crop, still_crop), 3)


def count_blobs(mask: np.ndarray) -> list[int]:
    """Connected-component areas (4-connectivity) of a boolean mask."""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    areas: list[int] = []
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or seen[y, x]:
                continue
            q: deque[tuple[int, int]] = deque([(y, x)])
            seen[y, x] = True
            area = 0
            while q:
                cy, cx = q.popleft()
                area += 1
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            areas.append(area)
    return areas


def person_blob_count(frame: np.ndarray, plate: np.ndarray, person_px: float) -> int:
    """Foreground blobs at quarter resolution, filtered to person size."""
    fg = np.abs(to_gray(frame) - plate) > FG_TOL
    fg = _dilate(fg, 3)
    small = fg.reshape(fg.shape[0] // 4, 4, fg.shape[1] // 4, 4).mean(axis=(1, 3)) > 0.25
    areas = count_blobs(small)
    lo = PERSON_MIN_FRAC * person_px / 16.0
    hi = PERSON_MAX_FRAC * person_px / 16.0
    return sum(1 for a in areas if lo <= a <= hi)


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


def analyze_clip(
    ogv: Path,
    still: Path,
    joints: Path | None = None,
    sample_every: int = 4,
    expected_figures: int = EXPECTED_FIGURES,
) -> dict:
    joint_data = load_joints(joints) if joints else None
    with tempfile.TemporaryDirectory(prefix="clip_identity_") as td:
        frames = decode_frames(ogv, Path(td))
    still_img = np.asarray(Image.open(still).convert("RGB"))
    sampled = frames[:: max(1, sample_every)]
    step = max(1, len(sampled) // 7)
    plate = np.median(np.stack([to_gray(f) for f in sampled[::step][:7]]), axis=0)

    frame_size = (frames[0].shape[1], frames[0].shape[0])
    box = body_box(joint_data, frame_size) if joint_data else (0, 0, *frame_size)
    still_box = (
        body_box(joint_data, (still_img.shape[1], still_img.shape[0]))
        if joint_data
        else (0, 0, still_img.shape[1], still_img.shape[0])
    )
    left, top, right, bottom = box
    sl, st_, sr, sb = still_box
    still_crop = np.asarray(
        Image.fromarray(still_img[st_:sb, sl:sr]).resize(
            (right - left, bottom - top), Image.LANCZOS
        )
    )
    person_px = float((right - left) * (bottom - top))

    sims = []
    max_blobs = 0
    for f in sampled:
        crop = f[top:bottom, left:right]
        sims.append(identity_sim(crop, still_crop))
        max_blobs = max(max_blobs, person_blob_count(f, plate, person_px))
    sims_arr = np.asarray(sims, dtype=np.float64)
    flags: list[str] = []
    if float(np.median(sims_arr)) < DRIFT_MED_MIN:
        flags.append(f"identity_drift median={float(np.median(sims_arr)):.2f}")
    if float(sims_arr.min()) < DRIFT_ABS_MIN:
        flags.append(f"identity_swap worst={float(sims_arr.min()):.2f}")
    if max_blobs > expected_figures:
        flags.append(f"second_figure blobs={max_blobs}")
    return {
        "take": ogv.name,
        "frames": len(frames),
        "sampled": len(sampled),
        "identity_median": round(float(np.median(sims_arr)), 3),
        "identity_worst": round(float(sims_arr.min()), 3),
        "identity_series": [round(float(s), 3) for s in sims],
        "person_blobs_max": max_blobs,
        "expected_figures": expected_figures,
        "status": "check" if flags else "ok",
        "flags": flags,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ogv", type=Path)
    parser.add_argument(
        "--still", type=Path, required=True, help="locked still (identity reference)"
    )
    parser.add_argument("--joints", type=Path, help="rp-still-joints@1 body box")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--sample-every", type=int, default=4)
    parser.add_argument("--expected-figures", type=int, default=EXPECTED_FIGURES)
    args = parser.parse_args(argv)
    result = analyze_clip(
        args.ogv, args.still, args.joints, args.sample_every, args.expected_figures
    )
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    med = result["identity_median"]
    blobs = result["person_blobs_max"]
    print(f"{result['take']}: {result['status']} (sim med {med}, blobs {blobs})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
