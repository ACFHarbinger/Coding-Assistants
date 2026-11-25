#!/usr/bin/env python3
"""M5 'vacated-region ghost residue' metric for arm-swing clips (Q12, C2).

The owner's rejection of ``measured-cut_attack-skin_idle-alert_seed7.ogv``: "it
leaves a sort of electro-magnetic field looking blur (with the same shape as her
arm) where her arm was at the start and where it will end ... 2 arms, 1 made of
skin and 1 made of energy". This module measures that, from the clip alone.

Method (docs/planning/metric-m5-ghost-residue.md has the validation):

1. Arm geometry per frame. With ``--track`` (``rp-arm-track@1``) the posed arm is
   three capsules (upper arm, forearm, hand+blade) from the track bones; the
   frame-0 arm is the same capsules at the track's rest pose. Without a track
   the frame-0 arm is the Rsho-Relb-Rwr capsule chain of an ``rp-still-joints@1``
   file and the posed arm at frame f is found by change detection (pixels that
   differ from BOTH the first and the last frame, outside the frame-0 region).
2. Background estimate: per pixel, among the frames where the pixel is outside the
   dilated posed arm, the observation at the 80th percentile of distance from the
   frame-0 colour (the frames that look least like the arm; resists a ghost that
   covers most frames, where a plain temporal median would absorb it).
3. Vacated regions: V_start(f) = arm(frame 0) minus dilated arm(f);
   V_end(f) = arm(frame of maximum displacement) minus dilated arm(f) minus
   dilated arm(frame 0) (the pose the arm is about to reach / has just left).
4. Per frame and region, inside V: colour residual vs the background (CIE76 dE,
   median and p95), edge excess (Sobel of the frame minus Sobel of the
   background), shape IoU (residual map vs the frame-0 arm silhouette, the
   pixels of the arm region that differ from the background) and the
   translucency fraction (V pixels whose colour lies on the segment between the
   background colour and the frame-0 arm colour: a blend, ``retention``
   in 0.1..0.9, off-line distance below ``BLEND_PERP_DE``).
5. Score per frame = ghost fraction: share of V pixels that are residual, arm
   shaped and blend-like (see ``frame_score``). ``flags`` name the reason and
   the frames.

Limits that matter (honest list in the doc): a ghost that is identical in
every frame is partly absorbed into the median background (the metric then
under-reads; the translucency test against the frame-0 arm still sees it when
the ghost is a blend of arm and background); the joints are eyeballed; the
no-track fallback cannot separate a ghost from a real posed arm that overlaps
the frame-0 region.

GPU-free (numpy + Pillow + ffmpeg). Usage:

    python3 pipeline/src/assets/videos/clip_ghost.py CLIP.ogv \
        --joints pipeline/data/comfyui/clips/motions/measured_cut-locked.joints.json \
        --track pipeline/data/comfyui/clips/motions/arm-tracks/measured-cut.arm-track.json \
        --json out.json --debug-strip strip.png
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image

JOINTS_FORMAT = "rp-still-joints@1"
TRACK_FORMAT = "rp-arm-track@1"

# ---------------------------------------------------------------- thresholds
# Calibration source for every constant: the 2026-11 measured-cut / strike /
# advance clip set and the verdicts in verdicts.jsonl (docs/planning/
# metric-m5-ghost-residue.md). Sample size is tiny; treat as provisional.
CAPSULE_RADII_FRAC = (
    0.042,
    0.032,
    0.020,
)  # upper, fore, blade x frame width (arm_skin_warp DEFAULT_RADII_FRAC)
JOINT_CAPSULE_RADII_FRAC = (0.042, 0.032)  # joints-only mode: sho-elb, elb-wr
POSED_DILATE_PX = 6  # posed arm is dilated before it is subtracted from the vacated region
CHANGE_DE = 40.0  # no-track fallback: dE vs first AND last frame that marks 'posed arm'
SEARCH_PX = 60  # no-track fallback: posed arm is searched this far around the frame-0 arm region
MIN_V_PIXELS = 150  # a vacated region smaller than this in a frame is not scored
BG_QUANTILE = 0.8  # rank (0..1) of the background pick by distance from frame 0
BG_MIN_FRAMES = 3  # frames needed to form a background for a pixel (else it is unscored)
RESIDUAL_DE = 7.0  # dE vs background above which a V pixel counts as residual
ARM_BG_DE = 25.0  # frame-0 arm pixel must differ from background by this to define the blend line
BLEND_PERP_DE = 5.0  # max off-line (Lab) distance of a blend pixel
BLEND_LO, BLEND_HI = 0.15, 0.85  # retention range of a blend
RES_FRAC_FULL = 0.25  # share of V that must be residual for the shape IoU to count in full
IOU_FLAG = 0.30  # shape IoU above this = arm-shaped residual
SCORE_CHECK = 0.20  # per-frame ghost score above this is a flag
SCORE_FRAMES_CHECK = 2  # ... on at least this many frames, or p95 above SCORE_P95_CHECK
SCORE_P95_CHECK = 0.20
DE_MEDIAN_FLAG = 5.0  # median residual dE flagged as 'strong residual' (informational reason)
EDGE_EXCESS_FLAG = 12.0  # Sobel excess (0..255 luma) noted as 'edge energy' (informational only)

MIN_EXCURSION_FRAC = (
    0.08  # track mode: tip must travel this x frame width, else no vacated region exists (n/a)
)
MIN_MOVED_FRAC = (
    0.20  # fallback mode: share of the rest-arm region that must change vs frame 0 at some frame
)
PAL_RING_PX = (8, 40)  # background palette ring: this many px outside the dilated arm regions
PAL_SEP_DE = (
    7.0  # arm palette colour must be this far from every ring colour to be 'arm-distinctive'
)
PAL_MATCH_DE = 6.0  # V pixel within this dE of an arm-distinctive colour counts as arm-like
PAL_MAX = 600  # palette subsample size
PAL_MIN = 12  # fewer distinctive arm colours than this: palette test unavailable

ARM_REGION_NAMES = ("start", "end")


# ---------------------------------------------------------------- io
def load_joints(path: Path) -> dict[str, list[float]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if str(data.get("format")) != JOINTS_FORMAT:
        raise ValueError(f"{path}: format must be {JOINTS_FORMAT!r}")
    joints = data.get("joints")
    if not isinstance(joints, dict):
        raise ValueError(f"{path}: missing 'joints' table")
    for name in ("Rsho", "Relb", "Rwr"):
        if name not in joints:
            raise ValueError(f"{path}: joints missing {name!r}")
    return {str(k): [float(v[0]), float(v[1])] for k, v in joints.items()}


def load_track(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format") != TRACK_FORMAT:
        raise ValueError(f"{path}: format must be {TRACK_FORMAT}")
    for key in ("rest", "frames", "size"):
        if key not in data:
            raise ValueError(f"{path}: missing {key}")
    return data


def decode_frames(ogv: Path, tmp: Path) -> np.ndarray:
    """All frames of a clip as a (N, H, W, 3) uint8 array (ffmpeg)."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(ogv), "-f", "image2", str(tmp / "f_%05d.png"), "-y"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {ogv}: {proc.stderr.strip()}")
    paths = sorted(tmp.glob("f_*.png"))
    if len(paths) < 3:
        raise RuntimeError(f"{ogv}: decoded {len(paths)} frames, need >= 3")
    return np.stack([np.asarray(Image.open(p).convert("RGB")) for p in paths])


