"""3D arm-chain attack track (shoulder, elbow, wrist, held-item tip) -> rp-arm-track@1 JSON.

Run (CPU only, headless; the GPU is reserved):
  CUDA_VISIBLE_DEVICES= blender -b --python pipeline/src/assets/animation/blender/arm_track.py -- \
      --character all --out-dir game/tools/art/comfyui/clips/motions/arm-tracks
  (--character measured-cut|strike|advance|block for one; --blend <path> also saves the .blend)

What it builds, per character
  * An armature of three CONNECTED bones (upper arm sho->elb, forearm elb->wr, held item wr->tip), so
    segment lengths are constant in 3D and the hand can never detach from the forearm.
  * Rest pose lies in the view plane (depth 0) and is placed on the 2D joints in the idle-frame pixel
    space (see CHARS below), so with the ortho camera it projects exactly onto them.
  * Elbow: one hinge axis (bone-local Z) with a Limit Rotation constraint: it can straighten at most to
    0 deg of bend and flex at most 150 deg, i.e. it only bends one way. Wrist: hinge limited +-45 deg,
    twist/roll locked. Shoulder: free 3D rotation (in-plane, pitch toward/away from camera, yaw), driven
    in the world frame, which makes the chain foreshorten when it swings toward the camera.
  * Torso: the whole armature is parented to an Empty at the spine pivot; a tiny yaw counter-rotation
    plus a lean of a few px is keyed on it (the shoulder is pinned to the torso, not to the world).
  * 16 frames at 16 fps: anticipation (f0-4), fast slash (f4-7), follow-through (f7-9), recovery
    (f9-15) with f15 == rest so the clip loops with the idle.
Orthographic projection: px_x = X, px_y = -Z (y down), depth = world Y (+ = away from camera).
Scene units = pixels of the idle frame. Needs only bpy + numpy-free stdlib.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[5]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from pipeline.src.assets import _paths  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MOTIONS = str(_paths.COMFY_DATA_DIR / "clips" / "motions")
FPS = 16
NFRAMES = 16


# --------------------------------------------------------------------------- rest geometry (px)
def _lsho(joints_name, size):
    j = json.load(open(os.path.join(MOTIONS, joints_name)))["joints"]
    return j["Lsho"][0] * size[0]


def _measured_cut():
    # Same derivation as fx_over_idle.load_arm_geometry (elbow pivot, wrist, tip) on 480x640; the
    # shoulder is read off the idle frame (the lock Rsho sits ~15 px off the jacket shoulder seam).
    w, h = 480, 640
    j = json.load(open(os.path.join(MOTIONS, "measured_cut-locked.joints.json")))["joints"]
    rs, re_, rw = (j[k] for k in ("Rsho", "Relb", "Rwr"))
    rsho = (rs[0] * w, rs[1] * h)
    relb = (re_[0] * w, re_[1] * h)
    rwr = (rw[0] * w, rw[1] * h)
    elb = (0.45 * rsho[0] + 0.55 * relb[0] - 0.052 * w, 0.35 * rsho[1] + 0.65 * relb[1] - 0.008 * h)
    wr = (rwr[0] - 0.014 * w, rwr[1] - 0.020 * h)
    vx, vy = wr[0] - elb[0], wr[1] - elb[1]
    m = math.hypot(vx, vy)
    tip = (wr[0] + vx / m * 0.132 * w, wr[1] + vy / m * 0.132 * w)
    # skin2: the derived tip sits ~7 px below and 9 px short of the real dagger point in the idle (read off a
    # 5x crop: point at about (66,182)); with the capsule on the wrong spot the matte dragged shoji along.
    tip = (66.0, 183.0)
    return dict(size=(w, h), sho=(190.0, 128.0), elb=elb, wr=wr, tip=tip, torso_x=(190.0 + j["Lsho"][0] * w) / 2)


def _frac(joints_name, size, extra_tip_frac):
    j = json.load(open(os.path.join(MOTIONS, joints_name)))["joints"]
    px = lambda k: (j[k][0] * size[0], j[k][1] * size[1])  # noqa: E731
    return dict(size=size, sho=px("Rsho"), elb=px("Relb"), wr=px("Rwr"),
                tip=(extra_tip_frac[0] * size[0], extra_tip_frac[1] * size[1]),
                torso_x=(px("Rsho")[0] + px("Lsho")[0]) / 2)


def characters():
    mc = _measured_cut()
    # strike: idle frames are 480x848 but the lock joints are for a 720x1280 still and sit ~35 px off the
    # real glove, so (like fx_over_idle.STRIKE_RIG) elbow/wrist/tip are the eyeballed idle-frame points
    # STRIKE_ELBOW (62,250), STRIKE_WRIST (78,150), STRIKE_TIP (345,0); the shoulder is read off the idle
    # frame (back view, raised arm; lock Rsho (.31,.37) is ~55 px too low).
    sx = dict(size=(480, 848), sho=(140.0, 258.0), elb=(62.0, 250.0), wr=(78.0, 150.0), tip=(345.0, 0.0),
              torso_x=(140.0 + _lsho("strike-locked.joints.json", (480, 848))) / 2)
    adv = _frac("advance-locked.joints.json", (480, 640), (0.010, 0.909))   # sword point, eyeballed on the lock
    blk = _frac("block-locked.joints.json", (480, 640), (0.080, 0.500))     # shield outer-face centre, eyeballed
    return {"measured-cut": mc, "strike": sx, "advance": adv, "block": blk}


# --------------------------------------------------------------------------- motion (degrees)
# vector order: a shoulder in-plane (+ = clockwise on screen), p shoulder pitch (+ = hand goes up toward
# camera... see sign note below), c shoulder yaw about vertical, e elbow flex delta (+ = more bend),
# w wrist in-plane flick (+ = clockwise), t torso yaw, lx torso lean px.
ORDER = ("a", "p", "c", "e", "w", "t", "lx")
MOTION = {
    # dagger forearm points left/toward camera. Wind-up raises + cocks back, slash sweeps down & across.
    # skin2 revision: the art points the 29 px upper arm at the camera, so the swing is forearm-and-
    # wrist-led (shoulder in-plane turn + elbow hinge + wrist flick; the elbow cannot straighten past 0 deg), the shoulder only turns a few
    # degrees, pitch/yaw are small (little foreshortening), the tip travels ~125 px (was ~240 px, which
    # folded the whole arm across the torso). `pre` adds an ease-in key at f2 (slow anticipation).
    "measured-cut": dict(W=(8, -3, -5, 20, 12, -1.5, 1.2), S=(-16, 3, 7, -12, -28, 2.0, -1.5),
                         F=(-20, 4, 9, -12, -32, 2.5, -2.0), pre=0.22),
    # katana raised behind her head, cut comes down-forward (clockwise on screen)
    "strike": dict(W=(-16, -10, -14, 18, -14, -3.0, 2.0), S=(36, 8, 14, -30, 24, 4.0, -3.0),
                   F=(46, 10, 18, -34, 32, 5.0, -4.0)),
    # sword hangs down; wind-up out and back, slash swings the low point across the body and up
    "advance": dict(W=(5, -12, -6, 8, 4, -3.0, 2.0), S=(-24, 16, 12, -8, -14, 4.0, -3.0),
                    F=(-30, 20, 16, -4, -20, 5.0, -4.0), fs=8, gain=0.7),
    # shield arm: pull back, then drive the shield forward across (a bash)
    "block": dict(W=(18, -18, -14, 22, 10, -3.0, 2.0), S=(-25, 18, 18, -12, -10, 4.0, -3.0),
                  F=(-38, 22, 22, -8, -18, 5.0, -4.0), gain=0.9),
}


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def keys_for(m):
    z = (0.0,) * len(ORDER)
    g, pre = m.get("gain", 1.0), m.get("pre", 0.0)
    m = {k: tuple(x * g for x in m[k]) for k in ("W", "S", "F")} | {"fs": m.get("fs", 7)}
    s = m["fs"]  # impact frame; long blades (advance sword, 290 px) get a slower slash
    keys = {0: z, 4: m["W"], 5: lerp(m["W"], m["S"], 0.30), s: m["S"], s + 2: m["F"],
            12: lerp(m["F"], z, 0.60), 14: lerp(m["F"], z, 0.92), 15: z}
    if pre:
        keys[2] = tuple(x * pre for x in m["W"])  # ease-in: slow start, fast middle, ease-out
    return keys


def pchip(xs, ys, x):
    """Monotone cubic (PCHIP) through (xs, ys); extremes get zero slope so peaks don't overshoot."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = 0.0, 0.0
    i = max(k for k in range(n - 1) if xs[k] <= x) if x < xs[-1] else n - 2
    t = (x - xs[i]) / h[i]
    h00, h10 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
    h01, h11 = -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]


