"""Blender 5.3 Grease Pencil headless trial: 3 hand-placed smear arcs, transparent PNG per frame.

Run (CPU only):
  CUDA_VISIBLE_DEVICES= blender -b --python pipeline/src/assets/animation/opentoonz/gp_trial.py -- OUT_DIR
Coordinates: X = px_x, Z = -px_y of the 864x1152 locked still (same convention as swing_ref.py).
"""
import math
import os
import sys

import bpy

out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/gp_out"
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x, sc.render.resolution_y = 864, 1152
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.display.shading.light = "FLAT"
sc.display.shading.color_type = "VERTEX"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type, cam.data.ortho_scale = "ORTHO", 1152
sc.collection.objects.link(cam)
cam.location, cam.rotation_euler = (432, -10, -576), (math.pi / 2, 0, 0)
sc.camera = cam
gp = bpy.data.grease_pencils.new("smear")
ob = bpy.data.objects.new("smear", gp)
sc.collection.objects.link(ob)
layer = gp.layers.new("ink")
mat = bpy.data.materials.new("ink")
bpy.data.materials.create_gpencil_data(mat)
mat.grease_pencil.color = (1, 0.95, 0.8, 1)
gp.materials.append(mat)
N = 3
for f in range(N):
    drawing = layer.frames.new(f + 1).drawing
    n = 24
    drawing.add_strokes([n, n])
    for k, (s, rad) in enumerate(zip(drawing.strokes, (0.0, 40.0))):
        for i, p in enumerate(s.points):
            t = i / (n - 1)
            a = math.radians(200 + 60 * f + 70 * t)
            p.position = (432 + (250 + rad) * math.cos(a), 0, -520 + (250 + rad) * math.sin(a) * 0.9)
            p.radius = 6 * math.sin(math.pi * t) + 1
            p.opacity = 1.0
sc.frame_start, sc.frame_end = 1, N
for f in range(1, N + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, "gp_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
print("done", out)
