# Attack Read Without Body Motion — Bezier Slash FX Over Kept Idle (T175 / T185)

**Date:** 2026-11-23
**Author:** Gemini (`gemini-1`, `agent/gemini`)
**Status:** T185 Bezier slash redo verified at 100% native pixels (`480×640`, `16 fps`, `1.00 s`); ready for owner review and compatible with Gemini-3 (`clip_player` FX stack) / Kimi (`rig_preview --fx-only`).

---

## 1. T185 Redo: Why the T175 Smear Looked Like a Floating Sheet & How v2 Fixes It

T175 reused the retired `attack.v4` rig smears (`60–80 px` translucent pale wedges derived from a rotated rig arm at `x = 88`), which sat offset from the real dagger in the keeper idle and read as a floating pale sheet.

In **T185**, we measured the **exact dagger coordinates directly from `measured-cut_idle-alert_seed7_fast.ogv` (`f05`, `480×640`)**:
- **Idle dagger tip:** `(72, 178)` (`(130, 320)` in `864×1152` FX space)
- **Idle mid-blade / guard:** `(104, 170)` / `(132, 162)` (`(187, 306)` / `(238, 292)`)

All 4 FX overlays (`game/art/concepts/cards/measured_cut-rig/fx/{fx_smear_01,fx_smear_02,fx_smear_03,fx_impact_flash}.png`) were redrawn at 4× supersampling along ONE continuous **cubic Bezier trajectory** (`P0=(172,198), P1=(68,342), P2=(196,498), P3=(416,548)` in `864×1152`, where `t=0.25` passes directly through the real dagger tip `(135, 306)` → `(75, 170)` in `480×640`!):
- **Razor-thin tapered ribbon (`max half-width 5.0–7.5 px` white core on `864×1152` = `3–4 px` on `480×640`):** pure opaque `#FFFFFF` hot core tapering smoothly to `0 px` needle points at both tail and leading tip, edged with a saturated crimson-gold cel speed rim (`#C9366E` / `#F2C56B`), hairline `#1E1824` outer cutting edge, parallel cel speed wisps, and flying steel sparks — **zero translucent pale blob**.
- **Tangent-aligned impact cross (`f08`):** asymmetric white/gold/crimson slash-cross centered on `B(1.0) = (416, 548)` (`(231, 304)` in `480×640`) rotated along `B'(1.0)`.
- **Clean `f09` settle:** dropped the T175 `25%` alpha flash echo (which left a faint grey outline smudge on her skirt) so `f09` snaps cleanly back to her living idle with a crisp `(+1, -1)` recoil settle.

---

## 2. Reusable CPU Pipeline & Timing (`pipeline/src/assets/effects/fx_over_idle.py`)

```bash
python3 pipeline/src/assets/effects/fx_over_idle.py \
  --idle game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv \
  --fx-dir game/art/concepts/cards/measured_cut-rig/fx \
  --out temp/renders/clips/measured-cut/measured-cut_attack-fx_idle-alert_seed7.ogv \
  --crops-out game/art/concepts/cards/measured_cut-rig/attack-fx-over-idle.crops.png
```

### Frame Timing Table (`16` frames @ `16 fps` = `1.00 s`, encoded `libtheora -q:v 8 -an`)

| Frame(s) | Time (s) | Base | Overlay / Effect | Camera Offset (edge-clamped) | Viewer Read |
| --- | :---: | --- | --- | :---: | --- |
| `f00–f02` | `0.00–0.13` | Keeper idle | None | `(0, 0)` | Clean poised blade-ready lock with living hair/cloth. |
| `f03–f04` | `0.19–0.25` | Keeper idle | Crisp 4-point ivory steel glint (`r=14 → 21 px`) on exact tip `(72, 178)` | `(0, 0)` | Sharp anticipation telegraph directly on the dagger tip. |
| `f05` | `0.31` | Keeper idle | `fx_smear_01.png` (`t ∈ [0.04, 0.44]`) | `(0, 0)` | Razor-thin crescent ignites right through her dagger tip and cuts downward-left. |
| `f06` | `0.38` | Keeper idle | `fx_smear_02.png` (`t ∈ [0.14, 0.88]`) | `(0, 0)` | Blazing white-and-crimson tapered whip slices diagonally across the foreground with speed wisps + sparks. |
| `f07` | `0.44` | Keeper idle | `fx_smear_03.png` (`t ∈ [0.46, 1.00]`) | `(0, 0)` | Sleek needle-tapered tail finishes the cut into the impact zone + 3 flying steel sparks. |
| `f08` | `0.50` | Keeper idle | `fx_impact_flash.png` (`B(1.0) = (231, 304)`) | `(-3, +2)` | Asymmetric tangent-aligned white/gold/crimson slash-cross + 4 sparks + micro hit-punch. |
| `f09` | `0.56` | Keeper idle | None (clean settle) | `(+1, -1)` | Crisp recoil settle with zero dark/grey echo smudge. |
| `f10–f15` | `0.63–0.94` | Keeper idle | None | `(0, 0)` | Clean recovery on uninterrupted living idle motion. |

