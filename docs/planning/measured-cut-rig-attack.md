# `measured-cut` 2D Rig Dagger Attack — Keyframe Spec & FX Plan (T137)

**Date:** 2026-11-23
**Source still:** `game/art/concepts/cards/measured_cut-locked.jpg` (`864×1152`, sha256 `4edc7273…`)
**Part set:** `game/art/concepts/cards/measured_cut-rig/parts.json` (`rp-rig-parts@1`, Kimi T136 — 19 parts + `background_plate.png`)
**Timing:** **24 fps** (`96 frames`, `f00`–`f95` = **4.00 s** exact loop; `f96 == f00`). Animated **on twos** (`12` drawings/s) during breath, anticipation, and recovery, and **on ones** (`24` drawings/s) across the explosive strike/smear/impact (`f28`–`f35`) so the slash snaps crisply without feeling choppy.
**Scope:** Docs only; GPU-free; no generation. Built for Cursor's `rig_preview.py` (`rp-rig-keys@1`, T138) and Claude's rig assembly (T140).

---

## 1. Rig Hierarchy, Sign Conventions & `uncut` Safe Bounds

All part names and pivots match Kimi's `parts.json` (`864×1152` canvas, `x` right, `y` down):
- **Rotation convention:** Degrees **clockwise (`+`)** / **counter-clockwise (`-`)** around each part's `pivot` (local delta relative to parent; `0°` = exact `measured_cut-locked.jpg` rest pose).
- **Offset convention:** `(dx, dy)` in full-canvas `864×1152` pixels (`-dx` = viewer-left / toward target; `+dy` = downward).
- **Parent-child chains:**
  - `root` (virtual hip/pelvis driver `hip_shift`) → `torso` (`[425, 245]` `neck`), `skirt_front` & `skirt_back` (`[425, 444]`), `leg_R` (`[350, 445]`) → `boot_R` (`[288, 985]`), `leg_L` (`[478, 440]`) → `boot_L` (`[632, 958]`)
  - `torso` → `head_face` (`[425, 245]` `neck`) → `hair_front` (`[393, 52]`), `hair_back` (`[372, 52]`)
  - `torso` → `upper_arm_R` (`[335, 240]` `Rsho`) → `forearm_R` (`[354, 288]` `Relb`) → `hand_R` (`[251, 314]` `Rwr`) → `dagger` (`[251, 314]` `Rwr`)
  - `torso` → `upper_arm_L` (`[548, 235]` `Lsho`) → `forearm_L` (`[565, 409]` `Lelb`) → `hand_L` (`[598, 484]` `Lwr`)
  - `torso` → `blazer_tail_R` (`[335, 240]`), `blazer_tail_L` (`[548, 235]`)

**Safe bounds from `parts.json` `uncut` notes (prevents rig-seam gaps):**
- `torso` rotation kept within **`[-8°, +6°]`** (avoids shoulder-yoke seam gaps on big leans).
- `head_face` local counter-rotation kept within **`[-6°, +7°]`** (choker/neck band stays cleanly seated).
- `dagger` stays **rigidly parented to `hand_R`** (`[-4°, +8°]` subtle wrist-snap only; `dx=0, dy=0`) — guarantees **zero floating, zero clipping, zero lengthening, and zero left-hand swaps**.
- `boot_R` / `boot_L` stay **planted on the tatami** (legs rotate `≤ ±4°` around `Rhip`/`Lhip` with `boot` counter-rotation so her feet never skate or squat; `nose.y` stays within `±1%` of standing height!).

---

## 2. 24 fps Keyframe Table (`96` Frames / `4.00 s` Loop-Safe Attack)

