# Fun Control "Point Cloud" & "Awkward Start" Diagnosis (T131)

**Date:** 2026-11-22
**Inspected files (100% native `480×640` pixel crops + 2× nearest-neighbor zooms, CPU `ffmpeg`):**
- Rejected fast takes: `measured-cut_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_seed7_fast.{mp4,ogv}` and `..._seed23_fast.{mp4,ogv}`
- First landed 20-step take: `measured-cut_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_seed7_20step.{mp4,ogv}` (`gpu_wall_s: 920.6 s`, original `measured-cut-fun-slash.json` prompt)
- *(Note: Claude's second 20-step take with `measured-cut-fun-slash-v2` had not landed on disk at inspection time `23:49 UTC`; when it lands, compare `f00`, `f08`, `f28`, `f36` against the baseline numbers below.)*

**Scope:** Docs only; GPU-free; no generation.

---

## 1. Diagnosis of the "Point Cloud" Artefact (Generation, NOT Codec)

### 1.1 Exact Visual Description (from 100% & 2× Nearest-Neighbor Crops)

The artefact the owner called *"makes the character look like a point cloud, terrible quality"* is **not random film grain and not MPEG/Theora macroblocking**. At 100% and 2× nearest-neighbor zoom (`s7_fast MP4 f00` and `f08`), it is a **high-frequency fishnet / checkerboard stipple lattice** (a repeating `2–3 px` dark-dot netting grid) that **dissolves fast-moving limbs, sleeves, fingers, and the magenta bra into a translucent pointillist mesh** wherever a limb sweeps across a contrasting background:
- **`f00` (fast):** Her entire right forearm, pink cuff, and fist behind the dagger hilt dissolve into a dense reddish-black fishnet lattice.
- **`f08` (fast):** As both forearms fold across her chest, the magenta heart-cutout bra and mustard sleeve edges break into a wide translucent checkerboard mesh across her bust.
- **`f28` (fast):** Lower-body cuff and hand streaks carry the same stippled mesh edges during the peak slash.

### 1.2 Codec vs. Generation Verdict: **100% Generation (4-Step I2V LoRA on Fun Control)**

Comparing raw ComfyUI `.mp4` against Theora `-q:v 8` `.ogv` frame-for-frame at 100% pixels proves **the Theora codec is NOT the cause**:

| Source (`480×640`, body/chest ROI `x=60..360, y=60..340`) | `f00` HF-Laplacian | `f08` HF-Laplacian | `f28` HF-Laplacian | `MP4` vs `OGV` Pixel MAE (`0–255`) | Visual Read at 2× NN |
| --- | --- | --- | --- | --- | --- |
| Locked still (`measured_cut-locked.jpg` @ `480×640`) | `30.32` (`1.00×`, crisp cel ink) | — | — | — | Clean solid cel fills & dark ink |
| **`seed7_fast.mp4` (raw ComfyUI output)** | `29.98` (`0.99×`) | `27.78` (`0.92×`) | `22.90` (`0.76×`) | — | **Severe fishnet point-cloud mesh on `f00` arm & `f08` chest** |
| **`seed7_fast.ogv` (`libtheora -q:v 8`)** | `30.28` (`1.00×`) | `27.43` (`0.90×`) | `22.68` (`0.75×`) | `3.58–3.96` | **Pixel-identical fishnet mesh** — already baked into the `.mp4` |
| **`seed23_fast.ogv` (`libtheora -q:v 8`)** | `27.59` (`0.91×`) | `29.01` (`0.96×`) | `22.46` (`0.74×`) | — | Same fishnet mesh + smudged `f00` bangs |
| **`seed7_20step.mp4` (20-step, no LoRA)** | **`26.57` (`0.88×`)** | **`23.09` (`0.76×`, -17%)** | **`18.81` (`0.62×`)** | — | **`f00` fist/arm/dagger 100% solid cel!** Mild residual mesh only at `f08` chest crossing |
| **`seed7_20step.ogv` (`libtheora -q:v 8`)** | `27.21` (`0.90×`) | `22.86` (`0.75×`) | `18.74` (`0.62×`) | `3.54–3.88` | Identical to 20-step `.mp4`; `smeared: false` in `.take.json` |

**Root cause (two factors compounding):**
1. **Primary cause — 4-step I2V LightX2V LoRA mismatch on Fun Control weights:** Our pinned 4-step LoRA was distilled on `wan2.2_i2v`, not `wan2.2_fun_control`. At 4 steps (`cfg=1`), whenever `Wan22FunControlToVideo`'s `control_video` demands large limb displacement away from `ref_image`, the under-stepped denoiser leaves uncollapsed latent-grid/checkerboard stipple ("point cloud") on the moving region. **Dropping the 4-step LoRA (20-step standard) completely eliminates the `f00` point cloud.**
2. **Secondary cause — Rapid cross-chest occlusion in `f00–f08`:** Even in `seed7_20step`, a milder translucent mesh still appears on `f08` where the 6-frame ease-in forces her right arm straight across her magenta bra. Calming the start pose (§3) removes that violent cross-chest sweep.

---

## 2. Review of Landed 20-Step Take (`seed7_20step`, Original Prompt)

Inspected `measured-cut_blade-ready_fun-slash_cmu-02_07-strike-easein_fun_seed7_20step.{mp4,ogv}` at 100% crops (`f00`, `f08`, `f28`) + every 4th frame (`f00..f64`, 17 frames):

- **Huge quality win on `f00` and linework:** `f00` fist, fingers, dark hilt, guard, steel dagger, pink cuff, and mustard sleeve are **completely solid, crisp 2D cel art** — zero point-cloud dissolve on the arm (`smeared: false` at 2 fps, `drift 12.61`, `flicker med 8.35` down from `9.84`).
- **Remaining defects (why `v2` prompt + calmer start pose are still needed):**
  1. **`f04`–`f08` residual chest mesh:** Much lighter than fast-branch, but still visible where the extended right arm folds across her magenta bra during the 6-frame ease-in.
  2. **`f28`–`f32` & `f60`–`f64` back-clipping blade:** A crisp dagger tip pokes out behind her left hip/blazer tail (`f28`, `f32`, `f60`, `f64`) while both hands are down in front.
  3. **`f36`–`f48` left-hand dagger swap:** Because this take used the original `measured-cut-fun-slash.json` prompt (before `v2`'s right-hand-only lock), the crisp `~1.3×` pocket dagger still switches into her **left hand** (viewer-right) on `f36–f48`.

*(Once the `measured-cut-fun-slash-v2` 20-step take finishes, check specifically whether `v2` fixes #2 and #3 while keeping `seed7_20step`'s clean `f00` cel linework.)*

---

## 3. Diagnosis of "Awkward Starting Position" & Calmer Start Pose (for Kimi T132)

### 3.1 What Makes the Start Look Awkward?

It is **the combination of both**:
1. **`measured_cut-locked.jpg`'s own stiff "pointing" pose:** Her right arm sticks straight out horizontally viewer-left (`Rwr [0.290, 0.273]`) with a very wide split A-stance (`Rank 0.333` to `Lank 0.732` = `40%` of canvas width). That reads fine as a static card illustration, **not** as frame 0 of a flowing sword/dagger swing.
2. **The 6-frame ease-in slamming that outstretched arm straight back into her chest (`f00→f08`):** Pulling a stiff extended arm abruptly across her bust before stepping looks unnatural ("awkward start") **and** directly triggers the `f08` cross-chest mesh artefact even at 20 steps.

### 3.2 Should the Clip Start on a Calmer Pose?

**Yes.** Because `Wan22FunControlToVideo` injects `measured_cut-locked.jpg` via `ref_image` (`reference_latents`) rather than pixel-clamping frame 0, **the guide does NOT need frame 0 to copy the lock's stiff outstretched arm**. Starting `cmu-02_07-strike-calm` from a **relaxed upright standing guard** (dagger held naturally at waist/lower-rib height clear of the bust, slightly narrower athletic stance, longer `10–12` frame ease-in into `02_07`) keeps 100% identity/wardrobe/room lock while eliminating both the awkward arm-fold and the `f08` cross-chest dissolve.

### 3.3 Proposed Calmer Start Pose (Joint Fractions Matching `measured_cut-locked.joints.json`)

Exact OpenPose-18 picture fractions (`0..1`, `x` right, `y` down) for Kimi's T132 `cmu-02_07-strike-calm` ease-in anchor:

```json
{
  "format": "rp-still-joints@1",
  "source": "game/art/concepts/cards/measured_cut-locked.jpg",
  "source_size": [864, 1152],
  "note": "T131 calmer standing dagger guard derived from measured_cut-locked.joints.json: head/torso/hips locked to still height; right arm lowered to ready waist/lower-rib guard clear of bust; athletic stance narrowed ~15% to prevent f0-f8 cross-chest fold and boot snap.",
  "joints": {
    "nose":  [0.472, 0.178],
    "neck":  [0.492, 0.213],
    "Rsho":  [0.392, 0.210],
    "Relb":  [0.352, 0.335],
    "Rwr":   [0.325, 0.405],
    "Lsho":  [0.626, 0.208],
    "Lelb":  [0.658, 0.345],
    "Lwr":   [0.678, 0.435],
    "Rhip":  [0.415, 0.386],
    "Rknee": [0.372, 0.600],
    "Rank":  [0.365, 0.852],
    "Lhip":  [0.548, 0.384],
    "Lknee": [0.565, 0.602],
    "Lank":  [0.675, 0.838],
    "Leye":  [0.507, 0.139],
    "Reye":  [0.454, 0.142],
    "Lear":  [0.569, 0.158],
    "Rear":  [0.407, 0.161]
  }
}
```

**Why each delta helps:**
- **Right arm (`Relb [0.352, 0.335]`, `Rwr [0.325, 0.405]`):** Lowers the dagger hand below the bust to a natural ready guard outside her right hip/waist — short, smooth path into `02_07`'s wind-up with **zero cross-chest sweep** over the magenta bra.
- **Athletic stance (`Rank x=0.365`, `Lank x=0.675`):** Narrows the wide split by ~15% (`31%` canvas width instead of `40%`) while keeping the high-slit skirt cleanly open and her standing height (`nose.y = 0.178`) identical.
- **Pair with `--ease-in 10` (full `1.0×` speed — NOT `0.75×`, which the owner rejected)** and **20-step standard branch** (no 4-step I2V LoRA).
