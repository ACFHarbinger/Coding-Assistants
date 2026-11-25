# Handmade-tools trial: Blender 5.3 (dagger prop + 3D swing reference)

**Date:** 2026-11-24. **Author:** Claude. **Status:** experiment only; nothing registered in the manifest or ai-register (owner decides).
Blender: `/home/pkhunter/Downloads/Apps/blender-5.3.0-linux-x64/blender`, headless (`-b --python`), `CUDA_VISIBLE_DEVICES=` empty, Cycles `device = CPU`.

## Artifacts

| What | Path |
| --- | --- |
| Dagger model script (bmesh, palette materials, glb export, turntable) | `pipeline/src/assets/animation/blender/dagger_model.py` |
| Contact-strip helper (Pillow) | `pipeline/src/assets/animation/blender/contact_strip.py` |
| Swing rig + 24-frame slash + tip/wrist tracking | `pipeline/src/assets/animation/blender/swing_ref.py` |
| Strip composer + 2D-warp comparison | `pipeline/src/assets/animation/blender/swing_compare.py` |
| Model | `game/art/models/dagger/dagger.glb` |
| Turntable contact strip (every 3rd of 24 frames) | `game/art/models/dagger/dagger-turntable-strip.png` |
| Swing motion-reference strip (every 3rd of 24 frames, tip arc mustard, wrist path plum) | `game/art/models/dagger/swing-ref-strip.png` |
| Numeric comparison | `game/art/models/dagger/swing-ref-stats.json` |
| Full renders (gitignored) | `temp/renders/models/dagger-turntable/f00..f23.png` (512x512 RGBA), `temp/renders/models/swing-ref/` (432x576 RGBA) |

```bash
CUDA_VISIBLE_DEVICES= blender -b --python pipeline/src/assets/animation/blender/dagger_model.py -- \
  --glb game/art/models/dagger/dagger.glb --render-dir temp/renders/models/dagger-turntable
python3 pipeline/src/assets/animation/blender/contact_strip.py game/art/models/dagger/dagger-turntable-strip.png temp/renders/models/dagger-turntable 3 256
CUDA_VISIBLE_DEVICES= blender -b --python pipeline/src/assets/animation/blender/swing_ref.py -- \
  --json temp/renders/models/swing-ref.json --render-dir temp/renders/models/swing-ref
python3 pipeline/src/assets/animation/blender/swing_compare.py temp/renders/models/swing-ref temp/renders/models/swing-ref.json \
  game/art/models/dagger/swing-ref-strip.png game/art/models/dagger/swing-ref-stats.json
```

## 1. Dagger from scratch

Shape read off `measured_cut-locked.jpg`: short leaf blade (about 11 units, widest near the guard), small flat crossguard, swelling octagonal grip with cord wraps, round pommel. Built from lofted hex cross-sections, a box, an 8-gon grip and closed wrap rings; about 1 unit = 1 cm, 17 long. Flat colours from `_template.svg`: ivory_hi blade faces, navy_light edge bevels, mustard_base guard, plum_base grip, plum_light wraps, mustard_shadow pommel, ink #1E1824 outline. glb is small (see `ls -l`), five meshes, five flat-colour materials, no textures.

Run time: whole script (glb export + 24 frames at 512x512, 16 samples, CPU) about 2 s wall in Blender (Cycles on a small ortho scene is cheap). Swing reference: 6.3 s wall, about 1m47 CPU-seconds for 24 frames at 432x576.

### Iterations (each looked at as a PNG)

1. Inverted-hull outline via Solidify: the whole model came out near-black (ink everywhere), no colour visible.
2. Replaced the solidify with a hand-pushed hull plus a Backfacing mix shader; blade was blown out to white, guard/pommel near black, spiral wrap showed black seams. Moved the sun, still dark.
3. Closed wrap rings instead of a spiral strip, narrowed blade bevels, bevel/flat material split. Still dark with the hull (so the hull, not lighting, was the culprit: rendering with the outline off gave correct colours, confirming it).
4. Recalculated face normals on lofted parts. Hull still opaque. Gave up on hulls (code kept behind `HULL_OUTLINE=1`; cause not found, Cycles has no backface culling and my Backfacing mix did not behave as expected).
5. Freestyle (silhouette + border + crease, 2 px ink): clean cel outline, colours correct. That is the shipped look.

### Failures (exact messages / symptoms)

- `AttributeError: 'NoneType' object has no attribute 'color' and no __dict__ for setting new attributes`: a new Freestyle lineset has `linestyle = None` in 5.3 headless; must create with `bpy.data.linestyles.new()` and assign. That run exported the glb but did not render, so the strip I looked at was stale (easy to be fooled; check the render step printed `rendered 24`).
- `DeprecationWarning: 'Material.use_nodes' is expected to be removed in Blender 6.0` (harmless now; will need a change for Blender 6).
- Inverted hull / Solidify outline: no error, wrong result (see above).

### Quality verdict

