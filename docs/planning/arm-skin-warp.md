# Skinned-arm warp (arm_skin_warp.py)

Owner approved the "Blender motion route" after rejecting measured-cut warp3 ("the hand
moves without the arm, so for a moment it appears her hand has been cut off and is
floating"). `game/tools/art/arm_skin_warp.py` moves the whole chain (shoulder, upper arm,
forearm, hand, held blade) as one skinned piece, driven by a joint track. CPU only
(NumPy + Pillow + ffmpeg). Nothing here is a verdict: the owner decides.

## Inputs

- Idle `.ogv` (the kept idle, loop version when one exists).
- Track `rp-arm-track@1` (`game/tools/art/comfyui/clips/motions/arm-tracks/<character>.arm-track.json`):
  `rest` and 16 `frames`, joints `sho elb wr tip` in idle-frame pixels, y down. Optional
  `radii` {upper, fore, blade} in pixels.
- Lock joints file (`rp-still-joints@1`); only `neck`, `Rhip`, `Lhip` are used (torso pin).

```
python3 game/tools/art/arm_skin_warp.py LOOP.ogv --track T.json --joints J.json --out OUT.ogv \
    [--fx] [--fx-scale 0.5] [--debug-bones] [--radii upper=20,fore=16,blade=17] [--no-matte]
```

Output frames = min(input frames, track frames) (16 for the attack clips). `--debug-bones`
writes `OUT.bones.png`: three poses, each as image with bones (grey = rest, red = upper arm,
green = forearm/blade) next to the weight map (R upper, G forearm+blade, B body).

## Method

1. Bones: `upper_arm` (sho->elb), `forearm_hand_blade` (elb->tip; wrist, hand and blade ride
   it), `body` (identity). Each moving bone is the similarity (rotation, uniform scale clamped
   0.6..1.6, shift) taking its rest segment onto the posed one, so the tip lands exactly on
   the track tip.
2. Weights at the destination pixel from normalised distance to the POSED capsules
   (radius defaults 4.2 / 3.2 / 2.0 % of frame width), cosine falloff to 0 at 2x radius.
   Upper-arm weight is faded to 0 at the shoulder joint (smoothstep over 0.4..2 r) and on the
   torso side of the shoulder (toward the neck), so displacement is 0 at the shoulder and
   continuous around it: no tear. The forearm is NOT torso-pinned (an earlier version pinned
   it too and the blade vanished when it swung across the chest). Body weight = 1 - max(arm),
   weights are cubed and normalised, so the elbow blends 50/50 and the sleeve edge follows
   the upper arm.
3. Inverse skinning: source = sum_b w_b * M_b^-1(p), bilinear sample. This is the per-pixel
   limit of a dense mesh (no mesh rasteriser needed; no holes).
4. Two layers. Body layer: the idle frame with the rest-pose arm region (capsules at 1.5 r,
   limited to a dilated colour matte) replaced by mirrored-neighbour fill: each pixel is
   reflected across the nearest capsule edge, again if it lands still inside; only pixels of
   the same frame are used. Arm layer: arm pixels skinned, alpha = rest alpha (capsule at
   1.15 r x colour matte, shoulder-faded) sampled at the source point and gated by the arm
   bone weights, composited on top with soft edges. A frame whose pose equals rest within
   0.05 px is passed through untouched.
5. Colour matte: colours sampled along the rest bone axes (skin, sleeve, cuff, steel, grip)
   define what counts as arm outside the inner 0.45 r core, so window grid and hair beside
   the arm are not dragged along.
6. `--fx`: PNG overlays from `measured_cut-rig/fx/` at frames 5..8 (smear 1-3, impact flash),
   resized to the clip, scaled about their alpha centroid by `--fx-scale` (default 0.5), and
   shifted by (tip_t - tip_rest) so they ride the track's tip path.

## Tests

`game/tests/tools/test_arm_skin_warp.py` (synthetic idle with a drawn arm, synthetic track):
rest pose gives mean abs diff < 1.0 (run with a sub-pixel nudge so the real path executes);
35 degree forearm rotation puts the tip dot within 2 px of the expected point; shoulder
patch unchanged; old tip location no longer shows the arm; no NaN; CLI path on a 16-frame
ffmpeg-made Theora clip returns 16 frames and writes the bones PNG; FX anchor and scale
within 2 px. Run: `cd game/tests/tools && python3 -m unittest discover -s . -p 'test_arm_skin_warp.py'`.

## Renders and honest flaws

Crops sheets: `game/art/concepts/cards/measured-cut-skin-over-idle.crops.png`,
`game/art/concepts/cards/strike-skin-over-idle.crops.png` (100% crops, frame labels).
Clips (temp, untracked): `temp/renders/clips/measured-cut/measured-cut_attack-skin_idle-alert_seed7.ogv`,
`temp/renders/clips/strike/strike_attack-skin_idle-alert_seed5.ogv` (strike rendered with
`--radii upper=20,fore=16,blade=17`).

measured-cut (default radii, idle `..._seed7_fast.ogv`, no loop file exists):
- Reads as one limb: sleeve, cuff, hand and dagger travel together f01..f14; the hand is never
  detached from a sleeve. No tear at the shoulder.