# ---------------------------------------------------------------- colour / filters
def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB uint8/float (..., 3) in 0..255 to CIE Lab (D65), float32."""
    c = rgb.astype(np.float32) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ],
        dtype=np.float32,
    )
    xyz = lin @ m.T
    xyz /= np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    return np.stack(
        [
            116.0 * f[..., 1] - 16.0,
            500.0 * (f[..., 0] - f[..., 1]),
            200.0 * (f[..., 1] - f[..., 2]),
        ],
        -1,
    )


def sobel_mag(gray: np.ndarray) -> np.ndarray:
    g = np.pad(gray.astype(np.float32), 1, mode="edge")
    gx = (g[:-2, 2:] + 2 * g[1:-1, 2:] + g[2:, 2:]) - (g[:-2, :-2] + 2 * g[1:-1, :-2] + g[2:, :-2])
    gy = (g[2:, :-2] + 2 * g[2:, 1:-1] + g[2:, 2:]) - (g[:-2, :-2] + 2 * g[:-2, 1:-1] + g[:-2, 2:])
    return np.hypot(gx, gy) / 4.0


def dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    """Binary dilation by a (2r+1) square done as two separable max passes."""
    if radius <= 0:
        return mask
    out = mask.copy()
    for axis in (0, 1):
        acc = out.copy()
        for s in range(1, radius + 1):
            acc |= np.roll(out, s, axis) & _edge_ok(out.shape, axis, s, +1)
            acc |= np.roll(out, -s, axis) & _edge_ok(out.shape, axis, s, -1)
        out = acc
    return out


def _edge_ok(shape: tuple[int, ...], axis: int, s: int, sign: int) -> np.ndarray:
    ok = np.ones(shape, dtype=bool)
    idx = [slice(None)] * 2
    idx[axis] = slice(0, s) if sign > 0 else slice(shape[axis] - s, None)
    ok[tuple(idx)] = False
    return ok


# ---------------------------------------------------------------- geometry
def capsule_mask(
    shape: tuple[int, int], points: Sequence[Sequence[float]], radii: Sequence[float]
) -> np.ndarray:
    """Union of capsules along consecutive ``points`` (pixel xy), one radius per segment."""
    h, w = shape
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    mask = np.zeros(shape, dtype=bool)
    for (a, b), r in zip(pairwise(points), radii, strict=False):
        abx, aby = b[0] - a[0], b[1] - a[1]
        den = abx * abx + aby * aby
        if den < 1e-6:
            d = np.hypot(xs - a[0], ys - a[1])
        else:
            t = np.clip(((xs - a[0]) * abx + (ys - a[1]) * aby) / den, 0.0, 1.0)
            d = np.hypot(xs - (a[0] + t * abx), ys - (a[1] + t * aby))
        mask |= d <= r
    return mask


def track_masks(
    track: dict, shape: tuple[int, int], n_frames: int
) -> tuple[np.ndarray, np.ndarray, list[float]]:
    """(rest mask, per-frame posed masks, per-frame tip displacement) from an arm track."""
    h, w = shape
    tw, th = track["size"]
    sx, sy = w / float(tw), h / float(th)
    radii = track.get("radii")
    if isinstance(radii, dict):
        rr = [
            float(radii.get(k, f * w))
            for k, f in zip(("upper", "fore", "blade"), CAPSULE_RADII_FRAC, strict=True)
        ]
    else:
        rr = [f * w for f in CAPSULE_RADII_FRAC]

    def pts(pose: dict) -> list[list[float]]:
        return [[pose[j][0] * sx, pose[j][1] * sy] for j in ("sho", "elb", "wr", "tip")]

    rest = capsule_mask(shape, pts(track["rest"]), rr)
    frames = track["frames"]
    n = min(n_frames, len(frames))
    posed = np.stack([capsule_mask(shape, pts(frames[i]), rr) for i in range(n)])
    rest_tip = np.array(pts(track["rest"])[-1])
    disp = [float(np.hypot(*(np.array(pts(frames[i])[-1]) - rest_tip))) for i in range(n)]
    return rest, posed, disp


def joints_rest_mask(joints: dict[str, list[float]], shape: tuple[int, int]) -> np.ndarray:
    h, w = shape
    pts = [[joints[n][0] * w, joints[n][1] * h] for n in ("Rsho", "Relb", "Rwr")]
    return capsule_mask(shape, pts, [f * w for f in JOINT_CAPSULE_RADII_FRAC])


def change_posed_masks(lab: np.ndarray, rest: np.ndarray) -> tuple[np.ndarray, list[float]]:
    """No-track fallback: posed arm = pixels near the rest arm unlike first AND last frame."""
    window = dilate(rest, SEARCH_PX) & ~dilate(rest, POSED_DILATE_PX)
    d_first = np.linalg.norm(lab - lab[0], axis=-1)
    d_last = np.linalg.norm(lab - lab[-1], axis=-1)
    moved = (d_first > CHANGE_DE) & (d_last > CHANGE_DE) & window[None]
    disp = [float(m.sum()) for m in moved]
    return moved, disp


# ---------------------------------------------------------------- core
def background_estimate(
    lab: np.ndarray, posed: np.ndarray, region: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Per-pixel background Lab over the frames where the pixel is not posed arm.

    The estimate is the observation at rank ``BG_QUANTILE`` of the distance to the frame-0
    colour among the eligible frames (BG_QUANTILE 0.5 would be the plain temporal median
    of distances). A ghost covers a pixel with a partial copy of the arm, so the frames that
    look LEAST like the arm are the closest to the true background; a high quantile
    still ignores single-frame outliers. Returns (bg (H, W, 3), valid (H, W)). Pixels
    outside ``region`` get the plain median over all frames (context for the edge measure).
    """
    n = lab.shape[0]
    ok = ~posed
    count = ok.sum(0)
    dist = np.linalg.norm(lab - lab[0], axis=-1)
    dist = np.where(ok, dist, -1.0)
    order = np.argsort(dist, axis=0)  # ineligible (-1) first
    rank = (n - count) + np.floor(BG_QUANTILE * np.maximum(count - 1, 0)).astype(np.int64)
    rank = np.clip(rank, 0, n - 1)
    pick = np.take_along_axis(order, rank[None], axis=0)[0]
    bg = np.take_along_axis(lab, pick[None, ..., None].repeat(3, axis=-1), axis=0)[0]
    fallback = np.median(lab, axis=0)
    valid = (count >= BG_MIN_FRAMES) & region
    bg = np.where(region[..., None] & (count >= BG_MIN_FRAMES)[..., None], bg, fallback)
    return bg.astype(np.float32), valid


