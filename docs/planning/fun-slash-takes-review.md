# First Fun Control Takes Review: `measured-cut` `fun-slash` (Seed 7 & Seed 23, T126)

**Date:** 2026-11-22
**Reviewed takes (Sprint 23, `wan22_fun_control.api.json`, `fast` 4-step branch, `480×640`, `65 frames` @ `16 fps`):**
- **Seed 7:** `temp/renders/clips/measured-cut/measured-cut_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_seed7_fast.ogv` (`gpu_wall_s: 165.1 s`)
- **Seed 23:** `temp/renders/clips/measured-cut/measured-cut_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_seed23_fast.ogv` (`gpu_wall_s: 105.7 s`)
- **Guide:** `cmu-02_07-strike-easein` (`02_07.bvh` `f1686–2045`, `yaw 0°`, `ease_in 6`)
- **Prompt:** `game/tools/art/comfyui/clips/prompts/measured-cut-fun-slash.json` (T122 Rank-1 text)

**Inspection method:** CPU-only `ffmpeg` extraction of **every 4th frame** (`f00, f04, f08, ..., f64` = 17 frames per take) plus 1:1 upper-body/face/hand crops (`f00, f12, f16, f20, f28, f32, f36, f44, f64`) and `sweeps/measured-cut-fun-slash/compare.png`. **Docs only; GPU-free; no generation.**

---

## 1. Executive Verdict

**Fun Control is a major breakthrough — both takes read unmistakably as a committed, upright, body-driven combat slash with real weight transfer and facial effort (zero squat, zero step-back retreat).**
Between the two fast-branch takes, **Seed 7 is clearly better than Seed 23** (`drift 12.75` vs `15.23`, `smear_cells 10` vs `17` at 12 fps, cleaner `f00` face, cleaner high-slit skirt parity, and a crisp dagger on `f36–f48`).

However, **neither fast-branch take is ship-ready yet** due to three specific, fixable artefacts caught frame by frame:
1. **Dagger disappears during the two-handed wrist cluster (`f12–f24`)** and **swaps into her LEFT hand on `f36–f48` in Seed 7** (or vanishes into motion-blur wisps in Seed 23).
2. **Smear is NOT just fast blade blur:** `f00–f08` shows real 4-step **ease-in dissolve haze** over her right forearm and magenta bra as her arm folds rapidly across her chest, in addition to legitimate fast-swing blur at `f28–f32`.
3. **Non-looping end pose (`f56–f64`):** Both takes finish in the viewer-left fencing guard (`loop = 0.191 / 0.236`), not back on the front-facing lock still.

---

## 2. Side-by-Side Metrics (from `.take.json` @ 2 fps & `compare.png` @ 12 fps)

| Take | `gpu_wall_s` | 12 fps `motion` / `flicker p95` | 12 fps `drift` | 12 fps `smear_cells` | 2 fps `recolour` / `desat` | `travel` / `loop` / `hold` | Advisory Read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Seed 7 (`fast`)** | `165.1 s` | `2.74` / **`4.98`** (under 5.0!) | **`12.75`** (in 9–14 band) | `10` (`8` @ 2 fps) | `166` / `50` | `0.234` / `0.191` / `0.0049` | **Better take** — clean face, clean skirt, crisp dagger on `f36–f48` (but swapped to left hand) |
| **Seed 23 (`fast`)** | `105.7 s` | `3.01` / `5.19` | `15.23` (above 14) | `17` (`16` @ 2 fps) | `223` / `60` | `0.266` / `0.236` / `0.0040` | **Worse** — smudged `f00` face, skirt slit merges `f20–f32`, blade vanishes `f36–f48` |

---

## 3. Frame-by-Frame Review (Every 4th Frame, Against T111 10-Point Checklist & T122 Rubric)

### A. Seed 7 (`measured-cut_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_seed7_fast.ogv`)

| Frame Range | Visual Observation | Rubric / Checklist Status |
| --- | --- | --- |
| **`f00`** | Stance, outfit, room, and face match `measured_cut-locked.jpg` closely (ease-in worked!). **Defect:** her right forearm/sleeve has an orange/purple translucent dissolve haze right behind the dagger hilt. | Upright PASS; `f00` lock PASS; **real 4-step haze artefact** |
| **`f04`–`f08`** | Right arm folds across her chest into the fencing coil; both hands cross over her magenta bra, leaving a **pink/reddish smear cloud** over the bust and **obscuring the dagger**. | Anticipation PASS; **real ease-in cross-chest smear** |
| **`f12`–`f24`** | Crisp upright forward-left advance (`f12`–`f20`), strong shoulder rotation and mustard blazer tail sweep (`f24`). **Defect:** because `cmu-02_07` stacks both wrists together on viewer-left, the **dagger vanishes into tiny dark wisps** between her fists (`f12`, `f16`, `f20`). | Attack read PASS (no step-back); **blade disappears** |
| **`f28`–`f32`** | Committed downward-diagonal cross-body cut with athletic forward lean (not a squat), fierce knitted-brow glare toward viewer, dynamic ponytail swing. **Smear:** fast hand/blade sweep creates dark motion-blur streaks near her lower right wrist / thigh gap (`f28`, `f32`). | Attack read PASS; face effort PASS; **mixed blade motion blur + hand blur** |
| **`f36`–`f48`** | Clean upright follow-through and settle facing front (`f40`–`f48`), eyes locked fiercely on viewer, crisp blazer/skirt/ponytail physics. **CRITICAL DEFECT — HAND SWAP:** the dagger **reappears cleanly in her LEFT hand** (viewer-right, exact `~1.3×` short pocket length, firm grip!), while her right hand sits empty at her waist (`f36`, `f40`, `f44`, `f48`). | Face effort PASS; outfit/skirt PASS; **blade swapped to left hand!** |
| **`f52`–`f64`** | Drops arms across front (`f52`) and rotates back into the viewer-left guard (`f56`–`f64`); dagger dissolves into faint tips on `f60`–`f64`. Ends facing 3/4 viewer-left rather than front lock (`loop 0.191`). | Recovery PARTIAL (open loop) |

