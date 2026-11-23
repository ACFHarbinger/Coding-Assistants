# Visible-Motion Idles & Rig v2 Artefact Review (T146)

**Date:** 2026-11-23
**Author:** Gemini (`agent/gemini`)
**Scope:** GPU-free CPU 100% native-pixel inspection of (1) the 4 new Wan 2.2 visible-motion idle takes (`idle-alert`, `idle-breeze`, seeds `7` and `23`, fast branch) and (2) the `attack.v2` 2D rig preview frames (`f00`, `f24`, `f32`, `f48`), mapping every rig artefact to the exact `parts.json` layer that causes it for Kimi (T148).

---

## 1. Visible-Motion Idles Review & Ranking

**Clips inspected (art-lab `temp/renders/clips/takes/`):**
- `measured-cut_blade-ready_idle-breeze_seed7_fast.ogv`
- `measured-cut_blade-ready_idle-breeze_seed23_fast.ogv`
- `measured-cut_blade-ready_idle-alert_seed23_fast.ogv`
- `measured-cut_blade-ready_idle-alert_seed7_fast.ogv`

All four takes were extracted at `f00`, `f16`, `f32`, `f48`, `f64` and inspected at **100% native pixels** (full frames plus 100% face, ponytail, right hand/dagger, and skirt-hem crops).

### 1.1 Executive Verdict

All four takes are **dramatically cleaner** than any Fun Control slash take (`smear 1–3`, `drift 5.82–7.15`, zero point-cloud stipple, hands/dagger/face/costume rock-solid at 100% pixels) and deliver **clearly visible ambient life** compared to the owner-rejected `too-still` `idle-breath` take.

**Recommended ranking (motion visibility vs cleanliness & loop seam):**

| Rank | Clip | `f0→f64` Loop MAE | Step MAEs (`0→16→32→48→64`) | Flicker / `p95` | Drift | Smear | Visual Summary (100% Crops) |
| :---: | --- | :---: | --- | :---: | :---: | :---: | --- |
| **#1** | **`idle-breeze` seed 7** | **9.56** *(best)* | `14.54 / 13.48 / 12.88 / 15.60` | `5.12 / 5.22` | `7.15` | `2` | **Best overall.** Unmistakable ponytail sweep (`f16–f48` sweeping viewer-left and returning cleanly by `f64`), visible mustard blazer-tail & navy skirt-hem ripple, crisp dagger & fist at 100%, clean face with zero distortion, tightest natural loop seam. |
| **#2** | **`idle-alert` seed 23** | `13.09` | `13.71 / 12.28 / 10.85 / 12.46` | `5.18 / 5.32` | **5.82** *(best)* | **1** *(best)* | **Cleanest single-frame cel quality.** Razor-sharp cel lines, lowest drift and smear (`1`), subtle chest breath + poised ponytail lift at `f32`. Ranked #2 only because its `f64` ponytail rests on a slightly different curve (`13.09` MAE); a 6-frame crossfade closes it effortlessly. |
| **#3** | **`idle-breeze` seed 23** | `9.85` *(2nd)* | `12.56 / 12.00 / 11.09 / 10.68` | **4.86** / `5.66` | `6.69` | `3` | Very low median flicker (`4.86`) and clean face/blade, smooth continuous hair sway, but on `f64` the ponytail fans wider viewer-left than `f00` (slightly more visible hair silhouette jump at loop wrap than `breeze_s7`). |
| **#4** | **`idle-alert` seed 7** | `13.50` *(widest)* | `15.05 / 14.06 / 11.44 / 15.39` | `5.85 / 6.39` | `6.30` | `2` | Lively ponytail swing on `f32–f48` and solid blade/grip, but highest flicker (`p95 6.39`) and widest `f0→f64` hair seam (`13.50`). |

### 1.2 Loop Seam & Shipping Recommendation

- **Pick for primary idle:** **`idle-breeze` seed 7** (with **`idle-alert` seed 23** as the clean alternate if the owner prefers calmer hair movement).
- **Loop closure:** Even `#1` (`9.56` MAE) has a small ponytail position offset between `f64` and `f00`. Re-encoding the owner's winner with Cursor's T129 `--loop-crossfade 6` (or `8`) on CPU will dissolve the remaining hair-tip pop into a completely seamless idle loop with zero GPU cost.

---

## 2. Rig v2 (`attack.v2`) Frame-by-Frame Artefact Audit

**Frames inspected:** `temp/renders/rigs/attack.v2/frames/frame_{0000,0024,0032,0048}.png` against `game/art/concepts/cards/measured_cut-rig/parts.json` (`rp-rig-parts@1`, 19 layers, `rest_diff = 0.0`).

- **`f00` (rest pose):** Pixel-identical to `measured_cut-locked.jpg` (`rest_diff = 0.0`). Zero artefacts.
- **`f24` (peak coil), `f32` (strike peak), `f48` (recovery):** **Multiple severe layer-separation and hidden-fill artefacts break the silhouette at 100% crops**, and the attack barely reads because limb rotations are small (`upper_arm_R -22°`) with no drawn smear/flash FX overlays yet — leaving the eye fixated on the broken ribbons and ghost blade instead of the strike.

### 2.1 Artefact-to-`parts.json` Mapping (for Kimi T148)

