#!/usr/bin/env python3
"""M4 hand-forearm coupling (limb rigidity) for a clip (Q12 metric M4, failure C1).

Detects the owner's "the hand moves without the arm, so it looks cut off and
floating" and "stiff unnatural arm". Design: ``docs/planning/research/
anime-stitcher-extractor/round-2-research-claude-q12.md`` (C1, M4); results:
``docs/planning/metric-m4-limb-coupling.md``. Our own code, numpy + Pillow only
(no OpenCV, no scipy: neither is installed in the repo python).

Method
------
1. Frame 0: from an ``rp-still-joints@1`` file (``Rsho``/``Relb``/``Rwr``, as
   ``clip_arm_energy.py``) or ``--arm-track`` rest pose (px) build capsule
   masks around the upper arm, forearm and hand (wrist, extended along the
   forearm direction). Inside each capsule pick corner features with a
   Shi-Tomasi (min-eigenvalue) detector so points sit on line crossings, not on
   flat fill, spread by a minimum distance.
2. Track the points through all frames with pyramidal Lucas-Kanade (numpy),
   frame to frame. A forward-backward check (track back, error must be below
   ``FB_MAX_PX``) kills unreliable tracks permanently.
3. Per frame, from the surviving points:
   (a) ``ratio``: median displacement from frame 0 of the hand points over the
       median displacement of the distal forearm points (denominator floored
       at ``RATIO_FLOOR_PX`` so a still arm does not explode the ratio);
   (b) ``len_upper_fore`` / ``len_fore_hand``: centroid-to-centroid segment
       lengths relative to frame 0 (same surviving points at frame 0);
   (c) ``conn_resid_px``: fit a 2D similarity (frame 0 -> t) to the forearm
       points, predict the hand points, allow a hinge (rotation about the
       predicted wrist, clamped to ``HINGE_MAX_DEG``), residual in px (median
       over hand points); ``conn_inside_frac`` is the fraction of hand points
       within ``CONN_INSIDE_PX`` of the model.
4. Flags (reason strings with frame numbers) when a quantity exceeds its named
   threshold; ``status`` is ``ok`` or ``check`` (advisory, never a gate).

    python3 pipeline/src/assets/videos/clip_limb.py temp/renders/clips/measured-cut/X.ogv \
        --joints pipeline/data/comfyui/clips/motions/measured_cut-locked.joints.json \
        --json out.json --debug-strip out.png
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

JOINTS_FORMAT = "rp-still-joints@1"

# ---- thresholds (named; calibration source in docs/planning/metric-m4-limb-coupling.md)
# Calibrated on the owner-kept measured-cut idle take (seed7_fast) plus the
# strike seed-5 idle keeps: values sit above the keepers' observed maxima with
# margin. Sample is a handful of clips; they are advisory starting points.
FB_MAX_PX = 1.5  # forward-backward error above which a track dies (design)
RATIO_FLOOR_PX = 2.0  # denominator floor of the hand/forearm ratio (design)
RATIO_MIN_HAND_PX = 4.0  # ratio only judged when the hand moved at least this (design)
RATIO_MAX = 3.0  # flag: hand moves > 3x forearm  (calibration: keepers max ratio, see doc)
CONN_RESID_MAX_PX = 5.0  # flag: median hand residual vs forearm model (keepers, see doc)
CONN_INSIDE_PX = 4.0  # a hand point is "connected" inside this residual (design)
CONN_INSIDE_MIN_FRAC = 0.5  # flag if fewer hand points than this stay inside
LEN_RANGE = (0.75, 1.35)  # segment-length ratio tolerance vs frame 0 (keepers, see doc)
HINGE_MAX_DEG = 45.0  # wrist hinge clamp, matches arm_track.py wrist limit
SCALE_CLAMP = (0.7, 1.4)  # similarity scale clamp (foreshortening allowance)
MIN_POINTS = 2  # per hand/forearm group, else status check "insufficient-tracks"
HAND_LOSS_MIN_PRIOR = 3  # abrupt hand-track loss: hand points alive before the step
HAND_LOSS_MIN_FORE = 3  # and forearm points still alive after it
MIN_FLAG_RUN = 1  # a violation must last this many frames to flag

# ---- seeding
N_UPPER, N_FORE, N_HAND = 4, 8, 6
DISTAL_FORE_T = 0.4  # forearm points beyond this fraction elbow->wrist count as "beside the wrist"
LK_WIN = 7  # half window (15x15)
LK_LEVELS = 3
LK_ITERS = 20


# ---------------------------------------------------------------- geometry
def load_chain(joints_path: Path, size: tuple[int, int]) -> dict[str, np.ndarray]:
    data = json.loads(Path(joints_path).read_text(encoding="utf-8"))
    if str(data.get("format")) != JOINTS_FORMAT:
        raise ValueError(f"{joints_path}: format must be {JOINTS_FORMAT!r}")
    j = data["joints"]
    w, h = size
    return {n: np.array([j[n][0] * w, j[n][1] * h], float) for n in ("Rsho", "Relb", "Rwr")}


def load_chain_from_arm_track(path: Path) -> dict[str, np.ndarray]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    r = d["rest"]
    return {
        "Rsho": np.array(r["sho"], float),
        "Relb": np.array(r["elb"], float),
        "Rwr": np.array(r["wr"], float),
        "tip": np.array(r["tip"], float),
    }


def _seg_dist(xx: np.ndarray, yy: np.ndarray, a: np.ndarray, b: np.ndarray):
    ab = b - a
    denom = max(float(ab @ ab), 1e-9)
    t = np.clip(((xx - a[0]) * ab[0] + (yy - a[1]) * ab[1]) / denom, 0.0, 1.0)
    return np.hypot(xx - (a[0] + t * ab[0]), yy - (a[1] + t * ab[1]))


def capsule_masks(chain: dict[str, np.ndarray], shape: tuple[int, int]) -> dict[str, np.ndarray]:
    """Boolean masks for upper / fore / hand (hand wins overlaps, fore beats upper)."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    sho, elb, wr = chain["Rsho"], chain["Relb"], chain["Rwr"]
    lf = float(np.linalg.norm(wr - elb))
    lu = float(np.linalg.norm(elb - sho))
    d = (wr - elb) / max(lf, 1e-9)
    hand_len = 0.5 * lf
    if "tip" in chain:
        hand_len = min(float(np.linalg.norm(chain["tip"] - wr)), 0.5 * lf)
    hand_end = wr + d * hand_len
    cap = 0.06 * min(h, w)
    r_up = float(np.clip(0.3 * lu, 5.0, cap))
    r_fo = float(np.clip(0.25 * lf, 5.0, cap))
    r_hd = float(np.clip(0.28 * lf, 6.0, cap))
    hand = _seg_dist(xx, yy, wr, hand_end) <= r_hd
    fore = (_seg_dist(xx, yy, elb, wr) <= r_fo) & ~hand
    upper = (_seg_dist(xx, yy, sho, elb) <= r_up) & ~hand & ~fore
    return {"upper": upper, "fore": fore, "hand": hand}


