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

Usage:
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

COMFY_DIR = Path(__file__).resolve().parent / "comfyui"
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
        fx_scale: float = 0.5, fx_dir: Path = DEFAULT_FX_DIR, debug: bool = False, matte: bool = True, radii: dict | None = None) -> dict:  # fmt: skip
    track = load_track(track_path)
    if radii:
        track["radii"] = {**track.get("radii", {}), **radii}
    fps = float(track.get("fps", 16))
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        srcs = decode(clip, tmp)
        first = Image.open(srcs[0]).convert("RGB")
        if list(first.size) != list(track["size"]):
            raise ValueError(f"clip size {first.size} != track size {track['size']}")
        rig = Rig(track, torso_from_joints(joints, first.size))
        if matte:
            rig.set_matte(np.asarray(first, dtype=np.float32))
        n = min(len(srcs), len(track["frames"]))
        ovs = load_fx(fx_dir, first.size) if fx else {}
        for i in range(n):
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
        if debug:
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
    a = ap.parse_args()
    r = run(a.clip, a.track, a.joints, a.out, fx=a.fx, fx_scale=a.fx_scale, fx_dir=a.fx_dir,
            debug=a.debug_bones, matte=not a.no_matte,
            radii=parse_radii(a.radii))  # fmt: skip
    print(f"wrote {r['out']} ({r['frames']} frames)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