### B. Seed 23 (`measured-cut_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_seed23_fast.ogv`)

| Frame Range | Visual Observation | Rubric / Checklist Status |
| --- | --- | --- |
| **`f00`** | Wide A-stance matches lock, **but bangs/hair smudge darkly across her eyes** and right forearm shows dissolve haze. | `f00` face **worse than Seed 7** |
| **`f04`–`f08`** | Heavier orange/pink smear haze over her entire chest/bra as arms cross inward; dagger disappears. | **Heavy real cross-chest smear artefact** |
| **`f12`–`f24`** | Dagger flashes briefly pointing down-left at `f12`, then vanishes at `f16`–`f20`. **Outfit drift:** on `f20`–`f32`, the high-slit navy skirt panel over her right thigh **merges into a solid dark curtain**, hiding the slit and raising `drift` to `15.23` (`recolour 223`). | Attack read PASS; **skirt-slit drift + blade loss** |
| **`f28`–`f36`** | Heavy wrist/cuff motion blur (`f28`, `f32`) where the pink cuff and fingers streak into her thigh; strong effort glare at `f36`. | Face effort PASS; **heavy hand/cuff smear** |
| **`f40`–`f48`** | Upright settle with strong glare and ponytail swing, **but no readable dagger in EITHER hand** — only spiky dark blur wisps on her right wrist at her waist (`f44`) while her left hand is open/empty. | **Blade completely lost** |
| **`f52`–`f64`** | Swings back to viewer-left guard (`f56`–`f64`) with a faint blade tip near her right wrist (`f64`); open loop (`0.236`). | Recovery PARTIAL (open loop) |

---

## 4. Smear Breakdown: Blade Motion Blur vs. Real Artefacts

The `clip_metrics` smear flag (`10` cells on Seed 7, `17` on Seed 23 at 12 fps) is **a mix of two distinct causes**:
1. **Real artefacts (~60% of the visual problem — must fix):**
   - **4-step fast-branch ease-in haze (`f00–f08`):** Rapid 6-frame fold from extended right arm to crossed chest produces translucent orange/pink smudge clouds over her forearm and magenta bra.
   - **Wrist-collision dissolution (`f12–f24`):** Overlapping `Rwr`/`Lwr` skeleton joints confuse Fun Control's 4-step sampler, dissolving the fingers and dagger into dark static wisps.
2. **Legitimate fast-swing motion blur (~40% — acceptable if kept inside blade region):**
   - **`f28–f32` peak slash:** High wrist speed across the torso causes genuine directional blur on the blade and pink cuff (which Kimi's T127 blade-region smear mask will cleanly separate from body/face smear).

Running the **20-step standard branch** (no 4-step I2V LoRA, T129/T130) directly targets cause #1 while preserving the real motion.

---

## 5. Proposals for the Next Pair (2 Prompt Edits + 1 Guide Change)

### Prompt Edit 1 — Hard Single-Hand Lock (Prevent Left-Hand Dagger Swap)
- **Change:** Replace `"Her free left hand stays open and separate for balance, never touching the blade."` with:
  > `"Only her right hand holds the small pocket dagger from the first frame to the last frame, never switching hands; her left hand stays completely empty with open fingers at all times."`
- **Reason:** Directly fixes Seed 7's `f36–f48` left-hand dagger swap when the left arm extends outward after the `f12–f24` wrist cluster.

### Prompt Edit 2 — Crisp Cel Linework & No Translucent Smear Haze
- **Change:** Add after the cel-shading opener:
  > `"Crisp solid black cel ink outlines on her hands, cuffs, and steel dagger on every frame, with no motion-blur haze or translucent smear over her chest or arms."`
- **Reason:** Directly suppresses the `f00–f08` cross-chest dissolve haze and `f28–f32` pink-cuff streaking (especially when paired with the 20-step branch).

### Guide Change 1 — Slow to `0.75×` Speed + `10`-Frame Ease-In (Pairs with Kimi T127)
- **Change:** Build `cmu-02_07-strike-easein` at **`--speed 0.75`** (slower sweep across the 65 frames) with **`--ease-in 10`** (instead of `6`) and **`--hold-last 10`** (matching Kimi's T127 `--speed` + `--hold-last` additions).
- **Reason:**
  1. Expanding `ease_in` from `6` to `10` frames slows the initial arm fold (`f00–f10`), eliminating the `f00–f08` forearm/chest dissolve haze.
  2. Running at `0.75×` speed lowers peak wrist velocity during `f28–f32`, giving Wan 2.2 cleaner frames to keep the short dagger solid and attached to her right fist instead of smearing into wisps.
  3. Holding the final guard for 10 frames (`--hold-last 10`) stabilizes the end of the clip for Cursor's T129 `--loop-crossfade` loop closer.