Reads as a dagger at icon size and the palette matches the UI; blade and wrap read well on the strip. It is a primitive: flat-shaded hex blade, no fuller or blade edge-line, blade colour is a slightly dull grey-cream (ivory under a neutral sun, no cel threshold step), wrap rings are uniform and regular rather than hand-wrapped, the pommel is a lumpy sphere. It does not match the painted still's dagger (which has a darker steel blade and a dark grip with highlights). Fine as a pose/silhouette reference and as a 3D FX anchor; not as a hero asset without more modelling time (UV-less flat colours are a plus for cel use, but a proper cel ramp needs a Shader-to-RGB node).

## 2. Swing reference on a stick arm

`swing_ref.py` builds a 3-bone armature (upper arm, forearm, hand) from `Rsho`/`Relb`/`Rwr` in `measured_cut-locked.joints.json`, scene units equal px of the 864x1152 still, ortho camera framed exactly on the still. The dagger is bone-parented to the hand bone (scale 9, blade tip about 100 px, matching the still). Limb meshes are navy capsules. Bones rotate about the view axis; keys at f0, 4, 8, 10, 13, 15, 17, 21, 23 (coil, hold, snap, strike, hit hold, recover), Bezier-interpolated. Tracking dumps shoulder/elbow/wrist/tip per frame. `swing_compare.py` overlays the render on a dimmed copy of the still with the tip arc.

### Arm travel versus the 2D warp (480x640 px)

Warp = `DEFAULT_ARM_WARP_KEYS` in `fx_over_idle.py` applied to the tip from `load_arm_geometry`; Blender values scaled by 480/864.

| | path length | extent (x, y) | max distance from rest |
| --- | --- | --- | --- |
| 2D warp tip (16 frames) | 112 px | 14 x 54 | 34 px |
| Blender tip (24 frames) | 768 px | 227 x 197 | 225 px |
| Blender wrist (24 frames) | 294 px | 96 x 76 | 96 px |

The Blender key angles (about 125 degrees total strike sweep over shoulder + elbow + wrist) are my guess at a full-body slash, not a calibrated value, so the 6.6x ratio mostly shows what a real arc looks like, not what the warp should be scaled to. The warp's roughly 25 degree rotation plus about 15 px translation only moves the tip about 34 px from rest.

### Verdict: could a Blender-posed reference drive better hand motion than the 2D warp?

Yes in principle, with caveats:

- It gives a physically consistent hand path (arm length preserved, wrist travels on an arc, blade stays rigid), including the depth-free wind-up and follow-through, which the capsule warp cannot make since it only rotates a rigid blob about the elbow and cannot lengthen/shorten or sweep across the body. The warp physically cannot reach the strike endpoint (`(416,548)` in the FX space) without tearing the sleeve and torso.
- But the reference only is a guide. To use it you still need the pixels of the hand and blade in each new pose: options (a) feed per-frame Blender silhouettes/depth/lines as ControlNet guides to the image-to-video or per-frame generator (the pose-guide route that already exists with `pose_from_bvh.py`); (b) hand-paint a few extra drawings (forearm + hand + dagger in 3 or 4 key poses) and use the track as in-betweening paths; (c) render the 3D dagger itself (this model) as an overlay prop and hide the original dagger, which needs inpainting of the original blade and hand-matched shading.
- What it would take: (1) real joint data for the full arm in 3D, ideally from the BVH / pose estimator rather than eyeballed 2D fractions with no depth (the current rig is in-plane only, so the slash has no foreshortening); (2) shoulder/torso counter-motion so the arm does not detach from the body (visible in the strip: at the coil and hit poses the upper arm and torso mismatch the painted sleeve); (3) a matching hand model with a grip pose; (4) an art pass for the overlay or a generator guided by these frames, then an owner pass.
- Cheap win today: use the Blender track as the source of the warp's per-frame (rot, dx, dy) keys instead of hand-tuned numbers, and have the warp swing bigger with a bigger `--swing-scale` (the tool already scales). A 225 px swing is beyond what the localized warp can feather, so expect the middle of the clip to need new drawn pixels.

### Honest critique

The rig is a stick arm with eyeballed joints, in-plane only, with a hand-tuned key table. The strip shows the arc reads clearly (coil up-left, sweep down across the chest, recover) but the pose at f13 to f17 puts the tip far into her torso region, a choice an animator would refine. It shows feasibility and gives measurable numbers; it is not production animation.

## Limits and notes

- Workbench engine ran headless without a display on this machine in a quick test (1.6 s), but it may touch the GPU through OpenGL; the shipped renders use Cycles CPU only.
- Freestyle outline thickness is in render px, so it does not scale with resolution.
- Nothing was added to `game/data/assets/manifest.json` or `game/art/ai-register.csv`; the glb/strips are hand-made content (no generator), ownership and registry placement are for the owner.

## Recommendations

1. Keep Blender in the toolbox for: prop silhouettes, motion tracks and pose guides; it runs headless on CPU in seconds.
2. Do not spend more time on this dagger unless a 3D overlay approach is wanted; if so add a cel ramp (Shader to RGB), a blade fuller and a proper grip shape first.
3. Next experiment worth doing: import the existing BVH (`pose_from_bvh.py`) onto a proper armature, attach this dagger, and export pose guides per frame to the generation pipeline.
4. Use Freestyle for outlines; avoid the inverted-hull route in Cycles.
