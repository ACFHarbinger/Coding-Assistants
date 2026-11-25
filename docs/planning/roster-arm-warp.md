# Roster Arm / Shield / Cloak Warp Spec & Prototype — `block` & `advance` (T197)

**Date:** 2026-11-24
**Author:** `gemini-2` (`agent/cursor`)
**Prototype CLI:** `pipeline/src/assets/effects/fx_over_idle_roster.py --warp` (CPU only — NumPy + Pillow inverse bilinear remap + `ffmpeg`/`ogv_encode`; zero edits to `fx_over_idle.py`).
**Upstream reference:** `gemini-1` T195 (`docs/planning/attack-fx-over-idle.md` §4, localized C¹ cosine-feathered capsule inverse warp over `measured-cut`).

---

## 1. Per-Character OpenPose-18 Joint Tables (`rp-still-joints@1`)

Measured from zoomed coordinate grids of the locked stills (`864×1152`) and cross-checked against frame `0` of each card's cleanest T177 idle take (`480×640`). Image-left is the character's right side (`R*`), matching `measured_cut-locked.joints.json`.

Tracked JSON files:
- `game/tools/art/comfyui/clips/motions/block-locked.joints.json` (`block-locked.jpg`)
- `game/tools/art/comfyui/clips/motions/advance-locked.joints.json` (`advance-locked.jpg`)

| Joint | `block` (`frac`) | `block` (`480×640 px`) | `advance` (`frac`) | `advance` (`480×640 px`) | Role in Warp / Pin |
| --- | :---: | :---: | :---: | :---: | --- |
| `nose` | `[0.491, 0.163]` | `(236, 104)` | `[0.421, 0.146]` | `(202, 93)` | Pinned (`w = 0`) |
| `neck` | `[0.523, 0.201]` | `(251, 129)` | `[0.454, 0.184]` | `(218, 118)` | Pinned (`w = 0`) |
| `Rsho` | `[0.435, 0.226]` | `(209, 144)` | `[0.356, 0.222]` | `(171, 142)` | Pin anchor (shield / sword shoulder) |
| `Relb` | `[0.343, 0.313]` | `(164, 200)` | `[0.301, 0.358]` | `(144, 229)` | **Primary pivot** (`block` shield / `advance` sword) |
| `Rwr` | `[0.255, 0.389]` | `(122, 249)` | `[0.227, 0.486]` | `(109, 311)` | Moving grip (`block` shield boss / `advance` sword hilt) |
| `Lsho` | `[0.644, 0.219]` | `(309, 140)` | `[0.574, 0.219]` | `(276, 140)` | Pinned (`w = 0`) |
| `Lelb` | `[0.782, 0.326]` | `(376, 209)` | `[0.630, 0.358]` | `(302, 229)` | Pinned (`block`) / **Cloak-arm pivot** (`advance`) |
| `Lwr` | `[0.833, 0.455]` | `(400, 291)` | `[0.667, 0.479]` | `(320, 307)` | Pinned (`block`) / Moving trailing hand (`advance`) |
| `Rhip` | `[0.468, 0.500]` | `(224, 320)` | `[0.375, 0.451]` | `(180, 289)` | Pinned (`w = 0`) |
| `Rknee` | `[0.278, 0.646]` | `(133, 413)` | `[0.426, 0.660]` | `(204, 422)` | Pinned (`block` thigh pin boundary / `advance` front leg) |
| `Rank` | `[0.130, 0.865]` | `(62, 553)` | `[0.370, 0.885]` | `(178, 567)` | Pinned (`w = 0`) |
| `Lhip` | `[0.630, 0.486]` | `(302, 311)` | `[0.523, 0.438]` | `(251, 280)` | Pinned (`w = 0`) |
| `Lknee` | `[0.588, 0.729]` | `(282, 467)` | `[0.551, 0.660]` | `(264, 422)` | Pinned (`w = 0`) |
| `Lank` | `[0.829, 0.885]` | `(398, 567)` | `[0.579, 0.865]` | `(278, 553)` | Pinned (`w = 0`) |

---

## 2. Per-Character Warp Masks, Pin Boundaries & Bijectivity Budget

To avoid inverse-map folds (duplicate edge echoes) on a flattened 2D idle frame without a background matte split, peak boundary displacement `|Δ|` must remain strictly below `~0.65 × (r_outer - r_core)` and never pull pixels inward from an image border (`src_x > w - 1`).