| Frame (Time) | Phase / Cadence | Easing Out | `hip_shift` `(dx, dy)` | `torso` rot | `head_face` (local) | `upper_arm_R` / `forearm_R` / `hand_R` / `dagger` | `upper_arm_L` / `forearm_L` / `hand_L` | `hair_back` / `blazer_tail_R,L` / `skirt_front,back` (lag) | `leg_R,L` (planted) | Viewer Read (Attack, Not Step-Back) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`f00`** (0.00 s) | Neutral Lock (on 2s) | `ease_in_out` | `(0, 0)` | `0°` | `0°` | `0° / 0° / 0° / 0°` | `0° / 0° / 0°` | `0° / 0°, 0° / 0°, 0°` | `0°, 0°` | Exact locked card guard; seamless loop anchor (`f96 == f00`). |
| **`f08`** (0.33 s) | Ready Inhale (on 2s) | `ease_in_out` | `(0, -3)` | `0°` | `-1°` | `+2° / +2° / 0° / 0°` | `-2° / -2° / 0°` | `+1° / +1°, -1° / 0°, 0°` | `0°, 0°` | Subtle living breath; alerts viewer before the coil. |
| **`f16`** (0.67 s) | Anticipation Start (on 2s) | `ease_out` | `(+10, +4)` | `+4°` | `-4°` | `+22° / +18° / +10° / +6°` | `-10° / -14° / -6°` | `+3° / +4°, +3° / +2°, +2°` | `+2°, +1°` | Weight loads onto rear foot; dagger raises high-right to strike (feet planted — clearly loading, not retreating). |
| **`f24`** (1.00 s) | **Coil Peak** (hold `f24–f27`) | `linear` (hold) | `(+14, +6)` | `+6°` | `-6°` | `+34° / +26° / +14° / +8°` | `-14° / -18° / -8°` | `+8° / +8°, +7° / +5°, +4°` | `+3°, +2°` | Crisp 4-frame anticipation hold (`f24–f27`); eyes locked dead-on viewer; coiled spring silhouette reads as imminent attack. |
| **`f28`** (1.17 s) | **Drive Launch** (on 1s) | `ease_in` | `(-12, +2)` | `-3°` | `+3°` | `+8° / +20° / +12° / +8°` | `+4° / -8° / -4°` | `+12° / +10°, +9° / +6°, +5°` | `-2°, -1°` | **Kinetic chain:** hips & torso snap forward-left FIRST while forearm, dagger, and ponytail drag behind. |
| **`f29`** (1.21 s) | **Smear 1 — Upper Arc** (on 1s) | `linear` | `(-18, +3)` | `-5°` | `+5°` | `-22° / -18° / -10° / -4°` | `+10° / +4° / +4°` | `+6° / +2°, +2° / +2°, +2°` | `-3°, -2°` | Blade accelerates across upper-front; **FX `smear_01` ON** (upper silver-ivory crescent). |
| **`f30`** (1.25 s) | **Smear 2 — Peak Velocity** (on 1s) | `linear` | `(-24, +4)` | `-7°` | `+6°` | `-48° / -24° / -12° / hidden` | `+15° / +10° / +8°` | `-4° / -6°, -8° / -4°, -3°` | `-4°, -2°` | Maximum cut speed across target line; **`dagger` hidden 1 frame, FX `smear_02` ON** (full diagonal crescent arc). |
| **`f31`** (1.29 s) | **Smear 3 — Brake Wake** (on 1s) | `ease_out` | `(-28, +5)` | `-8°` | `+7°` | `-62° / -14° / -8° / -4°` | `+17° / +12° / +10°` | `-12° / -11°, -13° / -7°, -6°` | `-4°, -3°` | Rigid `dagger` snaps back visible in `hand_R`; **FX `smear_03` ON** (thin fading wake tail). |
| **`f32`** (1.33 s) | **IMPACT POSE + FLASH** (on 1s) | `ease_out` | `(-30, +6)` | `-8°` | `+7°` | `-66° / -12° / -6° / -4°` | `+18° / +14° / +10°` | `-16° / -14°, -16° / -9°, -8°` | `-4°, -3°` | **Peak upright diagonal cut** (`nose.y` drop `< 1%`, zero squat); **FX `impact_flash` ON (1 frame)**; left counterbalance arm wide & clear of skirt. |
| **`f35`** (1.46 s) | **Hit-Stop & Overlap Peak** (hold `f33–f39`) | `ease_out` | `(-29, +5)` | `-8°` | `+7°` | `-64° / -11° / -5° / -3°` | `+18° / +14° / +10°` | **`-20° / -15°, -17° / -11°, -9°`** | `-4°, -3°` | Body holds crisp impact pose (`f33–f39`) while ponytail, blazer tails, and skirt hit peak rotational follow-through (`3` frames after impact). |
| **`f39`** (1.63 s) | **Hold End / Cloth Settle** (on 2s) | `ease_in_out` | `(-28, +5)` | `-7°` | `+6°` | `-62° / -10° / -5° / -2°` | `+16° / +12° / +8°` | `-8° / -6°, -7° / -4°, -4°` | `-3°, -2°` | Clean readable attack hold ends; cloth settles smoothly with zero freeze-pop. |
| **`f48`** (2.00 s) | Recovery Start (on 2s) | `ease_in_out` | `(-18, +3)` | `-5°` | `+4°` | `-40° / -8° / -4° / -1°` | `+10° / +8° / +5°` | `-2° / -2°, -3° / -2°, -2°` | `-2°, -1°` | Pushes cleanly off lead foot back toward neutral; right arm retracts along outer arc (never crossing bust). |
| **`f60`** (2.50 s) | Mid-Recovery (on 2s) | `ease_in_out` | `(-6, +1)` | `-2°` | `+2°` | `-14° / -4° / -2° / 0°` | `+4° / +3° / +2°` | `+3° / +3°, +2° / +2°, +1°` | `-1°, 0°` | Smooth weight re-centering; slight positive cloth counter-swing (`+3°`) sells weight. |
| **`f70`** (2.92 s) | Return Arrival (on 2s) | `ease_out` | `(0, 0)` | `0°` | `0°` | `0° / 0° / 0° / 0°` | `0° / 0° / 0°` | `+2° / +2°, +1° / +1°, +1°` | `0°, 0°` | Body arrives at exact locked guard; hair/blazer take 4 more frames to finish settling. |
| **`f76`** (3.17 s) | Exhale Settle (on 2s) | `ease_in_out` | `(0, +2)` | `0°` | `+1°` | `-1° / 0° / 0° / 0°` | `+1° / +1° / 0°` | `0° / 0°, 0° / 0°, 0°` | `0°, 0°` | Calm post-strike exhale; all secondary motion damped to rest. |
| **`f86`** (3.58 s) | Idle Breath (on 2s) | `ease_in_out` | `(0, -2)` | `0°` | `-1°` | `+1° / +1° / 0° / 0°` | `-1° / -1° / 0°` | `0° / 0°, 0° / 0°, 0°` | `0°, 0°` | Subtle combat idle breath bridging back into the loop. |
| **`f95`** (3.96 s) | Loop Close (`→ f00`) | `ease_in_out` | `(0, 0)` | `0°` | `0°` | `0° / 0° / 0° / 0°` | `0° / 0° / 0°` | `0° / 0°, 0° / 0°, 0°` | `0°, 0°` | Exact `0° / (0, 0)` match to `f00` — **zero loop seam**. |