- f07..f12: the vacated area behind the arm is filled by mirrored hair, which shows as a dark
  chunky hair mass with hard straight edges and a few cut strands (worst f08..f10). The
  upper-arm sleeve leaves a faint orange ghost near the shoulder (f08..f11).
- f08..f12: the dagger tip looks tinted orange in places (the matte lets sleeve and shoji
  colours through at the blade's edge).
- Hair and ponytail near the arm are disturbed (dragged strands) f06..f12; torso untouched.
- The track puts the dagger swinging down in front of the skirt and hips (f07..f13).

strike (katana, track rest axis wr->tip is about 20 px off the real blade, so a larger blade
radius is needed):
- Glove, forearm and katana move together, but the swung blade drags a flat black slab of sky
  (the dark sky passes the colour matte) over the hair crest, with sharp edges, f08..f12.
  A red hair wedge of mirrored fill sits above the head at f08..f12. This is the clearly
  visible artefact in this clip.
- The katana is longer than the frame allows: only existing pixels move, the part beyond the
  frame edge in the idle is not invented.
- With default radii the blade is clipped to a thin dark line at f08..f10; hence the override.

General limits: masks are static in rest coordinates while the idle itself drifts; the matte
is a colour key, so dark hair beside a dark grip or blade is ambiguous; mirror fill duplicates
nearby pixels symmetrically, never new content.

## Ghost arm (skin2): cause and fix

Owner verdict on skin1 (measured-cut): first and last frames good, the middle "very off", and an
arm-shaped electro-magnetic blur stays where the arm was, so she seems to have two arms.

Causes found (all in the soft-alpha design, measured on the frames, not guessed):
1. The vacate mask was a wide soft capsule (1.0 to 1.5 r cosine ramp x dilated matte), so inside the
   ramp the output kept `1 - v` of the ORIGINAL arm pixels: a translucent arm-shaped residue.
2. The arm layer alpha was also soft (capsule edge x matte) and gated by the arm-bone weights; where
   the weights handed back to the body near the shoulder the half-faded fill leaked through as an
   orange hexagon haze over the sleeve.
3. The colour matte used ONE palette for the whole arm. Steel reflects the orange shoji and the sleeve
   is orange, so the blade capsule dragged shoji and hair along (orange block at the dagger point,
   dark hair slab under the hand).
4. The track's rest dagger tip sat ~7 px below and ~9 px short of the drawn point, so the real point
   stayed outside the vacated area and was left behind as a second blade tip (f9..f11).

Fixes (arm_skin_warp.py):
- Hard masks. `_hard_arm`: binary (upper capsule 1.15 r OR forearm capsule 1.0 r, AND colour matte)
  plus a geometric tapering blade strip with no colour key (`_blade_mask`, 0.8 r_blade half-width at
  the guard, 60 % at the tip, 4 px past the track tip). Arm alpha = that mask with a 1 px feather and
  no dilation (no background fringe travels with the arm); vacate = the same mask grown 3 px, 1 px
  feather, so no old arm pixel (outline, anti-alias fringe) survives.
- Arm composite gate is steep, `smoothstep((wu+wf - 0.30)/0.40)`, so a pixel the bones no longer
  cover shows pure fill. Near the pinned shoulder (source within 4 px of the pixel) the arm layer
  stays opaque and the vacate fades out (`shoulder_zone`, vacate off below shoulder gate 0.5): there
  displacement is ~0 and a half-faded fill would only add haze.
- Matte palettes are per segment (upper, forearm, blade; blade samples only the axis and skips the
  tapering tip). Mirror fill reflects across the capsule at 1.3 r (`REFLECT`).
- The track's rest tip for measured-cut is now (66, 183) (read off a 5x crop), see arm-track.md.

Numeric check (measured-cut, 16 frames; mean abs diff between the output and the same-frame
vacated-layer-only render `mirror_fill(idle)` over the old arm footprint, vacate > 0.5, excluding
pixels within 1.25 r of the posed capsules, i.e. only pixels where no arm should be):
old code on the new track f3..f13: 0.5 to 2.8 (peak 2.75 at f5, 2.44 at f2);
new code f1..f14: 0.00 to 0.54 (f3 0.16, f5 0.53, f8 0.43, f9 0.54, f13 0.54), f14 0.00.
The end of the swing (f13, f14, arm returning) is covered by the same check; f15 is the untouched
idle (re-encode loss only, mean diff 1.6 against the decoded idle). Regression tests:
`test_no_translucent_arm_residue_in_old_footprint` (synthetic, < 1.0) and
`test_vacate_covers_arm_alpha_and_is_hard`.

Remaining flaws (looked at 100% crops f3..f13): the fill under the old forearm is mirrored hair and
shoji with a straight seam where the two reflections meet along the axis (hard diagonal hair edge,
f7..f10); a faint dotted light line follows the edge of the moved dark hair patch under the hand
(f8..f10); a bright orange blob of mirrored wood at the old dagger point at f5; the hair patch under
the hand travels with the arm (it passes the matte, dark like the glove). Strike (katana, rest axis
~20 px off the drawn blade) is NOT fixed: the old katana stays visible next to the swung one and a
black slab still crosses the hair f08..f10, so its track needs a hand-measured rest axis first.