def _nearest_de(points: np.ndarray, palette: np.ndarray) -> np.ndarray:
    """Distance from each point (N, 3) to its nearest palette colour (M, 3)."""
    best = np.full(len(points), np.inf, dtype=np.float32)
    for i in range(0, len(palette), 64):
        d = np.linalg.norm(points[:, None, :] - palette[None, i : i + 64, :], axis=-1)
        best = np.minimum(best, d.min(1))
    return best


def arm_palette(lab0: np.ndarray, rest: np.ndarray, excluded: np.ndarray) -> np.ndarray | None:
    """Arm-distinctive Lab colours: frame-0 arm core colours that no nearby background pixel has."""
    core = ~dilate(~rest, 3) & rest
    if core.sum() < PAL_MIN:
        core = rest
    ring = dilate(rest, PAL_RING_PX[1]) & ~dilate(rest, PAL_RING_PX[0]) & ~excluded
    if ring.sum() < PAL_MIN or core.sum() < PAL_MIN:
        return None
    rng = np.random.default_rng(0)
    arm = lab0[core]
    bgc = lab0[ring]
    arm = arm[rng.permutation(len(arm))[:PAL_MAX]]
    bgc = bgc[rng.permutation(len(bgc))[: PAL_MAX * 2]]
    keep = _nearest_de(arm, bgc) > PAL_SEP_DE
    pal = arm[keep]
    return pal if len(pal) >= PAL_MIN else None


