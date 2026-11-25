#!/usr/bin/env python3
"""Mutation test for clip_limb (M4): inject limb faults into a known-good clip.

Faults (CPU only, numpy): ``detach`` pastes the hand patch ``d`` px away from
the forearm for a few frames (ramped in/out over one frame each side);
``freeze`` freezes the forearm capsule from frame ``f0`` while the hand patch
drifts ``d`` px; ``coupled`` (control that must NOT fire) shifts the hand and
forearm patch together by ``d`` px; ``none`` is the untouched clip.

    python3 pipeline/src/assets/videos/clip_limb_mutation.py KEEPER.ogv \
        --arm-track game/tools/art/comfyui/clips/motions/arm-tracks/measured-cut.arm-track.json \
        --json out.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets.videos import clip_limb as L  # noqa: E402

HAND_GROW_PX = 4  # px the hand capsule is grown to form the pasted hand patch
DETACH_LEN = 4  # frames the hand stays fully displaced
RAMP = 3  # frames to ramp in and out (24 px -> 6 px per frame, like a fast swing)


def _disc(shape, centre, r):
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]]
    return (xx - centre[0]) ** 2 + (yy - centre[1]) ** 2 <= r * r


def _ramp(k: int) -> float:
    """Displacement fraction at frame offset k: RAMP frames up, DETACH_LEN held, RAMP down."""
    if k < 0 or k >= DETACH_LEN + 2 * RAMP:
        return 0.0
    if k < RAMP:
        return (k + 1) / (RAMP + 1)
    if k >= DETACH_LEN + RAMP:
        return (DETACH_LEN + 2 * RAMP - k) / (RAMP + 1)
    return 1.0


def _dilate(mask, r):
    out = mask.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                out |= np.roll(np.roll(mask, dy, 0), dx, 1)
    return out


def _shift(frame, mask, dx, dy):
    """Paste ``frame[mask]`` displaced by (dx, dy) over a copy of frame."""
    out = frame.copy()
    # fill the vacated hole with the mean colour of a ring around it (cheap inpaint)
    ring = _dilate(mask, 6) & ~mask
    out[mask] = frame[ring].mean(0).astype(frame.dtype)
    ys, xs = np.nonzero(mask)
    ny, nx = ys + round(dy), xs + round(dx)
    ok = (ny >= 0) & (ny < frame.shape[0]) & (nx >= 0) & (nx < frame.shape[1])
    out[ny[ok], nx[ok]] = frame[ys[ok], xs[ok]]
    return out


def mutate(frames, chain, kind: str, d: float, f0: int):
    """Return mutated copy of frames; the displacement direction is away along
    the forearm (wrist minus elbow), i.e. the hand slides off the sleeve."""
    if kind == "none":
        return [f.copy() for f in frames]
    wr, el = chain["Rwr"], chain["Relb"]
    ax = (wr - el) / np.linalg.norm(wr - el)
    shape = frames[0].shape[:2]
    masks = L.capsule_masks(chain, shape)
    # hand patch = the hand capsule grown a little, minus the forearm capsule
    hand = _dilate(masks["hand"], HAND_GROW_PX) & ~masks["fore"]
    arm = masks["fore"] | masks["hand"] | hand
    out = []
    for t, f in enumerate(frames):
        g = f.copy()
        if kind == "detach":
            k = t - f0
            amp = _ramp(k)
            if amp:
                g = _shift(f, hand, ax[0] * d * amp, ax[1] * d * amp)
        elif kind == "freeze" and t >= f0:
            frozen = frames[f0]
            g[masks["fore"]] = frozen[masks["fore"]]
            amp = min(1.0, (t - f0) / 10.0)
            h2 = _shift(g, hand, ax[0] * d * amp, ax[1] * d * amp) if amp else g
            g = h2
        elif kind == "coupled":
            k = t - f0
            amp = _ramp(k)
            if amp:
                g = _shift(f, arm, ax[0] * d * amp, ax[1] * d * amp)
        out.append(g)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip", type=Path)
    ap.add_argument("--arm-track", type=Path, required=True)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args(argv)
    frames = L.decode_frames(args.clip)
    chain = L.load_chain_from_arm_track(args.arm_track)
    rows = []
    cases = [("none", 0.0, 0)]
    for f0 in (12, 30, 48):
        cases.append(("none", 0.0, f0))
        for d in (6, 12, 24):
            cases += [("detach", d, f0), ("coupled", d, f0)]
        cases.append(("freeze", 12, f0))
    seen = set()
    for kind, d, f0 in cases:
        if kind == "none" and (kind, d, 0) in seen:
            continue
        seen.add((kind, d, f0 if kind != "none" else 0))
        res = L.analyze_frames(mutate(frames, chain, kind, d, f0), chain)
        s = res["summary"]
        rows.append(
            {
                "kind": kind,
                "px": d,
                "start_frame": f0,
                "status": res["status"],
                "ratio_max": s["ratio_max"],
                "conn_resid_max_px": s["conn_resid_max_px"],
                "conn_inside_min": s["conn_inside_min"],
                "flags": [f"{f['reason'][:40]} {f['frames']}" for f in res["flags"]],
            }
        )
        print(
            rows[-1]["kind"],
            d,
            f0,
            rows[-1]["status"],
            f"ratio={s['ratio_max']:.2f}",
            f"resid={s['conn_resid_max_px']:.2f}",
        )
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
