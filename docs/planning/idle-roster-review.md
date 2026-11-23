# Idle-Roster 100% Crop Review & Advisory Ranking (T177)

**Date:** 2026-11-23
**Author:** `gemini-2` (`agent/cursor`)
**Scope:** GPU-free CPU **100% native-pixel** crop inspection and advisory ranking of the `idle-roster` Wan 2.2 `fast`-branch takes under `temp/renders/clips/{strike,block,advance}/`. Covers the **12 primary `idle-roster` sweep takes** (`seeds 7, 23` × `idle-alert, idle-breeze` × `strike, block, advance`) plus notes on the **12 extra-seed takes** (`seeds 11, 42`) present in the same directories.

> **Authority note:** This ranking is strictly advisory. The owner's eye is final authority; nothing here is promoted or locked.

---

## 1. Executive Summary & Cross-Subject Findings

All takes were decoded with `ffmpeg` (`65 frames @ 16 fps`) and audited at **100% native pixels** (`f00 / f16 / f32 / f48 / f64`, focusing on face identity, hair flow, hands/grips, weapons/shields, cloth, and loop wrap `f64 → f00`).

### 1.1 Top Advisory Picks (12 Primary `seed 7 / 23` Takes + Extra-Seed Standouts)

| Subject | Primary Pick (`seed 7 / 23`) | Key Numbers (`loop` / `flk` / `drift` / `smear`) | Extra-Seed Standout (`seed 11 / 42`, if considered) | Biggest Failure Mode Observed |
| --- | --- | --- | --- | --- |
| **`strike`** (`480×848`) | **`strike_blade-guard_idle-breeze_seed7_fast`** *(alt: `idle-alert_seed23_fast`)* | `5.19` / `2.12–2.47` / `3.17` / `32*` | `idle-breeze_seed42_fast` (`flk 1.43/1.73`, `recol 12.0`) | No severe visual defects; `*smear=25–32` is a starfield-background `soft_cells` false positive, not character smear |
| **`block`** (`480×640`) | **`block_shield-guard_idle-breeze_seed23_fast`** | `9.68` / `2.82–3.03` / `4.06` / `5` | **`idle-breeze_seed42_fast`** (`recol 6.0`, `drift 2.87`, `loop 8.55`) & **`idle-breeze_seed11_fast`** (`smear 4`, `loop 8.31`) | **"Glint" explosion:** `idle-alert_seed7` blows out the shield into a blinding flare that bleaches her crimson hair pink at `f64` (`loop 22.05`) |
| **`advance`** (`480×640`) | **`advance_cloak-guard_idle-breeze_seed23_fast`** | `10.54` / `3.47–4.33` / `5.74` / `17` | **`idle-breeze_seed11_fast`** (`smear 11`, `recol 16.0`, `loop 10.04`) & **`idle-breeze_seed42_fast`** (`recol 15.0`, `loop 10.92`) | **Sword fire-ignition:** `idle-alert_seed23` & `idle-breeze_seed7` turn the dark steel blade into a glowing lightsaber (`recol 73.0`, red face glare) |

### 1.2 Two Systemic Pipeline Findings

1. **"Glint" prompts trigger plasma/fire flare explosions on dark-backdrop weapons/shields:** Asking Wan 2.2 for *"crisp bright metallic glint"* / *"warm golden-white glint"* over dark scenes caused catastrophic over-exposure on `block_idle-alert_seed7` (bleached hair/skin), `block_idle-breeze_seed7` (neon shield halo), `advance_idle-alert_seed23` (molten red sword + face glare), and `advance_idle-breeze_seed7` (`recolour 73.0`, flaming sword). Future prompts should omit animated weapon glints or specify *"no glowing energy, fire, or lens flare"*.
2. **`strike` `smeared = True` (`25–32 cells`) is a starfield false positive:** Every `strike` take (`480×848`) has crisp cel linework on the character, face, hair, and katana at 100% pixels. The `soft_cells` detector triggers on the pitch-black background's 1–2 px white star dots softening slightly when drifting — NOT on character smear.

---

## 2. `strike` (`strike-locked.jpg`, `480×848`) — Primary 4 Takes Ranked

All 4 primary `strike` takes hold identity, blue eyes, leather straps, gloved grip, and straight katana geometry cleanly at 100% pixels. None suffer the flare bugs seen on `block` or `advance`.

