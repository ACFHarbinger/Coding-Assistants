# Metric M4: hand-forearm coupling (limb rigidity)

**Date:** 2026-11-24. **Author:** Claude. **Status:** built, advisory only (not a gate). Our own code, numpy and Pillow only (no OpenCV, scipy or third-party metric packages are installed or used).
**Design source:** `docs/planning/research/anime-stitcher-extractor/round-2-research-claude-q12.md` (C1, section 4.2, M4). **Code:** `pipeline/src/assets/videos/clip_limb.py`, mutation harness `clip_limb_mutation.py`, tests `pipeline/test/assets/test_clip_limb.py`.

## What it is for
The owner rejected `measured-cut_attack-warp3_idle-alert_seed7.ogv`: "the hand moves without the arm, so for a moment it appears her hand has been cut off and is floating in the air", and earlier "elbow dislocated" and "arm too stiff". M4 asks only one question: do the hand points behave as part of the same limb as the forearm?

## Method as built
1. Frame 0: capsule masks around the upper arm, forearm and hand (hand = wrist extended along the forearm direction, at most half a forearm length). Geometry comes from `--arm-track` (rest pose in take pixels, preferred: the strike lock joints sit about 35 px off the glove) or `--joints` (`rp-still-joints@1`, Rsho/Relb/Rwr).
2. Seed 4 upper-arm, 8 forearm, 6 hand corners with a Shi-Tomasi detector run on a lightly blurred frame (so 1-3 px dust and star dots do not qualify, sleeve line crossings do), greedy minimum distance.
3. Pyramidal Lucas-Kanade in numpy (3 levels, 15x15 window), frame to frame; forward-backward check, a track dies for good above 1.5 px.
4. Per frame: (a) `ratio` = median displacement from frame 0 of hand points over median of the distal forearm points, denominator floored at 2 px; (b) centroid-to-centroid segment lengths upper-forearm and forearm-hand relative to frame 0; (c) fit a 2D similarity (scale clamped 0.7-1.4) to the forearm points, predict the hand points, allow a wrist hinge (rotation about the predicted wrist, clamped to 45 deg), take the residual in px (`conn_resid_px` = median; `conn_inside_frac` = fraction within 4 px). Frames with fewer than 2 live hand or forearm points are not judged.
5. Output: per-frame dict, summary (max and p95 of ratio and residual, min of inside fraction, min/max of the lengths), `flags` (reason plus frame range), `status` `ok|check`, thresholds. Flags also include "all hand tracks lost in one step while the forearm held" and "insufficient features seeded".

```
python3 pipeline/src/assets/videos/clip_limb.py CLIP.ogv --arm-track pipeline/data/comfyui/clips/motions/arm-tracks/measured-cut.arm-track.json --json out.json --debug-strip out.png
```

## Thresholds (named constants in `clip_limb.py`)
| constant | value | basis |
| --- | --- | --- |
| `RATIO_MAX` | 3.0 | Keeper `idle-alert_seed7_fast` ratio max 1.24; every measured-cut attack clip that is not detached 1.1-1.7 (one outlier 3.8, see table). Injected 12/24 px detach: 2.0-11. Design inference with a thin sample. |
| `CONN_RESID_MAX_PX` | 5.0 | Keeper max residual 0.9 px; rest of clean measured-cut idles 0.3-0.9; clean fast swings (warp2 x2) 2.4. Rejected warp3 reaches 6.8 for one frame. Chosen between 2.4 and 6.8, so the margin on warp3 is thin (1.4x). |
| `CONN_INSIDE_PX` / `CONN_INSIDE_MIN_FRAC` | 4 px / 0.5 | design |
| `LEN_RANGE` | 0.75-1.35 | keeper range 0.93-1.06 widened for foreshortening; arm-track says min foreshortening 0.86 for measured-cut |
| `RATIO_FLOOR_PX`, `RATIO_MIN_HAND_PX` | 2 / 4 | design: stop a still arm from exploding the ratio |
| `FB_MAX_PX` | 1.5 | design; 1.0 killed too many tracks on dark sleeves |
| `HINGE_MAX_DEG` | 45 | matches the wrist limit in `arm_track.py` |