---

## 3. 100% Native Crop QA (`attack-fx-over-idle.crops.png`)

Inspected `game/art/concepts/cards/measured_cut-rig/attack-fx-over-idle.crops.png` (`360×360` 100% native `480×640` crops of `f00`, `f04`, `f05`, `f06`, `f07`, `f08`, `f09`, `f15`) by eye:
- **Anatomy & props (`f00–f15`):** Face, hands, dagger, blazer, skirt, and hair remain 100% owner-kept cel quality with zero tearing or stipple.
- **Slash trajectory:** `f04` glint and `f05` launch sit directly on her real blade tip `(72, 178)`; `f05 → f06 → f07 → f08` form one continuous, razor-sharp, needle-tapered diagonal slash with a blazing white core (no pale floating sheet); `f09` settles cleanly with zero ghost smudge.
- **Output `.ogv` probe:** `codec_name=theora`, `480×640`, `16/1 fps`, `duration=1.000000 s` (`temp/renders/clips/measured-cut/measured-cut_attack-fx_idle-alert_seed7.ogv`).


---

## 4. T195 Localized Dagger-Arm Warp Over Idle (`--warp-arm`)

Owner rejected the static-hand FX-over-idle clip (`"her hand doesn't move with the swing animation"`). In **T195**, `pipeline/src/assets/effects/fx_over_idle.py` gained `--warp-arm` (NumPy + Pillow CPU inverse bilinear remap) to warp **only the forearm + hand + dagger capsule** derived from `measured_cut-locked.joints.json` (`Rsho`, `Relb`, `Rwr`), synchronized to the 4-frame Bezier slash while leaving the rest of the body 100% untouched from `measured-cut_idle-alert_seed7_fast.ogv`.

### 4.1 Joint-Derived Capsule Mask & Eased Motion (`fx_over_idle.py --warp-arm`)

- **Joint mask (`load_arm_geometry`):** reads `Rsho`, `Relb`, `Rwr` fractions from `game/tools/art/comfyui/clips/motions/measured_cut-locked.joints.json`, derives `(elbow_pivot, wrist, blade_tip)` in frame pixels (`480×640`), and evaluates a two-segment capsule `(elbow → wrist → blade_tip)` with:
  - **Rigid core (`r_core = 18 px`, `w = 1.0`):** encloses the hand, wrist, and full steel dagger so the blade moves rigidly with zero bending, zero holes, and zero duplicate ghost dagger.
  - **Smooth C¹ cosine feather (`r_core..r_outer = 18..44 px`):** ramps `w` smoothly from `1.0 → 0.0`.
  - **Shoulder pin (`x ∈ [elbow_x - 10, elbow_x + 14]`):** forces `w = 0.0` rightward of the shoulder so the bust, torso, face, skirt, and left arm remain pixel-identical to the idle take.
- **Eased arm-warp curve (`DEFAULT_ARM_WARP_KEYS`):**
  - `f00–f02`: `0.0°`, `(0, 0)` (exact untouched idle).
  - `f03–f04`: `+5.5° → +9.5°`, `dx +1.5 → +2.5`, `dy -3.0 → -5.5 px` (arm & dagger visibly coil up; blade glint tracks the coiled tip).
  - `f05`: `+1.0°`, `(-0.5, -0.5)` (`fx_smear_01` snap launch).
  - `f06–f08`: `-10.0° → -14.0° → -15.5°`, `dx -2.5 → -4.0`, `dy +6.0 → +9.5 px` (`25.0°` + `15 px` total coil-to-slash swing synced to `fx_smear_02`, `fx_smear_03`, and `fx_impact_flash`).
  - `f09–f15`: eased recovery `-12.5° → -8.0° → -4.5° → -2.0° → -0.5° → 0.0°`.
- **Command:**
  ```bash
  python3 pipeline/src/assets/effects/fx_over_idle.py --warp-arm \
    --crops-out game/art/concepts/cards/measured_cut-rig/attack-warp-over-idle.crops.png
  ```
  Outputs `temp/renders/clips/measured-cut/measured-cut_attack-warp_idle-alert_seed7.ogv` (`480×640`, `16 fps`, `1.00 s` Theora, `439 KB`).

