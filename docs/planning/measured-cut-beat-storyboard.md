# `measured-cut` Action Beat Storyboard & End-Still Specification (T101)

**Source still:** `game/art/concepts/cards/measured_cut-locked.jpg` (`ai-register.csv` row `51`, `864×1152`, sha256 `4edc7273…`).
**Stated intent:** A **committed, purposeful short-blade lunge attack** against an off-screen opponent positioned **toward the viewer** (never named as an acting figure in the prompt).
**Supersedes for action beats:** `docs/planning/measured-cut-end-still-brief.md` (which specified a wrist-only delta before decision 34 proved whole-body motion + clear intent are required).

---

## 1. Five-Pose Action Storyboard (`blade-ready` / `lunge`)

Target beat length: **2.5–4.0 s** (`41–65 frames` at `16 fps`), static camera, flat 2D anime cel shading.
For **first/last-frame (`wan22_flf2v`)**, `start_still` is Pose 1 (`measured_cut-locked.jpg`) and `end_still` is **Pose 3 (Extension / Peak)** so Wan 2.2 drives decisively into a locked attack pose without wandering; Pose 5 (Recovery) applies to full-cycle I2V or a separate recovery cut.

| # | Beat / Timing (16 fps) | Body parts & sequence (feet → hips → shoulders → arms → follow-through) | Dagger & grip | Gaze & expression |
| --- | --- | --- | --- | --- |
| **1** | **Wind-up / Coil** (`f0`–`f12`, 0.0–0.75 s) | Starts on `measured_cut-locked.jpg`. Feet stay planted; knees soften; hips drop ~5%; right shoulder rotates slightly back while right elbow pulls back along the pointing line; left hand closes from relaxed open fingers into an alert balance fist; ponytail and skirt begin settling. | **Firm 5-finger fist** around dark hilt; plain round guard; short straight blade stays **`~1.3×` fist length**, aimed along its initial forward-left line. | Calm focus shifts to locked target gaze toward viewer-front; chin dips slightly. |
| **2** | **Commit / Drive** (`f13`–`f24`, 0.75–1.5 s) | Weight transfers onto lead foot (viewer's right / character's left knee drives forward and bends ~25°); rear leg braces; hips and ribcage drop and twist ~15° into the thrust; right shoulder leads forward ahead of the hand; left arm pulls out and back for counterbalance; ponytail and slit skirt trail behind momentum. | Grip stays tight (no floating or wrist flip); blade stays **`~1.3×` fist length**, tracking straight forward toward the viewer-front target. | Eyes locked straight onto viewer-front target; brows gently set. |
| **3** | **Extension / Peak (FLF End Still)** (`f25`–`f36`, 1.5–2.25 s) | Deep, committed low combat lunge: head drops ~10–12% lower in frame; lead knee deeply bent (~35–40°), rear leg straight/braced with heel planted; torso leaned ~12° forward; right arm extended decisively forward-left toward target; left arm counter-balancing clearly visible outside her left hip (clear of skirt); ponytail and navy skirt panels flared outward. | **Firm closed fist**; short straight dagger **`~1.3×` fist length**, plain round guard, tip aimed cleanly toward viewer-front target (never crossing chest, never lengthening). | Sharp, focused combat gaze directly at viewer-front target; chin slightly tucked. |
| **4** | **Hold / Read** (`f37`–`f46`, 2.25–2.9 s) | Crisp combat hold at Pose 3 so the player reads the strike cleanly; only ponytail tips, open blazer tails, and skirt hem settle with follow-through; chest rises subtly on exhale. | Locked steady in fist at **`~1.3×` fist length**; zero drift or droop. | Holds target gaze. |
| **5** | **Recovery** (`f47`–`f64`, 2.9–4.0 s; full-cycle I2V only) | Pushes smoothly back off the lead foot; hips and shoulders rise back to standing silhouette; torso untwists; right arm eases back to start guard; left hand relaxes open; hair and skirt settle to match `measured_cut-locked.jpg`. | Stays gripped at **`~1.3×` fist length** all the way back to start guard. | Relaxes back to calm composed gaze. |

---

