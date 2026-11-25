# Reference motions (`rp-motion@1`)

Keyframe data for the GPU-free reference-motion generator `pose_motion.py`
(T107). A motion is a handful of 2D joint poses on the OpenPose-18 body
model; the tool interpolates them into a per-frame skeleton PNG sequence
(ControlNet annotator colours on black), a flat silhouette variant, a GIF,
and a labelled contact strip. Pillow only, deterministic, no model runs.

## Files

- `upright-slash.json` / `upright-thrust.json` — **OWNER-REJECTED motion
  shapes** (sprint 20, 2026-11-22: "too awkward, don't read like an offensive
  or defensive move"). Kept only as format examples and for the start joints
  in their frame 0; **do not reuse these motions or render them into a
  guide**. Hand-placed keyframes are not the guide source; real mocap is
  (see below).
- `measured_cut-locked.joints.json` — the lock's OpenPose-18 joints
  (eyeballed, T107) as reusable data; the retarget-fit target for
  `pose_from_bvh.py`.
- Owner approval of the *motion shapes* is a prerequisite for any
  pose-guided generation: the owner reviews the strip/GIF previews, and the
  mocap source must come from a licensed origin (T111/T113 register).

## Format

```json
{
  "format": "rp-motion@1",
  "id": "upright-slash",
  "width": 480, "height": 640, "fps": 16, "frames": 65,
  "keyframes": [
    {"frame": 0, "easing": "ease_in_out", "joints": {"nose": [0.472, 0.178], "...": 18}},
    {"frame": 12, "easing": "ease_in_out", "joints": {"Rwr": [0.318, 0.218]}}
  ]
}
```

- Joints are `picture fractions` (0–1 from top-left) named `nose, neck, Rsho,
  Relb, Rwr, Lsho, Lelb, Lwr, Rhip, Rknee, Rank, Lhip, Lknee, Lank, Leye,
  Reye, Lear, Rear` (image-left = her right, as in the source still).
- The first keyframe (must be frame 0) defines all 18 joints; later
  keyframes may override a subset — unlisted joints keep the previous value.
- `easing` applies to the segment starting at that keyframe: `linear`,
  `ease_in`, `ease_out`, `ease_in_out`.
- Render: `python3 pose_motion.py clips/motions/upright-slash.json \
  --out-dir temp/renders/clips/motions/upright-slash`

## Limits (by design)

- The dagger is not a joint; it rides the right forearm line. Blade length
  and grip must be pinned by the prompt or an FLF end still — skeletons
  cannot encode rigid props (see `docs/planning/wan22-motion-guide-options.md`).
- Head/hands/feet are single points; the silhouette approximates body mass.
- Joints are eyeballed from the lock, not extracted by a pose estimator.

## How a pose video reaches the runner (planned, not wired)

Cursor's T108 adds the plan/runner slot (`"control_video": path`). The
intended route, per the T106 options doc, is **Wan 2.2 14B Fun Control**
(`Wan22FunControlToVideo`, core node in ComfyUI 0.43.x, no custom nodes):
`ref_image` = the locked start still, `control_video` = the skeleton
sequence from this tool (or the silhouette variant for a mask-style
control). Frame 0 is guided, not pixel-clamped, so it should be checked
against the lock (frame-0 LAB drift). Nothing here runs a model; this tool
only manufactures the reference inputs.

## BVH mocap route (the guide source after the sprint-20 rejection)

`pose_from_bvh.py` (same directory) converts a `.bvh` clip (Blender
headless) into the same skeleton/silhouette outputs: it maps the BVH
skeleton to OpenPose-18, projects it with an orthographic front camera,
**retarget-fits** frame 0 to `measured_cut-locked.joints.json` (uniform
scale + offset, both facings tried), and resamples to the take's frame
count. Use it with a licensed mocap clip (T111 recommends the CMU
database; the source must be registered per T113) rather than authoring
keyframes by hand.