---

## 3. Smear & Impact FX Plan (Krita / OpenToonz Overlay Layers)

Rendered as **4 transparent `864×1152` RGBA PNG overlay frames** composited above `dagger` in painter order (authored in Krita or OpenToonz per `.agent/workflows/sprite-rig-2d.md`, zero generative smear):

1. **`fx_smear_01.png` (`f29` only):** Tight curved crescent arc tracing the dagger tip's upper sweep (`~35°` arc), flat warm-ivory core (`#FFF7E6` at `85%` alpha) edged with crisp dark cel ink (`#1E1824`) and 2 short motion lines trailing the upper edge.
2. **`fx_smear_02.png` (`f30` only, rigid `dagger.png` hidden):** Full high-speed diagonal slash crescent (`~85°` arc spanning `f29→f31` tip path), razor-sharp leading edge in bright warm-white (`#FFFDF5`) stepping down into cool steel-grey (`#C8CEDB`) with notched cel-animated trailing streaks (classic 2D anime smear — zero airbrushed blur or point-cloud noise!).
3. **`fx_smear_03.png` (`f31` only, rigid `dagger.png` visible again):** Thin tapered wake ribbon (`~30°` arc) detaching behind the braking blade tip (`50%` alpha warm-ivory + fine ink tail) to bridge `f30` smoothly into the solid `f32` blade.
4. **`fx_impact_flash.png` (`f32` only — 1 white flash frame):** Crisp 4-point cel impact star (`#FFFFFF` core with `#FFE2A8` sunset rim) centered at the `f32` dagger tip + optional `12%` opacity warm-white full-frame impact pop on `f32` only (gone completely on `f33`). Gives the strike immediate game-feel "hit" punch without distorting a single pixel of the character!

