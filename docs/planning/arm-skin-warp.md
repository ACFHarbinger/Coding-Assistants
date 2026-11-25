# Skinned-arm warp (arm_skin_warp.py)

Owner approved the "Blender motion route" after rejecting measured-cut warp3 ("the hand
moves without the arm, so for a moment it appears her hand has been cut off and is
floating"). `pipeline/src/assets/animation/arm_skin_warp.py` moves the whole chain (shoulder, upper arm,
forearm, hand, held blade) as one skinned piece, driven by a joint track. CPU only
(NumPy + Pillow + ffmpeg). Nothing here is a verdict: the owner decides.

## Inputs

- Idle `.ogv` (the kept idle, loop version when one exists).
- Track `rp-arm-track@1` (`game/tools/art/comfyui/clips/motions/arm-tracks/<character>.arm-track.json`):
  `rest` and 16 `frames`, joints `sho elb wr tip` in idle-frame pixels, y down. Optional
  `radii` {upper, fore, blade} in pixels.
- Lock joints file (`rp-still-joints@1`); only `neck`, `Rhip`, `Lhip` are used (torso pin).

```
python3 pipeline/src/assets/animation/arm_skin_warp.py LOOP.ogv --track T.json --joints J.json --out OUT.ogv \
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

`pipeline/test/assets/test_arm_skin_warp.py` (synthetic idle with a drawn arm, synthetic track):
rest pose gives mean abs diff < 1.0 (run with a sub-pixel nudge so the real path executes);
35 degree forearm rotation puts the tip dot within 2 px of the expected point; shoulder
patch unchanged; old tip location no longer shows the arm; no NaN; CLI path on a 16-frame
ffmpeg-made Theora clip returns 16 frames and writes the bones PNG; FX anchor and scale
within 2 px. Run: `cd game/test/tools && python3 -m unittest discover -s . -p 'test_arm_skin_warp.py'`.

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

## skin3: using the metrics as live checks

Owner verdicts: skin "intermediate movement very off ... electro-magnetic field blur with the shape of her
arm where it was and where it ends, 2 arms"; skin2 (after a helper said the ghost was fixed) "exact same
issue of the ghost arm and unnatural arm movement (looks like her elbow dislocates)".

### What was wrong with the earlier self-check
The skin2 numeric check compared the output with `mirror_fill(idle)`, the pipeline's own vacated layer, over
the old footprint. That can only say "the arm layer is not translucent over my own fill"; it cannot say the
fill itself is a smear, nor that the footprint was the wrong shape. M5 (`clip_ghost.py`) and M4
(`clip_limb.py`) were built from the owner's notes and measure the output against other frames and against the
tracked arm; skin2 scores 0.70 and "check" on both. Lesson: validate against an independent reference, and
look at the frames.

### Root causes found by looking (frame crops, overlays of the old masks, per-frame diffs)
1. The idle is not still. Against its own frame 0 the whole frame differs by 4 (f1) to 15 (f15) mean abs
   levels and the arm region by 14 to 49 (video-model drift and shimmer, no loop file). Masks and fill were
   static in rest coordinates but sampled per frame, so the vacated "background" was a different picture every
   frame and the arm layer carried drifted hair and shoji.
2. The old hard mask (`_hard_arm`, overlay checked at 6x) contained the whole upper-arm sleeve blob and clipped
   the hand (fingers and lower cuff outside the 15 px forearm capsule). The sleeve was dragged by the upper-arm
   bone while the cuff was cut: this is the elbow "dislocation". The upper arm is only 29 px because the arm
   points at the camera, so a bone there just moves the jacket.
3. The mirrored fill reflects arm-adjacent pixels (hair, sleeve, shoji) across the capsule: at f6..f10 of skin2
   it produced a dark chunky hair mass, orange sleeve slivers and a straight seam where reflections met, i.e.
   an arm-shaped patch of the wrong content where the arm had been.
Not isolated: I did not separately measure how much each of 1 and 3 contributes to the blur the owner sees.

### Changes (arm_skin_warp.py `--bend`, `BendRig`)
- Upper arm and shoulder do not move. The forearm (sleeve stub, cuff, hand, blade) bends about the elbow with an
  axial smoothstep weight ramp (-20..+8 px along the forearm axis, so sleeve texture bends instead of tearing)
  and the hand/blade hinges about the wrist (-4..+4 px ramp). Inverse map evaluated at the destination, no
  blending of two bone transforms. The arm layer is limited to 28 px of the posed chain (the ramp slab folds
  far from the arm and put a stray blade pixel across the frame in a synthetic test).
- Hand-traced rest outline of cuff, hand and guard (`arm-masks/measured-cut.arm-mask.json`), blade strip
  without warm (shoji) pixels, sleeve stub colour-keyed; vacated footprint ignores the colour key and is grown 2 px.
- One frozen source frame (idle f0) for arm and plate in every frame: the idle's own motion can no longer leak
  residue. Cost: the body does not breathe or sway during the 16 frames; f15 equals f0 exactly (seamless loop
  into the idle start, but f15 is not the idle's own f15).
- Plate = exemplar (Criminisi) inpainting, numpy only: stub refilled from jacket texture, hand and blade
  footprint with sleeve-coloured sources forbidden, the far half of the blade by nearest same-column pixel (a
  wide search copied the dark wood bar into the lit strip).
- Motion pulled toward rest by `--gain 0.62` (`scale_track`, written to `arm-tracks/measured-cut-skin3.arm-track.json`;
  the Blender track is unchanged): tip travel 65 px (original track peak 105), forearm sweep about 19 deg,
  blade about 38 deg. Gain was picked partly by metric (see below), not by eye alone.

### Numbers (measured-cut, 16 frames, track mode)
| clip | M4 | ratio max | resid px max | lengths upper-fore / fore-hand | M5 | score (start / end) |
| --- | --- | --- | --- | --- | --- | --- |
| skin | check (f2) | 1.49 | 1.0 | 0.83-1.00 / 0.98-1.00 | check | 0.61 (0.24 / 0.61) |
| skin2 | check (f3-4) | 1.71 | 8.2 | 0.96-1.01 / 0.82-1.02 | check | 0.70 (0.57 / 0.70) |
| skin3 (gain 0.62) | ok | 1.53 | 1.4 | 1.00-1.00 / 0.86-1.00 | ok, applicable (excursion 0.135) | 0.03 (0.02 / 0.03) |

Gain sweep of the same renderer (M4 / M5): 0.55 ok / ok 0.05 (tip travel 58 px, under the 60 px target);
0.60 ok / ok 0.04; 0.62 ok / ok 0.03; 0.65 ok / check 0.32 (a brown fill smudge at the old blade tip, since
fixed, then M4 residual 6.4 px at f6, f12, f13); 0.70 check / check 0.34; 0.75 check 4.8 px / ok. M4 and M5 are
not monotonic in gain, which is a sign of their noise at this sample size; one M4/M5 pass at 0.62 is a thin
margin, not a guarantee.

### Eyes on every frame (100% crops, difference against idle f0, `measured-cut-skin3-over-idle.crops.png`)
Difference maps show change only inside the arm footprints and the posed arm: no field outside them, f15 identical
to f0. The forearm, cuff, hand and dagger move as one piece; the sleeve bends smoothly and the shoulder side does
not move (no dislocation seen f1-f14). Flaws I still see:
- f8-f13: the hair/shoji fill where the hand was has a serrated, stair-stepped upper edge (exemplar patches) and a
  small brown rectangle above the cuff; visible at 3x, subtle at 1x, but it is a fake patch.
- f3-f6: a faint dotted line along the lower blade edge where the old guard highlight was.
- Whole body is frozen for the 16 frames (design cost above); the owner may find that stiff.
- The idle's own motion is gone, and the Blender track still has a snap f4 -> f5 (blade back from raised to near rest
  in one frame); I did not change the timing.
M5 flagged a false positive on the way: at gain 0.65 the arm-distinctive palette (dark brown sleeve seams) matched the
brown shoji bar fill at the old tip, which was a real smudge (fixed), so there the metric was right.
Verdict: closer than skin/skin2 by eye and by both metrics, ghost and dislocation not visible to me, but not
declared a success: the owner's eye is the authority and the fill patch edge (f8-f13) is a known weakness.

## skin4: eased track (Claude, 2026-11-24)

Same renderer as skin3 (`--bend`, mask poly, gain 1.0 on an already gain-0.62 track). Only change: a 3-tap [0.25, 0.5, 0.25] smoothing of the elbow, wrist and tip joints over frames 3-8 (`arm-tracks/measured-cut-skin4.arm-track.json`) to soften the f4 to f5 snap. The stair-stepped fill edge (f8-f13) and the frozen body are NOT addressed. M4 ok (ratio max 1.49, residual 1.75 px), M5 ok (score 0.029). Both are advisory and passed skin3 too, which the owner rejected, so this is not a claim of success: the owner's eye decides. Clip: `temp/renders/clips/measured-cut/measured-cut_attack-skin4_idle-alert_seed7.ogv` (not committed).

## skin5: diffusion edge blend on the plate (Claude, 2026-11-24, #155)

Same track and renderer as skin4, plus `--plate-edge 6`: inside the vacated hole, within 6 px of its boundary, the exemplar fill is blended toward a harmonic (Laplace) fill that is exactly continuous with the surround (`harmonic_fill`, `boundary_depth` in `arm_skin_warp.py`), aimed at the stair-stepped seam seen at f8-f13 in skin3 and skin4. First try included the thin far-blade strip and smeared a horizontal streak across the shoji (the "electro-magnet" look the owner rejected), so that strip is excluded and keeps its column fill.

Metrics (advisory, both passed skin3 too, which the owner rejected): M4 ok (ratio max 1.49, residual 1.5 px), M5 ok (score 0.053 max). My own look at 2x crops (`temp/renders/clips/measured-cut/measured-cut-skin5-vs-skin4.crops.png`, skin4 top, skin5 bottom): the stepped seam is softer, but **a dark knot of the old guard remains beside the dagger at f9-f13 (in skin4 as well) and a lighter rectangular patch sits above the cuff at f9-f11.** The body is still frozen and the f4 to f5 snap is only eased by skin4's smoothing. Not a success claim; the owner's eye decides. Clip: `temp/renders/clips/measured-cut/measured-cut_attack-skin5_idle-alert_seed7.ogv` (not committed).
