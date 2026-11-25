# M5: vacated-region ghost residue (`clip_ghost.py`)

Own code, CPU only (numpy, Pillow, ffmpeg). Design source: Q12 section 3 (C2),
4.2, 6, 7 row M5 (`research/anime-stitcher-extractor/round-2-research-claude-q12.md`).
Run:

```
python3 pipeline/src/assets/videos/clip_ghost.py CLIP.ogv \
  --joints pipeline/data/comfyui/clips/motions/<char>-locked.joints.json \
  [--track pipeline/data/comfyui/clips/motions/arm-tracks/<char>.arm-track.json] \
  [--json out.json] [--debug-strip out.png]
```

Tests: `cd game/test/tools && python3 -m unittest discover -s . -p 'test_clip_ghost.py'`
(9 synthetic tests, also in the `comfy-check` recipe).

## 1. Method as built

1. Arm geometry. With `--track`, the posed arm per frame is three capsules
   (upper arm, forearm, hand+blade; radii 0.042 / 0.032 / 0.020 x frame width,
   from `arm_skin_warp.DEFAULT_RADII_FRAC`) and the frame-0 arm is the track's
   rest pose. Without a track the frame-0 arm is the Rsho-Relb-Rwr capsule
   chain from the joints file, and the posed arm is change detection (pixels
   within 60 px of the rest arm that differ by more than dE 40 from both the
   first and the last frame).
2. Applicability gate. Track mode: the tip must travel at least 0.08 x frame
   width. Joints mode: at least 20 % of the rest-arm region must change (dE > 40)
   against frame 0 at some frame. Otherwise nothing is vacated and the result is
   `ok`, `applicable: false` (this is what every idle takes get: "near zero" is
   really "not applicable").
3. Vacated regions. Start: arm(frame 0) minus dilated arm(f). End: arm at the
   frame of maximum displacement, minus dilated arm(f), minus the dilated rest
   arm (the pose the arm is about to reach or has just left). Regions under 150
   px in a frame are not scored.
4. Background estimate per pixel: among the frames where the pixel is outside
   the dilated posed arm, the observation at the 80th percentile of distance
   from the frame-0 colour (the frames that look least like the arm). The
   brief asked for the temporal median; I first built that and it absorbed a
   ghost that covers most frames (known failure, section 5), so the pick is
   biased toward the most-vacated observation. A clean clip is unaffected
   (every observation is the background).
5. Per frame and region, inside V: residual dE vs background (CIE76, median,
   p95), edge excess (Sobel of frame minus Sobel of background), shape IoU
   (residual map vs the frame-0 arm silhouette = region pixels that differ from
   the background by dE > 25), translucency fraction (V silhouette pixels lying
   on the segment background -> frame-0 arm colour: retention 0.15..0.85, off-line
   distance < 5 dE), plus two additions made while calibrating: `arm_like`
   (V pixels within dE 6 of an arm-distinctive colour, i.e. an arm colour no
   pixel of the surrounding ring has) and `shape_score` = IoU x min(1, residual
   share / 0.25).
6. Per-frame ghost score = max(blend fraction x shape gate, arm_like, shape_score).
   Flag (status `check`) when the score exceeds 0.20 on at least 2 frames of a
   region (or one frame and the region p95 above 0.20). Edge energy is reported as
   a note only: it fires on every clip, including clean ones.

Output JSON (`rp-clip-ghost@1`): per-frame values, summary (max, p95, frame of
max, per region), `flags` with reason string and frame numbers, `notes`,
`status`, `applicable`, `excursion`, and the thresholds used.

## 2. Thresholds and their basis

All are named constants at the top of `clip_ghost.py`. Calibration source is the
set below (about 25 clips, 2 labelled ghosts), so every one is provisional.