*(Optional Claude T140 gentle Wan post-pass — only with owner go: if tested later, restrict to `denoise ≤ 0.20` or subtle idle-breath/hair shimmer only; never let Wan re-synthesize the limbs or blade!)*

---

## 4. `rp-rig-keys@1` Data Mapping (for Cursor T138 `rig_preview.py`)

Each row in §2 maps directly to a deterministic JSON keyframe file for `game/tools/art/rig_preview.py`:

```json
{
  "format": "rp-rig-keys@1",
  "parts": "game/art/concepts/cards/measured_cut-rig/parts.json",
  "fps": 24,
  "frames": 96,
  "loop": true,
  "fx_overlays": {
    "29": "fx/fx_smear_01.png",
    "30": "fx/fx_smear_02.png",
    "31": "fx/fx_smear_03.png",
    "32": "fx/fx_impact_flash.png"
  },
  "hide_parts": {
    "30": ["dagger"]
  },
  "keyframes": [
    {
      "frame": 0,
      "easing": "ease_in_out",
      "root": {"dx": 0, "dy": 0},
      "parts": {
        "torso": {"rot": 0},
        "head_face": {"rot": 0},
        "upper_arm_R": {"rot": 0},
        "forearm_R": {"rot": 0},
        "hand_R": {"rot": 0},
        "dagger": {"rot": 0}
      }
    }
  ]
}
```

---

## 5. Verification Against T111 10-Point Animation-Principles Checklist

| # | Principle | How This 2D Rig Keyframe Table Satisfies It |
| --- | --- | --- |
| 1 | **Anticipation** | `f12–f27` (`0.63 s` coil + 4-frame `f24–f27` peak hold) clearly loads weight and raises the blade before release. |
| 2 | **Upright height lock** | `hip_shift dy` stays within `[-3, +6] px` on `1152 px` canvas (`< 0.8%` height variance — zero squat!). |
| 3 | **Weight transfer** | `hip_shift dx` drives `+14 px` (load) → `-30 px` (strike) → `0 px` (recover) while `boot_R`/`boot_L` stay planted. |
| 4 | **Hip-to-shoulder chain** | `f28` snaps `hip_shift` and `torso` forward-left `1–2` frames before `forearm_R` and `dagger` whip through on `f29–f31`. |
| 5 | **Fast strike + readable hold** | `4`-frame explosive cut (`f28–f31` on ones) into a `7`-frame impact hold (`f32–f39`) so the player reads the strike cleanly. |
| 6 | **Eyes & head lead** | `head_face` counter-rotates (`-6°` on coil, `+7°` on impact) so her eyes stay locked straight onto the viewer on all 96 frames. |
| 7 | **Attack silhouette clarity** | High-to-low diagonal slash with `3` cel smear arcs + `1` white impact flash — zero step-back, zero aimless waving. |
| 8 | **Counterbalance separation** | `upper_arm_L` / `forearm_L` / `hand_L` open cleanly (`+18° / +14° / +10°`) outside her left hip on impact, clear of skirt. |
| 9 | **Follow-through & overlap** | `hair_back`, `blazer_tail_R/L`, and `skirt_front/back` peak `3` frames after impact (`f35`) and settle smoothly through `f39` and `f74`. |
| 10 | **Clean loop recovery** | Slow, controlled recovery (`f40–f70`, `1.25 s`) + idle breath (`f72–f95`) returns to exact `0° / (0, 0)` at `f95 → f00`. |