# ---------------------------------------------------------------- features
def _box(a: np.ndarray, r: int) -> np.ndarray:
    k = 2 * r + 1
    p = np.pad(a, r, mode="edge")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def corner_response(gray: np.ndarray) -> np.ndarray:
    """Shi-Tomasi min-eigenvalue of the structure tensor (box window 5)."""
    g = _box(_box(gray, 2), 1)  # blur: 1-3 px dust/star dots vanish, sleeve line crossings stay
    iy, ix = np.gradient(g)
    sxx, syy, sxy = _box(ix * ix, 2), _box(iy * iy, 2), _box(ix * iy, 2)
    tr, det = sxx + syy, sxx * syy - sxy * sxy
    return tr / 2 - np.sqrt(np.maximum((tr / 2) ** 2 - det, 0))


def pick_points(resp: np.ndarray, mask: np.ndarray, n: int, min_dist: float) -> np.ndarray:
    """Up to n strongest corners inside mask, greedy with min distance. (x, y) rows."""
    m = resp * mask
    ys, xs = np.nonzero(m > 0)
    if len(ys) == 0:
        return np.zeros((0, 2))
    vals = m[ys, xs]
    thresh = 0.02 * float(resp.max())
    order = np.argsort(-vals)
    chosen: list[tuple[int, int]] = []
    for i in order:
        if vals[i] < thresh:
            break
        x, y = int(xs[i]), int(ys[i])
        if all((x - cx) ** 2 + (y - cy) ** 2 >= min_dist**2 for cx, cy in chosen):
            chosen.append((x, y))
            if len(chosen) >= n:
                break
    return np.array(chosen, float).reshape(-1, 2)