| Card / Region | Shape Primitive (`480×640`) | Pivot (`480×640`) | Rigid Core `r_core` | C¹ Cosine Feather `r_outer` | Pin Boundaries (`w → 0`) | Peak Keyframe (`rot_deg`, `dx`, `dy`) |
| --- | --- | :---: | :---: | :---: | --- | --- |
| **`block` — Kite shield + shield arm** | Convex 6-vertex kite shield `(122,134), (188,206), (150,324), (46,464), (28,336), (58,188)` + segment `Relb → Rwr` | `0.45·Rsho + 0.55·Relb + (7, 19)` ≈ `(192, 220)` | `4 px` (whole shield polygon `dist = 0`) | `34 px` (into starfield) | Torso/bust pin `x ∈ [180, 196]`; forward-thigh diagonal pin `(x-150)·0.80 + (y-324)·0.60 ∈ [2, 16]` | `f04`: `(-2.2°, +1.5, +3.5)` dip; **`f05`: `(+3.8°, -3.5, -9.5)` shield raise**; `f06`: `(+2.8°, +2.0, -7.5)` impact brace |
| **`advance` — Region A (sword forearm + blade)** | 2-segment capsule `Relb (144,229) → Rwr (109,311) → tip (6,580)` | `Relb (144, 229)` | `14 px` | `44 px` | Waist/hip pin `x ∈ [138, 158]`; upper-bust pin `y ∈ [214, 234]` | `f04`: `(-1.8°, +1.5, -2.0)` coil; **`f06`: `(+2.6°, -3.5, +3.0)` forward surge** |
| **`advance` — Region B (billowing cloak + left arm)** | Convex 5-vertex cloak polygon `(316,252), (474,326), (476,598), (358,626), (316,424)` + segment `Lelb → Lwr` | `Lelb (302, 229)` | `8 px` | `44 px` | Torso/legs pin `x ∈ [294, 314]`; upper-shoulder/diamond pin `y ∈ [220, 242]`; right frame-border pin `x ∈ [458, 476]` | `f04`: `(+2.0°, +1.0, +2.5)` gather; **`f06`: `(-3.8°, +3.5, -11.5)` upward cloak billow** |

### FX Tracking Synchronization
- **`block --warp`:** `_make_block_fx` transforms all 6 `SHIELD_VERTS`, the upper-right chamfer glint (`f03–f04`), the hexagonal barrier ring (`f05–f07`), and the parry impact star (`f05–f06`) by the exact same `BLOCK_WARP_KEYS[f]` transform around the shield pivot, so the barrier hugs the lifted shield pixel-for-pixel.
- **`advance --warp`:** `_make_advance_fx` transforms the sword crossguard glint (`f03–f04`), blade-edge streak (`f06`), and blade-tip flash (`f06`) by `ADVANCE_SWORD_WARP_KEYS[f]` around `Relb`.

---

## 3. Honest 100% Native-Pixel Crop Audit (No Claims)

Inspected both committed 100% native-pixel `4×2` crop sheets (`f00`, `f04`, `f05`, `f06`, `f07`, `f08`, `f10`, `f15`) at `480×640`:

### 3.1 `block` (`game/art/concepts/cards/block-warp-over-idle.crops.png`)
- **Cleanest candidate across the roster:**
  - The entire rigid kite shield dips subtly on `f04`, snaps visibly upward on `f05` (`~12–14 px` lift) inside the tracked hexagonal cel barrier, braces into the `f06` parry burst, and recovers smoothly across `f07–f11`.
  - **Zero folds, zero bottom-tip echo, zero shield bending**, and her face, hair, bust, torso, and legs stay **100% pixel-identical** to `block_shield-guard_idle-breeze_seed42_fast.ogv`.
  - Because `block` sits on a dark starfield with no architectural background lines, there is **zero visible geometric background warping**.
- **Minor honest observation (visible on close freeze-frame inspection):**
  - Tiny 1–2 px background star dots inside the `4..34 px` feather halo drift/elongate by ~2–4 px around the shield perimeter on `f05–f06`; unnoticeable at `16 fps`.

### 3.2 `advance` (`game/art/concepts/cards/advance-warp-over-idle.crops.png`)
- **What is clean:**
  - **Zero blade-tip fold and zero right-edge border-clamp streaks** (enforced by the bijective displacement cap and upward/outward cloak lift + right-edge pin).
  - The sword forearm & ornate blade coil slightly on `f04` and surge forward on `f06` while the burgundy cloak & trailing left hand lift and billow upward (`~12 px`) in sync with the crimson/gold wind trails; face, bust, waist, thighs, and boots stay **100% pixel-identical** to `advance_cloak-guard_idle-breeze_seed11_fast.ogv`.
- **Honest limitations (visible at 100% crops):**
  - **Background diamond flex:** straight glowing orange geometric diamond beams cross behind both the sword (`x ≈ 20..120, y ≈ 260..480`) and the upper cloak (`x ≈ 350..460, y ≈ 240..360`). Inside the `14..44 px` feather zone on peak frames (`f05–f06`), those orange beams visibly flex by ~3–6 px (softer than `measured-cut`'s crisp shoji mullions, but still noticeable on freeze-frames).
  - **Modest sword arc:** because the ornate sword extends `~375 px` from `Relb`, keeping the 2D inverse warp strictly fold-free caps total sword rotation to `4.4°` peak-to-peak (`-1.8° → +2.6°`, ~`15–18 px` tip travel). A dramatic wide sword swing without orange-beam distortion would require a separate foreground/background matte split.

---

## 4. Reproduction & Outputs

```bash
python3 pipeline/src/assets/effects/fx_over_idle_roster.py --warp
```

- Local gitignored `.ogv` renders (verified via `ffprobe`: `theora`, `480×640`, `16 fps`, `1.00 s`):
  - `temp/renders/clips/block/block_warp_idle-breeze_seed42.ogv`
  - `temp/renders/clips/advance/advance_warp_idle-breeze_seed11.ogv`
- Committed 100% native-pixel crop QA sheets:
  - `game/art/concepts/cards/block-warp-over-idle.crops.png`
  - `game/art/concepts/cards/advance-warp-over-idle.crops.png`