---

## 6. v2 Safe-Range Bounds & Reduced Keyframe Table (`attack.v2.json`, Sprint 26 T143)

Kimi's v2 part cut-out (`game/art/concepts/cards/measured_cut-rig/parts.json`, `rest_diff.mean_abs = 0.0`, `max_abs = 0`, corrected right-elbow pivot `[308, 281]`) provides exact per-part `hidden_depth_px` continuation bounds. The v1 table (`attack.json`) exceeded those depths (e.g. `upper_arm_R -66°`, `forearm_L -18°`, `hair_back -20°`), tearing shoulder yokes, detaching `forearm_L` (`hidden_depth_px = 0`), and dragging background pockets baked into `hair_back` / `skirt_back`.

**v2 design rule:** Keep every part strictly inside its painted continuation depth so **zero seams or unpainted gaps ever open**, and let the **3 drawn cel smear frames (`f29–f31`) + 1-frame white impact flash (`f32`)** sell the explosive slash energy.

### 6.1 Per-Part Safe Bounds (Verified Against Kimi v2 `parts.json`)

| Part(s) | Pivot (v2) | `hidden_depth_px` | Governing `uncut` Constraint | v1 Peak | **v2 Safe Bound** |
| --- | --- | --- | --- | --- | --- |
| `root` (`hip_shift`) | canvas | `boot_L: 0`, `boot_R: 11` | Boots must stay planted with no background gap | `(-30, +6)` | **`dx ∈ [-12, +6]`, `dy ∈ [-2, +4]` px** |
| `torso` | `[425, 245]` | `181` (`skirt_front: 28`) | Blazer yoke rides torso; shirt knot crosses waist (`28 px / 200 px ≈ 8°` max) | `[-8°, +6°]` | **`[-4°, +3°]`** (`≤ 14 px` waist travel) |
| `head_face` | `[425, 245]` | `0` (`hair_front: 35`) | Choker/neck band & inner bangs ride head | `[-6°, +7°]` | **`[-3°, +4°]`** (counter-rotates to lock gaze) |
| `upper_arm_R` | `[335, 240]` | `155` (`blazer_tail_R: 54`) | Shoulder yoke + `blazer_tail_R` `54 px` (`~30°` max) | `[-66°, +34°]` | **`[-22°, +14°]`** |
| `forearm_R` | **`[308, 281]`** | `167` | Corrected real elbow pivot; stays clean under `upper_arm_R` | `[-24°, +26°]` | **`[-14°, +12°]`** |
| `hand_R` / `dagger` | `[251, 314]` | `30` / `0` | Rigidly locked to `Rwr`; zero float/clip/swap | `[-12°, +14°]` | **`hand_R [-6°, +6°]`, `dagger [-4°, +4°]`** |
| `upper_arm_L` | `[548, 235]` | `119` (`blazer_tail_L: 50`) | `blazer_tail_L` `50 px` continuation | `[-14°, +18°]` | **`[-6°, +8°]`** |
| `forearm_L` / `hand_L` | `[565, 409]` / `[598, 484]` | **`0` / `0`** | Pink wrist bracelet on `forearm_L`; **zero hidden fill** | `[-18°, +14°]` | **`forearm_L [-4°, +5°]`, `hand_L [-2°, +3°]`** |
| `hair_back` / `hair_front` | `[372, 52]` / `[393, 52]` | `133` / `35` | Window pockets & warm sliver ride inside `hair_back` | `[-20°, +12°]` | **`hair_back [-7°, +5°]`, `hair_front [-5°, +4°]`** |
| `blazer_tail_R` / `L` | `[335, 240]` / `[548, 235]` | `54` / `50` | `50 px / 300 px ≈ 9.5°` max before gap | `[-17°, +10°]` | **`[-6°, +4°]` / `[-7°, +4°]`** |
| `skirt_front` / `skirt_back` | `[425, 444]` | `28` / `255` | `skirt_front` `28 px`; floor shadow pool rides `skirt_back` | `[-11°, +6°]` | **`skirt_front [-4°, +3°]`, `skirt_back [-2°, +2°]`** |
| `leg_R` / `leg_L` | `[350, 445]` / `[478, 440]` | `135` / `183` | `boot_L` `0 px`, `boot_R` `11 px` — keep stance grounded | `[-4°, +3°]` | **`[-2°, +1.5°]`** |

