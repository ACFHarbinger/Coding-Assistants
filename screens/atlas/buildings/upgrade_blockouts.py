"""Lane 30: upgrade Atlas street-level blockouts (CPU, headless Blender).

Kimi Cross's gothic street-corner trial is the construction reference:
blue limestone, slate roofs, oak doors, occupied-window glass, modular boxes.
Outputs stay under $ROGUE_PLAY_DATA/atlas/models/ (not git).

    blender -b --factory-startup --python upgrade_blockouts.py -- \\
        --out-root "$ROGUE_PLAY_DATA/atlas/models"
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import bpy

SEED = 27011


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    default_root = Path(os.environ.get("ROGUE_PLAY_DATA", Path.home() / "RoguePlay-Data"))
    p.add_argument("--out-root", type=Path, default=default_root / "atlas" / "models")
    return p.parse_args(argv)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, roughness=0.85, metallic=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    m.diffuse_color = (*color, 1.0)
    return m


def box(name, loc, dims, material):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    return obj


def export_glb(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_apply=True,
        export_yup=True,
        export_texcoords=False,
        export_normals=True,
        export_materials="EXPORT",
    )


def build_harbour(lod: int, mats):
    stone, slate, oak, glass, iron = mats
    box("harbour_hall", (0, 0, 2.1), (10.0, 7.0, 4.2), stone)
    box("harbour_roof", (0, 0, 5.2), (10.6, 7.4, 2.0), slate)
    if lod < 2:
        box("dock", (0, 4.2, 0.55), (4.0, 2.4, 1.1), stone)
        box("crane", (-5.6, 0.6, 2.7), (1.4, 1.4, 5.4), iron)
        box("store", (5.2, -1.4, 1.1), (1.8, 2.6, 2.2), stone)
    if lod == 0:
        box("door", (-2.4, 3.55, 1.45), (1.5, 0.12, 2.4), oak)
        box("win_a", (0.6, 3.55, 2.1), (0.7, 0.08, 1.45), glass)
        box("win_b", (2.4, 3.55, 2.1), (0.7, 0.08, 1.45), glass)
        box("win_c", (4.0, 3.55, 2.1), (0.7, 0.08, 1.45), glass)


def build_courtyard(lod: int, mats):
    stone, slate, oak, glass, iron = mats
    box("court_body", (0, 0, 3.6), (8.0, 5.0, 7.2), stone)
    box("court_roof", (0, 0, 8.15), (8.6, 5.4, 1.9), slate)
    if lod < 2:
        box("balcony", (0, 2.7, 3.7), (3.2, 1.1, 0.18), iron)
        box("pier_l", (-2.6, 2.55, 1.8), (0.28, 0.28, 3.6), stone)
        box("pier_r", (2.6, 2.55, 1.8), (0.28, 0.28, 3.6), stone)
    if lod == 0:
        box("door", (-2.1, 2.55, 1.5), (1.5, 0.12, 2.5), oak)
        box("win_low", (1.4, 2.55, 1.9), (1.15, 0.10, 1.55), glass)
        box("win_up_l", (-2.1, 2.55, 4.8), (1.2, 0.10, 1.55), glass)
        box("win_up_r", (1.4, 2.55, 4.8), (1.2, 0.10, 1.55), glass)


def build_gallery(lod: int, mats):
    stone, slate, oak, glass, iron = mats
    box("nave", (0, 0, 2.3), (12.0, 5.6, 4.6), stone)
    box("nave_roof", (0, 0, 5.7), (12.6, 6.0, 2.2), slate)
    if lod < 2:
        box("lantern", (0, 0, 7.0), (2.2, 2.2, 1.6), stone)
        box("cupola", (0, 0, 8.4), (1.6, 1.6, 1.2), slate)
    if lod == 0:
        box("door", (0, 2.85, 1.4), (1.4, 0.12, 2.3), oak)
        for i, x in enumerate((-4.2, -2.1, 2.1, 4.2)):
            box(f"win_{i}", (x, 2.85, 1.95), (0.85, 0.10, 1.7), glass)


def build_surroundings(mats):
    stone, slate, oak, glass, iron = mats
    cobble = mat("Cobble", (0.18, 0.21, 0.235), 0.93)
    box("ground", (0, 0, -0.08), (20.2, 20.2, 0.16), cobble)
    for i in range(10):
        x = -6.1 + i * 0.8
        box(f"pavement_{i}", (x, 1.22, 0.11), (0.775, 1.48, 0.17), stone)
    box("curb", (-2.5, 0.46, 0.13), (8.4, 0.18, 0.26), stone)
    box("lamp_post", (4.1, -0.05, 2.01), (0.18, 0.18, 4.02), iron)
    box("lamp_glass", (4.1, -0.05, 4.12), (0.28, 0.28, 0.22), glass)
    box("crate_a", (3.4, 2.1, 0.24), (0.55, 0.50, 0.48), oak)
    box("crate_b", (4.05, 2.35, 0.18), (0.42, 0.40, 0.36), oak)
    box("drain", (3.65, -2.25, 0.03), (1.0, 0.52, 0.05), iron)


def make_mats():
    stone = mat("StoneLimestone", (0.25, 0.28, 0.31), 0.91)
    slate = mat("SlateRoof", (0.075, 0.095, 0.13), 0.78)
    oak = mat("OldOak", (0.19, 0.095, 0.042), 0.82)
    glass = mat("OccupiedGlass", (0.48, 0.17, 0.035), 0.30,
                emission=(1.0, 0.26, 0.045), strength=1.25)
    iron = mat("BlackIron", (0.035, 0.045, 0.052), 0.40, metallic=0.78)
    return stone, slate, oak, glass, iron


BUILDINGS = [
    ("eastern_island_offshoot", "island_harbour_town", build_harbour),
    ("iron_conservatory", "academy_courtyard", build_courtyard),
    ("quicksilver_gallery", "gallery_hall", build_gallery),
]


def main():
    args = parse_args()
    written = []
    for region, name, builder in BUILDINGS:
        for lod in (0, 1, 2):
            reset()
            mats = make_mats()
            builder(lod, mats)
            fname = f"{name}.glb" if lod == 0 else f"{name}_lod{lod}.glb"
            out = args.out_root / region / fname
            export_glb(out)
            written.append(out)
    reset()
    mats = make_mats()
    build_surroundings(mats)
    kit = args.out_root / "_kit" / "street_surroundings.glb"
    export_glb(kit)
    written.append(kit)
    for path in written:
        size = path.stat().st_size if path.exists() else 0
        print(f"wrote {path} ({size} bytes)")
    print(f"seed={SEED} files={len(written)}")


if __name__ == "__main__":
    main()