## 2. End-Still Specification for Krita Paint-Over (`Pose 3 — Extension`)

**Target files (beside the lock, never overwriting `*-locked.*`):**
- Layered source: `game/art/concepts/cards/measured_cut-lunge-end.kra`
- Flattened PNG export: `game/art/concepts/cards/measured_cut-lunge-end.png` (`864×1152`, exact match to `measured_cut-locked.jpg`)
- **Status:** Leave unregistered and unlocked until the owner reviews and approves; then record provenance (`hand-made Krita paint-over from measured_cut-locked.jpg`) before setting `source.end_still` in `measured-cut.json`.

### 2.1 Exact Pose Delta (what changes from `measured_cut-locked.jpg`)

1. **Vertical drop & center of gravity:** Drop her head and upper torso **~10–12% lower** in the `864×1152` canvas (top of pink hair bow moves from `y ≈ 18 px` down to `y ≈ 115–135 px`, matching the effective silhouette drop seen in `lunge` `f39`).
2. **Stance & legs:**
   - Lead leg (viewer's right / character's left): bend knee **~35–40°** outward/forward, shin angled slightly forward, white-toe boot planted firmly on the tatami.
   - Rear leg (viewer's left / character's right): brace straighter at a wider diagonal angle, boot planted solidly (no sliding off-frame).
   - Navy high-slit skirt panels flare outward around the wider stance, keeping coverage identical to the locked still.
