#!/usr/bin/env python3
"""M7 effect-vs-body travel ratio for attack clips (Q12 metric M7, failure A1).

The owner's rejection of the FX-over-idle attack: "her hand doesn't move with
the swing animation" — the effect arcs while the body stays still. This module
measures exactly that, from the clip plus the arm track we author anyway.

Design: ``docs/planning/research/anime-stitcher-extractor/round-2-research-
claude-q12.md`` (row 7); results: ``docs/planning/metric-m7-effect-vs-body-
travel.md``. Our own code, numpy + Pillow only. Advisory only.

Method
------
1. Hand proxy: the VISIBLE hand, not the authored track — the A1 fault is
   precisely that the rendered hand stays still while the effect swings.
   The track's rest pose (``sho``/``elb``/``wr``) defines the arm-region
   box (padded 1.6x); per frame the hand position is the centroid of the
   change residual (|frame - temporal-median plate| > 18) inside that box.
2. Effect centroid per frame: pixels matching the FX palette (near-white
   core, crimson/gold speed rims — the colours ``fx_over_idle.py`` paints
   with), centroid over the mask.
3. ``hand_travel`` / ``effect_travel``: path lengths of the two centroid
   series. ``ratio = effect / hand`` (hand floored at ``HAND_FLOOR_PX``).
   ``effect_without_hand`` fires when the effect travelled more than
   ``EFFECT_MIN_PX`` while the ratio exceeds ``RATIO_MAX`` — the A1 fault.
4. Peak alignment: frame of peak hand step speed vs frame of peak effect
   step; ``peak_misaligned`` fires when they differ by more than
   ``ALIGN_MAX_FRAMES``.

Limits (doc §4): the palette mask also catches her ivory blouse glints and
blonde-platinum hair highlights — restricting the mask to the track's
sword-arm side of the box helps but is not exact; a slow drift pan of the
background can move the mask centroid without any FX; effects designed as
long trails read a high ratio by design (the owner sees the same number).

    python3 pipeline/src/assets/videos/clip_effect_travel.py CLIP.ogv \
        --track pipeline/data/comfyui/clips/motions/arm-tracks/measured-cut.arm-track.json \
        --json out.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets.videos import clip_limb as L  # noqa: E402

TRACK_FORMAT = "rp-arm-track@1"

# ---- thresholds (named; calibration source in docs/planning/metric-m7-effect-vs-body-travel.md)
HAND_FLOOR_PX = 4.0  # hand path denominator floor (a truly static hand must not explode the ratio)
EFFECT_MIN_PX = 20.0  # effect must travel: keeper leak 16.1, owner-rejected slash 26.7 (doc §3)
RATIO_MAX = 2.0  # effect may at most double the hand's travel before A1 is flagged (doc §3)
ALIGN_MAX_FRAMES = 4  # peak hand speed and peak effect progress should coincide (doc §3)


def load_track(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format") != TRACK_FORMAT:
        raise ValueError(f"{path}: format must be {TRACK_FORMAT!r}")
    for key in ("rest", "frames", "size"):
        if key not in data:
            raise ValueError(f"{path}: missing {key}")
    return data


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
    if len(frames) < 3:
        raise RuntimeError(f"{ogv}: decoded {len(frames)} frames, need >= 3")
    return frames


def effect_centroid(
    frame: np.ndarray, exclude: tuple[int, int, int, int] | None = None
) -> tuple[float, float] | None:
    """Centroid of FX-palette pixels (white core / crimson / gold rims).

    ``exclude`` (a body box expanded by 14 px) removes her ivory costume,
    which otherwise dominates the mask — the FX-over-idle slash extends
    outside the figure, so excluding the body keeps the genuine effect.
    """
    r = frame[..., 0].astype(np.int32)
    g = frame[..., 1].astype(np.int32)
    b = frame[..., 2].astype(np.int32)
    # white/ivory cores; her ivory blouse also passes (it is excluded via
    # the body box in real use — colour alone cannot separate them)
    white = (r > 240) & (g > 235) & (b > 215) & ((r + g + b) > 700)
    crimson = (r > 140) & (g < 110) & (b < 130) & (r - g > 50)
    gold = (r > 170) & (g > 120) & (b < 100) & (r - b > 80)
    mask = white | crimson | gold
    if exclude is not None:
        left, top, right, bottom = exclude
        mask[max(0, top) : min(mask.shape[0], bottom), max(0, left) : min(mask.shape[1], right)] = (
            False
        )
    if int(mask.sum()) < 24:
        return None
    ys, xs = np.nonzero(mask)
    return (float(xs.mean()), float(ys.mean()))


def path_length(points: list[tuple[float, float]]) -> float:
    total = 0.0
    for (x0, y0), (x1, y1) in itertools.pairwise(points):
        total += float(np.hypot(x1 - x0, y1 - y0))
    return total


def analyze_clip(ogv: Path, track: Path) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

    data = load_track(track)
    with tempfile.TemporaryDirectory(prefix="clip_effect_travel_") as td:
        frames = decode_frames(ogv, Path(td))
    n = min(len(data["frames"]), len(frames))
    h_img, w_img = frames[0].shape[:2]
    # Hand signal: M4's validated tracker (forward-backward LK on hand-capsule
    # corners). A residual centroid was measured to be FX-polluted (21 px of
    # fake "hand" travel on a static hand); the FX overlay has too few corners
    # to move M4's tracks.
    chain = L.load_chain_from_arm_track(track)
    limb_res = L.analyze_frames(frames[:n], chain)
    hand_disp = np.asarray(limb_res["per_frame"]["hand_disp_px"], dtype=float)
    hand_travel = float(hand_disp.max()) if hand_disp.size else 0.0
    hand_steps = [abs(float(hand_disp[i + 1] - hand_disp[i])) for i in range(len(hand_disp) - 1)]
    peak_hand = int(np.argmax(hand_steps)) if hand_steps else 0
    # Effect mask excludes the arm hull AND the torso side (her ivory blouse
    # otherwise dominates the mask): extend the hull toward the shoulder by
    # 1.6x the chain width.
    rest = data["rest"]
    axs = [rest["sho"][0], rest["elb"][0], rest["wr"][0]]
    ays = [rest["sho"][1], rest["elb"][1], rest["wr"][1]]
    aw = max(1.0, max(axs) - min(axs))
    torso_side = 1 if rest["sho"][0] >= rest["wr"][0] else -1
    ex_left = int(min(axs)) - 6 if torso_side > 0 else int(min(axs)) - int(1.6 * aw)
    ex_right = int(max(axs)) + int(1.6 * aw) if torso_side > 0 else int(max(axs)) + 7
    exclude = (
        max(0, ex_left),
        max(0, int(min(ays)) - 6),
        min(w_img, ex_right),
        min(h_img, int(max(ays)) + 7),
    )
    effects = [effect_centroid(frames[i], exclude) for i in range(n)]
    fx_points = [p for p in effects if p is not None]
    effect_travel = path_length(fx_points) if len(fx_points) >= 2 else 0.0
    ratio = effect_travel / max(hand_travel, HAND_FLOOR_PX)
    fx_series = [p if p is not None else (np.nan, np.nan) for p in effects]
    fx_steps = [
        float(
            np.hypot(fx_series[i + 1][0] - fx_series[i][0], fx_series[i + 1][1] - fx_series[i][1])
        )
        if not np.isnan(fx_series[i][0]) and not np.isnan(fx_series[i + 1][0])
        else 0.0
        for i in range(n - 1)
    ]
    peak_fx = int(np.argmax(fx_steps)) if fx_steps else 0
    align_delta = abs(peak_hand - peak_fx)
    flags: list[str] = []
    if effect_travel >= EFFECT_MIN_PX and ratio > RATIO_MAX:
        flags.append(f"effect_without_hand ratio={ratio:.2f}")
    if (
        effect_travel >= EFFECT_MIN_PX
        and fx_steps
        and max(fx_steps) > 0
        and align_delta > ALIGN_MAX_FRAMES
    ):
        flags.append(f"peak_misaligned delta={align_delta}")
    return {
        "take": ogv.name,
        "frames_compared": n,
        "hand_travel_px": round(hand_travel, 1),
        "effect_travel_px": round(effect_travel, 1),
        "ratio": round(ratio, 2),
        "peak_hand_frame": peak_hand,
        "peak_effect_frame": peak_fx,
        "status": "check" if flags else "ok",
        "flags": flags,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ogv", type=Path)
    parser.add_argument("--track", type=Path, required=True, help="rp-arm-track@1 hand track")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    result = analyze_clip(args.ogv, args.track)
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"{result['take']}: {result['status']} (ratio {result['ratio']}, flags {result['flags']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
