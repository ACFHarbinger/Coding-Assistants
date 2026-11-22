---
name: blender
description: Run Blender 5.x headless for 3D assets (GLB export, renders, rig/pose scripts) in this repo
---
# Blender (5.3.0 verified)

Path: `B=$(.agent/tools/find-tool.sh blender)`. Python is `bpy`; there is no system `bpy`.

```bash
# run a script headless; --factory-startup ignores the user's addons/prefs
"$B" -b --factory-startup --python path/to/script.py -- arg1 arg2
# open a .blend, run a script, then exit
"$B" -b file.blend --python script.py
# still render frame 1 / animation
"$B" -b file.blend -o //out/frame_#### -F PNG -f 1
"$B" -b file.blend -o //out/frame_#### -F PNG -a
```

Script skeleton (verified: exports a valid GLB):

```python
import bpy, sys
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
bpy.ops.wm.read_factory_settings(use_empty=True)   # clean scene
# ... build or bpy.ops.wm.open_mainfile(filepath=...)
bpy.ops.export_scene.gltf(filepath="out.glb", export_format="GLB",
                          export_apply=True, export_yup=True)
```

Notes
- Blender's own ops error with a traceback but may still exit 0; check the output file exists and is non-empty.
- The dashboard GLB viewer reads `.glb` only; keep one object hierarchy, apply transforms, no external textures (embed).
- Godot imports `.glb` directly; do not commit the import cache.
- Set `bpy.context.scene.render.engine` explicitly; GPU renders hold the GPU lock (rules/art-tools.md #7).
- For 2D characters (Grease Pencil / cut-out) see `workflows/sprite-rig-2d.md` before choosing Blender.