These were set by looking at the same clips used for validation below, so the agreement figures are optimistic: there is no held-out set.

## Validation on real clips
Labels: last verdict per clip in `RoguePlay-Data/media/verdicts.jsonl` (read-only). Only one clip in the measured-cut and strike folders has an owner `keep` with a per-clip verdict: `measured-cut_blade-ready_idle-alert_seed7_fast.ogv`. The strike seed-5 idles are covered by the roster-strike montage keep, not per-clip verdicts, so they are listed as "no per-clip verdict". `loop.ogv` files are skipped. 53 clips run (measured-cut 33, strike 20), arm-track rest geometry for each character. Columns: ratio max, residual max (px), min connected fraction, segment-length range (upper-forearm / forearm-hand), hand/forearm max displacement px, flags.

| clip | owner verdict and note | status | ratio | resid px | inside | lengths | disp | flags | agrees |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mc_attack-fx_ia_s7.ogv | reject Her hand doesnt move with the swing animation | ok | 1.1 | 0.6 | 0.83 | 0.96-1.00 / 0.97-1.06 | 8/7 | - | recorded (expected low motion, not coupling) |
| mc_attack-skin2_ia_s7.ogv | reject Exact same issue of the ghost arm and unnatural arm movement (looks like her elb... | check | 1.7 | 8.2 | 0.00 | 0.96-1.01 / 0.82-1.02 | 29/19 | hand off forearm model f3-4; under 50% of hand points connected f3-4 | n/a (other failure) check |
| mc_attack-skin_ia_s7.ogv | reject The first and last frames are good, but the intermediate movement still looks ve... | check | 1.5 | 1.0 | 1.00 | 0.83-1.00 / 0.98-1.00 | 9/6 | all hand tracks lost in one step f2 | n/a (other failure) check |
| mc_attack-warp2_ia_s7_x1.ogv | (none)  | ok | 1.3 | 1.0 | 0.83 | 0.89-1.15 / 0.95-1.06 | 16/13 | - | no verdict |
| mc_attack-warp2_ia_s7_x2.ogv | maybe Same issue of the small hand movement compared to the VFX | ok | 1.4 | 2.4 | 0.80 | 0.83-1.33 / 0.94-1.06 | 31/27 | - | n/a (other failure) ok |
| mc_attack-warp2_ia_s7_x2p5.ogv | (none)  | check | 1.2 | 1.0 | 0.80 | 0.70-1.16 / 1.00-1.06 | 33/28 | upper-forearm segment length outsi f12-15 | no verdict |
| mc_attack-warp3_ia_s7.ogv | reject Ok, the hand movement is better in this, but the hand moves without the arm, so ... | check | 1.2 | 6.8 | 0.00 | 0.90-1.00 / 0.87-1.06 | 28/24 | hand off forearm model f4; under 50% of hand points connected f4 | agree |
| mc_attack-warp3_ia_s7_x1p5.ogv | (none)  | check | 1.3 | 20.9 | 0.00 | 0.90-1.15 / 0.95-1.23 | 23/21 | hand off forearm model f5-15; under 50% of hand points connected f5-15 | no verdict |
| mc_attack-warp_ia_s7.ogv | maybe This is better, but her hand still moves far less than the slash visual effects ... | ok | 1.3 | 1.0 | 0.83 | 0.89-1.15 / 0.95-1.06 | 16/13 | - | n/a (other failure) ok |
| mc_blade-ready_body_s7_fast.ogv | maybe This is better than the previous batch, but the motion still reads a bit awkward... | check | 1.2 | 9.3 | 0.00 | 0.91-1.00 / 0.49-1.12 | 70/78 | hand off forearm model f14-21; under 50% of hand points connected f13-21; forearm-hand segment length outsid f13-21 | n/a (other failure) check |
| mc_blade-ready_feint_s7_fast.ogv | reject It has the same issues as ready_body_seed7_fast, and it is made worse by the lac... | ok | 0.9 | 0.7 | 1.00 | 0.95-1.00 / 1.00-1.02 | 3/3 | - | n/a (other failure) ok |
| mc_blade-ready_fun-slash-v2_cmu-02_07-strike-easein_fun_s7_20step.ogv | reject THIS IT TERRIBLE! WTF IS GOING ON!?! Her face and body are all fucked up! | ok | 0.0 | 0.0 | 1.00 | 1.00-1.00 / 1.00-1.00 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_s23_fast.ogv | reject Very awkward starting position and the movement makes the character look like a ... | ok | 0.0 | 0.0 | 1.00 | 1.00-1.00 / 1.00-1.00 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_s7_20step.ogv | reject THIS IT TERRIBLE! WTF IS GOING ON!?! | ok | 0.0 | 0.0 | 1.00 | --- / 1.00-1.00 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_s7_fast.ogv | reject Very awkward starting position and the movement makes the character look like a ... | check | 0.0 | 21.3 | 0.00 | 1.00-1.00 / 1.00-1.79 | 0/19 | hand off forearm model f1; under 50% of hand points connected f1; forearm-hand segment length outsid f1 | n/a (other failure) check |
| mc_blade-ready_ia_s23_fast.ogv | reject  | ok | 0.1 | 0.7 | 1.00 | 0.99-1.00 / 0.99-1.03 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_ia_s7_20step.ogv | reject Arm movement too stiff and unatural | ok | 0.1 | 0.4 | 1.00 | 0.81-1.00 / 1.00-1.00 | 0/0 | - | MISS |
| mc_blade-ready_ia_s7_fast.ogv | keep We finally have a winner! | ok | 1.2 | 0.9 | 0.83 | 0.96-1.00 / 0.96-1.06 | 6/6 | - | agree |
| mc_blade-ready_idle-breath_s23_fast.ogv | maybe  | ok | 0.2 | 0.8 | 0.83 | 0.99-1.00 / 0.92-1.00 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_idle-breath_s7_fast.ogv | reject Basically a worse version than the other one, barely any movement at all | ok | 0.1 | 0.6 | 0.83 | 1.00-1.00 / 0.97-1.05 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_idle-breeze_s23_fast.ogv | reject  | ok | 0.1 | 0.3 | 1.00 | 0.99-1.00 / 1.00-1.03 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_idle-breeze_s7_fast.ogv | reject  | ok | 0.2 | 0.5 | 1.00 | 0.99-1.00 / 1.00-1.03 | 0/0 | - | n/a (other failure) ok |
| mc_blade-ready_lunge_s7_fast.ogv | reject This movement makes absolutely no sense, why is she squating??? She should attac... | ok | 1.0 | 2.5 | 0.67 | 0.98-1.01 / 0.98-1.15 | 81/81 | - | n/a (other failure) ok |
| mc_blade-ready_parry_s7_fast.ogv | reject The knife movement is awkward and a random new character spawns in and then walk... | ok | 1.2 | 1.4 | 1.00 | 0.89-1.00 / 0.89-1.00 | 8/7 | - | n/a (other failure) ok |
| mc_blade-ready_s7_fast.ogv | reject The arm movement and hand grip looks awkward | check | 1.1 | 9.0 | 0.00 | 0.91-1.63 / 0.68-1.21 | 68/62 | hand off forearm model f11-28; hand off forearm model f31; under 50% of hand points connected f8-29; under 50% of hand points connected f31; upper-forearm segment length outsi f16-30; forearm-hand segment length outsid f33-34 | n/a (other failure) check |
| mc_blade-ready_slash_s7_fast.ogv | reject Movement is still awkward and, worse than that, her arm contorts when swinging b... | ok | 1.0 | 1.7 | 0.75 | 0.82-1.00 / 1.00-1.12 | 11/11 | - | n/a (other failure) ok |
| mc_blade-ready_step-thrust-effort_s23_fast.ogv | reject Slightly less awkward movement than the other one, but still pretty awkward, as ... | check | 1.1 | 8.9 | 0.00 | 0.75-1.00 / 1.00-1.11 | 37/33 | hand off forearm model f6-7; under 50% of hand points connected f5-7 | n/a (other failure) check |
| mc_blade-ready_step-thrust-effort_s7_fast.ogv | reject Very awkward movement, she looks like she is taking a step back with the knife, ... | check | 1.2 | 4.9 | 0.20 | 0.72-1.00 / 0.78-1.04 | 49/46 | under 50% of hand points connected f5-6; under 50% of hand points connected f14-15; upper-forearm segment length outsi f3 | n/a (other failure) check |
| mc_blade-ready_step-thrust_s7_fast.ogv | maybe The best until now, it is dynamic and it looks like an offensive knife swinging ... | check | 1.0 | 5.2 | 0.40 | 1.00-1.34 / 0.82-1.00 | 14/14 | hand off forearm model f15; under 50% of hand points connected f14-15 | n/a (other failure) check |
| mc_proplock_s7_fast.ogv | reject The movement makes no sense, I have no idea what she is trying to do, and the kn... | check | 1.1 | 7.1 | 0.00 | 0.99-2.55 / 0.28-1.06 | 138/125 | hand off forearm model f21-22; hand off forearm model f25-32; under 50% of hand points connected f20-33; under 50% of hand points connected f41-44; under 50% of hand points connected f49-56; under 50% of hand points connected f59-64; upper-forearm segment length outsi f24-64; forearm-hand segment length outsid f24-64 | n/a (other failure) check |
| mc_tight_s7_fast.ogv | reject The movement makes no sense, I have no idea what she is trying to do, and the kn... | check | 1.2 | 10.0 | 0.20 | 0.97-2.64 / 0.07-1.01 | 141/128 | hand off forearm model f20; hand off forearm model f23-24; hand off forearm model f26-48; hand off forearm model f50-54; hand off forearm model f59-64; under 50% of hand points connected f18-48; upper-forearm segment length outsi f25-64; forearm-hand segment length outsid f26-64 | n/a (other failure) check |
| mc_v2_s23_fast.ogv | reject The hand grip looks solid in this one, but the arm movement still looks awkward ... | check | 1.2 | 10.4 | 0.00 | 0.85-1.00 / 0.42-1.01 | 69/57 | hand off forearm model f6-17; hand off forearm model f20-24; under 50% of hand points connected f4-17; under 50% of hand points connected f20-24; forearm-hand segment length outsid f5-24 | n/a (other failure) check |
| mc_v2_s7_20step.ogv | reject Worst of the batch, as it not only has the movement and grip awkwardness issues,... | check | 3.8 | 36.1 | 0.00 | --- / 0.92-1.16 | 36/39 | hand moves more than forearm f17-19; hand off forearm model f18-30; under 50% of hand points connected f18-22; under 50% of hand points connected f25-30 | n/a (other failure) check |
| mc_v2_s7_fast.ogv | reject The best of the batch, although it still has issues with the lack of dynamism, a... | check | 1.1 | 6.4 | 0.00 | 1.00-1.30 / 0.99-1.40 | 118/111 | hand off forearm model f21-47; under 50% of hand points connected f19-49; forearm-hand segment length outsid f44-47 | n/a (other failure) check |
| strike_attack-skin2_ia_s5.ogv | (none; seed5 = roster montage keep)  | check | 1.7 | 18.0 | 0.00 | 0.94-1.00 / 0.99-1.02 | 22/15 | hand off forearm model f2-4; under 50% of hand points connected f2-4 | n/a (other failure) check |
| strike_attack-skin_ia_s5.ogv | (none; seed5 = roster montage keep)  | check | 1.8 | 19.2 | 0.00 | 0.94-1.00 / 0.95-1.02 | 22/15 | hand off forearm model f2-4; under 50% of hand points connected f2-4 | n/a (other failure) check |
| strike_attack-warp3_ia_s7.ogv | (none)  | check | 1.1 | 9.0 | 0.00 | 1.00-1.09 / 0.99-1.01 | 13/13 | hand off forearm model f3-4; hand off forearm model f6; under 50% of hand points connected f3-4; under 50% of hand points connected f6 | no verdict |
| st_ia_s11_fast.ogv | (none)  | check | 2.9 | 34.1 | 0.00 | 1.00-1.07 / 0.94-1.11 | 16/16 | hand off forearm model f5-45; under 50% of hand points connected f4-45 | no verdict |
| st_ia_s13_fast.ogv | (none)  | check | 29.7 | 64.7 | 0.00 | 0.99-1.03 / 0.99-1.46 | 65/11 | hand moves more than forearm f18-64; hand off forearm model f14-64; under 50% of hand points connected f5-12; under 50% of hand points connected f14-64; forearm-hand segment length outsid f52-64 | no verdict |
| st_ia_s17_fast.ogv | (none)  | check | 1.2 | 26.0 | 0.00 | 1.00-1.05 / 1.00-1.03 | 18/16 | hand off forearm model f11-24; under 50% of hand points connected f11-24 | no verdict |
| st_ia_s23_fast.ogv | (none)  | check | 2.1 | 106.7 | 0.00 | 0.99-1.12 / 0.90-1.03 | 26/16 | hand off forearm model f2-64; under 50% of hand points connected f2-64 | no verdict |
| st_ia_s3_fast.ogv | (none)  | check | 2.0 | 7.1 | 0.00 | 1.00-1.04 / 1.00-1.06 | 10/9 | hand off forearm model f6-24; hand off forearm model f43-44; under 50% of hand points connected f5-25; under 50% of hand points connected f39-44 | no verdict |
| st_ia_s42_fast.ogv | (none)  | check | 3.0 | 10.6 | 0.00 | 0.99-1.05 / 0.97-1.26 | 17/13 | hand moves more than forearm f54; hand off forearm model f12-57; under 50% of hand points connected f10-57 | no verdict |
| st_ia_s5_fast.ogv | (none; seed5 = roster montage keep)  | check | 0.8 | 6.6 | 0.00 | 1.00-1.00 / 1.00-1.01 | 4/5 | hand off forearm model f4-5; under 50% of hand points connected f4-5 | n/a (other failure) check |
| st_ia_s7_fast.ogv | (none)  | check | 3.2 | 27.6 | 0.00 | 1.00-1.04 / 0.95-1.26 | 43/14 | hand moves more than forearm f30-32; hand off forearm model f11-47; under 50% of hand points connected f11-47 | no verdict |
| st_idle-breeze_s11_fast.ogv | (none)  | check | 5.9 | 42.3 | 0.00 | 0.99-1.02 / 0.92-1.37 | 40/9 | hand moves more than forearm f4-23; hand off forearm model f3-49; under 50% of hand points connected f3-49; forearm-hand segment length outsid f22-23 | no verdict |
| st_idle-breeze_s13_fast.ogv | (none)  | check | 11.3 | 76.9 | 0.20 | 0.99-1.01 / 1.00-1.48 | 71/6 | hand moves more than forearm f2-20; hand off forearm model f2-20; under 50% of hand points connected f2-19; forearm-hand segment length outsid f15-20 | no verdict |
| st_idle-breeze_s17_fast.ogv | (none)  | check | 2.3 | 5.8 | 0.50 | 0.97-1.01 / 0.97-1.07 | 7/5 | hand off forearm model f3 | no verdict |
| st_idle-breeze_s23_fast.ogv | (none)  | check | 0.1 | 16.5 | 0.00 | 1.00-1.01 / 1.00-1.00 | 1/4 | hand off forearm model f1-2; under 50% of hand points connected f1-2 | no verdict |
| st_idle-breeze_s3_fast.ogv | (none)  | check | 2.5 | 7.9 | 0.20 | 1.00-1.02 / 1.00-1.29 | 15/7 | hand off forearm model f15-43; under 50% of hand points connected f5; under 50% of hand points connected f12-43 | no verdict |
| st_idle-breeze_s42_fast.ogv | (none)  | check | 1.3 | 4.1 | 0.33 | 1.00-1.02 / 1.00-1.05 | 6/5 | under 50% of hand points connected f24-29 | no verdict |
| st_idle-breeze_s5_fast.ogv | (none; seed5 = roster montage keep)  | ok | 0.9 | 1.7 | 0.60 | 0.98-1.00 / 1.00-1.04 | 12/13 | - | n/a (other failure) ok |
| st_idle-breeze_s7_fast.ogv | (none)  | check | 2.5 | 7.6 | 0.00 | 0.98-1.02 / 0.98-1.53 | 10/6 | hand off forearm model f3; hand off forearm model f5-24; hand off forearm model f33; hand off forearm model f56; under 50% of hand points connected f4-26; under 50% of hand points connected f33-35; under 50% of hand points connected f56; forearm-hand segment length outsid f25-26; forearm-hand segment length outsid f31-34 | no verdict |

### Reading the table
- **Keeper:** `mc_blade-ready_ia_s7_fast` is `ok` (ratio 1.2, residual 0.9 px). Sample of owner keeps: 1 clip. Not a false-positive rate.
- **Target reject (hand detached):** `mc_attack-warp3_ia_s7` is `check`: residual 6.8 px and connected fraction 0 at frame 4 only. The metric does see it, but narrowly (threshold 5 px) and on one frame. The `x1p5` variant of the same clip (no verdict) is flagged strongly (21 px, frames 5-15). The first warp3 results with the joints file instead of the arm-track gave ratio 6.3 at frames 3-4, so the result depends on the seeded geometry and which points survive.
- **attack-fx (hand static):** `ok`. Hand displacement 8 px, forearm 7 px, coupled. As expected M4 does not report "hand too still"; that is `clip_arm_energy.py` and the VFX-vs-hand ratio (M7).
- **attack-skin2, v2_20step:** `check`, but their rejection reasons are ghost arm and general awkwardness, so "agreement" is incidental. `attack-skin` (ghost, rejected) is `check` only through an "all hand tracks lost" flag at frame 2.
- **"Arm too stiff" (`idle-alert_seed7_20step`):** `ok`, a MISS. M4 measures coupling, not stiffness; displacement is 0.2 px. Stiffness belongs to the arm-energy floor.
- **Other rejects (`slash`, `lunge`, `tight`, `proplock`, ...):** many `check` flags fire on the big arm swings (residual 5-10 px, upper-forearm length 1.3-2.6 on `tight`, `proplock`), which are real arm and sleeve deformation or upper-arm tracks on the torso/hair. They coincide with owner rejects but those rejects were "awkward/aimless", so treat as unproven.
- **Strike:** unreliable. The sleeve is flat black and the background stars scroll, the arm-track points were eyeballed off the lock, and many tracks end on hair, blade or sky. `st_ia_s5_fast` (roster keep, no per-clip verdict) is `check` at frames 4-5 (6.6 px) which is likely a false positive; `st_idle-breeze_s5_fast` is `ok`. Most other strike idles flag, so a strike result should not be trusted until the geometry is re-measured on a take frame 0. Only measured-cut is validated.
- A few fun-slash clips show displacement 0 everywhere (frames basically static for the arm); they are `ok` trivially.

## Mutation tests
Keeper `measured-cut_blade-ready_idle-alert_seed7_fast.ogv` (65 frames), faults injected by `clip_limb_mutation.py`, each at three start frames (12, 30, 48). `detach`: the hand patch (hand capsule grown 4 px, minus forearm) is pasted `px` away along the forearm axis, vacated hole filled with the ring mean, ramped in and out over 3 frames each side, held 4 frames. `freeze`: forearm capsule frozen from the start frame while the hand patch drifts 12 px over 10 frames. `coupled`: hand and forearm patch moved together (a control that must not fire). `none`: untouched clip.

| fault | px | start | status | ratio max | resid max px | inside min | flags |
| --- | --- | --- | --- | --- | --- | --- | --- |
| none | - | - | ok | 1.20 | 0.94 | 0.83 | - |
| detach | 6 | 12 | ok | 1.24 | 3.94 | 0.50 | - |
| coupled | 6 | 12 | ok | 1.25 | 1.50 | 0.83 | - |
| detach | 12 | 12 | check | 1.43 | 11.11 | 0.00 | hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| coupled | 12 | 12 | ok | 1.33 | 3.89 | 0.50 | - |
| detach | 24 | 12 | check | 3.46 | 23.59 | 0.00 | hand moves more than forearm, hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| coupled | 24 | 12 | check | 1.31 | 2.57 | 0.83 | upper-forearm segment length |
| freeze | 12 | 12 | check | 2.35 | 13.45 | 0.00 | hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| detach | 6 | 30 | check | 1.80 | 4.80 | 0.25 | under 50% of hand points con |
| coupled | 6 | 30 | ok | 1.11 | 2.08 | 0.83 | - |
| detach | 12 | 30 | check | 4.93 | 11.56 | 0.00 | hand moves more than forearm, hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| coupled | 12 | 30 | ok | 1.25 | 2.68 | 0.83 | - |
| detach | 24 | 30 | check | 10.92 | 24.05 | 0.00 | hand moves more than forearm, hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| coupled | 24 | 30 | ok | 1.10 | 4.11 | 0.50 | - |
| freeze | 12 | 30 | check | 3.26 | 12.55 | 0.00 | hand moves more than forearm, hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| detach | 6 | 48 | ok | 1.32 | 3.06 | 0.83 | - |
| coupled | 6 | 48 | ok | 1.20 | 0.94 | 0.83 | - |
| detach | 12 | 48 | check | 1.98 | 10.99 | 0.00 | hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| coupled | 12 | 48 | ok | 1.22 | 0.97 | 0.83 | - |
| detach | 24 | 48 | check | 4.68 | 22.47 | 0.00 | hand moves more than forearm, hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |
| coupled | 24 | 48 | ok | 1.20 | 1.34 | 0.83 | - |
| freeze | 12 | 48 | check | 2.61 | 9.47 | 0.00 | hand off forearm model (medi, under 50% of hand points con, forearm-hand segment length  |

Summary (22 runs, 3 start positions each):
- detach 24 px: 3/3 flagged (ratio 3.5-10.9 against threshold 3.0, residual 22-24 px against 5.0). Margin 4.5x on residual.
- detach 12 px: 3/3 flagged (residual 11.1-11.9, margin 2.2x; ratio only exceeds 3 in one of three, 4.9).
- detach 6 px: 1/3 flagged (via the connected-fraction flag; residual 4.8 at best, under the 5.0 limit; 3.1-3.9 on the others; threshold 5.0). 6 px is below the detection limit; this is the sensitivity floor, not a defect.
- freeze forearm: 3/3 flagged (ratio 2.4-3.3, residual 9.5-13.5; the ratio alone fires in one of three, the residual in all three).
- coupled control: 1 of 9 flagged (24 px at start 12, upper-forearm length 15-18 only: the pasted arm patch overlaps the upper-arm tracks). 0 of 9 on residual or ratio. The untouched control: `ok`.
- Caveat on severities: an earlier version with a 1-frame ramp (12 px per frame) lost the hand tracks completely at 24 px and was missed in 2 of 3 positions (hence the "all hand tracks lost" flag, which also fired on the benign `attack-skin` clip). Tracker reach is the main limit: a hand that jumps further than about 12 px in one frame is not followed and is detected only through track loss.

## Known failure modes and limits
- Sample size is a handful of clips with a single per-clip keep. All thresholds were tuned on these clips, so numbers are not held-out.
- Tracks die on flat fill and dark sleeves (strike); fewer than 2 forearm or hand points means the frames are not judged (a listed flag) and the verdict is `check`/unmeasured, not `ok`.
- Points seeded inside the capsule may sit on blade, hair or background if the geometry is off: strike geometry is eyeballed, and the metric trusts it. Background that moves (strike stars) pollutes the tracks.
- Foreshortening and cloth: segment-length and residual flags can fire on a legitimate big swing (several measured-cut rejects flag, and so does the strike keeper). It is advisory; look at the debug strip.
- Does not detect: hand static or too stiff (ratio near 1), ghost arm duplicates, hand jump beyond tracker reach with fewer than 3 hand tracks, a detach under about 6 px.
- Hinge allowance (45 deg) can absorb part of a small perpendicular hand shift; that is why the residual, not the ratio, is the primary signal at small detach sizes.
- Decode needs `ffmpeg`; run time about 0.5-1 s per 16-65 frame clip, CPU only.