def frame_score(
    lab_f: np.ndarray,
    gray_f: np.ndarray,
    v: np.ndarray,
    bg: np.ndarray,
    bg_edge: np.ndarray,
    lab0: np.ndarray,
    valid: np.ndarray,
    palette: np.ndarray | None = None,
) -> dict[str, float] | None:
    """The four residual measures plus the ghost score for one frame and one vacated region."""
    v = v & valid
    n = int(v.sum())
    if n < MIN_V_PIXELS:
        return None
    resid = np.linalg.norm(lab_f - bg, axis=-1)
    r_v = resid[v]
    # arm silhouette in frame 0 inside this region: where the arm differs from the background
    arm_vec = lab0 - bg
    arm_mag = np.linalg.norm(arm_vec, axis=-1)
    sil = v & (arm_mag > ARM_BG_DE)
    res_map = v & (resid > RESIDUAL_DE)
    union = int((res_map | sil).sum())
    iou = float((res_map & sil).sum()) / union if union else 0.0
    # edge excess
    edge = sobel_mag(gray_f)
    edge_excess = float(np.mean(np.maximum(edge[v] - bg_edge[v], 0.0)))
    # translucency: V pixel on the segment bg -> arm colour (retention a in BLEND_LO..BLEND_HI)
    d = lab_f - bg
    den = np.maximum(arm_mag**2, 1e-6)
    a = (d * arm_vec).sum(-1) / den
    perp = np.linalg.norm(d - a[..., None] * arm_vec, axis=-1)
    blend = (
        sil & (a > BLEND_LO) & (a < BLEND_HI) & (perp < BLEND_PERP_DE) & (resid > RESIDUAL_DE * 0.5)
    )
    n_sil = max(int(sil.sum()), 1)
    blend_frac = float(blend.sum()) / n_sil
    # ghost score: share of the arm-silhouette pixels in V that are residual AND blend-like,
    # gated by the shape agreement (a sweep that does not follow the arm shape scores low).
    shape_gate = min(1.0, iou / IOU_FLAG) if iou > 0 else 0.0
    score = blend_frac * shape_gate
    # arm-likeness: V pixels whose colour is an arm-distinctive colour (catches a static ghost the
    # temporal background has absorbed)
    arm_like = 0.0
    if palette is not None:
        pts = lab_f[v]
        arm_like = float((_nearest_de(pts, palette) < PAL_MATCH_DE).mean())
    res_frac = float(res_map.sum()) / n
    shape_score = iou * min(1.0, res_frac / RES_FRAC_FULL)
    score = max(score, arm_like, shape_score)
    return {
        "v_pixels": n,
        "de_median": float(np.median(r_v)),
        "de_p95": float(np.percentile(r_v, 95)),
        "edge_excess": edge_excess,
        "iou": iou,
        "blend_frac": blend_frac,
        "retention": float(np.mean(a[sil])) if sil.any() else 0.0,
        "arm_like": arm_like,
        "res_frac": res_frac,
        "shape_score": shape_score,
        "score": score,
    }


