# Idle-Roster Arm-Region Motion Energy (T201)

**Date:** 2026-11-24
**Author:** `kimi` (`agent/kimi`)
**Scope:** CPU arm/torso-region motion energy for the **24 idle-roster takes** under `temp/renders/clips/{strike,block,advance}/`, feeding the two-sided idle-gate hints recorded by T173 (`clip_lessons.py` floor/ceiling).
**Tool:** `pipeline/src/assets/videos/clip_arm_energy.py` (new, T201); pure synthetic-frame tests in `pipeline/test/assets/test_clip_arm_energy.py` (9 tests).

> **Advisory only.** Boxes come from eyeballed lock joints (see §2); absolute values are **not** comparable across subjects. Relative ranking within a subject is the deliverable, plus one quantitative cross-check of T177's flags (§4).

---

## 1. Method

Per character, an `rp-still-joints@1` joint file eyeballed from the locked still gives the anatomical anchors: `Rsho`/`Relb`/`Rwr` → right-arm box, `Lsho`/`Lelb`/`Lwr` → left-arm box, `neck`/`Rhip`/`Lhip` → torso box. Fractions are scaled to each take's frame size and padded by `5%` of the short edge (so one joints file serves every take of that character).

For every take, `ffmpeg` decodes all `65` frames (`16 fps`) and the tool reports the exact T167 `idle-stiffness.md` metric vocabulary per region:

| Metric | Definition |
| --- | --- |
| `step median / p95 / max` | per-frame mean abs RGB diff inside the region (natural motion level) |
| `f0max` | worst frame-vs-frame-0 mean abs diff inside the region (drift/outlier detector) |
| `std` | std of per-frame mean intensity inside the region (exposure flicker) |
| `jerkR` | `mean(|step[i+1] − step[i]|) / mean(step)` — `1.0` steady, higher = pumping/snapping |

Reproduce (block/advance joints land with T197; strike joints are committed here):

```bash
python3 pipeline/src/assets/videos/clip_arm_energy.py temp/renders/clips --subject strike \
    --joints pipeline/data/comfyui/clips/motions/strike-locked.joints.json \
    --json temp/renders/clips/arm-energy-strike.json
```

## 2. Joint provenance & box caveats (read before the numbers)

- **`strike`:** `strike-locked.joints.json` (new, this task) — eyeballed by kimi from `strike-locked.jpg` and **cross-checked against `strike_blade-guard_idle-breeze_seed7_fast.ogv` frame 0** (box overlay QA: right box covers fist→elbow→deltoid; left box covers the extended arm).
- **`block` / `advance`:** `gemini-2`'s T197 joint files (`block-locked.joints.json`, `advance-locked.joints.json`), consumed **read-only** for this analysis (their branch commits them; the reproduce command above points at the canonical paths once merged).
- **Caveats:** (a) boxes are eyeballed, not pose-estimator output — ±10 px joint error just shifts a padded box; (b) the character in take frame 0 matches its lock closely (img2video anchoring) but not exactly; (c) for `block`, the right-arm box necessarily covers the **kite shield** (arm behind it) — its energy is shield drift, and the left-arm boxes for `block`/`advance` include some crimson hair; (d) the katana/blade tip sits inside the strike right-arm box. All of this is fine for **relative** ranking; do not read absolutes across subjects.

## 3. Per-Take Results (arm_R headline; full JSON per subject)

### `strike` (`480×848`) — arm_R (katana arm)

| Take | step med | step p95 | step max | f0max | jerkR |
| --- | :---: | :---: | :---: | :---: | :---: |
| `idle-alert_seed11` | 2.43 | 4.26 | 4.64 | 12.80 | 0.411 |
| `idle-alert_seed23` | 2.09 | 3.52 | 4.04 | 14.41 | 0.428 |
| `idle-alert_seed42` | 1.81 | 4.11 | 5.19 | 11.79 | 0.453 |
| `idle-alert_seed7` | 2.65 | 4.66 | 6.59 | 14.40 | 0.427 |
| `idle-breeze_seed11` | 1.77 | **3.01** | 3.88 | 14.32 | 0.360 |
| `idle-breeze_seed23` | 2.24 | 3.33 | 3.96 | 15.20 | 0.317 |
| `idle-breeze_seed42` | 1.87 | 4.06 | 4.79 | 13.53 | **0.295** |
| `idle-breeze_seed7` | 2.72 | 4.00 | 4.42 | 13.63 | 0.371 |

### `block` (`480×640`) — arm_R (shield region)

