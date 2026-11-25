#!/usr/bin/env python3
"""2D skinned-arm warp over a kept idle `.ogv` (owner-approved "Blender motion route", CPU only).

Moves the WHOLE arm chain (shoulder, upper arm, forearm, hand, held blade) as one connected
piece, driven by a per-frame joint track (``rp-arm-track@1``), instead of rotating a hand
capsule on its own (fx_over_idle.py warp3, rejected: "the hand moves without the arm").

Method (docs/planning/arm-skin-warp.md):
  * Linear blend skinning with three bones: ``upper_arm`` (sho->elb), ``forearm_hand_blade``
    (elb->tip, hand and blade ride it) and ``body`` (identity). Each bone transform is the
    similarity (rotation + uniform scale + shift) taking its rest segment onto its posed one.
  * Weights are evaluated at the destination pixel from capsule distance to the POSED bones
    with a cosine falloff; the body weight rises toward the shoulder joint and the torso, so
    displacement is 0 at the shoulder and no seam opens there. Source position = weighted
    blend of the per-bone inverse maps (inverse skinning), sampled bilinearly.
  * Two layers: (1) background/body layer = the idle frame with the rest-pose arm region
    vacated by mirrored-neighbour fill (pixels only from the same frame), (2) arm layer =
    arm region skinned, composited on top with soft alpha edges.
  * Optional slash VFX (PNG overlays) scaled about their centroid and anchored on the track's
    tip path.

Usage (skin3: add --bend --mask-poly M.json --gain 0.65 --write-track T3.json):
  arm_skin_warp.py LOOP.ogv --track T.json --joints J.json --out OUT.ogv
                   [--fx] [--fx-scale 0.5] [--debug-bones]

Output frames = min(input frames, track frames). CPU only; needs ffmpeg.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

COMFY_DIR = _paths.COMFY_DATA_DIR
if str(COMFY_DIR) not in sys.path:
    sys.path.insert(0, str(COMFY_DIR))

import ogv_encode  # noqa: E402

TRACK_FORMAT = "rp-arm-track@1"
DEFAULT_FX_DIR = Path("game/art/concepts/cards/measured_cut-rig/fx")
FX_TIMELINE = {5: "fx_smear_01.png", 6: "fx_smear_02.png", 7: "fx_smear_03.png", 8: "fx_impact_flash.png"}
JOINTS = ("sho", "elb", "wr", "tip")
# capsule radii as fractions of frame width (overridable by track["radii"] in pixels)
DEFAULT_RADII_FRAC = {"upper": 0.042, "fore": 0.032, "blade": 0.020}
FALLOFF = 2.0  # weight reaches 0 at FALLOFF x capsule radius
EDGE = 1.15  # arm-layer alpha reaches 0 at EDGE x capsule radius
EDGE_V = 1.5  # outer limit of the vacated (filled) region, x capsule radius
REFLECT = 1.3  # fill pixels are reflected across the capsule at REFLECT x radius
EDGE_HARD = 1.15  # hard arm mask: capsule limit (x radius) before the colour matte is applied
EDGE_FORE = 1.0  # forearm capsule limit of the hard mask (hair under the hand is dark like the glove)
BLADE_HALF = 0.80  # blade half-width at the guard as a fraction of the blade radius (tapers to 60 % at the tip)
MATTE_KEEP = 0.5  # matte level above which a pixel counts as arm (hard mask, no soft alpha)
NEAR_PX = 4.0  # source within this many px of the pixel itself counts as 'not moved'
W_LO, W_HI = 0.30, 0.70  # arm-bone weight range over which the composited arm alpha rises 0 -> 1


# ---------------------------------------------------------------- track / joints io
def load_track(path: Path) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("format") != TRACK_FORMAT:
        raise ValueError(f"{path}: format must be {TRACK_FORMAT}")
    for key in ("rest", "frames", "size"):
        if key not in d:
            raise ValueError(f"{path}: missing {key}")
    for pose in [d["rest"], *d["frames"]]:
        for j in JOINTS:
            if j not in pose or len(pose[j]) != 2:
                raise ValueError(f"{path}: pose missing joint {j}")
    return d


def torso_from_joints(path: Path | None, size: tuple[int, int]) -> dict | None:
    """Neck and hip-mid pixel points from an ``rp-still-joints@1`` file (fractions)."""
    if path is None:
        return None
    j = json.loads(Path(path).read_text(encoding="utf-8"))["joints"]
    w, h = size
    neck = np.array([j["neck"][0] * w, j["neck"][1] * h])
    hip = (np.array(j["Rhip"]) + np.array(j["Lhip"])) / 2 * np.array([w, h])
    return {"neck": neck, "hip": hip}


# ---------------------------------------------------------------- geometry
def _seg_dist(gx, gy, a, b):
    abx, aby = b[0] - a[0], b[1] - a[1]
    den = abx * abx + aby * aby
    if den < 1e-6:
        return np.hypot(gx - a[0], gy - a[1]), np.full_like(gx, a[0]), np.full_like(gx, a[1])
    t = np.clip(((gx - a[0]) * abx + (gy - a[1]) * aby) / den, 0.0, 1.0)
    px, py = a[0] + t * abx, a[1] + t * aby
    return np.hypot(gx - px, gy - py), px, py


def _smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def _fall(n, hi):
    """1 for n<=1, cosine to 0 at n>=hi."""
    u = np.clip((n - 1.0) / (hi - 1.0), 0.0, 1.0)
    return 0.5 * (1.0 + np.cos(np.pi * u))


def similarity(a0, b0, a1, b1):
    """2x3 matrix taking rest segment a0->b0 onto posed a1->b1 (rotate, scale, shift)."""
    v0 = np.array(b0, float) - a0
    v1 = np.array(b1, float) - a1
    n0, n1 = np.hypot(*v0), np.hypot(*v1)
    if n0 < 1e-6 or n1 < 1e-6:
        s, th = 1.0, 0.0
    else:
        s = float(np.clip(n1 / n0, 0.6, 1.6))
        th = math.atan2(v1[1], v1[0]) - math.atan2(v0[1], v0[0])
    c, sn = s * math.cos(th), s * math.sin(th)
    r = np.array([[c, -sn], [sn, c]])
    t = np.array(a1, float) - r @ np.array(a0, float)
    return np.hstack([r, t[:, None]])


def invert(m):
    r, t = m[:, :2], m[:, 2]
    ri = np.linalg.inv(r)
    return np.hstack([ri, (-ri @ t)[:, None]])


def _apply(m, x, y):
    return m[0, 0] * x + m[0, 1] * y + m[0, 2], m[1, 0] * x + m[1, 1] * y + m[1, 2]


class Rig:
    def __init__(self, track: dict, torso: dict | None):
        w, h = track["size"]
        self.w, self.h = w, h
        rad = dict(DEFAULT_RADII_FRAC)
        px = {k: v * w for k, v in rad.items()}
        px.update(track.get("radii", {}))
        self.r_up, self.r_fore, self.r_blade = px["upper"], px["fore"], px["blade"]
        self.rest = {j: np.array(track["rest"][j], float) for j in JOINTS}
        self.torso = torso
        self.gy, self.gx = np.mgrid[0:h, 0:w].astype(np.float32)
        self._rest_alpha = None
        self._rest_vac = None
        self._zone = None
        self.matte = None

    # capsule list: (a, b, radius, bone) for a pose
    def capsules(self, pose):
        p = {j: np.array(pose[j], float) for j in JOINTS}
        return [
            (p["sho"], p["elb"], self.r_up, "U"),
            (p["elb"], p["wr"], self.r_fore, "F"),
            (p["wr"], p["tip"], self.r_blade, "F"),
        ]

    def _bone_n(self, pose, gx, gy):
        """Normalised capsule distance per bone (min over its segments)."""
        n = {"U": None, "F": None}
        for a, b, r, bone in self.capsules(pose):
            d, _, _ = _seg_dist(gx, gy, a, b)
            nn = d / r
            n[bone] = nn if n[bone] is None else np.minimum(n[bone], nn)
        return n

    def _gate(self, pose, gx, gy):
        """Shoulder/torso gates in [0,1]: 0 pins to body, 1 free to follow the arm."""
        sho = np.array(pose["sho"], float)
        ds = np.hypot(gx - sho[0], gy - sho[1])
        g_sho = _smooth((ds - 0.4 * self.r_up) / (1.6 * self.r_up))
        g_torso = np.ones_like(gx)
        if self.torso is not None:
            # pin pixels on the torso side of the shoulder (toward the neck), ramp over ~1 r_up
            to_neck = self.torso["neck"] - self.rest["sho"]
            nn = np.hypot(*to_neck) or 1.0
            u = ((gx - self.rest["sho"][0]) * to_neck[0] + (gy - self.rest["sho"][1]) * to_neck[1]) / nn
            g_torso = 1.0 - _smooth((u - 0.15 * nn) / (0.45 * nn))
        return g_sho, g_torso

    def weights(self, pose, gx=None, gy=None):
        gx = self.gx if gx is None else gx
        gy = self.gy if gy is None else gy
        n = self._bone_n(pose, gx, gy)
        g_sho, g_torso = self._gate(pose, gx, gy)
        ru = _fall(n["U"], FALLOFF) * g_sho * g_torso
        rf = _fall(n["F"], FALLOFF)  # forearm/blade may cross the torso freely
        rb = 1.0 - np.maximum(ru, rf)
        wu, wf, wb = ru**3, rf**3, rb**3
        tot = wu + wf + wb + 1e-9
        return wu / tot, wf / tot, wb / tot

    def _shoulder_fade(self, n_u, gx, gy):
        g_sho, g_torso = self._gate(self.rest, gx, gy)
        return np.maximum(1.0 - (1.0 - g_sho * g_torso) * _fall(n_u, 2.0), 0.0)

    def shoulder_zone(self):
        """1 where the vacate fill is faded out because the shoulder pins the arm, else 0."""
        if self._zone is None:
            n = self._bone_n(self.rest, self.gx, self.gy)
            fade = self._shoulder_fade(n["U"], self.gx, self.gy)
            self._zone = (1.0 - _smooth((fade - 0.5) / 0.4)).astype(np.float32)
        return self._zone

    def _blade_mask(self):
        """Geometric blade mask: a tapering strip (no colour matte): steel reflects the orange shoji, so a
        colour key on the blade also keys the window and hair beside it (orange block, docs)."""
        a, b = self.rest["wr"], self.rest["tip"]
        b = b + (b - a) / (np.hypot(*(b - a)) + 1e-6) * 4.0  # the drawn point reaches a little past the track tip
        d, px, py = _seg_dist(self.gx, self.gy, a, b)
        ab = b - a
        t = np.clip(((self.gx - a[0]) * ab[0] + (self.gy - a[1]) * ab[1]) / (ab @ ab), 0.0, 1.0)
        hw = BLADE_HALF * self.r_blade * (1.0 - 0.4 * t) + 1.5
        return d <= hw

    def _hard_arm(self):
        """Binary rest-arm mask (capsule limit AND colour matte), no soft edge: a pixel is arm
        or it is not. Soft alpha here was the cause of the arm-shaped ghost (docs)."""
        n = self._bone_n(self.rest, self.gx, self.gy)
        nmin = np.minimum(n["U"], n["F"])
        d_up = _seg_dist(self.gx, self.gy, self.rest["sho"], self.rest["elb"])[0] / self.r_up
        d_fo = _seg_dist(self.gx, self.gy, self.rest["elb"], self.rest["wr"])[0] / self.r_fore
        inside = (d_up <= EDGE_HARD) | (d_fo <= EDGE_FORE)
        if self.matte is not None:
            inside &= (nmin <= 0.45) | (self.matte > MATTE_KEEP)
        inside |= self._blade_mask()
        return inside, nmin, n

    @staticmethod
    def _dilate(m, k):
        pad = np.pad(m, k, mode="edge")
        h, w = m.shape
        out = m.copy()
        for dy in range(2 * k + 1):
            for dx in range(2 * k + 1):
                out = np.maximum(out, pad[dy : dy + h, dx : dx + w])
        return out

    @staticmethod
    def _blur3(a):
        h, w = a.shape
        pad = np.pad(a, 1, mode="edge")
        return sum(pad[dy : dy + h, dx : dx + w] for dy in range(3) for dx in range(3)) / 9.0

    def rest_alpha(self):
        """Arm-layer alpha in rest coordinates: HARD arm mask (+1 px fringe, 1 px feather),
        faded only across the shoulder gate where the arm barely moves."""
        if self._rest_alpha is None:
            inside, _nmin, n = self._hard_arm()
            a = self._blur3(inside.astype(np.float32))
            self._rest_alpha = (a * self._shoulder_fade(n["U"], self.gx, self.gy)).astype(np.float32)
        return self._rest_alpha

    def rest_vacate(self):
        """Region replaced by fill: the hard arm mask grown ~2 px (outline and anti-alias
        fringe), 1 px feather. Always covers rest_alpha so no arm pixel is left behind."""
        if self._rest_vac is None:
            inside, nmin, n = self._hard_arm()
            m = self._dilate(inside.astype(np.float32), 3) * (nmin <= EDGE_V)
            v = self._blur3(m)
            fade = self._shoulder_fade(n["U"], self.gx, self.gy)
            # Not vacated at all while the shoulder gate is below 0.5: there the arm layer lies on
            # the unmoved idle pixels (displacement ~0), so a half-faded fill would only leak haze.
            v = np.maximum(v, self.rest_alpha()) * _smooth((fade - 0.5) / 0.4)
            self._rest_vac = v.astype(np.float32)
        return self._rest_vac

    def set_matte(self, img: np.ndarray, tol: float = 22.0, soft: float = 38.0) -> None:
        """Colour matte from the rest frame: pixels whose colour is far from every colour
        sampled along the arm axes (skin, sleeve, cuff, steel, grip) drop out of the arm layer,
        so the window grid or hair beside the arm is not dragged along with it."""
        # one palette PER SEGMENT (upper arm, forearm, blade): the sleeve colours must not let the
        # shoji/wood behind the blade through the blade's matte (orange block at the dagger end)
        mattes, dists = [], []
        for a, b, r, _bone in self.capsules(self.rest):
            pts = []
            for t in np.linspace(0.0, 0.8 if r <= self.r_blade else 1.0, 14):  # blade: skip the tapering tip
                c = a + (b - a) * t
                nv = np.array([-(b - a)[1], (b - a)[0]])
                nv = nv / (np.hypot(*nv) + 1e-6)
                for off in ((-0.5, 0.0, 0.5) if r > self.r_blade else (-0.25, 0.0, 0.25)):
                    q = c + nv * off * r
                    x, y = int(np.clip(q[0], 0, self.w - 1)), int(np.clip(q[1], 0, self.h - 1))
                    pts.append(img[y, x])
            dmin = np.full((self.h, self.w), 1e9, np.float32)
            for c in np.array(pts, np.float32):
                dmin = np.minimum(dmin, np.sqrt(((img - c) ** 2).sum(-1)))
            mattes.append(1.0 - _smooth((dmin - tol) / soft))
            dists.append(_seg_dist(self.gx, self.gy, a, b)[0] / r)
        which = np.argmin(np.stack(dists), axis=0)
        m = np.choose(which, mattes)
        # 3x3 box blur so the matte edge is soft
        pad = np.pad(m, 1, mode="edge")
        m = sum(pad[dy : dy + self.h, dx : dx + self.w] for dy in range(3) for dx in range(3)) / 9.0
        self.matte = m.astype(np.float32)
        self._rest_alpha = None
        self._rest_vac = None

    def bone_mats(self, pose):
        p = {j: np.array(pose[j], float) for j in JOINTS}
        r = self.rest
        mu = similarity(r["sho"], r["elb"], p["sho"], p["elb"])
        mf = similarity(r["elb"], r["tip"], p["elb"], p["tip"])
        return mu, mf

    def source_coords(self, pose):
        wu, wf, wb = self.weights(pose)
        mu, mf = self.bone_mats(pose)
        ux, uy = _apply(invert(mu), self.gx, self.gy)
        fx, fy = _apply(invert(mf), self.gx, self.gy)
        sx = wu * ux + wf * fx + wb * self.gx
        sy = wu * uy + wf * fy + wb * self.gy
        return sx.astype(np.float32), sy.astype(np.float32), (wu, wf, wb)


# ---------------------------------------------------------------- sampling / fill
def bilinear(arr, sx, sy):
    h, w = arr.shape[:2]
    sx = np.clip(sx, 0.0, w - 1.001)
    sy = np.clip(sy, 0.0, h - 1.001)
    x0, y0 = np.floor(sx).astype(np.int32), np.floor(sy).astype(np.int32)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = sx - x0, sy - y0
    if arr.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    top = arr[y0, x0] * (1 - fx) + arr[y0, x1] * fx
    bot = arr[y1, x0] * (1 - fx) + arr[y1, x1] * fx
    return top * (1 - fy) + bot * fy


def mirror_fill(img: np.ndarray, rig: Rig, rounds: int = 4) -> np.ndarray:
    """Idle frame with the rest-arm region replaced by mirrored same-frame neighbours.

    Each vacated pixel is reflected across the nearest capsule edge (radius EDGE_V x r); a
    reflection that still lands in the arm region is reflected again (up to ``rounds``).
    Only pixels of ``img`` are used, never invented content.
    """
    alpha = rig.rest_vacate()
    sel = alpha > 1e-3
    ys, xs = np.nonzero(sel)
    px = xs.astype(np.float32)
    py = ys.astype(np.float32)
    done = np.zeros(px.shape, bool)
    caps = rig.capsules(rig.rest)
    for _ in range(rounds):
        best_n = np.full(px.shape, 1e9, np.float32)
        qx, qy = px.copy(), py.copy()
        for a, b, r, _bone in caps:
            d, cx, cy = _seg_dist(px, py, a, b)
            nrm = d / r
            ex, ey = px - cx, py - cy
            ln = np.hypot(ex, ey)
            # on the axis: reflect along the segment normal
            nx = np.where(ln > 1e-3, ex / np.maximum(ln, 1e-3), -(b[1] - a[1]) / (np.hypot(*(b - a)) + 1e-6))
            ny = np.where(ln > 1e-3, ey / np.maximum(ln, 1e-3), (b[0] - a[0]) / (np.hypot(*(b - a)) + 1e-6))
            big_r = REFLECT * r + 1.5
            better = nrm < best_n
            qx = np.where(better, cx + nx * (2 * big_r - d), qx)
            qy = np.where(better, cy + ny * (2 * big_r - d), qy)
            best_n = np.where(better, nrm, best_n)
        # keep reflections that end outside the arm region fixed, re-reflect the others
        px = np.where(done, px, qx)
        py = np.where(done, py, qy)
        done = done | (bilinear(alpha, px, py) <= 1e-3)
        if done.all():
            break
    filled = bilinear(img, px, py)
    out = img.copy()
    a = alpha[sel][:, None]
    out[sel] = img[sel] * (1 - a) + filled * a
    return out


def render_frame(idle: np.ndarray, rig: Rig, pose: dict, bg: np.ndarray | None = None) -> np.ndarray:
    """One output frame (float32 RGB) for ``pose``; ``bg`` = precomputed mirror_fill(idle)."""
    if all(np.allclose(pose[j], rig.rest[j], atol=0.05) for j in JOINTS):
        return idle.copy()
    if bg is None:
        bg = mirror_fill(idle, rig)
    sx, sy, (wu, wf, _wb) = rig.source_coords(pose)
    arm = bilinear(idle, sx, sy)
    # alpha follows the arm: rest alpha at the source point, gated by the arm bones' weight so
    # pixels the weights hand back to the body never re-show the old arm
    gate = _smooth((wu + wf - W_LO) / (W_HI - W_LO))
    # where the source is (almost) the pixel itself (near the pinned shoulder) the arm layer is the
    # idle: keep it opaque there, otherwise the fill under it leaks through as a haze patch
    near = 1.0 - _smooth(np.hypot(sx - rig.gx, sy - rig.gy) / NEAR_PX)
    gate = np.maximum(gate, near * rig.shoulder_zone())
    a = (bilinear(rig.rest_alpha(), sx, sy) * gate)[..., None]
    return bg * (1 - a) + arm * a


# ---------------------------------------------------------------- skin3: bend rig over a frozen plate
# docs/planning/arm-skin-warp.md "skin3". The upper arm and shoulder are NOT moved; the forearm
# (sleeve stub, cuff, hand, blade) is bent about the elbow with a smooth axial weight ramp, the
# hand/blade rotates about the wrist on top of that. The vacated footprint is filled by exemplar
# inpainting (real pixels copied from outside the arm, hard edges, no blur) and ONE plate is used
# for every frame, so the idle's own shimmer cannot leak an arm-shaped residue.
BEND_RAMP = (-20.0, 8.0)  # axial px from the elbow (along elb->wr) where the bend weight goes 0 -> 1
WRIST_RAMP = (-4.0, 4.0)  # axial px from the wrist over which the hand/blade rotation goes 0 -> 1
SLEEVE_R = 22.0  # half-width of the sleeve-stub region that bends with the forearm
VACATE_PX = 2  # footprint growth (outline and anti-alias fringe)
MASK_FORMAT = "rp-arm-mask@1"


def scale_track(track: dict, gain: float) -> dict:
    """Return a copy of ``track`` with every pose pulled toward the rest pose by ``gain`` (1 = as is)."""
    out = json.loads(json.dumps(track))
    for pose in out["frames"]:
        for j in JOINTS:
            r = np.array(track["rest"][j], float)
            pose[j] = [float(v) for v in r + gain * (np.array(pose[j], float) - r)]
    return out


def load_mask_poly(path: Path | None) -> list[tuple[float, float]] | None:
    if path is None:
        return None
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("format") != MASK_FORMAT:
        raise ValueError(f"{path}: format must be {MASK_FORMAT}")
    return [tuple(map(float, p)) for p in d["poly"]]


def _ang(v):
    return math.atan2(v[1], v[0])


def _rot(th, x, y):
    c, s = np.cos(th), np.sin(th)
    return c * x - s * y, s * x + c * y


class BendRig(Rig):
    """Rest-space masks and the bend/hinge inverse map; the capsule geometry of ``Rig`` is reused."""

    def __init__(self, track: dict, poly=None, ramp=BEND_RAMP, sleeve_r: float = SLEEVE_R):
        super().__init__(track, None)
        self.ramp = ramp
        self.sleeve_r = sleeve_r
        self.poly = poly
        self._mask = None
        self._vac = None
        self._img0 = None

    # ---- axial coordinates / weights
    def _u(self, e, wr, gx, gy):
        d = wr - e
        d = d / (np.hypot(*d) + 1e-9)
        return (gx - e[0]) * d[0] + (gy - e[1]) * d[1]

    def _w(self, u, ramp):
        return _smooth((u - ramp[0]) / (ramp[1] - ramp[0]))

    def w_rest(self):
        return self._w(self._u(self.rest["elb"], self.rest["wr"], self.gx, self.gy), self.ramp)

    # ---- masks (rest space, hard)
    def _blade_strip(self, img: np.ndarray | None) -> np.ndarray:
        """Tapering strip wr->tip (wide at the guard), minus warm pixels (window wood and sky are
        warm, steel is grey/navy), closed by one pixel so a warm reflection does not punch a hole."""
        a, b = self.rest["wr"], self.rest["tip"]
        b = b + (b - a) / (np.hypot(*(b - a)) + 1e-6) * 6.0
        d, _px, _py = _seg_dist(self.gx, self.gy, a, b)
        ab = b - a
        t = np.clip(((self.gx - a[0]) * ab[0] + (self.gy - a[1]) * ab[1]) / (ab @ ab), 0.0, 1.0)
        strip = d <= 11.5 * (1.0 - t) + 5.0 * t
        if img is not None:
            warm = (img[..., 0] - img[..., 2]) > 25.0
            keep = strip & ~warm
            closed = self._dilate(keep.astype(np.float32), 1) > 0.5
            closed = ~(self._dilate((~closed).astype(np.float32), 1) > 0.5)
            strip = strip & (keep | closed)
        return strip

    def arm_mask(self, img: np.ndarray | None = None) -> np.ndarray:
        if self._mask is not None:
            return self._mask
        e, wr = self.rest["elb"], self.rest["wr"]
        m = self._blade_strip(img)
        if self.poly:
            pm = Image.new("L", (self.w, self.h), 0)
            ImageDraw.Draw(pm).polygon([tuple(p) for p in self.poly], fill=255)
            m = m | (np.asarray(pm) > 127)
        else:
            m = m | (_seg_dist(self.gx, self.gy, e, wr)[0] <= self.r_fore * 1.15)
        # sleeve stub: capsule about the elbow axis, limited to the bend ramp, colour keyed on the sleeve
        d = (wr - e) / (np.hypot(*(wr - e)) + 1e-9)
        a = e + d * self.ramp[0]
        b = e + d * 6.0
        stub = _seg_dist(self.gx, self.gy, a, b)[0] <= self.sleeve_r
        if img is not None:
            nv = np.array([-d[1], d[0]])
            pal = [img[int(np.clip((e + d * t + nv * o)[1], 0, self.h - 1)),
                       int(np.clip((e + d * t + nv * o)[0], 0, self.w - 1))]
                   for t in (-10.0, -4.0, 2.0, 6.0) for o in (-6.0, 0.0, 6.0)]  # fmt: skip
            dmin = np.full((self.h, self.w), 1e9, np.float32)
            for c in np.array(pal, np.float32):
                dmin = np.minimum(dmin, np.sqrt(((img - c) ** 2).sum(-1)))
            stub &= dmin < 34.0
        self._mask = m | stub
        return self._mask

    def core_mask(self, img: np.ndarray | None = None) -> np.ndarray:
        """Hand polygon (or forearm capsule) plus blade strip: what always moves rigidly with the forearm."""
        m = self._blade_strip(None)
        if self.poly:
            pm = Image.new("L", (self.w, self.h), 0)
            ImageDraw.Draw(pm).polygon([tuple(p) for p in self.poly], fill=255)
            return m | (np.asarray(pm) > 127)
        return m | (_seg_dist(self.gx, self.gy, self.rest["elb"], self.rest["wr"])[0] <= self.r_fore * 1.15)

    def vacate_mask(self, img: np.ndarray | None = None) -> np.ndarray:
        """Rest pixels that must be replaced by fill: arm mask grown VACATE_PX where the bend weight is not ~0."""
        if self._vac is None:
            # the vacated footprint ignores the colour key: a warm-looking blade pixel (reflected wood) must
            # still be replaced, or the old blade point stays behind as a grey speck
            full = self.arm_mask(img) | self._blade_strip(None)
            grown = self._dilate(full.astype(np.float32), VACATE_PX) > 0.5
            self._vac = grown & (self.w_rest() > 0.12)
        return self._vac

    # ---- inverse map: destination pixel -> rest source pixel
    def bend_coords(self, pose):
        r = self.rest
        e0, w0, t0 = r["elb"], r["wr"], r["tip"]
        e1, w1, t1 = (np.array(pose[j], float) for j in ("elb", "wr", "tip"))
        th_f = _ang(w1 - e1) - _ang(w0 - e0)
        s_f = float(np.clip(np.hypot(*(w1 - e1)) / np.hypot(*(w0 - e0)), 0.6, 1.6))
        d1 = (w1 - e1) / (np.hypot(*(w1 - e1)) + 1e-9)
        delta = _ang(t1 - w1) - _ang(t0 - w0) - th_f
        delta = (delta + math.pi) % (2 * math.pi) - math.pi
        s_h = float(np.clip(np.hypot(*(t1 - w1)) / (s_f * np.hypot(*(t0 - w0))), 0.6, 1.6))
        gx, gy = self.gx, self.gy
        # wrist hinge: undo the hand rotation about the posed wrist (weight from the destination axial coordinate)
        v = (gx - w1[0]) * d1[0] + (gy - w1[1]) * d1[1]
        w2 = self._w(v, WRIST_RAMP)
        px, py = _rot(-w2 * delta, gx - w1[0], gy - w1[1])
        k = s_h ** (-w2)
        px, py = w1[0] + px * k, w1[1] + py * k
        # elbow bend: weight from the axial coordinate along the posed forearm
        u = (px - e1[0]) * d1[0] + (py - e1[1]) * d1[1]
        w = self._w(u, self.ramp)
        qx, qy = _rot(-w * th_f, px - e0[0] - w * (e1[0] - e0[0]), py - e0[1] - w * (e1[1] - e0[1]))
        k = s_f ** (-w)
        sx, sy = e0[0] + qx * k, e0[1] + qy * k
        return sx.astype(np.float32), sy.astype(np.float32)


# exemplar inpainting (Criminisi priority, numpy only)
def exemplar_inpaint(img: np.ndarray, hole: np.ndarray, forbid: np.ndarray, patch: int = 9,
                     reach: int = 64) -> np.ndarray:  # fmt: skip
    """Fill ``hole`` by copying whole patches from pixels that are neither hole nor ``forbid``.
    Isophote-priority order keeps window bars and hair strands running through the hole."""
    h, w = hole.shape
    r = patch // 2
    out = img.astype(np.float32).copy()
    known = ~hole
    conf = known.astype(np.float32)
    src_ok = ~(hole | forbid)
    pad = np.pad(out, ((r, r), (r, r), (0, 0)), mode="edge")
    okp = np.pad(src_ok, r, mode="constant", constant_values=False)
    # candidate centres: every patch cell is a valid source pixel
    win = np.lib.stride_tricks.sliding_window_view(okp, (patch, patch)).reshape(h, w, -1).all(-1)
    gray = lambda a: a @ np.array([0.299, 0.587, 0.114], np.float32)  # noqa: E731
    hole = hole.copy()
    while hole.any():
        k = known.astype(np.float32)
        kp = np.pad(k, 1)
        front = hole & (
            (kp[:-2, 1:-1] + kp[2:, 1:-1] + kp[1:-1, :-2] + kp[1:-1, 2:]) > 0
        )
        ys, xs = np.nonzero(front)
        g = gray(out)
        gp = np.pad(g, 1, mode="edge")
        kk = np.pad(k, 1)
        gx = np.where((kk[1:-1, 2:] * kk[1:-1, :-2]) > 0, (gp[1:-1, 2:] - gp[1:-1, :-2]) / 2, 0.0)
        gy = np.where((kk[2:, 1:-1] * kk[:-2, 1:-1]) > 0, (gp[2:, 1:-1] - gp[:-2, 1:-1]) / 2, 0.0)
        # normal of the fill front from the blurred known mask
        km = Rig._blur3(Rig._blur3(k))
        kmp = np.pad(km, 1, mode="edge")
        nx = (kmp[1:-1, 2:] - kmp[1:-1, :-2]) / 2
        ny = (kmp[2:, 1:-1] - kmp[:-2, 1:-1]) / 2
        nn = np.hypot(nx, ny) + 1e-6
        data = np.abs(-gy * nx / nn + gx * ny / nn) / 255.0 + 1e-3
        cp = np.pad(conf, r, mode="constant")
        csum = np.lib.stride_tricks.sliding_window_view(cp, (patch, patch)).sum((-1, -2)) / (patch * patch)
        prio = csum[ys, xs] * data[ys, xs]
        i = int(np.argmax(prio))
        cy, cx = int(ys[i]), int(xs[i])
        tp = pad[cy : cy + patch, cx : cx + patch]
        tk = np.pad(known, r, constant_values=True)[cy : cy + patch, cx : cx + patch]
        y0, y1 = max(0, cy - reach), min(h, cy + reach + 1)
        x0, x1 = max(0, cx - reach), min(w, cx + reach + 1)
        cyx = np.argwhere(win[y0:y1, x0:x1]) + (y0, x0)
        if len(cyx) == 0:
            raise RuntimeError("exemplar_inpaint: no source patch inside the search window")
        idx_y = cyx[:, 0][:, None, None] + np.arange(patch)[None, :, None]
        idx_x = cyx[:, 1][:, None, None] + np.arange(patch)[None, None, :]
        cand = pad[idx_y, idx_x]  # N, p, p, 3 (padded coords == patch origin)
        d2 = (((cand - tp[None]) ** 2).sum(-1) * tk[None]).sum((1, 2))
        j = int(np.argmin(d2))
        best = cand[j]
        sel = ~tk
        newp = tp.copy()
        newp[sel] = best[sel]
        pad[cy : cy + patch, cx : cx + patch] = newp
        yy, xx = np.nonzero(sel)
        gyy, gxx = yy + cy - r, xx + cx - r
        ok = (gyy >= 0) & (gyy < h) & (gxx >= 0) & (gxx < w)
        gyy, gxx = gyy[ok], gxx[ok]
        out[gyy, gxx] = best[yy[ok], xx[ok]]
        conf[gyy, gxx] = csum[cy, cx]
        known[gyy, gxx] = True
        hole[gyy, gxx] = False
    return out


def column_fill(img: np.ndarray, hole: np.ndarray, bad: np.ndarray) -> np.ndarray:
    """Fill each hole pixel with the nearest usable pixel in its own column (above or below)."""
    out = img.copy()
    usable = ~(hole | bad)
    h, w = hole.shape
    for x in np.nonzero(hole.any(0))[0]:
        ys = np.nonzero(usable[:, x])[0]
        if len(ys) == 0:
            continue
        for y in np.nonzero(hole[:, x])[0]:
            out[y, x] = img[ys[np.argmin(np.abs(ys - y))], x]
    return out


def harmonic_fill(img: np.ndarray, hole: np.ndarray, iters: int = 400) -> np.ndarray:
    """Laplace (diffusion) fill of ``hole`` from its boundary values: no texture, but exactly continuous."""
    out = img.astype(np.float32).copy()
    ys, xs = np.nonzero(hole)
    if ys.size == 0:
        return out
    y0, y1, x0, x1 = max(ys.min() - 2, 0), ys.max() + 3, max(xs.min() - 2, 0), xs.max() + 3
    sub, h = out[y0:y1, x0:x1], hole[y0:y1, x0:x1]
    sub[h] = sub[~h].mean(axis=0) if (~h).any() else 0.0
    for _ in range(iters):
        avg = (np.roll(sub, 1, 0) + np.roll(sub, -1, 0) + np.roll(sub, 1, 1) + np.roll(sub, -1, 1)) / 4.0
        sub[h] = avg[h]
    return out


def boundary_depth(hole: np.ndarray, width: int) -> np.ndarray:
    """Per-pixel distance (in px, capped at ``width``) from the hole boundary, 0 outside the hole."""
    depth = np.zeros(hole.shape, np.float32)
    cur = hole.copy()
    for d in range(1, width + 1):
        er = cur.copy()
        er[1:] &= cur[:-1]
        er[:-1] &= cur[1:]
        er[:, 1:] &= cur[:, :-1]
        er[:, :-1] &= cur[:, 1:]
        depth[cur & ~er] = d
        cur = er
    depth[cur] = width
    return depth


def build_plate(img: np.ndarray, rig: BendRig, patch: int = 7, edge: int = 0) -> np.ndarray:
    """``img`` with the vacated footprint replaced by exemplar fill, in two passes.

    Pass 1 refills the vacated sleeve stub from any non-arm pixel (jacket texture continues).
    Pass 2 refills the hand, cuff and blade footprint with sleeve-coloured pixels forbidden as
    sources: behind the hand is hair and shoji, never the jacket (the first version copied
    sleeve chunks into the hole and read as a second sleeve)."""
    mask = rig.arm_mask(img)
    vac = rig.vacate_mask(img)
    forbid = Rig._dilate(mask.astype(np.float32), 4) > 0.5
    core = rig.core_mask(img)  # hand, cuff, guard, blade (not the sleeve stub)
    core_v = vac & (Rig._dilate(core.astype(np.float32), VACATE_PX) > 0.5)
    stub_v = vac & ~core_v
    out = img.astype(np.float32).copy()
    if stub_v.any():
        out = exemplar_inpaint(out, stub_v, forbid | core_v, patch=patch)
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    sleeve_like = (r > 195) & (b < 92) & (g < 175) & ((r - b) > 110)
    # the far half of the blade lies over a narrow lit shoji strip beside a wood bar: copy the nearest
    # known pixel of the same column (a wide exemplar search copied the bar across the strip, a brown smudge)
    wr, tip = rig.rest["wr"], rig.rest["tip"]
    far = np.hypot(rig.gx - wr[0], rig.gy - wr[1]) > 0.55 * float(np.hypot(*(tip - wr)))
    tip_v = core_v & far
    if tip_v.any():
        out = column_fill(out, tip_v, forbid | sleeve_like)
    out = exemplar_inpaint(out, core_v & ~tip_v, forbid | sleeve_like, patch=patch)
    if edge > 0:
        # skin5: the exemplar patches left a stair-stepped seam at the hole edge. Blend toward a diffusion fill
        # (exactly continuous with the surround) within ``edge`` px of the boundary, texture kept in the middle.
        hole = (core_v & ~tip_v) | stub_v  # the thin far blade strip would smear horizontally, keep its column fill
        harm = harmonic_fill(img.astype(np.float32), hole)
        w = np.clip(1.0 - boundary_depth(hole, edge) / float(edge), 0.0, 1.0)
        w = _smooth(w)[..., None]
        out = np.where(hole[..., None], out * (1 - w) + harm * w, out)
    a = np.maximum(Rig._blur3(vac.astype(np.float32)), vac.astype(np.float32))[..., None]
    return img * (1 - a) + out * a


def render_bend(plate: np.ndarray, idle: np.ndarray, rig: BendRig, pose: dict) -> np.ndarray:
    """One frame: plate + the rest arm bent to ``pose``. ``idle`` supplies the arm pixels."""
    if all(np.allclose(pose[j], rig.rest[j], atol=0.05) for j in JOINTS):
        return idle.copy()
    sx, sy = rig.bend_coords(pose)
    arm = bilinear(idle, sx, sy)
    mask = Rig._blur3(rig.arm_mask().astype(np.float32))
    a = np.clip(bilinear(mask, sx, sy) * 1.3 - 0.15, 0.0, 1.0)
    # the ramp slab is unbounded sideways and its inverse map folds: a far-away pixel can land on an arm
    # source pixel (a stray copy of the dagger). Keep the arm layer within reach of the posed chain.
    e1, w1, t1 = (np.array(pose[j], float) for j in ("elb", "wr", "tip"))
    d1 = (w1 - e1) / (np.hypot(*(w1 - e1)) + 1e-9)
    near = np.full(a.shape, 1e9, np.float32)
    for p0, p1 in ((e1 + d1 * rig.ramp[0], e1), (e1, w1), (w1, t1)):
        near = np.minimum(near, _seg_dist(rig.gx, rig.gy, p0, p1)[0])
    a = (a * (1.0 - _smooth((near - 28.0) / 6.0)))[..., None]
    return plate * (1 - a) + arm * a


# ---------------------------------------------------------------- fx
def load_fx(fx_dir: Path, size: tuple[int, int]) -> dict[int, Image.Image]:
    out = {}
    for i, name in FX_TIMELINE.items():
        p = Path(fx_dir) / name
        if p.is_file():
            out[i] = Image.open(p).convert("RGBA").resize(size, Image.Resampling.LANCZOS)
    return out


def apply_fx(frame: Image.Image, ov: Image.Image, scale: float, shift: tuple[float, float]) -> Image.Image:
    a = np.asarray(ov)[..., 3].astype(np.float32)
    tot = a.sum()
    if tot < 1.0:
        return frame
    ys, xs = np.mgrid[0 : a.shape[0], 0 : a.shape[1]]
    cx, cy = float((a * xs).sum() / tot), float((a * ys).sum() / tot)
    w, h = ov.size
    if abs(scale - 1.0) > 1e-3:
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        ov = ov.resize((nw, nh), Image.Resampling.LANCZOS)
        cx, cy = cx * scale, cy * scale
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    # the scaled overlay's centroid lands on the unscaled centroid + shift
    ocx, ocy = cx / scale, cy / scale
    layer.paste(ov, (round(ocx + shift[0] - cx), round(ocy + shift[1] - cy)))
    return Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")


# ---------------------------------------------------------------- debug
def debug_strip(idle: np.ndarray, rig: Rig, track: dict, out: Path) -> None:
    frames = track["frames"]
    tip0 = rig.rest["tip"]
    disp = [float(np.hypot(*(np.array(f["tip"]) - tip0))) for f in frames]
    picks = [0, int(np.argmax(disp)), len(frames) // 2]
    tiles = []
    for i in dict.fromkeys(picks):
        pose = frames[i]
        _sx, _sy, (wu, wf, wb) = rig.source_coords(pose)
        rgb = np.stack([wu, wf, wb], -1) * 255
        weights = Image.fromarray(rgb.astype(np.uint8))
        base = Image.fromarray(np.clip(idle, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(base)
        for a, b, _r, bone in rig.capsules(rig.rest):
            d.line([tuple(a), tuple(b)], fill=(120, 120, 120), width=2)
        for a, b, r, bone in rig.capsules(pose):
            col = (255, 60, 60) if bone == "U" else (60, 255, 60)
            d.line([tuple(a), tuple(b)], fill=col, width=3)
            d.ellipse([a[0] - 4, a[1] - 4, a[0] + 4, a[1] + 4], outline=(255, 255, 0), width=2)
        d.text((6, 6), f"f{i}", fill=(255, 255, 0))
        tiles += [base, weights]
    strip = Image.new("RGB", (sum(t.width for t in tiles), tiles[0].height))
    x = 0
    for t in tiles:
        strip.paste(t, (x, 0))
        x += t.width
    strip.save(out)


# ---------------------------------------------------------------- video io
def decode(clip: Path, out_dir: Path) -> list[Path]:
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg not found on PATH")
    subprocess.run([ff, "-y", "-v", "error", "-i", str(clip), str(out_dir / "src_%04d.png")], check=True)
    return sorted(out_dir.glob("src_*.png"))


def encode(frames_dir: Path, out: Path, fps: float) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-framerate", f"{fps:g}",
         "-i", str(frames_dir / "out_%04d.png"), "-c:v", "libtheora", "-q:v",
         str(ogv_encode.DEFAULT_QUALITY), "-pix_fmt", "yuv420p", "-an", str(out)],
        check=True,
    )  # fmt: skip


def parse_radii(spec: str | None) -> dict:
    return {k: float(v) for k, v in (kv.split('=') for kv in spec.split(','))} if spec else {}


def run(clip: Path, track_path: Path, joints: Path | None, out: Path, *, fx: bool = False,
        fx_scale: float = 0.5, fx_dir: Path = DEFAULT_FX_DIR, debug: bool = False, matte: bool = True, radii: dict | None = None,
        bend: bool = False, mask_poly: Path | None = None, gain: float = 1.0, write_track: Path | None = None,
        plate_edge: int = 0) -> dict:  # fmt: skip
    track = load_track(track_path)
    if gain != 1.0:
        track = scale_track(track, gain)
        if write_track is not None:
            Path(write_track).write_text(json.dumps(track, indent=1) + "\n", encoding="utf-8")
    if radii:
        track["radii"] = {**track.get("radii", {}), **radii}
    fps = float(track.get("fps", 16))
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        srcs = decode(clip, tmp)
        first = Image.open(srcs[0]).convert("RGB")
        if list(first.size) != list(track["size"]):
            raise ValueError(f"clip size {first.size} != track size {track['size']}")
        n = min(len(srcs), len(track["frames"]))
        ovs = load_fx(fx_dir, first.size) if fx else {}
        if bend:
            rig = BendRig(track, load_mask_poly(mask_poly))
            idle0 = np.asarray(first, dtype=np.float32)
            plate = build_plate(idle0, rig, edge=plate_edge)
        else:
            rig = Rig(track, torso_from_joints(joints, first.size))
            if matte:
                rig.set_matte(np.asarray(first, dtype=np.float32))
        for i in range(n):
            if bend:  # one frozen source frame: the idle's own motion never reaches the arm or the fill
                idle = idle0
                res = render_bend(plate, idle0, rig, track["frames"][i])
            else:
                idle = np.asarray(Image.open(srcs[i]).convert("RGB"), dtype=np.float32)
                res = render_frame(idle, rig, track["frames"][i])
            img = Image.fromarray(np.clip(np.rint(res), 0, 255).astype(np.uint8))
            if i in ovs:
                tip = np.array(track["frames"][i]["tip"]) - rig.rest["tip"]
                img = apply_fx(img, ovs[i], fx_scale, (float(tip[0]), float(tip[1])))
            img.save(tmp / f"out_{i + 1:04d}.png")
            if debug and i == 0:
                dbg_idle = idle
        encode(tmp, out, fps)
        if debug and not bend:
            debug_strip(dbg_idle, rig, track, out.with_suffix(".bones.png"))
    return {"frames": n, "out": str(out)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", type=Path)
    ap.add_argument("--track", type=Path, required=True)
    ap.add_argument("--joints", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fx", action="store_true")
    ap.add_argument("--fx-scale", type=float, default=0.5)
    ap.add_argument("--fx-dir", type=Path, default=DEFAULT_FX_DIR)
    ap.add_argument("--debug-bones", action="store_true")
    ap.add_argument("--radii", help="pixel capsule radii override, e.g. upper=20,fore=15,blade=24")
    ap.add_argument("--no-matte", action="store_true", help="skip the colour matte on the arm layer")
    ap.add_argument("--bend", action="store_true", help="skin3: bend rig (forearm only) over one frozen plate")
    ap.add_argument("--mask-poly", type=Path, help="rp-arm-mask@1 hand outline (bend mode)")
    ap.add_argument("--gain", type=float, default=1.0, help="scale the track's motion about the rest pose")
    ap.add_argument("--plate-edge", type=int, default=0, help="skin5: blend the fill toward a diffusion fill within N px of the hole edge")
    ap.add_argument("--write-track", type=Path, help="write the gain-scaled track here (for the metrics)")
    a = ap.parse_args()
    r = run(a.clip, a.track, a.joints, a.out, fx=a.fx, fx_scale=a.fx_scale, fx_dir=a.fx_dir,
            debug=a.debug_bones, matte=not a.no_matte,
            radii=parse_radii(a.radii), bend=a.bend, mask_poly=a.mask_poly, gain=a.gain,
            write_track=a.write_track, plate_edge=a.plate_edge)  # fmt: skip
    print(f"wrote {r['out']} ({r['frames']} frames)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