# ---------------------------------------------------------------- Lucas-Kanade
def _sample(img: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    h, w = img.shape
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    return (
        img[y0, x0] * (1 - fx) * (1 - fy)
        + img[y0, x0 + 1] * fx * (1 - fy)
        + img[y0 + 1, x0] * (1 - fx) * fy
        + img[y0 + 1, x0 + 1] * fx * fy
    )


def _pyramid(gray: np.ndarray, levels: int) -> list[np.ndarray]:
    out = [gray]
    for _ in range(levels - 1):
        g = out[-1]
        h, w = (g.shape[0] // 2) * 2, (g.shape[1] // 2) * 2
        g = g[:h, :w]
        out.append((g[0::2, 0::2] + g[1::2, 0::2] + g[0::2, 1::2] + g[1::2, 1::2]) / 4)
    return out


def lk_track(
    pyr_a: list[np.ndarray], pyr_b: list[np.ndarray], pts: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Pyramidal LK of pts (N,2 x,y) from image A to B. Returns (new pts, ok mask)."""
    n = len(pts)
    if n == 0:
        return pts.copy(), np.zeros(0, bool)
    r = LK_WIN
    off = np.arange(-r, r + 1, dtype=float)
    ox, oy = np.meshgrid(off, off)
    flow = np.zeros((n, 2))
    ok = np.ones(n, bool)
    for lvl in range(len(pyr_a) - 1, -1, -1):
        a, b = pyr_a[lvl], pyr_b[lvl]
        gy, gx = np.gradient(a)
        scale = 2.0**lvl
        p = pts / scale
        px = p[:, 0, None, None] + ox[None]
        py = p[:, 1, None, None] + oy[None]
        ta = _sample(a, px, py)
        ix, iy = _sample(gx, px, py), _sample(gy, px, py)
        gxx, gyy, gxy = (ix * ix).sum((1, 2)), (iy * iy).sum((1, 2)), (ix * iy).sum((1, 2))
        det = gxx * gyy - gxy * gxy
        bad = det < 1e-3 * (gxx + gyy + 1e-9) ** 2 / 4 + 1e-6
        d = flow / scale if lvl == len(pyr_a) - 1 else flow * 1.0
        if lvl != len(pyr_a) - 1:
            d = flow * 2.0
        flow = d
        for _ in range(LK_ITERS):
            tb = _sample(b, px + flow[:, 0, None, None], py + flow[:, 1, None, None])
            e = ta - tb
            bx, by = (e * ix).sum((1, 2)), (e * iy).sum((1, 2))
            sd = np.where(bad, 1.0, det)
            dx = (gyy * bx - gxy * by) / sd
            dy = (gxx * by - gxy * bx) / sd
            dx[bad], dy[bad] = 0, 0
            flow = flow + np.stack([dx, dy], 1)
            if np.max(np.hypot(dx, dy)) < 0.01:
                break
        ok &= ~bad | (lvl != 0)
    flow_full = flow
    new = pts + flow_full
    h, w = pyr_a[0].shape
    ok &= (new[:, 0] >= 0) & (new[:, 0] < w - 1) & (new[:, 1] >= 0) & (new[:, 1] < h - 1)
    return new, ok


def track_all(grays: list[np.ndarray], pts0: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Track pts0 through frames. Returns tracks (T,N,2) and alive mask (T,N)."""
    t_n, n = len(grays), len(pts0)
    tracks = np.zeros((t_n, n, 2))
    alive = np.zeros((t_n, n), bool)
    tracks[0], alive[0] = pts0, True
    pyrs = [_pyramid(g, LK_LEVELS) for g in grays]
    cur, live = pts0.copy(), np.ones(n, bool)
    for t in range(1, t_n):
        new, ok = lk_track(pyrs[t - 1], pyrs[t], cur)
        back, ok2 = lk_track(pyrs[t], pyrs[t - 1], new)
        fb = np.hypot(*(back - cur).T)
        live = live & ok & ok2 & (fb <= FB_MAX_PX)
        cur = np.where(live[:, None], new, cur)
        tracks[t], alive[t] = cur, live
    return tracks, alive


# ---------------------------------------------------------------- model
def fit_similarity(src: np.ndarray, dst: np.ndarray):
    """Umeyama 2D similarity src->dst; returns (scale, R, t). Scale clamped."""
    if len(src) == 1:
        return 1.0, np.eye(2), dst[0] - src[0]
    mu_s, mu_d = src.mean(0), dst.mean(0)
    s0, d0 = src - mu_s, dst - mu_d
    var = (s0**2).sum() / len(src)
    if var < 1.0:  # points too close: translation only
        return 1.0, np.eye(2), mu_d - mu_s
    u, sig, vt = np.linalg.svd(d0.T @ s0 / len(src))
    sgn = np.sign(np.linalg.det(u) * np.linalg.det(vt))
    dmat = np.diag([1.0, sgn])
    rot = u @ dmat @ vt
    scale = float(np.clip((sig * np.diag(dmat)).sum() / var, *SCALE_CLAMP))
    return scale, rot, mu_d - scale * rot @ mu_s


def _rot(theta: float) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s], [s, c]])