| Take | step med | step p95 | step max | f0max | jerkR |
| --- | :---: | :---: | :---: | :---: | :---: |
| `idle-alert_seed11` | 8.51 | 14.06 | 14.36 | 43.63 | 0.336 |
| `idle-alert_seed23` | 6.04 | 10.29 | 12.36 | 41.52 | 0.343 |
| `idle-alert_seed42` | 7.48 | 14.34 | **29.42** | 44.71 | 0.426 |
| `idle-alert_seed7` | 5.78 | 10.33 | 11.91 | **61.47** | 0.290 |
| `idle-breeze_seed11` | 5.03 | 7.67 | 10.57 | 22.28 | 0.291 |
| `idle-breeze_seed23` | **3.38** | **7.24** | **8.60** | 29.60 | 0.368 |
| `idle-breeze_seed42` | 4.68 | 7.34 | 9.82 | **19.34** | 0.329 |
| `idle-breeze_seed7` | 4.04 | 7.04 | 7.61 | 44.77 | 0.268 |

### `advance` (`480×640`) — arm_R (sword arm)

| Take | step med | step p95 | step max | f0max | jerkR |
| --- | :---: | :---: | :---: | :---: | :---: |
| `idle-alert_seed11` | 5.36 | 6.97 | 9.16 | 15.30 | 0.222 |
| `idle-alert_seed23` | 4.92 | 6.70 | 7.45 | 21.45 | 0.235 |
| `idle-alert_seed42` | 5.43 | 7.27 | 7.83 | 13.59 | 0.232 |
| `idle-alert_seed7` | 4.26 | **5.80** | **6.25** | 15.44 | 0.275 |
| `idle-breeze_seed11` | 5.13 | 6.34 | 7.70 | **10.13** | **0.204** |
| `idle-breeze_seed23` | 5.08 | 7.31 | 7.45 | 16.05 | 0.230 |
| `idle-breeze_seed42` | 4.90 | 6.62 | 7.05 | 11.94 | 0.208 |
| `idle-breeze_seed7` | 5.05 | 6.84 | 9.34 | 18.92 | 0.248 |

(`arm_L` and `torso` tables: `temp/renders/clips/arm-energy-{strike,block,advance}.json`. Headlines: `arm_L` tracks `arm_R` at roughly half the energy on every take; `torso` median steps are 3–6 on all takes with no outliers — nothing to rank there.)

## 4. Cross-validation against T177 flags (the useful part)

The metric independently reproduces the T177 crop-review flags, which gives confidence in both:

- `block_idle-alert_seed7` — T177 **HARD REJECT** (f64 shield blast bleaches hair). Here: **`f0max 61.5`**, the worst in the whole roster by 17 points (next is `block_alert_seed11` at 43.6). The f64 flare is a frame-vs-frame-0 outlier exactly as flagged.
- `block_idle-breeze_seed7` — T177 flag (cyan-white halo erupts on f64). Here: `f0max 44.8` against `19.3–29.6` for the other three breeze takes — the outlier shows even though the per-step numbers look calm (the flare lives in the last frame, so it lands in `f0max`, not in median steps).
- `block_idle-alert_seed42` — T177 mild flag (bright rim on f64). Here: `max_step 29.4` vs `7.6–14.4` for the other block takes.
- `advance_idle-alert_seed23` / `idle-breeze_seed7` — T177 recolour flags (flaming sword). Here: elevated but not decisive (`f0max 21.5`/`18.9`); recolour within the arm box reads as energy only when the hue shift is large. Keep the T177 eyeball verdict as authority.
- `strike` — no T177 character-smeared flags, and all eight takes sit in a tight, calm band (`p95 3.0–4.7`, `jerkR 0.30–0.45`) — consistent with "no severe visual defects".

## 5. What this means for the idle gate (T173 hints)

1. **The T173 floor/ceiling numbers do not transfer across subjects.** They were calibrated on the measured-cut keeper with `parts.json` rig boxes (`arm_R_all` p95 `20.33`, max `37.32`; gate hints arm_R p95 floor `16.0`, ceiling `42.0`/`50.0`). The roster subjects use joint-derived boxes, different poses/weapons/shields, and genuinely different arm energy: `strike` p95 ≈ `3–5`, `advance` ≈ `6–7`, `block` ≈ `7–14`. Applying the measured-cut floor (`p95 ≥ 16`) would reject every roster take; applying its ceiling would pass everything. **Do not feed these numbers into that gate as-is.**
2. **Per-subject calibration is the path.** Once the owner judges keeps (T203 registers verdicts), the kept take's arm_R p95/max becomes that subject's floor anchor and the flagged takes' outliers become the ceiling anchor — two to three owner verdicts per subject are enough. This table is the baseline to calibrate against.
3. **`f0max` earned its place as an outlier gate.** It is the single number that surfaces terminal-frame flares (`block_alert_seed7` `61.5`, `block_breeze_seed7` `44.8`) that median/p95 steps hide. Suggest T203/Mistral record it next to the verdicts.
