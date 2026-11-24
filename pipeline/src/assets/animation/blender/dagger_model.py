"""Pocket dagger from scratch (bmesh), flat palette colours, CPU turntable.

Run (CPU only):
  CUDA_VISIBLE_DEVICES= blender -b --python pipeline/src/assets/animation/blender/dagger_model.py -- \
      --glb game/art/models/dagger/dagger.glb \
      --render-dir temp/renders/models/dagger-turntable [--frames 24] [--size 512]
Dagger lies along +Z (tip up), blade width along X, thickness along Y.
Units: 1 unit = 1 cm-ish; total length ~ 17.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Vector

PAL = {  # game/art/ui/icons/_template.svg
    "steel": "#FFF5E4",       # ivory_hi (blade face)
    "steel_edge": "#D98CD2",  # unused fallback
    "blade_dark": "#3E4878",  # navy_light (blade bevel/shadow side)
    "guard": "#D69A3A",       # mustard_base
    "wrap": "#5C2A5A",        # plum_base
    "wrap_hi": "#8F4B88",     # plum_light
    "pommel": "#9A661C",      # mustard_shadow
}


def hexrgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [(x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, 1.0)


def mat(name, hexcol):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hexrgb(hexcol)
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Metallic"].default_value = 0.0
    return m


def obj_from_bm(name, bm, material):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])  # lofts have mixed winding; outline hull needs outward normals
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = False
    return o


def blade():
    """Leaf blade: ring cross-sections (hex: edge, bevel, spine) lofted base->tip."""
    bm = bmesh.new()
    # (z, half_width, half_thick) ; short leaf, widest near 25%, then taper to point
    prof = [(0.0, 0.95, 0.20), (1.0, 1.05, 0.22), (4.0, 1.15, 0.23), (7.0, 0.95, 0.20), (9.5, 0.55, 0.12)]
    rings = []
    for z, hw, ht in prof:
        # 6-gon: left edge, top-left, top-right, right edge, bot-right, bot-left
        pts = [(-hw, 0), (-hw * .8, ht), (hw * .8, ht), (hw, 0), (hw * .8, -ht), (-hw * .8, -ht)]
        rings.append([bm.verts.new((x, y, z)) for x, y in pts])
    tip = bm.verts.new((0.05, 0, 11.2))
    for a, b in zip(rings, rings[1:]):
        for i in range(6):
            f = bm.faces.new((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]))
            f.material_index = 1 if i in (0, 2, 3, 5) else 0  # edge bevels navy, flats ivory
    for i in range(6):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % 6], tip)).material_index = 1 if i in (0, 2, 3, 5) else 0
    bm.faces.new(rings[0][::-1])
    return bm


def box(sx, sy, sz, cz, taper=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx * (taper if v.co.z > 0 else 1.0)
        v.co.y *= sy
        v.co.z = v.co.z * sz + cz
    return bm


def grip():
    bm = bmesh.new()
    n = 8
    # slightly swelling octagonal grip, z -7..-0.0
    zs = [(-7.0, 0.70), (-5.2, 0.82), (-3.0, 0.88), (-1.0, 0.80), (0.0, 0.72)]
    rings = []
    for z, r in zs:
        rings.append([bm.verts.new((math.cos(2 * math.pi * i / n) * r * 1.15, math.sin(2 * math.pi * i / n) * r * 0.85, z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return bm


def wraps():
    """Closed cord rings (no spiral seam): chunky octagonal bands that follow the grip swell."""
    bm = bmesh.new()
    n = 8
    z = -6.5
    while z < -0.7:
        r = 0.80 + 0.12 * math.sin((z + 7) / 7 * math.pi)
        rs = [bm.verts.new((math.cos(2 * math.pi * i / n) * (r + d) * 1.15, math.sin(2 * math.pi * i / n) * (r + d) * 0.85, z + dz))
              for dz, d in ((0.0, 0.0), (0.12, 0.13), (0.42, 0.13), (0.54, 0.0)) for i in range(n)]
        rings = [rs[k * n:(k + 1) * n] for k in range(4)]
        for a_, b_ in zip(rings, rings[1:]):
            for i in range(n):
                bm.faces.new((a_[i], a_[(i + 1) % n], b_[(i + 1) % n], b_[i]))
        z += 0.9
    return bm


def pommel():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.95)
    for v in bm.verts:
        v.co.z = v.co.z * 0.8 - 7.6
        v.co.y *= 0.85
    return bm


def build():
    mats = {k: mat(k, v) for k, v in PAL.items()}
    parts = [
        obj_from_bm("blade", blade(), mats["steel"]),
        obj_from_bm("guard", box(4.6, 1.0, 0.7, -0.35, taper=1.0), mats["guard"]),
        obj_from_bm("grip", grip(), mats["wrap"]),
        obj_from_bm("wrap", wraps(), mats["wrap_hi"]),
        obj_from_bm("pommel", pommel(), mats["pommel"]),
    ]
    parts[0].data.materials.append(mats["blade_dark"])
    # shift so the guard centre is at origin-ish; dagger centre at z~+1
    root = bpy.data.objects.new("dagger", None)
    bpy.context.collection.objects.link(root)
    for p in parts:
        p.parent = root
    return root, parts


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def cel_world_and_render(scene, size, engine_cpu=True):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"


def add_outline(parts, t=0.14):
    """Inverted hull: copy pushed out along vertex normals; shader shows ink only on back faces
    (Cycles has no backface culling, so a Geometry>Backfacing mix emulates it)."""
    ink = bpy.data.materials.new("ink")
    ink.use_nodes = True
    nt = ink.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = hexrgb("#1E1824")
    nt.links.new(geo.outputs["Backfacing"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    for p in parts:
        o = p.copy()
        o.data = p.data.copy()
        o.name = p.name + "_ink"
        bpy.context.collection.objects.link(o)
        o.parent = p.parent
        o.data.materials.clear()
        o.data.materials.append(ink)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        # per-vertex normals are unreliable on flat-shaded hexes: push from the mesh centre axis
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * t
        bm.to_mesh(o.data)
        bm.free()


def add_freestyle(sc):
    """Ink outline via Freestyle (silhouette + border + crease), palette ink #1E1824."""
    sc.render.use_freestyle = True
    sc.render.line_thickness_mode = "ABSOLUTE"
    sc.render.line_thickness = 2.0
    vl = sc.view_layers[0]
    vl.use_freestyle = True
    ls = vl.freestyle_settings.linesets.new("ink") if not vl.freestyle_settings.linesets else vl.freestyle_settings.linesets[0]
    ls.select_silhouette = ls.select_border = ls.select_crease = True
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new('ink')
    ls.linestyle.color = hexrgb("#1E1824")[:3]
    ls.linestyle.thickness = 2.0
    vl.freestyle_settings.crease_angle = math.radians(40)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"--glb": "game/art/models/dagger/dagger.glb", "--render-dir": "", "--frames": "24", "--size": "512"}
    for i in range(0, len(argv) - 1, 2):
        opt[argv[i]] = argv[i + 1]
    clear()
    root, parts = build()
    # export first (no outline hulls in the glb)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(filepath=opt["--glb"], export_format="GLB", use_selection=False)
    print("exported", opt["--glb"])
    if not opt["--render-dir"]:
        return
    import os
    if os.environ.get('HULL_OUTLINE'):
        add_outline(parts)  # abandoned: inverted-hull came out opaque ink in Cycles (see doc)
    else:
        add_freestyle(bpy.context.scene)
    sc = bpy.context.scene
    n, size = int(opt["--frames"]), int(opt["--size"])
    cel_world_and_render(sc, size)
    # flat unlit look: emission-free; use strong world light + sun for cel-ish shading
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 1.6
    sun.rotation_euler = (math.radians(-60), 0, math.radians(35))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 21
    cam.location = (0, -30, 1.2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    root.rotation_euler = (math.radians(-12), 0, 0)  # slight tip-toward-camera tilt
    for f in range(n):
        root.rotation_euler = (math.radians(-12), 0, 0)
        root.rotation_mode = "XYZ"
        # turn about the dagger's own long axis tilted: spin Z of a parent pivot
        root.rotation_euler = (math.radians(-12), 0, 0)
        root.delta_rotation_euler = (0, 0, 2 * math.pi * f / n)
        # tip stays up, spin about vertical
        sc.render.filepath = f"{opt['--render-dir']}/f{f:02d}.png"
        bpy.ops.render.render(write_still=True)
    print("rendered", n)


main()
