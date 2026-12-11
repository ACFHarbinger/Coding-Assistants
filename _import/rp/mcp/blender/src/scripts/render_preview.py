"""Headless Blender bpy script: render 1-angle or N-angle turntable preview PNGs."""

import json
import math
import os
import sys
import traceback

import bpy
from mathutils import Vector

SENTINEL = os.environ.get("BLENDER_MCP_SENTINEL", "__BLENDER_MCP_JSON__:")


def _compute_bounds():
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mins = Vector((float("inf"), float("inf"), float("inf")))
    maxs = Vector((float("-inf"), float("-inf"), float("-inf")))
    found = False
    for obj in bpy.context.scene.objects:
        if obj.type not in ("MESH", "CURVE", "SURFACE", "META", "FONT"):
            continue
        if obj.hide_render:
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        for corner in eval_obj.bound_box:
            wc = eval_obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
            found = True
    if not found:
        return Vector((0.0, 0.0, 0.0)), 1.5
    center = (mins + maxs) * 0.5
    radius = max((maxs - mins).length * 0.5, 0.1)
    return center, radius


def _point_at(obj, target):
    direction = target - obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()


def _ensure_lighting(center, radius):
    has_light = any(
        o.type == "LIGHT" and not o.hide_render for o in bpy.context.scene.objects
    )
    if has_light:
        return
    dist = max(radius * 3.0, 3.0)
    specs = [
        (
            "PreviewKeyLight",
            (dist * 0.8, -dist * 0.9, dist * 1.1),
            150.0 * (dist / 4.0) ** 2,
            radius * 1.2,
        ),
        (
            "PreviewFillLight",
            (-dist * 1.0, -dist * 0.5, dist * 0.5),
            60.0 * (dist / 4.0) ** 2,
            radius * 1.6,
        ),
        (
            "PreviewRimLight",
            (0.0, dist * 1.1, dist * 0.9),
            90.0 * (dist / 4.0) ** 2,
            radius * 1.2,
        ),
    ]
    for name, offset, energy, size in specs:
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = max(size, 1.0)
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        bpy.context.scene.collection.objects.link(lobj)
        lobj.location = center + Vector(offset)
        _point_at(lobj, center)


try:
    argv = sys.argv[sys.argv.index("--") + 1 :]
    with open(argv[0], "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    in_path = cfg["input_path"]
    out_dir = cfg["output_dir"]
    ext = os.path.splitext(in_path)[1].lower()

    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=in_path)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=in_path)
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=in_path)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=in_path)
        else:
            raise ValueError(f"Unsupported input extension: {ext}")

    scene = bpy.context.scene
    engine = cfg["engine"]
    scene.render.engine = engine
    if engine == "CYCLES":
        scene.cycles.device = cfg["cycles_device"]
        scene.cycles.samples = int(cfg["samples"])
    elif (
        engine == "BLENDER_EEVEE"
        and hasattr(scene, "eevee")
        and hasattr(scene.eevee, "taa_render_samples")
    ):
        scene.eevee.taa_render_samples = int(cfg["samples"])

    scene.render.resolution_x = int(cfg["width"])
    scene.render.resolution_y = int(cfg["height"])
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = bool(cfg["transparent"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if cfg["transparent"] else "RGB"

    center, radius = _compute_bounds()
    _ensure_lighting(center, radius)

    angles = int(cfg["angles"])
    use_existing = (
        bool(cfg["use_existing_camera"]) and angles == 1 and scene.camera is not None
    )

    cam_obj = scene.camera if use_existing else None
    if cam_obj is None:
        cam_data = bpy.data.cameras.new(name="PreviewCamera")
        cam_data.type = cfg["camera_type"]
        if cam_data.type == "ORTHO":
            cam_data.ortho_scale = max(radius * 2.4, 0.5)
        else:
            cam_data.lens = 50.0
        cam_data.clip_start = max(radius * 0.01, 0.01)
        cam_data.clip_end = max(radius * 50.0, 100.0)
        cam_obj = bpy.data.objects.new(name="PreviewCamera", object_data=cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

    os.makedirs(out_dir, exist_ok=True)
    renders = []
    elev_rad = math.radians(float(cfg["elevation_deg"]))
    base_az = float(cfg["azimuth_deg"])
    dist = max(radius * float(cfg["distance_scale"]), 1.0)
    prefix = cfg["filename_prefix"]

    for i in range(angles):
        az_deg = (base_az + (360.0 * i / angles)) % 360.0
        if not use_existing:
            az_rad = math.radians(az_deg)
            horiz = dist * math.cos(elev_rad)
            cam_obj.location = Vector(
                (
                    center.x + horiz * math.sin(az_rad),
                    center.y - horiz * math.cos(az_rad),
                    center.z + dist * math.sin(elev_rad),
                )
            )
            _point_at(cam_obj, center)

        if angles == 1:
            fname = f"{prefix}.png"
        else:
            fname = f"{prefix}_{i:02d}_{int(round(az_deg)):03d}deg.png"
        out_file = os.path.join(out_dir, fname)
        scene.render.filepath = out_file
        bpy.ops.render.render(write_still=True)

        if not os.path.isfile(out_file) or os.path.getsize(out_file) == 0:
            raise RuntimeError(f"Render failed to produce non-empty PNG: {out_file}")
        renders.append(
            {
                "angle_deg": round(az_deg, 2),
                "path": out_file,
                "size_bytes": os.path.getsize(out_file),
            }
        )

    out = {
        "ok": True,
        "input_path": in_path,
        "output_dir": out_dir,
        "engine": engine,
        "camera_type": cam_obj.data.type,
        "resolution": [int(cfg["width"]), int(cfg["height"])],
        "transparent": bool(cfg["transparent"]),
        "renders": renders,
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