def sample(keys, f):
    fr = sorted(keys)
    return {n: pchip(fr, [keys[k][i] for k in fr], float(f)) for i, n in enumerate(ORDER)}


# --------------------------------------------------------------------------- blender rig
def v3(p):
    return Vector((p[0], 0.0, -p[1]))


def build(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    W, H = spec["size"]
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, NFRAMES - 1
    cam_d = bpy.data.cameras.new("cam")
    cam_d.type = "ORTHO"
    cam_d.sensor_fit = "HORIZONTAL"
    cam_d.ortho_scale = W
    cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (W / 2, -1000.0, -H / 2)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.camera = cam

    pts = {k: v3(spec[k]) for k in ("sho", "elb", "wr", "tip")}
    pivot = Vector((spec["torso_x"], 0.0, pts["sho"].z))
    torso = bpy.data.objects.new("torso", None)
    sc.collection.objects.link(torso)
    torso.location = pivot
    torso.rotation_mode = "XYZ"

    ad = bpy.data.armatures.new("arm")
    arm = bpy.data.objects.new("arm", ad)
    sc.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    chain = [("upper", "sho", "elb", None), ("fore", "elb", "wr", "upper"), ("item", "wr", "tip", "fore")]
    for name, a, b, par in chain:
        eb = ad.edit_bones.new(name)
        eb.head, eb.tail = pts[a], pts[b]
        eb.align_roll(Vector((0, -1, 0)))  # local Z = view axis -> in-plane hinge
        if par:
            eb.parent = ad.edit_bones[par]
            eb.use_connect = True
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"
    pb["upper"].rotation_mode = "QUATERNION"

    # rest bend of the elbow (deg) and its screen direction
    u = (pts["elb"] - pts["sho"]).normalized()
    f = (pts["wr"] - pts["elb"]).normalized()
    rest_bend = math.degrees(u.angle(f))
    cross2 = u.x * (-f.z) - (-u.z) * f.x  # 2D cross in y-down screen coords
    bend_dir = 1.0 if cross2 >= 0 else -1.0  # +1: more bend = clockwise on screen

    def add_limit(bone, lo, hi, free_xy=False):
        c = pb[bone].constraints.new("LIMIT_ROTATION")
        c.owner_space = "LOCAL"
        c.use_limit_x = c.use_limit_y = True
        c.min_x = c.max_x = c.min_y = c.max_y = 0.0
        if free_xy:
            c.min_x, c.max_x, c.min_y, c.max_y = (math.radians(-6), math.radians(6)) * 2
        c.use_limit_z = True
        c.min_z, c.max_z = math.radians(lo), math.radians(hi)

    # screen sign of +Z local rotation (empirical, so no hand-derived handedness mistakes)
    bpy.context.view_layer.update()
    cwz = {}
    for bone in ("fore", "item"):
        pb[bone].rotation_euler = (0, 0, math.radians(10))
        bpy.context.view_layer.update()
        h_, t_ = pb[bone].head.copy(), pb[bone].tail.copy()
        d = t_ - h_
        d0 = (pts["wr"] - pts["elb"]) if bone == "fore" else (pts["tip"] - pts["wr"])
        ang = math.atan2(-d.z, d.x) - math.atan2(-d0.z, d0.x)
        ang = (ang + math.pi) % (2 * math.pi) - math.pi
        cwz[bone] = 1.0 if ang > 0 else -1.0
        pb[bone].rotation_euler = (0, 0, 0)
    # elbow: delta e (+ = more bend) -> z = e * bend_dir * cwz; limits in z space
    kz = bend_dir * cwz["fore"]
    lo_e, hi_e = -rest_bend, 150.0 - rest_bend
    lo, hi = sorted((lo_e * kz, hi_e * kz))
    add_limit("fore", lo, hi)
    # wrist: +-45 deg, a little twist slack
    add_limit("item", -45.0, 45.0, free_xy=True)

    arm.parent = torso
    arm.matrix_parent_inverse = torso.matrix_world.inverted()
    return dict(sc=sc, cam=cam, arm=arm, torso=torso, pivot=pivot, kz=kz, cwz=cwz,
                rest_bend=rest_bend, W=W, H=H, pts=pts)


def pose_frame(rig, v):
    arm = rig["arm"]
    pb = arm.pose.bones
    d = lambda x: math.radians(x)  # noqa: E731
    lim = lambda x, m: max(-m, min(m, x))  # noqa: E731
    R = (Matrix.Rotation(d(lim(v["a"], 100)), 3, "Y") @ Matrix.Rotation(d(lim(v["p"], 70)), 3, "X")
         @ Matrix.Rotation(d(lim(v["c"], 60)), 3, "Z"))
    M = pb["upper"].bone.matrix_local.to_3x3()
    pb["upper"].rotation_quaternion = (M.inverted() @ R @ M).to_quaternion()
    pb["fore"].rotation_euler = (0, 0, d(v["e"] * rig["kz"]))
    pb["item"].rotation_euler = (0, 0, d(v["w"] * rig["cwz"]["item"]))
    t = rig["torso"]
    t.rotation_euler = (0, 0, d(v["t"]))
    t.location = rig["pivot"] + Vector((v["lx"], 0, 0))
    bpy.context.view_layer.update()


def read(rig):
    arm = rig["arm"]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = arm.evaluated_get(dg)
    mw = ev.matrix_world
    pb = ev.pose.bones
    pts = {"sho": mw @ pb["upper"].head, "elb": mw @ pb["upper"].tail,
           "wr": mw @ pb["fore"].tail, "tip": mw @ pb["item"].tail}
    out_px, out_z = {}, {}
    for k, co in pts.items():
        c = world_to_camera_view(rig["sc"], rig["cam"], co)
        out_px[k] = [round(c.x * rig["W"], 3), round((1 - c.y) * rig["H"], 3)]
        out_z[k] = round(co.y, 3)
    return out_px, out_z, pts


def run(name, spec, out_dir, blend=None):
    rig = build(spec)
    keys = keys_for(MOTION[name])
    pose_frame(rig, {n: 0.0 for n in ORDER})
    rest_px, _, rest3 = read(rig)
    for k in ("sho", "elb", "wr", "tip"):
        e = math.hypot(rest_px[k][0] - spec[k][0], rest_px[k][1] - spec[k][1])
        assert e < 0.05, (name, k, "rest does not project onto the lock joint", e)
    lens3 = [(rest3["elb"] - rest3["sho"]).length, (rest3["wr"] - rest3["elb"]).length,
             (rest3["tip"] - rest3["wr"]).length]
    frames, worst = [], 0.0
    for f in range(NFRAMES):
        pose_frame(rig, sample(keys, f))
        px, z, p3 = read(rig)
        l3 = [(p3["elb"] - p3["sho"]).length, (p3["wr"] - p3["elb"]).length, (p3["tip"] - p3["wr"]).length]
        worst = max(worst, max(abs(a - b) for a, b in zip(l3, lens3)))
        frames.append({**px, "depth": z})
    data = {"format": "rp-arm-track@1", "character": name, "fps": FPS, "size": list(spec["size"]),
            "rest": rest_px, "frames": frames}
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{name}.arm-track.json")
    json.dump(data, open(path, "w"), indent=1)
    print(f"arm_track {name}: wrote {path} (max 3D length drift {worst:.4f} px, rest bend "
          f"{rig['rest_bend']:.1f} deg, kz={rig['kz']:+.0f})")
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=blend)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"--character": "all", "--out-dir": os.path.join(MOTIONS, "arm-tracks"), "--blend": ""}
    for i in range(0, len(argv) - 1, 2):
        opt[argv[i]] = argv[i + 1]
    specs = characters()
    names = list(specs) if opt["--character"] == "all" else [opt["--character"]]
    for n in names:
        run(n, specs[n], opt["--out-dir"], opt["--blend"] or None)


main()
