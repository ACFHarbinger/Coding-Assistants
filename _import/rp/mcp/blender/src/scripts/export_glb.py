"""Headless Blender bpy script: export .blend/.fbx/.obj/.glb/.gltf to Godot-ready GLB/glTF."""

import json
import os
import sys
import traceback

import bpy

SENTINEL = os.environ.get("BLENDER_MCP_SENTINEL", "__BLENDER_MCP_JSON__:")

try:
    argv = sys.argv[sys.argv.index("--") + 1 :]
    with open(argv[0], "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    in_path = cfg["input_path"]
    out_path = cfg["output_path"]
    ext = os.path.splitext(in_path)[1].lower()

    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=in_path)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=in_path)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=in_path)
        elif ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=in_path)
        else:
            raise ValueError(f"Unsupported input extension: {ext}")

    selected = cfg.get("selected_objects")
    use_selection = False
    exported_names = [o.name for o in bpy.data.objects]
    if selected:
        use_selection = True
        bpy.ops.object.select_all(action="DESELECT")
        missing = []
        found = []
        for name in selected:
            obj = bpy.data.objects.get(name)
            if obj is None:
                missing.append(name)
            else:
                obj.select_set(True)
                found.append(name)
        if missing:
            raise ValueError(f"Selected objects not found in scene: {missing}")
        if found:
            bpy.context.view_layer.objects.active = bpy.data.objects[found[0]]
        exported_names = found

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    kwargs = {
        "filepath": out_path,
        "export_format": cfg["export_format"],
        "export_apply": bool(cfg["apply_modifiers"]),
        "export_yup": bool(cfg["y_up"]),
        "export_animations": bool(cfg["export_animations"]),
        "export_draco_mesh_compression_enable": bool(cfg["draco_compression"]),
        "export_image_format": cfg["image_format"],
        "export_materials": cfg["export_materials"],
        "use_selection": use_selection,
    }
    bpy.ops.export_scene.gltf(**kwargs)

    if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
        raise RuntimeError(
            f"Export completed but output file is missing or empty: {out_path}"
        )

    out = {
        "ok": True,
        "input_path": in_path,
        "output_path": out_path,
        "format": cfg["export_format"],
        "size_bytes": os.path.getsize(out_path),
        "exported_objects": exported_names[:200],
        "exported_object_count": len(exported_names),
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