| Rank | Take (`strike_blade-guard_...`) | `f0→f64` Loop MAE | Step Mean (`top` / `max`) | Flicker (`med` / `p95`) | Drift (`med` / `max`) | Smear\* | Recol | Flags & 100% Crop Notes |
| :---: | --- | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| **#1** | **`idle-breeze_seed7_fast`** | **5.19** *(best)* | `2.52` (`3.73 / 5.40`) | `2.12 / 2.47` | **3.17** / `4.26` | `32*` | `18.0` | **Best overall.** Tightest loop seam, lively crimson hair ripple flowing right and returning cleanly by `f64`, crisp face/eyes/hands, straight katana blade with subtle sheen. Recommend `--loop-crossfade 6`. |
| **#2** | **`idle-alert_seed23_fast`** | `6.01` | `1.65` (`2.77 / 4.56`) | **1.58 / 1.63** | `3.22` / **3.58** | `26*` | `20.0` | **Cleanest calm alternate.** Lowest flicker and lowest peak drift; razor-sharp face/eyes and katana; calmer hair wave than `breeze_s7`. |
| **#3** | **`idle-alert_seed7_fast`** | `6.10` | `2.45` (`3.75 / 6.44`) | `2.08 / 2.73` | `3.34` / `4.99` | `32*` | **14.0** | Strong flowing hair motion and solid identity/katana; slightly larger mid-clip shoulder/hair shift (`q=[7.93, 8.47, 9.89, 5.63]`) and higher peak drift (`4.99`). |
| **#4** | **`idle-breeze_seed23_fast`** | `6.91` | `2.04` (`3.32 / 4.63`) | `1.88 / 1.99` | `3.38` / `3.85` | `28*` | `18.5` | Clean face and blade with smooth hair wave, but widest `f0→f64` hair-tip offset (`6.91` MAE) of the primary four. |

*\*Starfield background false positive in `soft_cells`; zero visual character smear at 100% crops.*

- **Extra seeds (`11 / 42`):** `idle-breeze_seed42_fast` (`loop 6.56`, `flk 1.43/1.73`, `drift 3.18/3.59`, `recol 12.0`) is super clean; `idle-alert_seed11_fast` (`loop 6.53`, `recol 11.0`) and `idle-alert_seed42_fast` (`loop 6.63`) are also clean. **Flagged:** `idle-breeze_seed11_fast` (`loop 7.58`) develops an overly bright white highlight along the upper katana tip at `f32`.

---

## 3. `block` (`block-locked.jpg`, `480×640`) — Primary 4 Takes Ranked

Three of the four primary `block` takes suffer shield-flare artefacts triggered by the "metallic glint" wording; only `idle-breeze_seed23` stays clean across all frames.

| Rank | Take (`block_shield-guard_...`) | `f0→f64` Loop MAE | Step Mean (`top` / `max`) | Flicker (`med` / `p95`) | Drift (`med` / `max`) | Smear | Recol | Flags & 100% Crop Notes |
| :---: | --- | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| **#1** | **`idle-breeze_seed23_fast`** | **9.68** *(best)* | `3.44` (`6.48 / 8.87`) | `2.82 / 3.03` | `4.06` / **4.84** | **5** (`False`) | `22.5` | **Only clean primary pick.** Crisp face/blue eyes, intact cobalt kite shield geometry with zero flare explosion, smooth flowing crimson hair, natural braced breath, tightest primary loop seam. |
| **#2** | `idle-breeze_seed7_fast` | `11.88` | `3.50` (`6.36 / 9.14`) | `2.64 / 2.91` | `3.06` / `4.96` | `6` (`False`) | **16.5** | **FLAG — shield flare (`f64`):** Clean through `f00–f32`, then a bright cyan-white energy halo erupts across the upper shield rim on `f64`, breaking cel look and loop wrap. |
| **#3** | `idle-alert_seed23_fast` | `13.94` | `3.79` (`6.86 / 10.02`) | `2.78 / 3.68` | `3.64` / `6.57` | `5` (`False`) | `21.5` | **FLAG — heavy shield slash glare (`f64`):** Bright diagonal white-blue glare cuts across the shield face on `f64` (`drift_max 6.57`, `loop 13.94`); face/hair stay intact. |
| **#4** | `idle-alert_seed7_fast` | `22.05` *(worst)* | `3.86` (`6.91 / 14.19`) | `2.32 / 4.27` | `2.99` / `8.81` | `13` (`False`) | `21.5` | **HARD REJECT — identity/colour blow-out (`f64`):** Blinding blue-white shield blast washes out the entire frame on `f64`, bleaching her crimson hair pink and overexposing her face and skin (`loop 22.05`, `smear 13`). |