def evaluate_frames(
    frames: np.ndarray,
    rest: np.ndarray,
    posed: np.ndarray,
    disp: Sequence[float],
    keep_maps: bool = False,
) -> dict:
    """Score a (N, H, W, 3) frame stack given the rest-arm mask and per-frame posed masks."""
    n = min(len(frames), len(posed))
    frames = frames[:n]
    posed = posed[:n]
    lab = rgb_to_lab(frames)
    gray = frames.astype(np.float32) @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    posed_d = np.stack([dilate(m, POSED_DILATE_PX) for m in posed])
    f_max = int(np.argmax(disp[:n]))
    max_pose = posed[f_max]
    rest_d = dilate(rest, POSED_DILATE_PX)
    end_region = max_pose & ~rest_d
    region_union = rest | end_region
    # background: frames where the pixel is outside the dilated posed arm
    bg, valid = background_estimate(lab, posed_d, region_union)
    bg_rgb_gray = _lab_to_gray(bg)
    bg_edge = sobel_mag(bg_rgb_gray)
    palette = arm_palette(lab[0], rest, dilate(posed_d.any(0), 0))
    out_frames: list[dict] = []
    maps: list[tuple[np.ndarray, np.ndarray]] = []
    for f in range(n):
        rec: dict = {"frame": f}
        for name, base in (("start", rest), ("end", end_region)):
            v = base & ~posed_d[f]
            if name == "end":
                v &= ~rest_d
            m = frame_score(
                lab[f],
                gray[f],
                v,
                bg,
                bg_edge,
                lab[0] if name == "start" else lab[f_max],
                valid,
                palette,
            )
            rec[name] = m
            if keep_maps and name == "start":
                maps.append((v, np.linalg.norm(lab[f] - bg, axis=-1)))
        out_frames.append(rec)
    return {"frames": out_frames, "f_max": f_max, "maps": maps, "bg": bg}


def _lab_to_gray(lab: np.ndarray) -> np.ndarray:
    """Luminance proxy for the Sobel of the background: L* scaled to 0..255."""
    return lab[..., 0] * 2.55