### 6.2 Reduced v2 Keyframe Table (`game/art/concepts/cards/measured_cut-rig/attack.v2.json`)

Cumulative blade-tip arc remains a crisp **`89°` total sweep** (`+39°` high coil → `-50°` low diagonal cut across `torso + upper_arm_R + forearm_R + hand_R + dagger`), amplified visually by the 4 overlay frames (`fx_smear_01..03` on `f29–f31` + `fx_impact_flash` on `f32`):

| Frame | Phase | Easing | `root (dx, dy)` | `torso` / `head` | `arm_R` (`up/fore/hand/dag`) | `arm_L` (`up/fore/hand`) | `hair_b,f` / `blazer_R,L` / `skirt_f,b` | `leg_R,L` | FX / Viewer Read |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`f00`** | Rest Lock | `ease_in_out` | `(0, 0)` | `0° / 0°` | `0 / 0 / 0 / 0` | `0 / 0 / 0` | `0,0 / 0,0 / 0,0` | `0, 0` | Exact `rest_diff = 0.0` lock. |
| **`f08`** | Inhale | `ease_in_out` | `(0, -2)` | `0° / -0.5°` | `+2 / +1 / 0 / 0` | `-1 / -1 / 0` | `+1,+1 / +1,-1 / 0,0` | `0, 0` | Subtle living breath. |
| **`f16`** | Coil Start | `ease_out` | `(+4, +2)` | `+2° / -2°` | `+9 / +8 / +4 / +2` | `-4 / -3 / -1` | `+2,+2 / +2,+2 / +1,+1` | `+1, +0.5` | Weight loads onto rear foot; blade lifts high-right. |
| **`f24`** | Coil Peak (hold `f24–f27`) | `linear` | `(+6, +3)` | `+3° / -3°` | `+14 / +12 / +6 / +4` | `-6 / -4 / -2` | `+5,+4 / +4,+4 / +3,+2` | `+1.5, +1` | Loaded spring (`+39°` blade elevation); eyes locked on viewer. |
| **`f28`** | Drive Launch (on 1s) | `ease_in` | `(-4, +1)` | `-1° / +1°` | `+4 / +10 / +5 / +4` | `+2 / -2 / -1` | `+5,+4 / +4,+4 / +3,+2` | `-1, -0.5` | Hips/torso snap forward-left while forearm & ponytail drag. |
| **`f29`** | Smear 1 (on 1s) | `linear` | `(-7, +2)` | `-2.5° / +2.5°` | `-8 / -6 / -3 / -2` | `+4 / +2 / +1` | `+2,+1 / +1,+1 / +1,0` | `-1.5, -1` | **`fx_smear_01` ON** (upper ivory-silver crescent). |
| **`f30`** | Smear 2 (on 1s) | `linear` | `(-10, +3)` | `-3.5° / +3.5°` | `-16 / -12 / -5 / -4` | `+6 / +4 / +2` | `-2,-2 / -3,-4 / -2,-1` | `-2, -1` | **`fx_smear_02` ON** (`dagger` hidden 1 frame when FX added; full diagonal slash arc). |
| **`f31`** | Smear 3 (on 1s) | `ease_out` | `(-11, +3.5)` | `-4° / +4°` | `-20 / -14 / -6 / -4` | `+7 / +4.5 / +2.5` | `-5,-4 / -5,-6 / -3,-1.5` | `-2, -1.5` | **`fx_smear_03` ON** (blade reappears + fading wake). |
| **`f32`** | **IMPACT + FLASH** | `ease_out` | `(-12, +4)` | `-4° / +4°` | `-22 / -14 / -6 / -4` | `+8 / +5 / +3` | `-6,-4.5 / -5.5,-6.5 / -3.5,-2` | `-2, -1.5` | **`fx_impact_flash` ON** (1-frame white star); crisp `-50°` upright cut, zero seams. |
| **`f35`** | Hit-Stop Overlap | `ease_out` | `(-11.5, +3.5)` | `-4° / +4°` | `-21 / -13 / -5 / -3` | `+8 / +5 / +3` | **`-7,-5 / -6,-7 / -4,-2`** | `-2, -1.5` | Hair, blazer tails, and skirt hit peak 3-frame follow-through during hold. |
| **`f39`** | Hold End | `ease_in_out` | `(-11, +3)` | `-3.5° / +3.5°` | `-20 / -12 / -5 / -2` | `+7 / +4 / +2` | `-3,-2 / -3,-3 / -2,-1` | `-1.5, -1` | Clean readable attack hold ends. |
| **`f48`** | Recovery Start | `ease_in_out` | `(-7, +2)` | `-2.5° / +2.5°` | `-13 / -8 / -3 / -1` | `+4 / +3 / +1` | `-1,-1 / -1,-1 / -1,0` | `-1, -0.5` | Smooth return off lead foot. |
| **`f60`** | Mid-Recovery | `ease_in_out` | `(-2, +0.5)` | `-1° / +1°` | `-5 / -3 / -1 / 0` | `+2 / +1 / +0.5` | `+2,+1 / +1,+1 / +1,0` | `-0.5, 0` | Subtle `+2°` cloth counter-swing on arrival. |
| **`f70`** | Return Lock | `ease_out` | `(0, 0)` | `0° / 0°` | `0 / 0 / 0 / 0` | `0 / 0 / 0` | `+1,+1 / +1,+1 / 0,0` | `0, 0` | Body back at exact rest pose. |
| **`f76`** | Exhale Settle | `ease_in_out` | `(0, +1.5)` | `0° / +0.5°` | `-1 / 0 / 0 / 0` | `+0.5 / +0.5 / 0` | `0,0 / 0,0 / 0,0` | `0, 0` | Secondary motion damped. |
| **`f86`** | Idle Breath | `ease_in_out` | `(0, -1.5)` | `0° / -0.5°` | `+1 / +0.5 / 0 / 0` | `-0.5 / -0.5 / 0` | `0,0 / 0,0 / 0,0` | `0, 0` | Living combat breath before loop. |
| **`f95`** | Loop Close (`→ f00`) | `ease_in_out` | `(0, 0)` | `0° / 0°` | `0 / 0 / 0 / 0` | `0 / 0 / 0` | `0,0 / 0,0 / 0,0` | `0, 0` | Exact `0° / (0, 0)` match to `f00`. |

*(Note: `attack.v2.json` ships ready to run through `rig_preview.py` right now without missing-file errors; once the 4 RGBA FX PNGs from §3 are drawn, add the `fx_overlays` and `"hide_parts": {"30": ["dagger"]}` keys shown in §4.)*