| Constant | Value | Basis |
| --- | --- | --- |
| `RESIDUAL_DE` | 7 | residual of a clean inpainted vacate stays under it in the mutation base |
| `ARM_BG_DE` | 25 | blend line only defined when the arm differs clearly from the background; 15 gave blend noise on the clean base |
| `BLEND_PERP_DE`, `BLEND_LO/HI` | 5, 0.15..0.85 | exact 25 % / 50 % injections sit on the line; 8 and 0.10 made the clean base score 0.35 |
| `SCORE_CHECK` | 0.20 | clean mutation bases read 0.152 and 0.009; injected ghosts read 0.42 to 1.0; real swing clips 0.18 to 0.79 |
| `MIN_EXCURSION_FRAC` | 0.08 | idle takes with the tip nominally at rest; track swings are 0.22 to 0.51 of width |
| `MIN_MOVED_FRAC` | 0.20 | idle takes 0.02 to 0.16, swing clips 0.20 to 0.31 (tight; see failure modes) |
| `BG_QUANTILE` | 0.8 | chosen on the synthetic leftover test and the mutation set, not on owner labels |
| `PAL_*`, `RES_FRAC_FULL`, `IOU_FLAG` | see file | set by eye on the mutation set |

## 3. Clips run (track mode, 100 % of frames)

Owner verdicts from `verdicts.jsonl` (read-only, latest per path). "Flag" = status
`check`. Score = max per-frame ghost score (start / end region maxima in brackets).

| Clip | Owner verdict and note | M5 | Agreement |
| --- | --- | --- | --- |
| measured-cut attack-skin seed7 | reject: first/last frames good, in between an "electro-magnetic field blur with the arm's shape" where the arm was and will end, 2 arms | check 0.61 (0.24 / 0.61); end region flagged on 13 frames | yes (known ghost) |
| measured-cut attack-skin2 seed7 | reject: "exact same issue of the ghost arm", elbow dislocates | check 0.70 (0.57 / 0.70) | yes (ghost confirmed by owner) |
| measured-cut attack-warp3 seed7 | reject: hand floats, appears cut off | check 0.73 (0.73 / 0.65) | flags, but for a different cause (see below) |
| measured-cut attack-warp3 x1p5 | none | check 0.77 | n/a |
| measured-cut attack-fx seed7 | reject: hand does not move with the swing | check 0.65 | flags (arm stays in place) |
| measured-cut attack-warp seed7 | maybe: hand moves far less than the VFX | check 0.77 | flags (arm stays in place) |
| measured-cut attack-warp2 x1 / x2 / x2p5 | x2 maybe (earlier keep, relabelled maybe); x1, x2p5 none | check 0.77 / 0.79 / 0.79 | n/a |
| strike attack-skin seed5 | none | check 0.58 (end 0.58, start 0.03) | no label |
| strike attack-skin2 seed5 | none | check 0.51 (end 0.51) | no label |
| strike attack-warp3 seed7 | none | check 0.27 (2 start frames, 1 end) | no label |
| advance warp / warp2 x2 / warp3 seed11 | none | check 0.37 / 0.43 / 0.39 (start only) | no label |
| block warp / warp2 x2 seed42 | none | ok 0.18 / check 0.21 (2 frames) | no label |
| measured-cut blade-ready idle-alert seed7 fast | keep: "We finally have a winner!" | n/a, `ok` (joints mode, excursion 0.154) | consistent |
| measured-cut idle-alert seed23, idle-breeze seed7 | reject (not for ghosts) | n/a, `ok` | no signal expected |
| strike blade-guard idle-alert / idle-breeze seeds 5, 7, 23 | seed-5 takes in the owner-kept strike montages | n/a, `ok` (excursions 0.02 to 0.06) | consistent |
| advance cloak-guard idle-alert seed7, idle-breeze seed11 | none | n/a, `ok` | consistent |

Read this honestly:

- Both labelled ghosts (skin, skin2) are flagged and every idle take is `ok`.
  That is 2 positives and 11 idle negatives, but the idles are negatives by the
  applicability gate (nothing vacated), not by the score, so they prove the gate
  and not the discrimination.
- There is NO labelled clean swing clip. Every full-swing clip in the set
  flags, including ones the owner rejected for other reasons (warp, fx: the arm
  never leaves its rest position, so the vacated region still contains the arm,
  which M5 reads as residue). So the table cannot show that M5 separates "ghost"
  from "clean swing"; it shows it separates "swing clip" from "no swing".
- strike and advance skin/warp clips have no verdicts. Their flags are
  unvalidated; strike skin and skin2 flag only through the end region.
- Running an idle take with a track (contract mismatch, the track says the arm
  moved but the clip shows it still) reads 0.56 to 0.74 `check`, correctly: the
  arm is still in the "vacated" region.