def summarize(per_frame: list[dict]) -> dict:
    """Aggregate per-frame values to max / p95 / frame-of-max and the flags."""
    summary: dict = {}
    flags: list[dict] = []
    notes: list[dict] = []
    best_score = 0.0
    scores_all: list[float] = []
    for name in ARM_REGION_NAMES:
        rows = [(r["frame"], r[name]) for r in per_frame if r.get(name)]
        if not rows:
            summary[name] = None
            continue
        sc = [m["score"] for _, m in rows]
        fmax = rows[int(np.argmax(sc))][0]
        summary[name] = {
            "scored_frames": len(rows),
            "score_max": float(max(sc)),
            "score_p95": float(np.percentile(sc, 95)),
            "frame_of_max": int(fmax),
            "de_median_max": float(max(m["de_median"] for _, m in rows)),
            "de_p95_max": float(max(m["de_p95"] for _, m in rows)),
            "edge_excess_max": float(max(m["edge_excess"] for _, m in rows)),
            "iou_max": float(max(m["iou"] for _, m in rows)),
            "blend_frac_max": float(max(m["blend_frac"] for _, m in rows)),
            "arm_like_max": float(max(m["arm_like"] for _, m in rows)),
        }
        scores_all.extend(sc)
        best_score = max(best_score, *sc)
        hit = [f for f, m in rows if m["score"] > SCORE_CHECK]
        if len(hit) >= SCORE_FRAMES_CHECK or (hit and summary[name]["score_p95"] > SCORE_P95_CHECK):
            flags.append(
                {
                    "region": name,
                    "reason": (
                        f"ghost residue in the vacated {name} arm region: arm-shaped, "
                        "blend-coloured pixels "
                        f"(score > {SCORE_CHECK}) on {len(hit)} frames"
                    ),
                    "frames": hit,
                }
            )
        edge_hit = [f for f, m in rows if m["edge_excess"] > EDGE_EXCESS_FLAG]
        if edge_hit:
            notes.append(
                {
                    "region": name,
                    "reason": f"edge energy above background in the vacated {name} region (note)",
                    "frames": edge_hit,
                }
            )
    summary["score_max"] = best_score
    summary["score_p95"] = float(np.percentile(scores_all, 95)) if scores_all else 0.0
    return {
        "summary": summary,
        "flags": flags,
        "notes": notes,
        "status": "check" if flags else "ok",
    }


def evaluate_clip(
    clip: Path,
    joints: dict[str, list[float]] | None,
    track: dict | None,
    keep_maps: bool = False,
    frames: np.ndarray | None = None,
) -> dict:
    """Decode (unless ``frames`` given) and score one clip."""
    if frames is None:
        with tempfile.TemporaryDirectory(prefix="clip_ghost_") as tmp:
            frames = decode_frames(clip, Path(tmp))
    n, h, w, _ = frames.shape
    if track is not None:
        rest, posed, disp = track_masks(track, (h, w), n)
        mode = "track"
    elif joints is not None:
        rest = joints_rest_mask(joints, (h, w))
        posed = None
        disp = []
        mode = "joints+change"
    else:
        raise ValueError("need --joints or --track")
    # work on a crop around the arm (speed): track = every posed pose, joints = rest + search window
    union = rest if posed is None else rest | posed.any(0)
    ys, xs = np.where(union)
    pad = SEARCH_PX + 20
    y0, y1 = max(0, int(ys.min()) - pad), min(h, int(ys.max()) + 1 + pad)
    x0, x1 = max(0, int(xs.min()) - pad), min(w, int(xs.max()) + 1 + pad)
    frames = frames[:, y0:y1, x0:x1]
    rest = rest[y0:y1, x0:x1]
    if posed is not None:
        posed = posed[:, y0:y1, x0:x1]
    else:
        posed, disp = change_posed_masks(rgb_to_lab(frames), rest)
    if mode == "track":
        excursion = max(disp) / float(w)
        applicable = excursion >= MIN_EXCURSION_FRAC
    else:
        lab_all = rgb_to_lab(frames)
        changed = np.linalg.norm(lab_all - lab_all[0], axis=-1) > CHANGE_DE
        excursion = float((changed & rest[None]).sum((1, 2)).max()) / float(max(int(rest.sum()), 1))
        applicable = excursion >= MIN_MOVED_FRAC
    res: dict = {"f_max": 0, "frames": [], "maps": []}
    if applicable:
        res = evaluate_frames(frames, rest, posed, disp, keep_maps=keep_maps)
        if (
            mode != "track"
        ):  # change detection uses frames 0 and n-1 as references: they cannot be scored
            for rec in (res["frames"][0], res["frames"][-1]):
                rec["start"] = rec["end"] = None
        agg = summarize(res["frames"])
    else:
        agg = {
            "summary": {"score_max": 0.0, "score_p95": 0.0, "start": None, "end": None},
            "flags": [],
            "notes": [],
            "status": "ok",
        }
    out = {
        "format": "rp-clip-ghost@1",
        "clip": str(clip),
        "mode": mode,
        "frames": int(n),
        "size": [int(w), int(h)],
        "crop": [int(x0), int(y0), int(x1), int(y1)],
        "applicable": bool(applicable),
        "excursion": round(float(excursion), 3),
        "frame_of_max_displacement": res["f_max"],
        "per_frame": res["frames"],
        **agg,
        "thresholds": thresholds(),
    }
    if keep_maps:
        out["_maps"] = res["maps"]
        out["_frames"] = frames
        out["_rest"] = rest
    return out