### 4.2 Honest 100% Native Crop Audit (`attack-warp-over-idle.crops.png`, No Claims)

Inspected `game/art/concepts/cards/measured_cut-rig/attack-warp-over-idle.crops.png` (`f00`, `f04`, `f05`, `f06`, `f07`, `f08`, `f10`, `f15` at 100% native `480×640` pixels):
- **What is clean:**
  - The hand, cuff, forearm, and steel dagger **visibly coil up on `f04` and slash downward across `f06–f08`** synchronized with the razor-thin Bezier slash and impact star.
  - **Zero holes, zero torn sleeve slivers, zero duplicate ghost dagger, and zero blade bending** (unlike the retired cut-out rig).
  - Face, torso, bust, skirt, and left arm remain **100% untouched** across all 16 frames.
- **Honest artefact / limitation (visible at 100% crops):**
  - Because `--warp-arm` warps a single flattened idle frame with no foreground/background matte split, the **straight vertical wooden shoji mullions immediately behind the dagger tip (`x ≈ 20..70, y ≈ 145..255`) visibly bend into a gentle S-curve** inside the `18..44 px` feather annulus on peak swing frames (`f04`, `f07`, `f08`, receding on `f10`). Tightening the sweep from `[-21°, +13°]` (`r_outer=56`) down to `[-15.5°, +9.5°]` (`r_outer=44`) reduced that background flex noticeably, but it remains visible on close freeze-frame inspection because straight architectural lines betray any continuous 2D warp.
  - **Implication for `gemini-2` (T197 `block`/`advance`):** `warp_arm_frame` + `load_arm_geometry` are directly reusable; expect far less noticeable background flex on soft/dark/organic backgrounds (`strike` starfield, `block` blurred backdrop, `advance` warm haze) than on `measured-cut`'s crisp shoji grid.

---

## 5. `--swing-scale` Bigger Arm Swing (Claude, owner: "hand still moves far less than the slash FX")

**What changed:** `fx_over_idle.py` gained `--swing-scale S` (default `1.0`, old output unchanged). It multiplies the rotation, `dx` and `dy` of every `DEFAULT_ARM_WARP_KEYS` entry (`scale_swing_key`) and widens the falloff a little (`swing_falloff`: `r_core 18 + 2*(S-1)`, `r_outer 44 + 12*min(S-1, 2)`; S=2 gives `20/56`, S=2.5 gives `21/62`). The glint on `f03/f04` follows the scaled tip. Unit test: `pipeline/test/assets/test_fx_over_idle.py`.

```bash
python3 pipeline/src/assets/effects/fx_over_idle.py --warp-arm --swing-scale 2.0 \
  --out temp/renders/clips/measured-cut/measured-cut_attack-warp2_idle-alert_seed7_x2.ogv \
  --crops-out game/art/concepts/cards/measured_cut-rig/attack-warp2-over-idle.crops.png
```

**Measured travel (480x640 px, geometry-derived blade tip, analytic from the keys):**

| Scale | Tip rest to f08 | Tip f04 (coil) to f08 | Wrist rest to f08 | Peak swing (deg) |
| :---: | :---: | :---: | :---: | :---: |
| 1.0 | 34.3 | 55.6 | 18.2 | 25.0 coil-to-slash |
| 2.0 | 66.1 | 108.1 | 34.9 | 50.0 |
| 2.5 | 80.9 | 132.6 | 42.5 | 62.5 |

Clips (temp/, gitignored): `measured-cut_attack-warp2_idle-alert_seed7_x1.ogv`, `_x2.ogv`, `_x2p5.ogv` in `temp/renders/clips/measured-cut/`. Crops sheet (scale 2.0): `attack-warp2-over-idle.crops.png`.

**Honest flaws seen at 100%:**
- Background flex gets worse with scale, not better. The shoji mullions near the blade tip form visible S-curves and concentric ripples on `f04`, `f07`, `f08`; at 2.5 they are strong and the hair and sleeve edge also ripple.
- A ghost remnant of the old dagger tip (a thin stretched hook) stays near the old tip position on `f07/f08`, because pixels outside the destination capsule are only partly displaced. It is more visible at 2.0 and 2.5 than at 1.0. A wider falloff turns it into a smeared hook; a tight falloff leaves a clear second dagger.
- Tried (not adopted): also treating the old capsule as full-weight to vacate it. That removes the ghost hook but bends the shoji background much more. Fixing both needs a foreground matte or background plate, which was ruled out (no repainting).
- Head and torso are untouched (shoulder pin unchanged). No holes or tearing seen in the blade itself.
- 2.0 is the compromise rendered for the crops; 2.5 matches the slash arc better in size but is visibly more distorted. Whether either is acceptable is the owner's call.

