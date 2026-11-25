# Arm track (Blender motion route): 3D-derived arm-chain tracks for the 2D skinned-arm warp

**Date:** 2026-11-24. **Author:** Claude. **Status:** tracks generated and validated; the 2D consumer (`arm_skin_warp.py`) is built by another agent.

## Why
The 2D hand warp moves the blade tip about 34 px; a 3D swing moves it about 225 px; the owner rejected a clip because the hand moved without the arm. The track moves shoulder, elbow, wrist and held-item tip as one connected chain.

## How it works
`pipeline/src/assets/animation/blender/arm_track.py` (Blender 5.3, CPU, headless):

```bash
CUDA_VISIBLE_DEVICES= blender -b --python pipeline/src/assets/animation/blender/arm_track.py -- --character all \
  --out-dir game/tools/art/comfyui/clips/motions/arm-tracks
python3 pipeline/src/assets/animation/arm_track_check.py game/tools/art/comfyui/clips/motions/arm-tracks/*.json \
  --strip game/art/concepts/cards/arm-track-strips/<character>.png     # one track per --strip run
cd game/test/tools && python3 -m unittest discover -s . -p 'test_arm_track.py'
```

- Armature of three connected bones (upper arm, forearm, held item). Lengths are constant in 3D and equal the rest 2D lengths; the hand cannot detach.
- Rest pose is planar (depth 0) and placed on the 2D joints in idle-frame pixels, viewed by an orthographic camera (px = X, y = -Z, depth = world Y, + away from camera). The script asserts rest projects within 0.05 px of the lock joints.
- Elbow: single hinge with a Limit Rotation constraint, so it only bends one way (0..150 deg of bend). Wrist: hinge limited to +-45 deg, twist locked. Shoulder: free 3D rotation (in-plane, pitch, yaw, clamped to 100/70/60 deg), so foreshortening is real.
- Torso: the armature is parented to an Empty at the spine pivot; a counter-yaw of 3 to 6 deg and a 2 to 4 px lean are keyed. The shoulder is pinned to the torso, so it moves at most 3.7 px.
- 16 frames at 16 fps: anticipation f0-4, fast slash to impact (f7, f8 for advance), follow-through peak 2 frames later, recovery to f15 == rest (loops with the idle). Key values per character are in `MOTION` and are interpolated with a monotone cubic.

## Rest geometry per character (idle-frame px)
- measured-cut (480x640): elbow, wrist, tip use the same derivation as `fx_over_idle.load_arm_geometry`; shoulder (190,128) read off the idle frame. Segment lengths 28.8 / 38.3 / 63.4.
- strike (480x848): lock joints are for a 720x1280 still and sit about 35 px off the glove, so (as `STRIKE_RIG` does) elbow (62,250), wrist (78,150), tip (345,0) are the eyeballed idle-frame points; shoulder (140,258) read off the idle frame (lock Rsho would be 55 px too low). Lengths 78.4 / 101.3 / 306.2 (katana).
- advance (480x640): lock Rsho/Relb/Rwr x (480,640); tip = sword point eyeballed on the lock (0.010, 0.909). Lengths 91.0 / 89.3 / 290.1.
- block (480x640): lock joints; tip = shield outer-face centre eyeballed (0.080, 0.500). Lengths 71.1 / 64.4 / 110.0.

## Format
`rp-arm-track@1`, exactly as specified: `character, fps, size, rest{sho,elb,wr,tip}, frames[16]{sho,elb,wr,tip,depth{...}}`, pixels with y down. Files: `game/tools/art/comfyui/clips/motions/arm-tracks/<character>.arm-track.json`.

## Numbers (px, idle-frame space)
| character | tip travel from rest | tip path (16 f) | tip extent x,y | max tip speed /frame | wrist travel | min foreshortening (segment) |
| --- | --- | --- | --- | --- | --- | --- |
| measured-cut | 167 | 604 | 168 x 173 | 109 | 72 | 0.86 (wrist-tip) |
| strike | 187 | 489 | 113 x 206 | 62 | 63 | 0.93 (shoulder-elbow) |
| advance | 246 | 663 | 317 x 64 | 91 | 65 | 0.97 (wrist-tip) |
| block | 184 | 644 | 225 x 188 | 113 | 84 | 0.98 (wrist-tip) |

Frame 15 equals rest (0.0 px error) for every joint. Validator: format, 16 frames, finite numbers, frame 15 within 6 px of rest, tip speed <= 120 px/frame, 3D lengths within 1.5 px of rest.

## Looked at (contact strips in `game/art/concepts/cards/arm-track-strips/`)
Stick figure over idle frame 0 (measured-cut, strike) or the lock still (advance, block), rest in green, tip arc in yellow. measured-cut: the blade winds up and back over the shoulder, then cuts down across the torso; the arm folds in toward the body at follow-through. strike: the katana lifts slightly then sweeps down-right in a wide arc, with the elbow/forearm following. advance and block read as plausible pendulum-like arcs; the hand stays on the forearm in every frame.

## Honest limits
- Rest bone lengths are the eyeballed 2D lengths, so measured-cut has a 29 px upper arm (the arm points at the camera in the art; true 3D arm length is longer). The tip motion is mostly blade and wrist lever.
- Motion keys are hand-set guesses of a plausible slash, not mocap and not calibrated; the sword tips of advance and strike sweep far beyond the frame edge neighbourhood (advance wind-up goes about 70 px off the left edge, strike's rest tip already sits on the top edge) and the 2D side must clip or pick a smaller `gain`.
- The blade is a single rigid bone; the track says nothing about hand pose, sleeve or cloth. Depth is only used for foreshortening, not for occlusion order (the arm passing behind or in front of the torso is for the 2D tool to decide from `depth`).
- Orthographic: foreshortening only shrinks 2D lengths; no perspective scaling of the hand.
- advance and block rest geometry for the held item is eyeballed from the lock stills (no idle clip checked for those two).
- Tip speed of the fast slash is near 110 px/frame for measured-cut and block; the validator cap is 120.

## measured-cut revision (skin2)
Owner found the skin1 swing "very off". The old keys folded the whole arm across the torso (tip travel
about 240 px, forearm sweep about 85 deg, shoulder a = -52 deg, f4 -> f5 snap from a raised blade to
down). New MOTION (shoulder a +8/-16/-20 deg, elbow +20/-12/-12 deg (the hinge cannot straighten past
its 12 deg rest bend), wrist +12/-28/-32 deg, pitch/yaw a few degrees, ease-in key `pre` at f2): the
forearm-and-wrist-led swing has tip travel 105 px (peak), forearm sweep about 55 deg, max tip speed 67
px/frame (was 109), upper arm stays 29 px long, shoulder moves < 3 px, f0 and f15 equal rest. The rest
tip is now (66,183), the drawn dagger point. Other characters are untouched.