def thresholds() -> dict[str, float]:
    return {
        "RESIDUAL_DE": RESIDUAL_DE,
        "ARM_BG_DE": ARM_BG_DE,
        "BLEND_PERP_DE": BLEND_PERP_DE,
        "PAL_MATCH_DE": PAL_MATCH_DE,
        "PAL_SEP_DE": PAL_SEP_DE,
        "MIN_EXCURSION_FRAC": MIN_EXCURSION_FRAC,
        "MIN_MOVED_FRAC": MIN_MOVED_FRAC,
        "IOU_FLAG": IOU_FLAG,
        "RES_FRAC_FULL": RES_FRAC_FULL,
        "SCORE_CHECK": SCORE_CHECK,
        "SCORE_FRAMES_CHECK": SCORE_FRAMES_CHECK,
        "SCORE_P95_CHECK": SCORE_P95_CHECK,
        "EDGE_EXCESS_FLAG": EDGE_EXCESS_FLAG,
        "MIN_V_PIXELS": MIN_V_PIXELS,
        "BG_QUANTILE": BG_QUANTILE,
    }


def debug_strip(result: dict, path: Path, max_frames: int = 16) -> None:
    """Per frame: the frame crop with V_start tinted, over the residual heatmap."""
    frames, maps, rest = result["_frames"], result["_maps"], result["_rest"]
    ys, xs = np.where(dilate(rest, 12))
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    step = max(1, len(frames) // max_frames)
    tiles = []
    for f in range(0, len(maps), step):
        v, resid = maps[f]
        img = frames[f].astype(np.float32).copy()
        img[v] = 0.6 * img[v] + 0.4 * np.array([255, 0, 255], dtype=np.float32)
        heat = np.clip(resid / 30.0, 0, 1)
        hm = np.stack([heat * 255, heat * 160, (1 - heat) * 80], -1)
        hm[~v] *= 0.25
        tiles.append(np.concatenate([img[y0:y1, x0:x1], hm[y0:y1, x0:x1]], axis=0))
    Image.fromarray(np.concatenate(tiles, axis=1).astype(np.uint8)).save(path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip", type=Path)
    parser.add_argument("--joints", type=Path, help="rp-still-joints@1 file (Rsho, Relb, Rwr)")
    parser.add_argument("--track", type=Path, help="optional rp-arm-track@1 file (per-frame bones)")
    parser.add_argument("--json", type=Path, help="write the full result as JSON")
    parser.add_argument(
        "--debug-strip", type=Path, help="PNG of V_f and the residual heatmap per frame"
    )
    args = parser.parse_args(argv)
    if args.joints is None and args.track is None:
        parser.error("give --joints and/or --track")
    joints = load_joints(args.joints) if args.joints else None
    track = load_track(args.track) if args.track else None
    result = evaluate_clip(args.clip, joints, track, keep_maps=args.debug_strip is not None)
    if args.debug_strip is not None:
        args.debug_strip.parent.mkdir(parents=True, exist_ok=True)
        debug_strip(result, args.debug_strip)
    for key in ("_maps", "_frames", "_rest"):
        result.pop(key, None)
    s = result["summary"]
    print(
        f"{args.clip.name}: status={result['status']} mode={result['mode']} "
        f"score max={s['score_max']:.3f} p95={s['score_p95']:.3f}"
        + ("" if result["applicable"] else " (n/a: no arm excursion)")
    )
    for name in ARM_REGION_NAMES:
        r = s.get(name)
        if r:
            print(
                f"  {name}: max={r['score_max']:.3f} @f{r['frame_of_max']} "
                f"dE med<={r['de_median_max']:.1f} "
                f"p95<={r['de_p95_max']:.1f} edge<={r['edge_excess_max']:.1f} "
                f"iou<={r['iou_max']:.2f} "
                f"blend<={r['blend_frac_max']:.2f} armlike<={r['arm_like_max']:.2f}"
            )
    for flag in result["notes"]:
        print(f"  note [{flag['region']}] {flag['reason']}: frames {flag['frames']}")
    for flag in result["flags"]:
        print(f"  FLAG [{flag['region']}] {flag['reason']}: frames {flag['frames']}")
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
