"""3D swing reference: dagger on a 3-bone arm from the lock joints, 24-frame slash arc.

Run (CPU only):
  CUDA_VISIBLE_DEVICES= blender -b --python pipeline/src/assets/animation/blender/swing_ref.py -- \
      --render-dir temp/renders/models/swing-ref --json temp/renders/models/swing-ref/tracks.json
Scene units = pixels of the 864x1152 locked still (X=px_x, Z=-px_y, camera ortho, looking +Y), so
tracked wrist/tip positions are directly comparable to the 2D warp tool after x0.5556 (-> 480x640).
Needs dagger_model.py next to it (build()).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Quaternion, Vector

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[5]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from pipeline.src.assets import _paths  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "dagger_model.py")).read().replace("\nmain()\n", "\n")
exec(compile(src, "dagger_model", "exec"))  # build(), clear(), hexrgb(), mat()

W, H = 864, 1152
JOINTS = str(_paths.COMFY_DATA_DIR / "clips" / "motions" / "measured_cut-locked.joints.json")
S = 9.0  # dagger model units -> px (blade 11.2 units ~ 100 px in the still)

# clockwise-degrees keys per frame for (shoulder, elbow, wrist); interpolated between keys
KEYS = {
    0: (0, 0, 0), 4: (10, 22, 14), 8: (12, 30, 20), 10: (6, 14, 8),
    13: (-22, -30, -22), 15: (-38, -52, -42), 17: (-40, -54, -44), 21: (-14, -18, -12), 23: (0, 0, 0),
}


def jpx(j, n):
    x, y = j[n]
    return Vector((x * W, 0.0, -y * H))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"--render-dir": "temp/renders/models/swing-ref", "--json": "", "--engine": "CYCLES"}
    for i in range(0, len(argv) - 1, 2):
        opt[argv[i]] = argv[i + 1]
    j = json.load(open(JOINTS))["joints"]
    sho, elb, wr = jpx(j, "Rsho"), jpx(j, "Relb"), jpx(j, "Rwr")
    clear()
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 0, 23

    # armature: upper arm, forearm, hand (dagger direction = forearm direction, slight droop)
    arm_data = bpy.data.armatures.new("arm")
    arm = bpy.data.objects.new("arm", arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    fd = (wr - elb).normalized()
    hand_tail = wr + fd * 25
    chain = [("upper", sho, elb, None), ("fore", elb, wr, "upper"), ("hand", wr, hand_tail, "fore")]
    for name, h, t, par in chain:
        b = arm_data.edit_bones.new(name)
        b.head, b.tail = h, t
        b.roll = 0
        if par:
            b.parent = arm_data.edit_bones[par]
            b.use_connect = True
    bpy.ops.object.mode_set(mode="POSE")

    # dagger on the hand bone (child at bone tail; guard sits at the tail, blade along +bone Y)
    root, parts = build()
    for p in parts:
        p.parent = None
    root.scale = (S, S, S)
    root.parent = arm
    root.parent_type = "BONE"
    root.parent_bone = "hand"
    root.rotation_euler = (math.radians(-90), 0, 0)  # model +Z -> bone +Y
    root.location = (0, 0, 0)
    for p in parts:
        p.parent = root

    # keyframes: rotation about world Y (the view axis)
    def axis_for(pb):
        return (pb.bone.matrix_local.to_3x3().inverted() @ Vector((0, 1, 0))).normalized()

    axes = {n: axis_for(arm.pose.bones[n]) for n in ("upper", "fore", "hand")}
    for n in axes:
        arm.pose.bones[n].rotation_mode = "QUATERNION"
    for f, (s_, e_, w_) in KEYS.items():
        for n, deg in zip(("upper", "fore", "hand"), (s_, e_, w_)):
            pb = arm.pose.bones[n]
            # clockwise seen from -Y == positive rotation about +Y
            pb.rotation_quaternion = Quaternion(axes[n], math.radians(deg))
            pb.keyframe_insert("rotation_quaternion", frame=f)

    # materials for the silhouette look
    nav = mat("arm_navy", "#252A4A")
    for o in (arm,):
        pass
    # stick-figure limb meshes (cylinders from joint to joint) parented to the bones
    def limb(name, bone, a, b, r):
        import bmesh
        bm = bmesh.new()
        d = (b - a)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r, radius2=r * 0.8, depth=d.length)
        for v in bm.verts:
            v.co.z += d.length / 2
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(nav)
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        # cone axis +Z -> bone +Y, placed at bone head (bone-parent origin is tail, so offset back)
        o.parent = arm
        o.parent_type = "BONE"
        o.parent_bone = bone
        o.rotation_euler = (math.radians(-90), 0, 0)
        o.location = (0, -d.length, 0)
        return o

    limb("upper_m", "upper", sho, elb, 11)
    limb("fore_m", "fore", elb, wr, 9)
    limb("hand_m", "hand", wr, hand_tail, 12)

    # camera: ortho, frame == the 864x1152 still
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = H
    cam.location = (W / 2, -2000, -H / 2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.clip_end = 5000
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = W // 2, H // 2
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.engine = "BLENDER_WORKBENCH" if opt["--engine"] == "WORKBENCH" else "CYCLES"
    if sc.render.engine == "CYCLES":
        sc.cycles.device, sc.cycles.samples = "CPU", 8
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 1.5
    sun.rotation_euler = (math.radians(-60), 0, math.radians(35))
    bpy.context.collection.objects.link(sun)
    sh = sc.display.shading
    sh.light, sh.color_type = "FLAT", "MATERIAL"
    sh.show_object_outline = True
    sc.view_settings.view_transform = "Standard"

    tracks = []
    os.makedirs(opt["--render-dir"], exist_ok=True)
    for f in range(24):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        pb = arm.pose.bones
        tip = root.matrix_world @ Vector((0, 0, 11.2))
        # root.matrix_world already includes scale via S through parent chain? local tip uses model units
        tracks.append({
            "frame": f,
            "shoulder": [(arm.matrix_world @ pb["upper"].head).x, -(arm.matrix_world @ pb["upper"].head).z],
            "elbow": [(arm.matrix_world @ pb["fore"].head).x, -(arm.matrix_world @ pb["fore"].head).z],
            "wrist": [(arm.matrix_world @ pb["hand"].head).x, -(arm.matrix_world @ pb["hand"].head).z],
            "tip": [tip.x, -tip.z],
        })
        sc.render.filepath = os.path.join(opt["--render-dir"], f"f{f:02d}.png")
        bpy.ops.render.render(write_still=True)
    if opt["--json"]:
        json.dump(tracks, open(opt["--json"], "w"), indent=1)
    print("rendered 24 engine", sc.render.engine)


main()