3. **Torso & shoulders:** Lean upper torso **~12° forward** toward the viewer; rotate right shoulder forward toward the viewer-left target and left shoulder ~15° back.
4. **Right arm & dagger (critical):**
   - Drive the right forearm forward along the target line (viewer's left / front), elbow slightly bent (~150–160°, strong athletic thrust — never limp or bent across the belly).
   - **Grip:** Firm 5-finger closed fist around the dark hilt (knuckles clear, zero clipping between fingers and hilt).
   - **Dagger:** Exact same short straight steel blade with plain round dark guard, **`~1.3×` fist length** (measure directly against the locked still's blade pixels; do not lengthen or turn into a sword).
5. **Left arm (counterbalance):** Extend left arm slightly out-and-back outside her left hip with semi-closed alert fingers — **clearly separated from the navy skirt and blazer hem**, and **not hidden behind her torso** (avoiding the vanished-left-arm look in `lunge` `f39`/`f52`).
6. **Hair & blazer follow-through:** Shift her long purple ponytail and mustard blazer tails ~10–15° back/outward to sell forward momentum.

### 2.2 What MUST Stay Identical

- **Room & camera:** Zero camera pan, tilt, or zoom. Keep the locked tatami floor, shoji grid, sunset window, and sliding fusuma door pixel-identical; paint only the newly exposed shoji/wall strips where her head and shoulders lowered.
- **Identity & wardrobe:** Exact face (purple eyes, bangs, pink bow, magenta heart choker), mustard blazer with pink ruffled cuffs, tied white shirt, magenta heart-cutout bra and panties, navy slit skirt, black knee socks, white-toe heeled ankle boots.
- **Style & palette:** Flat 2D anime cel shading, crisp uniform dark ink outlines, unchanged warm sunset palette (no soft airbrushed shadows or bloom that break cel parity).
- **Single figure only:** Never add an opponent, shadow figure, slash VFX, or second weapon.

### 2.3 Krita Paint-Over Reference & Layer Checklist (`.agent/skills/krita`)

Per `.agent/skills/krita/SKILL.md` (`K=$(.agent/tools/find-tool.sh krita)`):

1. **Bootstrap `.kra` from a copy of the lock (never overwrite `*-locked.jpg`):**
   ```bash
   K=$(.agent/tools/find-tool.sh krita)
   "$K" --nosplash --export --export-filename game/art/concepts/cards/measured_cut-lunge-end.kra game/art/concepts/cards/measured_cut-locked.jpg
   ```
   *(If driving Krita live via MCP, call `krita_health` first; if it fails, ask the owner to start Krita rather than launching a second instance.)*
2. **Recommended layer stack (bottom to top) so the owner can toggle/diff cleanly:**
   - `00_lock_ref` — untouched `measured_cut-locked.jpg` (locked, reference).
   - `01_bg_clean_patch` — patched shoji/wall strips exposed by the 10–12% vertical head drop.
   - `02_figure_transform` — cut & transformed limbs/torso/legs/skirt from a duplicate of `00_lock_ref` (keeps exact original palette and line weight).
   - `03_pose_paintover` — clean cel ink + flat fills on joints, bent lead knee, flared skirt/ponytail, and visible counterbalance left arm.
   - `04_dagger_hand` — firm fist + exact-length (`~1.3×` fist) short dagger copied/rotated from `00_lock_ref` and cleaned on its own layer.
3. **Flatten export for FLF & owner review:**
   ```bash
   "$K" --nosplash --export --export-filename game/art/concepts/cards/measured_cut-lunge-end.png game/art/concepts/cards/measured_cut-lunge-end.kra
   ```
4. **Pre-approval checklist before handing to the owner:**
   - Canvas size exact `864×1152`; shoji/tatami lines align pixel-for-pixel with `measured_cut-locked.jpg`.
   - Blade length measured against `00_lock_ref` (`~1.3×` fist, within ±10%).
   - Left hand cleanly separated from skirt and torso; zero extra limbs or second figures.
   - Flat cel outlines and warm sunset palette match `00_lock_ref` with zero colour grade shift.

---

## 3. Independent Take Review: `lunge` and `parry` (Sprint 18, T101)

Inspected `temp/renders/clips/measured-cut/compare_intent.png` and 6-frame `.ogv` extractions (`f0`, `f13`, `f26`, `f39`, `f52`, `f64` of `65`, `480×640` @ `16 fps`) in `temp/renders/clips/measured-cut/gemini_t101/{lunge,parry}_6frames.png`.

### `measured-cut_blade-ready_lunge_seed7_fast.ogv` — **Intent READS (best action beat so far; polish via FLF / 20-step)**

- **Frame evidence:**
  - `f0` (`0%`): Exact lock still.
  - `f13` (`20%`): Clear wind-up — left hand closes into a guard fist, knees flex, torso begins lowering.
  - `f26` (`40%`): Clear commit — hips drop, lead knee bends forward, ponytail trails behind, right arm loads.
  - `f39`–`f52` (`60%`–`80%`): **Unmistakable low combat lunge** — deep bent lead knee, braced rear leg, forward torso lean, flared skirt/ponytail, short dagger held compact (`~1.3×–1.4×` fist length, zero sword bloat!).
  - `f64` (`100%`): Smooth full recovery back to the locked standing pose (loops cleanly).
- **Verdict:** **Intent clearly reads as an attack.** Whole-body commitment solved the "aimless puppet arm" problem from Sprints 16–17.
- **What still needs polish (why Pose 3 FLF end still + 20-step is the right next step):**
  - On `f39`–`f52`, her **left counterbalance arm vanishes straight behind her back/shoulder**, making the silhouette slightly cramped; keeping it cleanly visible outside her hip in the end still fixes this.
  - Right dagger points slightly off to viewer-left rather than driving cleanly toward the viewer-front target, and 4-step fast flicker p95 sits at `5.59` (slightly above the `5.0` gate; 20-step + FLF should smooth it).

### `measured-cut_blade-ready_parry_seed7_fast.ogv` — **Intent FAILS (Reject — hallucinated second character + smear)**

- **Frame evidence:**
  - `f0` (`0%`): Exact lock still.
  - `f13` (`20%`): **Major failure** — Wan 2.2 invents a **second character** (a grey-robed figure in a conical hat grappling her arm from the right) with heavy smear (`smeared=True:40`, flicker p95 `8.21`, drift `15.10`).
  - `f26` (`40%`): Hallucinated figure vanishes, leaving her turned awkwardly sideways in mid-step.
  - `f39`–`f64` (`60%`–`100%`): Drifts aimlessly back to center and ends at `f64` holding an elongated **long sword** (`~2.2×` fist length) down at her right side.
- **Verdict:** **Reject.** Confirms the hard prompting rule: **never mention an opponent performing an action** — specify only target direction (*"toward the viewer"*).
