# Idle-roster gate report (T213, Claude)

**Date:** 2026-11-24. **Status:** advisory metrics only; the owner's eye is the authority. CPU only, no generation.

Sources: `pipeline/src/assets/animation/loop_seam.py` (seam + recommended crossfade) and `pipeline/src/assets/videos/clip_arm_energy.py` (arm-region motion energy from each lock's joints). Loop files `*.loop.ogv` are written beside each take by `pipeline/src/assets/animation/idle_loops.py` (T211).

## Calibration caveat

The kept measured-cut idle (idle-alert seed 7, fast) scores arm_R step median 13.4 with the measured-cut joints (frame 480x640). Its 20-step take, which the owner rejected as stiff, scores 26.6, so **arm energy does not detect stiffness**: more motion is not better motion. The roster joint files are eyeballed per character and the frame sizes differ (strike takes are 480x848), so numbers are comparable within a character, not across characters or against the keeper. Treat a very low value only as a hint that a take may be too still (the owner rejected `idle-breath` for that).

## Per take (arm_R step median / p95, wrap seam, recommended crossfade, loop file)

| take | arm_R med | arm_R p95 | jerkR | seam n=0 | rec n | note |
| --- | --- | --- | --- | --- | --- | --- |
| `strike_blade-guard_idle-alert_seed11_fast` | 2.43 | 4.259 | 0.411 | 6.534 | 4 |  |
| `strike_blade-guard_idle-alert_seed23_fast` | 2.093 | 3.517 | 0.428 | 6.01 | 10 |  |
| `strike_blade-guard_idle-alert_seed42_fast` | 1.81 | 4.108 | 0.453 | 6.633 | 4 | pumpy; arm spike |
| `strike_blade-guard_idle-alert_seed7_fast` | 2.645 | 4.659 | 0.427 | 6.099 | 4 |  |
| `strike_blade-guard_idle-breeze_seed11_fast` | 1.772 | 3.009 | 0.36 | 7.58 | 6 | lowest arm energy for this character; open seam |
| `strike_blade-guard_idle-breeze_seed23_fast` | 2.244 | 3.331 | 0.317 | 6.91 | 8 |  |
| `strike_blade-guard_idle-breeze_seed42_fast` | 1.872 | 4.059 | 0.295 | 6.561 | 4 | arm spike |
| `strike_blade-guard_idle-breeze_seed7_fast` | 2.717 | 3.996 | 0.371 | 5.189 | 2 | highest arm energy for this character |
| `block_shield-guard_idle-alert_seed11_fast` | 8.51 | 14.058 | 0.336 | 13.134 | 4 | highest arm energy for this character; open seam |
| `block_shield-guard_idle-alert_seed23_fast` | 6.045 | 10.293 | 0.343 | 13.941 | 4 | open seam |
| `block_shield-guard_idle-alert_seed42_fast` | 7.482 | 14.343 | 0.426 | 10.762 | 2 | arm spike; open seam |
| `block_shield-guard_idle-alert_seed7_fast` | 5.778 | 10.33 | 0.29 | 22.051 | 10 | open seam |
| `block_shield-guard_idle-breeze_seed11_fast` | 5.029 | 7.67 | 0.291 | 8.314 | 4 | open seam |
| `block_shield-guard_idle-breeze_seed23_fast` | 3.383 | 7.241 | 0.368 | 9.68 | 4 | lowest arm energy for this character; arm spike; open seam |
| `block_shield-guard_idle-breeze_seed42_fast` | 4.683 | 7.341 | 0.329 | 8.553 | 2 | open seam |
| `block_shield-guard_idle-breeze_seed7_fast` | 4.039 | 7.035 | 0.268 | 11.877 | 4 | open seam |
| `advance_cloak-guard_idle-alert_seed11_fast` | 5.359 | 6.97 | 0.222 | 9.777 | 2 | open seam |
| `advance_cloak-guard_idle-alert_seed23_fast` | 4.916 | 6.697 | 0.235 | 15.409 | 4 | open seam |
| `advance_cloak-guard_idle-alert_seed42_fast` | 5.431 | 7.272 | 0.232 | 11.334 | 4 | highest arm energy for this character; open seam |
| `advance_cloak-guard_idle-alert_seed7_fast` | 4.256 | 5.8 | 0.275 | 14.366 | 4 | lowest arm energy for this character; open seam |
| `advance_cloak-guard_idle-breeze_seed11_fast` | 5.126 | 6.343 | 0.204 | 10.038 | 2 | open seam |
| `advance_cloak-guard_idle-breeze_seed23_fast` | 5.085 | 7.311 | 0.23 | 10.544 | 2 | open seam |
| `advance_cloak-guard_idle-breeze_seed42_fast` | 4.904 | 6.625 | 0.208 | 10.922 | 4 | open seam |
| `advance_cloak-guard_idle-breeze_seed7_fast` | 5.05 | 6.843 | 0.248 | 12.847 | 4 | open seam |

## Reading it

- Every take has a crossfade that passes the seam rule; none is REJECT, so all 24 have a `.loop.ogv`.
- Strike takes move the arm about five times less than the measured-cut keeper under the same tool, but the joints and frame size differ, so I would not call them too still without your eye. Watch them first.
- block `idle-alert seed 42` has an arm spike (max step 29 against a median of 7.5): check for a snap.
- Block takes carry the most arm motion (shield arm), advance the most even (lowest jerk).
- Smear, recolour and identity flags are in `docs/planning/idle-roster-review.md` (T177, gemini-2); this report does not repeat them.

Reproduce: `python3 pipeline/src/assets/videos/clip_arm_energy.py temp/renders/clips --subject <strike|block|advance> --joints pipeline/data/comfyui/clips/motions/<subject>-locked.joints.json --json out.json` and `python3 pipeline/src/assets/animation/loop_seam.py --roster temp/renders/clips`.
