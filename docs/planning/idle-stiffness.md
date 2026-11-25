# Idle Motion Stiffness Analysis — Keeper Fast vs 20-Step (T167)

**Date:** 2026-11-23
**Author:** `gemini-2` (`agent/cursor`)
**Verdicts compared:**
- **Keeper (`keep`, ts `1795444649`):** `measured-cut_blade-ready_idle-alert_seed7_fast.ogv` — *"We finally have a winner!"* (promoted to `game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv`).
- **Rejected (`reject`, ts `1795450772`):** `measured-cut_blade-ready_idle-alert_seed7_20step.ogv` — *"Arm movement too stiff and unatural"*.
- **Context baselines (also rejected, same still):** `idle-breath_seed7_fast` (`too-still`), `idle-breeze_seed7_fast`, and `idle-alert_seed23_fast`.

All analysis below is CPU-only (`ffmpeg` frame extraction + NumPy/Pillow per-region motion energy over exact anatomical boxes from `game/art/concepts/cards/measured_cut-rig/parts.json`, scaled to `480×640`). No GPU and no new generation.

---

## 1. Executive Summary

Contrary to intuition, the rejected 20-step take did **not** fail from having *less* arm motion — it failed from **over-driven, high-jerk mechanical arm-pumping**:

1. **Visual finding (`f00 / f16 / f32 / f48 / f64` at 100% crops):**
   - In **`idle-alert_seed7_fast` (keeper)**, her chest and shoulders breathe smoothly while her extended right arm and short dagger stay naturally poised along her guard line (gentle vertical weight settle, zero sudden snaps, crisp cel linework, `smear_cells = 2`).
   - In **`idle-alert_seed7_20step` (rejected)**, her straight right arm **pumps rigidly back and forth across her chest** like a mechanical lever (`f16` extended left → `f32` yanked rigid across her torso pointing down-right → `f48` snapped straight back out left → `f64` pulled straight back across her chest), while her left arm flares stiffly outward and snaps back (`f48→f60`).
2. **Metric finding:** `20step` shows **2.23× higher peak right-arm step spikes** (`max_step = 83.20` at `f41` vs `37.32` in the fast keeper), **2.30× higher forearm/hand peak snaps** (`107.46` vs `46.82`), **1.86× higher left-arm step energy** (`7.28` vs `3.92`), **1.82× higher torso step energy** (`18.12` vs `9.93`), and noticeably **higher temporal jerk ratios** across torso (`1.596` vs `1.407`), left arm (`1.598` vs `1.489`), and head (`1.592` vs `1.475`), while taking **8.4× more GPU time** (`505.1 s` vs `60.0 s`) and worsening `smear_cells` (`6` vs `2`) and `recolour_cells` (`48.5` vs `35.0`).
3. **Two-sided cause:**
   - **Workflow/branch:** The 20-step branch disables the LightX2V 4-step LoRA and runs 20 denoising steps at high CFG (`cfg ≈ 3.5–4.0` vs `cfg = 1.0` on `fast`). High CFG over-enforces conflicting prompt tokens.
   - **Prompt contradiction:** `measured-cut-idle-alert.json` (and our initial T156 `idle-roster` prompts) paired *"keeping her stance, arms, hands and dagger fixed in place"* with *"a deep, visible combat breath that lifts her chest and shoulders"*. Under high CFG, locking the arms while forcing deep shoulder/chest lift produces stiff piston/lever oscillation instead of relaxed breathing follow-through.

---

## 2. Per-Region CPU Motion-Energy Comparison

Metrics computed across all 65 frames (`16 fps`, `480×640`) using anatomical bounding boxes mapped from `measured_cut-rig/parts.json`:
- **Step MAE (`mean / p95 / max`):** mean absolute RGB difference between consecutive frames `|I[t] - I[t-1]|` inside the region (`0..255`). Measures per-frame motion speed and sudden snaps.
- **Max disp f0 (`f0max`):** maximum region MAE vs frame 0 (`|I[t] - I[0]|`). Measures total pose excursion.
- **Temporal std (`std`):** mean per-pixel temporal standard deviation across the clip.
- **Jerk ratio (`jerkR`):** `mean(|Δ_t - Δ_{t-1}|) / mean(|Δ_t|)` where `Δ_t = I[t] - I[t-1]`. Higher values indicate choppy direction reversals / mechanical snapping rather than smooth sinusoidal breathing.