- **Extra seeds (`11 / 42`) — STRONGER THAN PRIMARY:** Both **`idle-breeze_seed42_fast`** (`loop 8.55`, `flk 2.47/2.53`, `drift 2.87/3.41`, `smear 6`, **`recol 6.0`**) and **`idle-breeze_seed11_fast`** (**`loop 8.31`**, `flk 2.65/2.89`, `drift 3.21/3.55`, **`smear 4`**) are cleaner than `breeze_seed23` with zero shield flare and tight loop seams. `idle-alert_seed42_fast` (`loop 10.76`, `recol 11.0`) is also flare-free; `idle-alert_seed11_fast` (`loop 13.13`) has a mild bright upper shield rim on `f64`.

---

## 4. `advance` (`advance-locked.jpg`, `480×640`) — Primary 4 Takes Ranked

Same glint-ignition failure pattern as `block`: 3 of 4 primary takes ignite the dark ornate longsword into a glowing orange/red torch; `idle-breeze_seed23` stays completely clean.

| Rank | Take (`advance_cloak-guard_...`) | `f0→f64` Loop MAE | Step Mean (`top` / `max`) | Flicker (`med` / `p95`) | Drift (`med` / `max`) | Smear | Recol | Flags & 100% Crop Notes |
| :---: | --- | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| **#1** | **`idle-breeze_seed23_fast`** | **10.54** *(best)* | `4.33` (`4.45 / 6.31`) | **3.47 / 4.33** | `5.74` / **6.39** | `17` (`False`) | **26.0** | **Only clean primary pick.** Dark ornate sword stays crisp steel on every frame (zero fire ignition), face/amber eyes hold cleanly, burgundy coat tails and crimson hair billow visibly, tightest primary loop seam (`10.54`). |
| **#2** | `idle-alert_seed7_fast` | `14.37` | `3.92` (`4.40 / 7.41`) | `4.73 / 5.56` | `5.52` / `6.80` | **15** (`False`) | `30.5` | **FLAG — prop flame ignition (`f32`):** Ornate blade lights up with a bright golden-orange flame flare at `f32` before dimming by `f64`; face and cloak stay mostly intact, but `f64` hair/cloak drift leaves a wide seam (`14.37`). |
| **#3** | `idle-alert_seed23_fast` | `15.41` | `3.86` (`3.79 / 5.88`) | `4.15 / 4.70` | `5.97` / `9.71` | `14` (`False`) | `24.5` | **REJECT — prop ignition + face colour cast (`f64`):** Sword morphs into a glowing molten red-gold blade at `f64`, bathing her face, chest, and hair in harsh neon-red glow (`drift_max 9.71`, `loop 15.41`). |
| **#4** | `idle-breeze_seed7_fast` | `12.85` | `4.61` (`4.45 / 7.38`) | `5.25 / 7.86` | `7.97` / `9.98` | `19` (**`True`**) | `73.0` | **HARD REJECT — `smeared=True`, extreme recolour (`73.0`), prop fire blast (`f32`):** Massive fiery glow engulfs the blade at `f32` with heavy flicker (`p95 7.86`) and high colour drift (`7.97 / 9.98`). |

- **Extra seeds (`11 / 42`) — STRONGER THAN PRIMARY:** **`idle-breeze_seed11_fast`** (**`loop 10.04`**, **`smear 11`**, `recol 16.0`, `drift 5.15/5.63`) and **`idle-breeze_seed42_fast`** (`loop 10.92`, `smear 13`, **`recol 15.0`**, `flk 3.86/4.20`) both keep the dark ornate steel sword 100% flare-free with cleaner metrics than `breeze_seed23`. `idle-alert_seed42_fast` (`loop 11.33`, `recol 31.0`) has a mild orange glow at the lower blade tip on `f32`; `idle-alert_seed11_fast` (`loop 9.78`) ignites the full sword on `f32`.

---

## 5. Summary Recommendation for Owner Review

1. **Best single candidate per subject (if reviewing only the 12 primary `seed 7/23` takes):**
   - `strike`: **`strike_blade-guard_idle-breeze_seed7_fast`** (alt: `idle-alert_seed23_fast`)
   - `block`: **`block_shield-guard_idle-breeze_seed23_fast`**
   - `advance`: **`advance_cloak-guard_idle-breeze_seed23_fast`**
2. **If extra seeds (`11 / 42`) are in scope for owner review:** also inspect **`block_shield-guard_idle-breeze_seed42_fast`** (best overall `block` take), **`advance_cloak-guard_idle-breeze_seed11_fast`** (best overall `advance` take), and **`strike_blade-guard_idle-breeze_seed42_fast`**.
3. **Loop closure:** Apply CPU `--loop-crossfade 6` to whichever take(s) the owner marks `keep` before locking into `game/assets/clips/`.