def hinge_residuals(
    src_hand: np.ndarray, dst_hand: np.ndarray, sim, wrist0: np.ndarray
) -> np.ndarray:
    """Per-hand-point residual (px) after forearm similarity plus a wrist hinge."""
    sc, rot, tr = sim
    pred = (sc * (rot @ src_hand.T)).T + tr
    wr = sc * rot @ wrist0 + tr
    a, b = pred - wr, dst_hand - wr
    theta = np.arctan2((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum(), (a * b).sum())
    lim = np.radians(HINGE_MAX_DEG)
    theta = float(np.clip(theta, -lim, lim))
    pred = (_rot(theta) @ a.T).T + wr
    return np.hypot(*(pred - dst_hand).T)


# ---------------------------------------------------------------- analysis
def _runs(bad: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    out, start = [], None
    for i, v in enumerate([*bad, False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start >= min_len:
                out.append((start, i - 1))
            start = None
    return out


def _fmt_runs(runs: list[tuple[int, int]]) -> str:
    return ",".join(f"{a}" if a == b else f"{a}-{b}" for a, b in runs)


def to_gray(frame: np.ndarray) -> np.ndarray:
    f = np.asarray(frame, float)
    if f.ndim == 3:
        f = f[..., :3] @ np.array([0.299, 0.587, 0.114])
    return f


def analyze_frames(frames: list[np.ndarray], chain: dict[str, np.ndarray]) -> dict:
    """Run M4 on decoded frames (HxW or HxWx3 arrays) and a px arm chain."""
    grays = [to_gray(f) for f in frames]
    h, w = grays[0].shape
    masks = capsule_masks(chain, (h, w))
    resp = corner_response(grays[0])
    lf = float(np.linalg.norm(chain["Rwr"] - chain["Relb"]))
    groups = {"upper": N_UPPER, "fore": N_FORE, "hand": N_HAND}
    pts, gid = [], []
    for gi, (name, cnt) in enumerate(groups.items()):
        p = pick_points(resp, masks[name], cnt, max(3.0, 0.12 * lf))
        pts.append(p)
        gid += [gi] * len(p)
    pts0 = np.concatenate(pts) if pts else np.zeros((0, 2))
    gid_a = np.array(gid, int)
    tracks, alive = track_all(grays, pts0)
    T = len(grays)

    el, wr = chain["Relb"], chain["Rwr"]
    axis = (wr - el) / max(lf, 1e-9)
    par = ((pts0 - el) @ axis) / max(lf, 1e-9)
    is_upper, is_fore, is_hand = gid_a == 0, gid_a == 1, gid_a == 2
    is_distal = is_fore & (par >= DISTAL_FORE_T)
    if is_distal.sum() < MIN_POINTS:
        is_distal = is_fore  # sparse corners on a dark sleeve: use the whole forearm

    n_pts = len(pts0)
    n_hand, n_fore, ratio, hdisp, fdisp = [], [], [], [], []
    l_uf, l_fh, resid, inside = [], [], [], []
    nan = float("nan")
    for t in range(T):
        al = alive[t]
        disp = np.hypot(*(tracks[t] - tracks[0]).T)
        ha, fa = al & is_hand, al & is_distal
        if ha.sum() < MIN_POINTS or fa.sum() < MIN_POINTS:
            ha = fa = np.zeros(n_pts, bool)
        n_hand.append(int(ha.sum()))
        n_fore.append(int((al & is_fore).sum()))
        hd = float(np.median(disp[ha])) if ha.any() else nan
        fd = float(np.median(disp[fa])) if fa.any() else nan
        hdisp.append(hd)
        fdisp.append(fd)
        ratio.append(hd / max(fd, RATIO_FLOOR_PX) if ha.any() and fa.any() else nan)

        def cen(mask, k):
            return tracks[k][mask].mean(0)

        ua, fo = al & is_upper, al & is_fore
        if ua.sum() >= MIN_POINTS and fo.sum() >= MIN_POINTS:
            l0 = np.linalg.norm(cen(fo, 0) - cen(ua, 0))
            l_uf.append(float(np.linalg.norm(cen(fo, t) - cen(ua, t)) / max(l0, 1e-9)))
        else:
            l_uf.append(nan)
        if fo.any() and ha.any() and ha.sum() >= MIN_POINTS:
            l0 = np.linalg.norm(cen(ha, 0) - cen(fo, 0))
            l_fh.append(float(np.linalg.norm(cen(ha, t) - cen(fo, t)) / max(l0, 1e-9)))
        else:
            l_fh.append(nan)
        if fo.sum() >= MIN_POINTS and ha.sum() >= MIN_POINTS:
            sim = fit_similarity(tracks[0][fo], tracks[t][fo])
            rs = hinge_residuals(tracks[0][ha], tracks[t][ha], sim, wr)
            resid.append(float(np.median(rs)))
            inside.append(float((rs <= CONN_INSIDE_PX).mean()))
        else:
            resid.append(nan)
            inside.append(nan)

    def agg(v, fn):
        a = np.array(v, float)
        a = a[np.isfinite(a)]
        return float(fn(a)) if len(a) else None

    ratio_a = np.array(ratio, float)
    hd_a = np.array(hdisp, float)
    resid_a, in_a = np.array(resid, float), np.array(inside, float)
    summary = {
        "ratio_max": agg(ratio, np.max),
        "ratio_p95": agg(ratio, lambda a: np.percentile(a, 95)),
        "conn_resid_max_px": agg(resid, np.max),
        "conn_resid_p95_px": agg(resid, lambda a: np.percentile(a, 95)),
        "conn_inside_min": agg(inside, np.min),
        "len_upper_fore_min": agg(l_uf, np.min),
        "len_upper_fore_max": agg(l_uf, np.max),
        "len_fore_hand_min": agg(l_fh, np.min),
        "len_fore_hand_max": agg(l_fh, np.max),
        "hand_disp_max_px": agg(hdisp, np.max),
        "fore_disp_max_px": agg(fdisp, np.max),
    }
    flags: list[dict] = []
    min_hand = int(min((n for n in n_hand[:1]), default=0))
    if (is_hand.sum() < MIN_POINTS) or (is_distal.sum() < MIN_POINTS):
        flags.append(
            {
                "reason": f"insufficient-features: {int(is_hand.sum())} hand / "
                f"{int(is_distal.sum())} distal-forearm corners seeded (need {MIN_POINTS})",
                "frames": [],
            }
        )
    judged = np.isfinite(ratio_a) & (hd_a >= RATIO_MIN_HAND_PX)
    for a, b in _runs(judged & (ratio_a > RATIO_MAX), MIN_FLAG_RUN):
        flags.append(
            {
                "reason": f"hand moves more than forearm (ratio > {RATIO_MAX})",
                "frames": [a, b],
            }
        )
    for a, b in _runs(np.nan_to_num(resid_a) > CONN_RESID_MAX_PX, MIN_FLAG_RUN):
        flags.append(
            {
                "reason": f"hand off forearm model (median residual > {CONN_RESID_MAX_PX} px)",
                "frames": [a, b],
            }
        )
    for a, b in _runs(np.isfinite(in_a) & (in_a < CONN_INSIDE_MIN_FRAC), MIN_FLAG_RUN):
        flags.append(
            {
                "reason": f"under {CONN_INSIDE_MIN_FRAC:.0%} of hand points connected",
                "frames": [a, b],
            }
        )
    # abrupt loss of the hand tracks (patch jumped out of the LK / forward-backward reach)
    nh = np.array([int((alive[t] & is_hand).sum()) for t in range(T)])
    nf = np.array([int((alive[t] & is_fore).sum()) for t in range(T)])
    for t in range(1, T):
        if nh[t - 1] >= HAND_LOSS_MIN_PRIOR and nh[t] == 0 and nf[t] >= HAND_LOSS_MIN_FORE:
            flags.append(
                {
                    "reason": f"all hand tracks lost in one step ({nh[t - 1]} -> 0), "
                    f"{nf[t]} forearm tracks held",
                    "frames": [t, t],
                }
            )
            break
    for name, series in (("upper-forearm", l_uf), ("forearm-hand", l_fh)):
        arr = np.array(series, float)
        bad = np.isfinite(arr) & ((arr < LEN_RANGE[0]) | (arr > LEN_RANGE[1]))
        for a, b in _runs(bad, MIN_FLAG_RUN):
            flags.append(
                {
                    "reason": f"{name} segment length outside {LEN_RANGE} of frame 0",
                    "frames": [a, b],
                }
            )
    del min_hand
    return {
        "format": "rp-clip-limb@1",
        "size": [w, h],
        "frames": T,
        "points": {
            "seeded": {n: int((gid_a == i).sum()) for i, n in enumerate(groups)},
            "alive_final": {n: int((alive[-1] & (gid_a == i)).sum()) for i, n in enumerate(groups)},
        },
        "per_frame": {
            "ratio": ratio,
            "hand_disp_px": hdisp,
            "fore_disp_px": fdisp,
            "len_upper_fore": l_uf,
            "len_fore_hand": l_fh,
            "conn_resid_px": resid,
            "conn_inside_frac": inside,
            "n_hand": n_hand,
            "n_fore": n_fore,
        },
        "summary": summary,
        "flags": flags,
        "status": "check" if flags else "ok",
        "thresholds": {
            "FB_MAX_PX": FB_MAX_PX,
            "RATIO_FLOOR_PX": RATIO_FLOOR_PX,
            "RATIO_MIN_HAND_PX": RATIO_MIN_HAND_PX,
            "RATIO_MAX": RATIO_MAX,
            "CONN_RESID_MAX_PX": CONN_RESID_MAX_PX,
            "CONN_INSIDE_PX": CONN_INSIDE_PX,
            "CONN_INSIDE_MIN_FRAC": CONN_INSIDE_MIN_FRAC,
            "LEN_RANGE": list(LEN_RANGE),
            "HINGE_MAX_DEG": HINGE_MAX_DEG,
            "calibration": "owner-kept idle takes; see docs/planning/metric-m4-limb-coupling.md",
        },
        "_tracks": tracks,
        "_alive": alive,
        "_gid": gid_a,
    }


# ---------------------------------------------------------------- IO
def decode_frames(ogv: Path) -> list[np.ndarray]:
    with tempfile.TemporaryDirectory() as td:
        pattern = str(Path(td) / "f_%05d.png")
        proc = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(ogv), "-f", "image2", pattern, "-y"],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed for {ogv}: {proc.stderr.strip()}")
        frames = [
            np.asarray(Image.open(p).convert("RGB")) for p in sorted(Path(td).glob("f_*.png"))
        ]
    if len(frames) < 2:
        raise RuntimeError(f"{ogv}: decoded {len(frames)} frames, need >= 2")
    return frames


def analyze_clip(ogv: Path, joints: Path | None = None, arm_track: Path | None = None) -> dict:
    frames = decode_frames(ogv)
    h, w = frames[0].shape[:2]
    chain = load_chain_from_arm_track(arm_track) if arm_track else load_chain(joints, (w, h))
    res = analyze_frames(frames, chain)
    res["clip"] = str(ogv)
    res["_frames"] = frames
    return res


def debug_strip(res: dict, frames: list[np.ndarray], out: Path, cols: int = 6) -> None:
    """Contact strip: tracks (green forearm, orange hand, blue upper) plus ratio bars."""
    tracks, alive, gid = res["_tracks"], res["_alive"], res["_gid"]
    T = len(frames)
    idx = sorted({round(i) for i in np.linspace(0, T - 1, cols)})
    pts = tracks[0][gid >= 0]
    cx, cy = pts[:, 0].mean(), pts[:, 1].mean()
    half = 90
    h, w = frames[0].shape[:2]
    x0, y0 = int(max(0, min(w - 2 * half, cx - half))), int(max(0, min(h - 2 * half, cy - half)))
    z = 2
    tile = 2 * half * z
    colors = {0: (60, 120, 255), 1: (40, 220, 80), 2: (255, 150, 0)}
    ratio = np.array(res["per_frame"]["ratio"], float)
    img = Image.new("RGB", (tile * len(idx), tile + 70), (20, 20, 20))
    d = ImageDraw.Draw(img)
    for c, t in enumerate(idx):
        crop = Image.fromarray(frames[t]).crop((x0, y0, x0 + 2 * half, y0 + 2 * half))
        img.paste(crop.resize((tile, tile), Image.NEAREST), (c * tile, 0))
        for n in range(tracks.shape[1]):
            col = colors[int(gid[n])] if alive[t, n] else (255, 0, 0)
            trail = [
                ((tracks[k, n, 0] - x0) * z + c * tile, (tracks[k, n, 1] - y0) * z)
                for k in range(t + 1)
            ]
            if len(trail) > 1:
                d.line(trail, fill=col, width=1)
            px, py = trail[-1]
            d.ellipse((px - 3, py - 3, px + 3, py + 3), outline=col)
        d.text((c * tile + 4, 4), f"f{t}", fill=(255, 255, 255))
    ymax = max(RATIO_MAX * 1.5, float(np.nanmax(ratio)) if np.isfinite(ratio).any() else 1.0)
    bw = tile * len(idx) / T
    for t in range(T):
        v = ratio[t]
        if np.isfinite(v):
            hgt = int(60 * min(v, ymax) / ymax)
            col = (255, 60, 60) if v > RATIO_MAX else (180, 180, 180)
            d.rectangle((t * bw, tile + 65 - hgt, (t + 1) * bw - 1, tile + 65), fill=col)
    ly = tile + 65 - int(60 * RATIO_MAX / ymax)
    d.line((0, ly, tile * len(idx), ly), fill=(255, 255, 0))
    d.text(
        (4, tile + 2), f"hand/forearm ratio per frame (yellow = {RATIO_MAX})", fill=(255, 255, 255)
    )
    img.save(out)


def public(res: dict) -> dict:
    return {k: v for k, v in res.items() if not k.startswith("_")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("clip", type=Path)
    ap.add_argument("--joints", type=Path, help="rp-still-joints@1 file (Rsho, Relb, Rwr)")
    ap.add_argument(
        "--arm-track", type=Path, help="rp-arm-track@1 file: rest pose px (overrides joints)"
    )
    ap.add_argument("--json", type=Path)
    ap.add_argument("--debug-strip", type=Path)
    args = ap.parse_args(argv)
    if not args.joints and not args.arm_track:
        ap.error("--joints or --arm-track is required")
    res = analyze_clip(args.clip, args.joints, args.arm_track)
    out = public(res)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=2), encoding="utf-8")
    if args.debug_strip:
        args.debug_strip.parent.mkdir(parents=True, exist_ok=True)
        debug_strip(res, res["_frames"], args.debug_strip)
    s = out["summary"]
    print(f"{args.clip.name}: status={out['status']} points={out['points']['seeded']}")
    print(
        "  "
        + " ".join(f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in s.items())
    )
    for f in out["flags"]:
        print(f"  FLAG {f['reason']} frames={f['frames']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