### 2.1 Keeper (`fast`) vs Rejected (`20step`), Same Prompt & Seed 7

| Region (`parts.json` box @ `480×640`) | `fast_keep` step (`p95` / `max`) | `20step_reject` step (`p95` / `max`) | Step ratio (`20s/fast`) | `fast_keep` `f0max` | `20step_reject` `f0max` | `fast_keep` `std` | `20step_reject` `std` | `fast_keep` `jerkR` | `20step_reject` `jerkR` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_frame` | `4.50` (`6.75`) | `5.02` (`7.00`) | `1.12×` | `15.49` | `19.42` | `11.26` | `13.49` | `1.606` | `1.631` |
| **`arm_R_all`** | **`20.33` (`32.29` / `37.32`)** | **`27.55` (`51.98` / `83.20`)** | **`1.35×` (`2.23×` max)** | **`70.77`** | **`83.77`** | **`45.60`** | **`55.23`** | `1.680` | `1.691` |
| `upper_arm_R` | `17.39` (`31.37` / `37.83`) | `27.17` (`50.59` / `73.26`) | `1.56×` | `66.34` | `71.14` | `42.75` | `51.54` | `1.642` | `1.668` |
| **`forearm_hand_R`** | **`24.60` (`39.72` / `46.82`)** | **`31.69` (`67.19` / `107.46`)** | **`1.29×` (`2.30×` max)** | **`83.87`** | **`108.34`** | **`54.71`** | **`64.07`** | `1.739` | `1.725` |
| `dagger` | `16.94` (`29.87` / `38.08`) | `20.50` (`59.52` / `76.22`) | `1.21×` (`2.00×` max) | `60.45` | `86.79` | `38.77` | `51.00` | `1.630` | `1.675` |
| **`arm_L_all`** | **`3.92` (`6.51` / `7.85`)** | **`7.28` (`13.55` / `16.88`)** | **`1.86×` (`2.15×` max)** | **`16.34`** | **`30.84`** | **`10.72`** | **`18.22`** | **`1.489`** | **`1.598`** |
| **`torso`** | **`9.93` (`17.28` / `21.75`)** | **`18.12` (`31.39` / `46.70`)** | **`1.82×` (`2.15×` max)** | `51.61` | `53.61` | `29.51` | `37.71` | **`1.407`** | **`1.596`** |
| `head_face` | `11.61` (`19.41` / `22.19`) | `15.82` (`30.71` / `40.99`) | `1.36×` | `43.66` | `54.95` | `28.11` | `35.89` | `1.475` | `1.592` |
| `hair` | `10.09` (`14.21` / `15.79`) | `10.81` (`18.83` / `25.85`) | `1.07×` | `32.26` | `35.07` | `22.51` | `26.01` | `1.626` | `1.635` |
| `blazer_tails` | `11.63` | `11.63` | `1.00×` | `38.01` | `39.45` | `25.05` | `28.00` | `1.663` | `1.655` |
| `skirt` | `5.02` | `5.48` | `1.09×` | `19.70` | `20.37` | `13.33` | `15.17` | `1.567` | `1.620` |
| `legs_boots` | `4.32` | `4.92` | `1.14×` | `17.97` | `19.07` | `12.29` | `13.87` | `1.535` | `1.614` |

Secondary take-record metrics (from `.take.json`):
- `fast_keep`: `gpu_wall_s = 60.0 s`, `smear_cells = 2`, `drift_median = 6.30`, `recolour_cells = 35.0`, `motion_median = 5.85`.
- `20step_reject`: `gpu_wall_s = 505.1 s` (`8.4×` slower), `smear_cells = 6` (`3×` worse), `drift_median = 7.04`, `recolour_cells = 48.5`, `motion_median = 6.20`.

### 2.2 Five-Take Calibration Spectrum (Floor vs Sweet Spot vs Stiff Ceiling)

Comparing all five `measured-cut` idle takes shows that natural idle motion sits inside a **two-sided band** — neither frozen (`too-still`) nor snapped (`stiff/unnatural`):

| Take | Owner Verdict | `arm_R` step (`p95` / `max`) | `arm_L` step | `torso` step (`jerkR`) | Diagnosis |
| --- | --- | ---: | ---: | ---: | --- |
| `idle-breath_seed7_fast` | reject (`too-still`) | `11.13` (`16.40` / `17.23`) | `2.45` | `4.95` (`1.480`) | **Below floor:** statue-like, barely any visible movement |
| `idle-breeze_seed7_fast` | reject | `14.38` (`22.90` / `26.36`) | `2.51` | `5.74` (`1.517`) | **Below floor on torso/arms:** cloth flaps while upper body stays frozen |
| `idle-alert_seed23_fast` | reject | `17.36` (`24.55` / `26.41`) | `2.81` | `5.45` (`1.338`) | **Below floor on torso/left arm:** uneven, low breathing coupling |
| **`idle-alert_seed7_fast`** | **KEEP** | **`20.33` (`32.29` / `37.32`)** | **`3.92`** | **`9.93` (`1.407`)** | **Sweet spot:** natural breathing couples chest → shoulders → relaxed arms |
| `idle-alert_seed7_20step` | reject (`stiff`) | `27.55` (`51.98` / `83.20`) | `7.28` | `18.12` (`1.596`) | **Above ceiling:** high-CFG mechanical arm-pumping & snap spikes (`f41`/`f60`) |

---

## 3. Proposed CPU Gate Hints (for Mistral T173)

For `clip_lessons.py` / advisory idle screening on `480×640` Wan 2.2 idles:
1. **Too-still floor:** flag `arm_motion_low` when primary weapon-arm mean step MAE `< 16.0`, or off-hand mean step MAE `< 3.0`, or torso mean step MAE `< 7.0`.
2. **Stiff / snappy ceiling:** flag `arm_motion_stiff` when primary weapon-arm `p95_step > 42.0` or `max_step > 50.0`, or `torso jerk_ratio > 1.52` (catches `20step`'s `51.98 / 83.20 / 1.596` while leaving wide headroom around `fast_keep`'s `32.29 / 37.32 / 1.407`).

---

## 4. Recommended Prompt & Parameter Changes for `idle-roster`

### 4.1 Parameter Policy
1. **Keep `idle-roster.json` on `branch: ["fast"]` only** (`wan22_i2v` 4-step LightX2V LoRA, `cfg = 1.0`, `shift = 5.0`, `65 frames @ 16 fps`). Do **not** auto-promote idles to `20step` — on subtle idles, 4-step LightX2V avoids the Fun Control point-cloud issue (`smear_cells = 2`), costs `8.4×` less GPU time (`60 s` vs `505 s`), and yields softer, organic breathing coupling instead of high-CFG lever snaps.
2. **Seed budget:** Run 2 seeds (`[7, 23]`) per prompt on `fast` (total `12` takes ≈ `12 min` GPU once the owner gives go), picking the seed whose arm/torso metrics sit inside the sweet-spot band before applying CPU `--loop-crossfade`.
3. **If `20step` is ever tested on an idle later:** lower CFG to `2.0–2.5` (never `4.0`) and never include rigid *"arms fixed in place"* constraints.

### 4.2 Prompt Refinements Applied to `idle-roster` (`strike`, `block`, `advance`)
Replaced the contradictory rigid-arm phrasing (*"keeping her stance, arms, hands and [weapon] fixed in place"*) across all 6 `idle-roster` prompt files (`{strike,block,advance}-idle-{alert,breeze}.json`) with **coupled natural breathing weight**:
- **Keep:** flat 2D anime cel shading + crisp ink lines, feet planted in stance, deliberate blink + steady gaze, lively hair/cloak flow, crisp metallic blade/shield glint, fixed weapon geometry/length, completely still camera.
- **Change:** explicitly describe **relaxed, natural breathing follow-through** — her shoulders, elbows, wrists, and held weapon/shield rise and settle gently by a small amount in smooth rhythm with her chest breath, with natural relaxed weight and **no rigid arm lock, no sudden snaps, and no large swing**.

### 4.3 Dry-Run Verification
Verified GPU-free via `python3 pipeline/src/assets/videos/clip_run.py --sweep pipeline/data/comfyui/clips/sweeps/idle-roster.json --dry-run` (`12 take(s); 0 skip; 0 blocked; 12 pending; 0 waiting`, `fast` branch only, exit `0`, no GPU lock) and screened all 6 updated prompt files with `banned_tags.check()` (0 hits).
