"""Headless Blender bpy script: build a starter blockout .blend scene."""

import json
import math
import os
import sys
import traceback

import bpy
from mathutils import Vector

SENTINEL = os.environ.get("BLENDER_MCP_SENTINEL", "__BLENDER_MCP_JSON__:")


def _point_at(obj, target):
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


try:
    argv = sys.argv[sys.argv.index("--") + 1 :]
    with open(argv[0], "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = cfg["engine"]

    size = float(cfg["size"])
    half = size * 0.5
    prim = cfg["primitive"]

    if prim == "cube":
        bpy.ops.mesh.primitive_cube_add(size=size, location=(0.0, 0.0, half))
    elif prim == "uv_sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=half, location=(0.0, 0.0, half))
    elif prim == "ico_sphere":
        bpy.ops.mesh.primitive_ico_sphere_add(radius=half, location=(0.0, 0.0, half))
    elif prim == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(
            radius=half * 0.6, depth=size, location=(0.0, 0.0, half)
        )
    elif prim == "cone":
        bpy.ops.mesh.primitive_cone_add(
            radius1=half * 0.7, depth=size, location=(0.0, 0.0, half)
        )
    elif prim == "torus":
        bpy.ops.mesh.primitive_torus_add(
            major_radius=half,
            minor_radius=half * 0.25,
            location=(0.0, 0.0, half * 0.25),
        )
    elif prim == "monkey":
        bpy.ops.mesh.primitive_monkey_add(size=size, location=(0.0, 0.0, half))
    elif prim == "plane":
        bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, 0.0))
    elif prim == "none":
        pass
    else:
        raise ValueError(f"Unknown primitive: {prim}")

    target = Vector((0.0, 0.0, half if prim not in ("none", "plane") else 0.0))

    if cfg.get("add_ground"):
        bpy.ops.mesh.primitive_plane_add(
            size=max(size * 6.0, 10.0), location=(0.0, 0.0, 0.0)
        )
        bpy.context.active_object.name = "Ground"

    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.type = cfg["camera_type"]
    if cam_data.type == "ORTHO":
        cam_data.ortho_scale = max(size * 2.2, 2.0)
    else:
        cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new(name="Camera", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    dist = max(size * 3.0, 4.0)
    cam_obj.location = target + Vector((dist * 0.65, -dist * 0.85, dist * 0.55))
    _point_at(cam_obj, target)
    scene.camera = cam_obj

    if cfg.get("three_point_lighting", True):
        light_specs = [
            ("KeyLight", (dist * 0.8, -dist * 0.9, dist * 1.1), 200.0, size * 1.2),
            ("FillLight", (-dist * 1.0, -dist * 0.5, dist * 0.5), 80.0, size * 1.8),
            ("RimLight", (0.0, dist * 1.1, dist * 0.9), 120.0, size * 1.2),
        ]
        for lname, offset, energy, lsize in light_specs:
            ldata = bpy.data.lights.new(name=lname, type="AREA")
            ldata.energy = energy
            ldata.size = max(lsize, 1.0)
            lobj = bpy.data.objects.new(name=lname, object_data=ldata)
            scene.collection.objects.link(lobj)
            lobj.location = target + Vector(offset)
            _point_at(lobj, target)

    ref_img = cfg.get("reference_image")
    if ref_img:
        img = bpy.data.images.load(ref_img)
        empty = bpy.data.objects.new(name="ReferenceImage", object_data=None)
        empty.empty_display_type = "IMAGE"
        empty.empty_display_size = max(size * 1.5, 2.0)
        empty.data = img
        empty.location = (0.0, size, half)
        empty.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        scene.collection.objects.link(empty)

    out_path = cfg["output_path"]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out_path)

    if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
        raise RuntimeError(f"Failed to save .blend file: {out_path}")

    out = {
        "ok": True,
        "output_path": out_path,
        "size_bytes": os.path.getsize(out_path),
        "primitive": prim,
        "engine": cfg["engine"],
        "objects": [o.name for o in bpy.data.objects],
    }
    print(SENTINEL + json.dumps(out))
except Exception as exc:
    print(
        SENTINEL
        + json.dumps(
            {
                "ok": False,
                "error": str(exc),
                "traceback": traceback.format_exc()[-2000:],
            }
        )
    )
    sys.exit(1)
