# CMU Motion-Guide Previews Review & Fun Control Prompts (T118)

**Date:** 2026-11-22
**Reviewed previews (Kimi T116, in `art-lab/temp/renders/clips/motions/`):**
- `cmu-02_07-strike` (`02_07.bvh`, `f1686–2045`)
- `cmu-13-17-counter` (`13_17.bvh`, `f536–895`)
- `cmu-02_05-thrust` (`02_05.bvh`, `f1186–1545`)
- `cmu-135_01-parry` (`135_01.bvh`, `f3621–3980`)

**Scope:** Independent by-eye review of all 4 `composite.png` + `strip_skeleton.png` + `guide.json` outputs against the T111 10-point animation-principles checklist (`docs/planning/attack-defence-motion-sources.md` §5) and `docs/planning/clip-lessons.md`. **Docs only; GPU-free; no generation.** Owner task `a536d5147f2a416c93e332f594bf469f` stays the approval gate before any Fun Control run.

---

## 1. Executive Ranking & Attack vs. Step-Back Read

| Rank | Candidate | Source & Window | `fit_mean_error_px` | `nose_y` / `pelvis_y` range | Viewer Read: Attack vs. Step-Back | Recommendation for Owner |
| --- | --- | --- | --- | --- | --- | --- |
| **1** | **`cmu-02_07-strike`** | `02_07.bvh` `f1686–2045` (swordplay) | `49.5 px` | `0.116` / `0.054` | **Unmistakable blade attack** (`en garde` → forward-left thrust/advance `f11`–`f21` → cross-body diagonal slash `f27`–`f37` → upright settle `f43`–`f48`). Does **not** read as a step back. | **APPROVE FIRST** (best candidate for initial Fun Control test) |
| **2** | **`cmu-13-17-counter`** | `13_17.bvh` `f536–895` (boxing) | `56.5 px` | `0.102` / `0.102` | **Mixed:** `f11`–`f21` hits a crisp **upright counter-strike** straight along her locked dagger line, **but `f27`–`f64` reads as a defensive step-back / boxing retreat** (owner's exact complaint on `step-thrust-effort`). | **CONDITIONAL** (approve only as a defensive *strike-and-reset* test, or trim/re-window to cut the `f27`–`f64` retreat) |
| **3** | **`cmu-02_05-thrust`** | `02_05.bvh` `f1186–1545` (punch) | `37.9 px` | `0.064` / `0.041` | **Aimless fidgeting in place.** Front orthographic projection collapses the depth-directed punch straight into her ribcage; arms stay folded near waist across `f0`–`f64`. | **REJECT THIS PROJECTION** (re-render with oblique `--yaw 45` so forward punch extends across 2D frame) |
| **4** | **`cmu-135_01-parry`** | `135_01.bvh` `f3621–3980` (Bassai kata) | `67.3 px` | `0.206` / `0.223` | **BROKEN — deep 90° profile squat + head cropped off top of frame (`f21`–`f27`).** Triggers the owner's `lunge` reject (*"why is she squatting??"*) and loses the face entirely mid-clip. | **HARD REJECT** (do not run in Fun Control; pick an upright window from `135_02.bvh` instead) |

---

## 2. Ten-Point Animation-Principles Checklist Matrix (T111 §5)

Legend: **PASS** = clearly holds in the strip; **PARTIAL** = real human motion present, mild flaw/caveat; **FAIL** = broken or contradicts owner verdicts.

| # | T111 Checklist Principle | `cmu-02_07-strike` | `cmu-13-17-counter` | `cmu-02_05-thrust` | `cmu-135_01-parry` |
| --- | --- | --- | --- | --- | --- |
| 1 | **Anticipation (coil before strike)** | **PASS** (`f0`–`f5` en-garde load into `f11` advance) | **PARTIAL** (`f0`–`f11` tight guard coil, but turned sideways) | **FAIL** (peak at `f1`; no readable wind-up) | **FAIL** (frozen low squat `f0`–`f16`, then sudden jump) |
| 2 | **Upright height lock (no squat)** | **PARTIAL** (`11.6%` bob = athletic fighting lean, not a squat) | **PARTIAL** (`10.2%` bob; stays upright during `f16`–`f21` strike) | **PASS** (`6.4%` — most upright, but motionless) | **FAIL** (`20.6%` nose / `22.3%` pelvis — deep squat + head leaves frame `f21`–`f27`) |
| 3 | **Weight transfer (grounded feet)** | **PASS** (clear advance & pivot onto lead leg `f11`–`f37`) | **PASS** (wide lateral shift `0.285`, planted feet `f21`–`f48`) | **PARTIAL** (minor shuffle `f21`–`f64`, no forward drive) | **FAIL** (feet lift off-frame during `f21`–`f27` leap) |
| 4 | **Hip-to-shoulder kinetic chain** | **PASS** (natural real-mocap torque across `f21`–`f43`) | **PASS** (snappy hip-to-shoulder open on `f11`–`f21`) | **FAIL** (collapsed in front orthographic view) | **PARTIAL** (real kata torque, wasted by 90° profile + crop) |
| 5 | **Fast strike + readable peak hold** | **PASS** (peak `f33` = `52%`, clean settle `0.36` at `f37`–`f48`) | **PARTIAL** (peak early `f13`–`f21` = `20%`, then long retreat) | **FAIL** (peak `f1` = `1.6%`, no strike arc) | **FAIL** (peak `f31` is right after off-frame jump) |
| 6 | **Eyes & head lead the action** | **PARTIAL** (tracks target well, brief side-profile `f11`–`f21`) | **PARTIAL** (snaps front-facing on `f16`–`f21`, sideways on `f0`–`f11`) | **PASS** (head stays front-facing) | **FAIL** (head exits top edge `f21`–`f27`, 90° profile elsewhere) |
| 7 | **Thrust / parry silhouette clarity** | **PASS** (reads cleanly as advance + diagonal blade slash) | **PARTIAL** (`f16`–`f21` reads as crisp jab/slash; `f27`–`f64` reads as step-back) | **FAIL** (arms tucked; reads as nervous idle) | **FAIL** (reads as jumping/squatting kata, not dagger parry) |
| 8 | **Counterbalance arm separation** | **PARTIAL** (arms cluster on `f11`–`f21`, cleanly separated `f37`–`f48`) | **PASS** (`f16`–`f21` right arm high-left, left arm clearly tucked on opposite side) | **FAIL** (both forearms tucked across waist) | **FAIL** (arms overlap in 90° side profile) |
| 9 | **Follow-through & overlap** | **PASS** (smooth torso deceleration `f37`–`f48`) | **PASS** (natural boxing bounce after `f21`) | **FAIL** (no strike to follow through from) | **FAIL** (abrupt landing at `f32`) |
| 10 | **Clean recovery (loop readiness)** | **PARTIAL** (settles upright `f43`–`f48`, then re-enters guard `f59`–`f64`) | **FAIL** (ends in narrow stepped-back boxing guard `f64`, far from `f0`) | **PARTIAL** (ends near start, because nothing happened) | **FAIL** (ends facing viewer-right, opposite `f0`) |

---

## 3. First-Frame Mismatch Analysis (What Could Break in Wan 2.2 Fun Control)

Because `Wan22FunControlToVideo` injects `measured_cut-locked.jpg` via `ref_image` (`reference_latents`) rather than hard-masking frame 0 (`docs/planning/wan22-motion-guide-options.md` §3), **frame 0 of the generated video will deform toward the skeleton's `f0` pose**. Inspecting each `composite.png` (`frame 0 (fit)` panel) shows the exact failure risks:

### A. `cmu-02_07-strike` (`fit_mean_error_px: 49.5`)
- **What mismatches on `f0`:**
  1. **Stance width:** The locked still has a wide, open A-stance showing her high-slit navy skirt and thighs; `02_07` `f0` puts her boots **close together** inside the skirt gap.
  2. **Right arm & dagger:** The locked still extends her right arm straight out **viewer-left** holding the dagger; `02_07` `f0` bends her right forearm **inward across her mid-torso** (elbow down, wrist over belly).
  3. **Mid-clip side profile (`f11`–`f21`):** Both arms reach viewer-left in near-profile.
- **What Fun Control could break:**
  - On `f0`, her boots will snap inward (narrowing the slit skirt) and her dagger arm will pull across her tied white shirt — risk of **blade clipping into her blazer/torso** on `f0`–`f5`.
  - On `f11`–`f21`, the two-handed proximity of `Rwr` and `Lwr` could make Wan 2.2 **lengthen the pocket dagger into a two-handed sword** or glue her left hand onto the blade.
  - Turning near-profile on `f11`–`f21` increases **face/eye identity drift** slightly before she turns back front-facing at `f32`–`f48`.

### B. `cmu-13-17-counter` (`fit_mean_error_px: 56.5`)
- **What mismatches on `f0`:**
  1. **75° side-profile torso & scissored legs:** `13_17` `f0` faces strongly sideways with both legs overlapping diagonally (`Rank`/`Lank` clustered viewer-right) — completely different from the front-facing A-stance of `measured_cut-locked.jpg`.
  2. **Tucked arms:** Both elbows are tucked tight to her ribs on `f0`, then her right arm whips straight out to her locked-still dagger position at `f16`–`f21`.
- **What Fun Control could break:**
  - **Severe `f0` pose pop:** Frame 0 will twist her hips/skirt sideways and tangle the two navy skirt panels over scissored knees.
  - **Dagger disappearance on `f0`–`f11`:** With both hands tucked near her chest, Wan 2.2 may drop the dagger on `f0` and hallucinate a new/larger blade when her right arm snaps out at `f16`.
  - **`f27`–`f64` retreat read:** Even if `f16`–`f21` looks awesome, the second half of the clip bounces backward into a tight boxing guard, risking the owner's *"looks like she is taking a step back"* verdict.

### C. `cmu-02_05-thrust` (`fit_mean_error_px: 37.9`) & `cmu-135_01-parry` (`fit_mean_error_px: 67.3`)
- **`cmu-02_05-thrust`:** Lowest `f0` error because the actor faces front, but both hands are tucked at waist height (pulling the dagger inward) and the front-orthographic punch has almost zero 2D arm travel — Fun Control will produce an aimless torso wiggle.
- **`cmu-135_01-parry`:** `f0` is a deep 90° profile squat, and **`f21`–`f27` pushes the head skeleton completely off the top of the `480×640` frame** — Fun Control will either decapitate the framing or hallucinate a wild vertical camera pan/jump.

---

## 4. Fun Control Prompts (Per Viable Candidate)

All prompts below obey `docs/planning/clip-lessons.md`:
- Opponent named **only as a direction** (*"toward the viewer"*, never an acting person).
- **Upright posture** (no crouch/squat).
- **Small pocket dagger** (`shorter than her hand`) **firmly gripped in her right fist** (no floating, no clipping).
- **Effort face** (knitted brows, focused intense expression during the strike, easing on recovery).
- **Static camera & flat 2D anime cel parity**.

### Candidate 1 (Primary): `cmu-02_07-strike` (`measured-cut` — upright advance & diagonal slash)

> Same woman and same room. Flat 2D anime cel shading with the same crisp dark ink lines and the same warm flat sunset colours. She stands upright and attacks toward the viewer with a small pocket dagger held firmly in her right fist, fingers tightly wrapped around the dark hilt so the blade never floats or clips through her hand. She steps smoothly into a committed forward strike and sweeps the small dagger in a fast, decisive diagonal slash across her front, her hips and shoulders rotating behind the cut while keeping her height upright without crouching. Her face shows physical effort and fierce focus—brows drawn together, eyes locked straight toward the viewer, jaw set during the slash—then softens slightly as she recovers to her guard. Her free left hand stays open and separate for balance, never touching the blade. The dagger stays the exact same short pocket length, shorter than her hand, throughout every frame. Her purple ponytail, mustard blazer tails, and high-slit navy skirt swing naturally with the turn. The camera stays completely still.

### Candidate 2 (Secondary / Conditional): `cmu-13-17-counter` (`measured-cut` — upright snap counter-thrust & guard reset)

> Same woman and same room. Flat 2D anime cel shading with the same crisp dark ink lines and the same warm flat sunset colours. She stands upright and executes a fast, sharp counter-thrust toward the viewer with a small pocket dagger gripped firmly in her right fist, knuckles closed tightly around the dark hilt with zero floating or clipping. She snaps her hips and shoulders open to drive her right arm straight out in one crisp upright strike at chest height, then smoothly resets into a compact upright guard without crouching. Her face shows sudden physical effort—brows knitted, focused determined glare toward the viewer during the strike—then settles into watchful focus. Her free left hand stays visibly separate near her left side for balance. The dagger stays the exact same small pocket length, shorter than her hand, on every frame. Her purple ponytail, mustard blazer, and navy slit skirt shift cleanly with her footwork. The camera stays completely still.

*(If `cmu-02_05-thrust` is re-projected at `--yaw 45` in a follow-up pass, reuse Candidate 2's prompt with "counter-thrust" replaced by "straight chest-height thrust".)*

---

## 5. Actionable Suggestions Before Spending GPU (Optional T116 Follow-Up)

If the owner approves **`cmu-02_07-strike`** as-is, Claude can run the first Fun Control test on it immediately once Cursor's T119 sweep plan lands. If the owner wants stronger guides before running a full sweep:
1. **Re-project `02_05.bvh` at `--yaw 45`** (oblique 3/4 view instead of front orthographic) so the straight punch extends cleanly across the 2D frame instead of collapsing into her chest.
2. **Replace `cmu-135_01-parry`** with an upright, non-jumping window from `135_02.bvh` (*Empi*) or `02_08.bvh` / `02_09.bvh` (ensuring `nose.y` stays inside `[0.10, 0.25]` with zero top-edge crop).
3. **Optional 6-frame `f0` ease-in blend (future `pose_from_bvh.py` improvement):** Linearly/eased blend frames `0–5` from `measured_cut-locked.joints.json` into the mocap clip's frame `6` so Fun Control starts on an **exact** match to her wide A-stance and extended dagger arm without any frame-0 stance snap.