- Without `--track` (joints only) the same clips read similarly (skin2 0.58,
  warp2 x1 0.59, warp3 x1p5 0.64) and strike/advance clips are judged not
  applicable because the eyeballed joints and change detection do not see an
  excursion. The fallback is weaker; use tracks.
- A before/after check: removing the vacated-region content from skin2 by
  static inpainting (the mutation base below) drops the score from 0.70 to 0.15
  (strike skin2: 0.51 to 0.01). That is consistent with M5 measuring the
  ghost content, but the inpainting also removes hair and body pixels that the
  end region legitimately overlaps, so part of the 0.70 may be that overlap.

## 4. Mutation tests

Bases: skin2 clips with the vacated regions (start and end regions, every
frame) replaced by one static inpainted background patch (diffusion fill of
the frame-15 context). Visual check done on the 100 % crops. Ghost = alpha blend
of the frame-0 arm region into V; "4 fr" = frames 5 to 8 only, "all" = frames
2 to 13; "shift" = the copy offset 8 px right, 5 px down. Score = max per-frame
ghost score, flag threshold 0.20.

| Mutation | measured-cut base | strike base |
| --- | --- | --- |
| none (clean inpaint) | ok 0.152 | ok 0.009 |
| hair sweep, 3 frames (5 dark 3 px strands through V) | ok 0.152 | ok 0.045 |
| hair sweep, all frames | ok 0.175 | ok 0.078 |
| ghost 10 %, 4 fr, no shift / shift | ok 0.152 / ok 0.152 | ok 0.034 / ok 0.009 |
| ghost 25 %, 4 fr, no shift | check 1.00 | check 1.00 |
| ghost 25 %, 4 fr, shift | check 0.42 | ok 0.035 |
| ghost 50 %, 4 fr, no shift | check 1.00 | check 1.00 |
| ghost 50 %, 4 fr, shift | check 0.69 | check 0.46 |
| ghost 10 / 25 / 50 %, all frames, no shift | ok 0.15 / ok 0.15 / ok 0.15 | ok 0.00 / 0.08 / 0.16 |
| ghost 25 % / 50 %, all frames, shift | ok 0.19 / check 0.37 | ok 0.01 / ok 0.04 |

Margins: clean base to threshold 0.05 (measured-cut) and 0.19 (strike);
unshifted 25 % and 50 % ghosts in a few frames are detected with a wide margin;
hair sweeps stay under the threshold (shape gate and residual share).

Failures shown by the mutations, not hidden:

- 10 % ghosts are not detected (residual below dE 7), at any frame count.
- Ghosts present in every non-arm frame (`all`) are not detected unshifted. The
  background has no clean observation to pick, so the ghost becomes the
  background. The skin clips probably sit partly in this regime; their flags
  come from the end region and from the frames where the posed arm moves.
- Shifted 25 % ghosts are found on one base and missed on the other.
- The measured-cut clean base reads 0.152 (threshold 0.20): the threshold has
  little headroom on that character.

## 5. Failure modes and limits

1. A ghost that is constant across all frames is absorbed into the background
   estimate (above). The reference-free cues (arm-distinctive colours, shape)
   only partly cover for it; arm colours that also occur in the background
   (jacket orange vs the tan window) are not "arm-distinctive" and are lost.
2. The end region is the pose at maximum displacement. It overlaps hair and
   body, so legitimate hair or cloth there raises the end score (strike
   skin and skin2 flag on it alone, without a label).
3. A clip where the arm never leaves its place (warp, fx) is flagged for
   "residue" that is really the arm. The flag reason says ghost residue; the
   cause needs a person (or M-arm-presence).
4. The joints are eyeballed and the capsules approximate the arm; the track is
   exact only if `arm_skin_warp` used the same track and the clip size matches
   (it is scaled by the track's declared size).
5. The no-track fallback cannot separate a ghost from a real posed arm that
   overlaps the rest region and found no excursion on strike/advance clips.
6. Applicability gating hides idles with real hand motion near the rest region
   (the winner idle changed 15 % of the region, the gate is at 20 %).
7. Sample size: 2 labelled ghosts, 0 labelled clean swings. Thresholds are
   provisional and should be re-fit when the owner labels the strike/advance
   takes or a clean swing exists.