## 6. warp3: trail warp, shorter/smaller FX, strike (Claude, owner: "hand moves more, slash shorter and smaller")

**Status: not a success claim. Measured-cut is again at best "maybe"; the owner's eye decides.**

New options in `fx_over_idle.py` (defaults leave old output unchanged): `--fx-scale S` (slash overlays scaled about the displaced wrist at f07, independent of the warp), `--fx-frames N` (1..3 smear frames, always ending on the impact at f08), `--warp-mode trail|hybrid` (`inverse` = old T195), `--trail N` (sub-frame poses behind the hand, interpolated from the idle's own key timeline), `--vacate F` (0..1 cross-dissolve of the old blade/hand), `--character strike`.

- `trail`: the arm capsule is copied RIGIDLY (rotate+shift, feathered alpha) at the current pose plus N older sub-frame poses at falling weight. No inverse-weighted flex, so the shoji no longer forms S-curves (the main flaw of section 5). Cost: the old blade stays and shows as a second dagger unless vacated.
- `--vacate 1`: inside the old blade/hand zones only, the original pixels are blended toward the same idle frame sampled just outside the zone, mirrored across the zone edge (strength rises with hand travel). No new paint, but it IS reflected neighbour texture, which is the closest this gets to repainting; owner may reject it. Strike has a dark sky so it is almost invisible there; on shoji it leaves brown shards.
- `hybrid` (inverse warp + faint trail) was tried and dropped: the ghost hook and the shoji flex both stayed.
- Strike: rig eyeballed on the 480x848 idle (lock joints are ~35 px off the real glove, so they are not used for the mask); katana segment gated by pixel brightness so its dark halo is not pasted over the hair; slash crescents are procedural (`draw_strike_fx`) about the elbow. The first strike try (33 deg) dragged the blade across her face; the final keys are 13 deg + a 15/22 px shift.

```bash
python3 pipeline/src/assets/effects/fx_over_idle.py --warp-arm --warp-mode trail --vacate 1 --trail 2 \
  --swing-scale 2.0 --fx-scale 0.5 --fx-frames 2 \
  --out temp/renders/clips/measured-cut/measured-cut_attack-warp3_idle-alert_seed7.ogv \
  --crops-out game/art/concepts/cards/measured_cut-rig/attack-warp3-over-idle.crops.png
python3 pipeline/src/assets/effects/fx_over_idle.py --character strike --warp-arm --warp-mode trail --vacate 1 --trail 3 \
  --fx-scale 1.0 --fx-frames 2 --idle temp/renders/clips/strike/strike_blade-guard_idle-alert_seed7_fast.loop.ogv \
  --out temp/renders/clips/strike/strike_attack-warp3_idle-alert_seed7.ogv \
  --crops-out game/art/concepts/cards/strike-warp3-over-idle.crops.png
```

**Numbers (px, analytic from keys; arc = summed PCA length of the visible smear arcs):**

| Clip | Wrist rest to f08 | Wrist f04 to f08 | Far blade point rest to f08 | Slash arc length |
| :--- | :---: | :---: | :---: | :---: |
| measured-cut warp3 (x2.0, 2 smears, fx 0.5) | 34.9 | 57.8 | 66.1 | 170 (was 343 at fx 1.0) |
| measured-cut warp3 x1.5 | 26.8 | 43.9 | 50.5 | 170 |
| strike warp3 (fx 1.0, 2 smears) | 46.6 | 60.9 | 112 (blade runs off frame) | 42 |

**Honest flaws at 100% (see the two crops sheets; sheet labels still say smear_01 at f05 although with `--fx-frames 2` the smears sit on f06/f07):**
- Measured-cut: the arc is still about 3x the coil-to-slash wrist travel (170 vs 58), better than before (343) but not matched; `--fx-frames 1 --fx-scale 0.4` would match it, not rendered. Hand travel at x2.0 equals the old x2 clip (34.9), so "moves more" is only met by going higher, where the rigid copy gets messier.
- Measured-cut tearing/doubling: double cuff and a brown coat-sleeve shard near the old blade at f07/f08 (the rigid capsule includes sleeve), faint second hand at 2.0. No S-curve flex in the shoji any more, which was the section 5 problem. Ghost tip is gone with `--vacate 1`, replaced by reflected-texture patches.
- Strike: a faint dark ghost of the old glove/forearm remains on f07/f08 (dark on dark); the katana far end barely moves in frame because the pivot is the elbow and the blade leaves the frame; the blade copy overlaps her hair top. Slash crescents are small and read as streaks, not a katana cut.
- Background flex: none in `trail`; the only moving background is the feathered patch inside the arm capsule.
