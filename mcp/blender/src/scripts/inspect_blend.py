"""Headless Blender bpy script: inspect scenes, objects, meshes, rigs, materials, and actions."""

import json
import os
import sys
import traceback

import bpy

SENTINEL = os.environ.get("BLENDER_MCP_SENTINEL", "__BLENDER_MCP_JSON__:")
MAX_OBJECTS = 200
MAX_BONES = 200


def _r(vec):
    return [round(float(x), 4) for x in vec]


try:
    scenes = []
    for sc in bpy.data.scenes:
        scenes.append(
            {
                "name": sc.name,
                "frame_start": sc.frame_start,
                "frame_end": sc.frame_end,
                "fps": sc.render.fps,
                "render_engine": sc.render.engine,
                "resolution": [sc.render.resolution_x, sc.render.resolution_y],
                "active_camera": sc.camera.name if sc.camera else None,
            }
        )

    total_verts = 0
    total_faces = 0
    mesh_count = 0
    objects = []
    all_objs = list(bpy.data.objects)
    objects_truncated = len(all_objs) > MAX_OBJECTS

    for idx, obj in enumerate(all_objs):
        mesh_stats = None
        if obj.type == "MESH" and obj.data is not None:
            mesh_count += 1
            me = obj.data
            v_cnt = len(me.vertices)
            p_cnt = len(me.polygons)
            total_verts += v_cnt
            total_faces += p_cnt
            if idx < MAX_OBJECTS:
                tri_cnt = sum(max(0, len(p.vertices) - 2) for p in me.polygons)
                mesh_stats = {
                    "vertices": v_cnt,
                    "edges": len(me.edges),
                    "polygons": p_cnt,
                    "triangles": tri_cnt,
                    "uv_layers": [uv.name for uv in me.uv_layers],
                    "vertex_groups": len(obj.vertex_groups),
                    "shape_keys": len(me.shape_keys.key_blocks) if me.shape_keys else 0,
                }

        if idx < MAX_OBJECTS:
            entry = {
                "name": obj.name,
                "type": obj.type,
                "location": _r(obj.location),
                "rotation_euler": _r(obj.rotation_euler),
                "scale": _r(obj.scale),
                "dimensions": _r(obj.dimensions),
                "visible": not obj.hide_viewport,
                "parent": obj.parent.name if obj.parent else None,
                "collections": [c.name for c in obj.users_collection],
                "modifiers": [{"name": m.name, "type": m.type} for m in obj.modifiers],
            }
            if mesh_stats is not None:
                entry["mesh"] = mesh_stats
            if obj.type == "ARMATURE" and obj.data is not None:
                entry["armature_bone_count"] = len(obj.data.bones)
            objects.append(entry)

    armatures = []
    for arm in bpy.data.armatures:
        bones_list = list(arm.bones)
        armatures.append(
            {
                "name": arm.name,
                "bone_count": len(bones_list),
                "bones_truncated": len(bones_list) > MAX_BONES,
                "bones": [
                    {
                        "name": b.name,
                        "parent": b.parent.name if b.parent else None,
                        "head": _r(b.head_local),
                        "tail": _r(b.tail_local),
                    }
                    for b in bones_list[:MAX_BONES]
                ],
            }
        )

    materials = [
        {"name": m.name, "use_nodes": bool(m.use_nodes), "users": m.users}
        for m in bpy.data.materials
    ]

    actions = []
    for act in bpy.data.actions:
        act_info = {
            "name": act.name,
            "frame_range": [
                round(float(act.frame_range[0]), 2),
                round(float(act.frame_range[1]), 2),
            ],
            "users": act.users,
        }
        if hasattr(act, "fcurves"):
            act_info["fcurve_count"] = len(act.fcurves)
        if hasattr(act, "slots"):
            act_info["slot_count"] = len(act.slots)
        actions.append(act_info)

    cameras = [
        {
            "name": cam.name,
            "type": cam.type,
            "lens": round(float(cam.lens), 2),
            "ortho_scale": round(float(cam.ortho_scale), 3),
            "clip_start": round(float(cam.clip_start), 4),
            "clip_end": round(float(cam.clip_end), 2),
        }
        for cam in bpy.data.cameras
    ]

    collections = [
        {
            "name": col.name,
            "object_count": len(col.objects),
            "objects": [o.name for o in list(col.objects)[:50]],
        }
        for col in bpy.data.collections
    ]

    out = {
        "ok": True,
        "blender_version": bpy.app.version_string,
        "scenes": scenes,
        "objects": objects,
        "objects_truncated": objects_truncated,
        "armatures": armatures,
        "materials": materials,
        "actions": actions,
        "cameras": cameras,
        "collections": collections,
        "summary": {
            "scene_count": len(scenes),
            "object_count": len(all_objs),
            "mesh_count": mesh_count,
            "total_vertices": total_verts,
            "total_faces": total_faces,
            "armature_count": len(armatures),
            "material_count": len(materials),
            "action_count": len(actions),
            "camera_count": len(cameras),
            "collection_count": len(collections),
        },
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