| # | Visible Artefact | Frames | Exact `parts.json` Layer(s) Causing It | Root Mechanism |
| :---: | --- | :---: | --- | --- |
| **1** | **Floating dark/black curved ribbon slivers** slashing off the left edge of her right arm/blazer and hovering in empty wall space | `f24`, `f32`, `f48` *(worst on `f32`)* | **`hair_back`** (idx `1`, `hidden_px 38418`, `hidden_depth_px 133`), **`blazer_tail_R`** (idx `12`, `bbox [150,236,390,646]`), **`hair_front`** (idx `14`) | `hair_back`'s `133 px` hidden-fill continuation and `blazer_tail_R`'s dark-ink border/window-pocket slivers (`uncut[7–8]`) extend far beyond the visible seam. When `hair_back` and `blazer_tail_R` rotate in opposite directions (`f32`), those untrimmed dark-ink continuation bands swing out into open background as thick black curved ribbons. |
| **2** | **Ghost / duplicate horizontal silver dagger tip** staying frozen behind the rotated right hand/dagger on viewer-left | `f24`, `f32`, `f48` | **`background_plate.png`** and/or **`hair_back`** (idx `1`) / **`forearm_R`** (idx `9`, `hidden_depth_px 167`) / **`hand_R`** (idx `16`) | Pixels of the original horizontal silver dagger blade were not fully erased from the underlying layer(s) (`background_plate.png` or `hair_back` / `forearm_R` hidden fill under `dagger` idx `18`). As soon as `dagger` rotates away from `0°`, the static horizontal silver blade tip reappears sticking out to viewer-left. |
| **3** | **Left forearm vanishes into a solid black vertical wedge + smeared pink/brown wall block**, leaving `hand_L` detached below | `f24`, `f32`, `f48` *(severe on `f32` & `f48`)* | **`forearm_L`** (idx `11`, `hidden_px 6874`, **`hidden_depth_px 0`**), **`blazer_tail_L`** (idx `13`), **`upper_arm_L`** (idx `10`, `hidden_depth_px 119`) | Two compounding bugs: (a) `forearm_L` has `hidden_depth_px = 0` so its upper/inner seam has no clean sleeve continuation; (b) in `painter_order`, **`blazer_tail_L` (idx `13`) draws ON TOP OF `forearm_L` (idx `11`) and `upper_arm_L` (idx `10`)**! When they rotate apart (`f24`/`f32`/`f48`), `blazer_tail_L`'s muddy/black hidden-fill rectangle swings straight across and swallows `forearm_L`, leaving only `hand_L` (idx `17`) poking out below. |
| **4** | **Thin dark curved arcs floating beside the left shin/thigh and between the knees** | `f24`, `f48` | **`skirt_back`** (idx `0`, `hidden_px 121512`, `hidden_depth_px 255`), **`skirt_front`** (idx `7`), **`leg_L`** (idx `3`, `hidden_depth_px 183`), **`leg_R`** (idx `2`, `hidden_depth_px 135`) | `skirt_back`'s massive `255 px` dark-navy hidden continuation and the dark outline edges baked into `leg_L`/`leg_R` separate from `skirt_front` under differential rotation, projecting thin dark crescent slivers beside the legs. |
| **5** | **Flat tan/brown continuation blocks below the right chest & bright vertical white/skin streaks splitting the cleavage and tied shirt** | `f24`, `f32`, `f48` | **`torso`** (idx `6`, `hidden_px 33461`, `hidden_depth_px 181`), **`blazer_tail_R`** (idx `12`), **`upper_arm_R`** (idx `8`, `hidden_depth_px 155`), **`hair_front`** (idx `14`) | `torso`'s `181 px` Gaussian-relaxed hidden fill bleeds average brown/tan/white values across the chest/waist seam under `blazer_tail_R` and `hair_front`. When `blazer_tail_R` (idx `12`) or `hair_front` (idx `14`) shifts by even a few degrees, those flat continuation blocks and hairline seam cracks show directly over her bust and tied white shirt. |

### 2.2 Concrete Fix List for Kimi (T148)

1. **Scrub the ghost dagger blade:** Inspect `background_plate.png`, `hair_back.png`, `forearm_R.png`, and `hand_R.png` under `dagger`'s rest bbox and cleanly remove every leaked silver blade pixel so rotating `dagger` never leaves a second horizontal blade tip behind.
2. **Cap hidden-fill depth tightly (`≤ 12–16 px` instead of `133–255 px`):** Trim the hidden-fill continuation masks on `hair_back`, `hair_front`, `blazer_tail_R`, `blazer_tail_L`, `skirt_back`, `leg_R`, and `leg_L` to a tight `12–16 px` overlap collar behind their covering neighbour. Deep `133–255 px` fills are what swing out as floating black ribbons and brown wall wedges whenever two neighbours counter-rotate.
3. **Fix `forearm_L` vs `blazer_tail_L` occlusion & zero-depth sleeve:**
   - Give `forearm_L` a clean mustard-sleeve continuation (`12–16 px` depth, matching sleeve colour rather than dark shadow/wall).
   - Audit `painter_order` for `upper_arm_L` / `forearm_L` vs `blazer_tail_L` (and `upper_arm_R` / `forearm_R` vs `blazer_tail_R`): a blazer tail hanging behind the arm must NOT draw on top of the forearm with opaque hidden fill that swallows the sleeve on `f32`–`f48`.
4. **Localise `torso` hidden fill & seal chest/shirt seams:** Restrict `torso`'s hidden fill under `blazer_tail_R` and `hair_front` to local neighbouring colours (mustard blazer / white shirt / skin, `≤ 12 px` collar) so dark brown/tan rectangles and vertical white seam cracks stop appearing across her chest and waist.
5. **Re-verify `rest_diff = 0.0` + re-render `f00`/`f24`/`f32`/`f48`:** Keep `rig_preview.py --check-rest` at `0.0` and check the four key frames at 100% crops before adding drawn smear/flash FX overlays (`fx_smear_01..03`, `fx_impact_flash`) to sell the strike.
