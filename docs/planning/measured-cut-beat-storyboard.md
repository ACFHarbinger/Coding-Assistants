# `measured-cut` Upright Action Beat Storyboard & End-Still Specification (T101 / T106)

**Source still:** `game/art/concepts/cards/measured_cut-locked.jpg` (`ai-register.csv` row `51`, `864×1152`, sha256 `4edc7273…`).
**Stated intent:** A **committed, upright short-blade attack** (diagonal slash or straight step-thrust) against an off-screen opponent positioned **toward the viewer** (never named as an acting figure in the prompt).
**Revision note (T106, 2026-11-22):** Revised Pose 3 and the Krita end-still spec from the T101 low lunge to an **upright extension** after the owner rejected `lunge` (*"why is she squatting?? She should attack or parry with the knife"*). **Hard rule: keep standing height — zero knee drop, zero squat, zero head drop.**
**Supersedes for action beats:** `docs/planning/measured-cut-end-still-brief.md` (wrist-only delta, pre-decision 34) and the T101 low-lunge Pose 3.

---

## 1. Five-Pose Upright Action Storyboard (`blade-ready`)

Target beat length: **2.5–4.0 s** (`41–65 frames` at `16 fps`), static camera, flat 2D anime cel shading.
For **first/last-frame (`wan22_flf2v`)**, `start_still` is Pose 1 (`measured_cut-locked.jpg`) and `end_still` is **Pose 3 (Upright Extension / Peak)** so Wan 2.2 drives decisively into a locked upright attack pose without wandering; Pose 5 (Recovery) applies to full-cycle I2V or a return clip.
Two upright variants share this 5-pose rhythm (matching T107 procedural motion data `upright-slash` and `upright-thrust`):
- **Primary (`upright-slash`):** Upright diagonal cross-body cut from high on her right side down across to mid-left (cleanest blade-length read in `compare_upright.png`).
- **Alternate (`upright-thrust`):** Upright forward step + chest-height straight dagger thrust toward the viewer-front target.

| # | Beat / Timing (16 fps) | Body parts & sequence (feet → hips → shoulders → arms → follow-through) | Dagger & grip | Gaze & expression |
| --- | --- | --- | --- | --- |
| **1** | **Wind-up / Coil** (`f0`–`f12`, 0.0–0.75 s) | Starts on `measured_cut-locked.jpg`. **Standing height kept** (head top stays at `y ≈ 18–35 px`). Feet stay planted; weight shifts subtly onto the rear foot; hips and shoulders coil ~10–15° back to her right; right arm loads (raised slightly high-right for **slash**, or chambered back at chest height for **thrust**); free left hand lifts slightly open for balance. | **Firm 5-finger fist** around dark hilt; plain round guard; short straight blade stays **`~1.3×` fist length**. | Calm focus locks directly onto viewer-front target. |
| **2** | **Step & Turn / Drive** (`f13`–`f24`, 0.75–1.5 s) | **Upright forward step** — weight transfers briskly onto the lead foot (knees stay nearly straight / softly braced ≤ 10–15°, zero squat); hips and torso rotate decisively ~20–25° forward-left; right shoulder drives ahead of the hand; free left arm opens slightly out/back for counterbalance; ponytail and high-slit skirt swing with the torso turn. | Grip stays tight (zero floating or wrist flip); blade stays **`~1.3×` fist length**, tracking the slash arc or straight chest-height line. | Sharp combat focus toward viewer-front target. |
| **3** | **Upright Extension / Peak (FLF End Still)** (`f25`–`f36`, 1.5–2.25 s) | **Upright full-body strike (no knee drop / no head drop):** head remains at full standing height (`≤ 2%` natural stride variance); lead foot planted with knee upright/braced, rear foot pivoted on the ball to power the ~20–25° hip/shoulder rotation; spine upright (`≤ 5°` forward lean). **Slash:** right arm extended cleanly on a diagonal cut across her front toward mid-left (`~145–155°` elbow). **Thrust:** right arm extended straight forward at chest height (`~155–165°` elbow). Free left arm clearly visible outside her left hip/side for counterbalance; ponytail and skirt panels swung cleanly with the turn. | **Firm closed 5-finger fist**; exact short straight dagger **`~1.3×` fist length** (plain round guard, zero sword bloat). | Focused combat gaze straight at viewer-front target. |
| **4** | **Hold / Read** (`f37`–`f46`, 2.25–2.9 s) | Crisp upright combat hold at Pose 3 so the player reads the strike cleanly; only ponytail tips, open blazer tails, and skirt hem settle with rotational follow-through; chest rises subtly on exhale. | Locked steady in fist at **`~1.3×` fist length**; zero drift or droop. | Holds target gaze. |
| **5** | **Recovery** (`f47`–`f64`, 2.9–4.0 s; full-cycle I2V or motion-guided loop) | Pushes smoothly back off the lead foot while keeping standing height; hips and shoulders untwist back to front-facing guard; right arm returns cleanly to the start guard; left hand relaxes to side; hair and skirt settle to match `measured_cut-locked.jpg`. | Stays gripped at **`~1.3×` fist length** all the way back to start guard. | Relaxes back to calm composed gaze. |

---

## 2. End-Still Specification for Krita Paint-Over (`Pose 3 — Upright Extension`, for T105/T110)

**Target files (beside the lock, never overwriting `*-locked.*`):**
- **Primary (Upright Slash):**
  - Layered source: `game/art/concepts/cards/measured_cut-slash-end.kra`
  - Flattened PNG export: `game/art/concepts/cards/measured_cut-slash-end.png` (`864×1152`, exact match to `measured_cut-locked.jpg`)
- **Alternate (Upright Step-Thrust, if owner prefers thrust over slash):**
  - `game/art/concepts/cards/measured_cut-thrust-end.{kra,png}` (`864×1152`)
- **Status & provenance (per T103/T109 manifest rules):** Leave unregistered and unlocked until the owner reviews and approves. Once approved, record provenance as `kind: "krita_paintover"` naming the tool (`Krita`), exact version (from `.agent/tools/find-tool.sh krita`, e.g. `5.3.4.1`), source still (`game/art/concepts/cards/measured_cut-locked.jpg`) + source sha256 (`4edc7273…`), and add its own `game/art/ai-register.csv` row before setting `source.end_still` in `measured-cut.json`.

### 2.1 Exact Pose Delta (what changes from `measured_cut-locked.jpg`)

1. **Height & posture (CRITICAL — no squat):**
   - Keep her head and pink hair bow at **standing height** (`top of pink bow y ≈ 18–35 px` on the `864×1152` canvas — zero 10–12% drop).
   - Keep her spine **upright** (`≤ 5°` forward lean), never hunched or crouched.
2. **Stance & step:**
   - Lead leg (viewer's right / character's left): planted firmly with **upright, softly braced knee (`≤ 10–15°` flex)** — NOT a 35–40° deep lunge bend.
   - Rear leg (viewer's left / character's right): stepped slightly forward/inward and pivoted on the ball of the boot to drive hip rotation.
   - Navy high-slit skirt panels swing naturally with the hip turn, keeping coverage identical to the locked still.
3. **Torso & shoulders:**
   - Rotate hips ~15–20° and shoulders ~20–25° cleanly into the strike (right shoulder driven forward toward the viewer-left/front target, left shoulder rotated ~15–20° back).
4. **Right arm & dagger (critical):**
   - **Primary (`upright-slash`):** Right arm extended in a decisive diagonal cross-body finish (from high on her right down across her torso toward viewer-right/mid-chest level, elbow athletic at `~145–155°`), forearm and wrist aligned along the cut line.
   - **Alternate (`upright-thrust`):** Right arm driven straight forward at chest height toward the viewer-front target (`~155–165°` elbow), forearm foreshortened cleanly along the thrust line.
   - **Grip:** Firm 5-finger closed fist around the dark hilt (knuckles clear, zero clipping between fingers and hilt).
   - **Dagger:** Exact same short straight steel blade with plain round dark guard, **`~1.3×` fist length** (measure directly against the locked still's blade pixels; do not lengthen or turn into a sword).
5. **Left arm (counterbalance):**
   - Extend left arm cleanly out/back outside her left hip with open or semi-closed alert fingers — **clearly separated from the navy skirt and blazer hem**, and **never hidden behind her torso**.
6. **Hair & blazer follow-through:**
   - Swing her long purple ponytail and open mustard blazer tails ~15–20° trailing behind her shoulder rotation to sell the speed of the upright strike.

### 2.2 What MUST Stay Identical

- **Room & camera:** Zero camera pan, tilt, or zoom. Keep the locked tatami floor, shoji grid, sunset window, and sliding fusuma door pixel-identical; patch only the small shoji/tatami areas uncovered by the shoulder turn, arm swing, and skirt/ponytail sweep.
- **Identity & wardrobe:** Exact face (purple eyes, bangs, pink bow, magenta heart choker), mustard blazer with pink ruffled cuffs, tied white shirt, magenta heart-cutout bra and panties, navy slit skirt, black knee socks, white-toe heeled ankle boots.
- **Style & palette:** Flat 2D anime cel shading, crisp uniform dark ink outlines, unchanged warm sunset palette (no soft airbrushed shadows or bloom that break cel parity).
- **Single figure only:** Never add an opponent, shadow figure, slash VFX, or second weapon.

### 2.3 Krita Paint-Over Reference & Layer Checklist (`.agent/skills/krita`)

Per `.agent/skills/krita/SKILL.md` (`K=$(.agent/tools/find-tool.sh krita)`):

1. **Bootstrap `.kra` from a copy of the lock (never overwrite `*-locked.jpg`):**
   ```bash
   K=$(.agent/tools/find-tool.sh krita)
   "$K" --nosplash --export --export-filename game/art/concepts/cards/measured_cut-slash-end.kra game/art/concepts/cards/measured_cut-locked.jpg
   ```
   *(If driving Krita live via MCP, call `krita_health` first; if it fails, ask the owner to start Krita rather than launching a second instance.)*
2. **Recommended layer stack (bottom to top) so the owner can toggle/diff cleanly:**
   - `00_lock_ref` — untouched `measured_cut-locked.jpg` (locked, reference).
   - `01_bg_clean_patch` — patched shoji/tatami strips uncovered by the torso rotation and trailing hair/skirt.
   - `02_figure_transform` — cut & rotated torso/shoulders/arms/legs/skirt from a duplicate of `00_lock_ref` (keeps standing head height, exact palette, and line weight).
   - `03_pose_paintover` — clean cel ink + flat fills on rotated shoulders, upright braced legs, swung skirt/ponytail, and visible counterbalance left arm.
   - `04_dagger_hand` — firm fist + exact-length (`~1.3×` fist) short dagger copied/rotated from `00_lock_ref` and cleaned on its own layer.
3. **Flatten export for FLF & owner review:**
   ```bash
   "$K" --nosplash --export --export-filename game/art/concepts/cards/measured_cut-slash-end.png game/art/concepts/cards/measured_cut-slash-end.kra
   ```
4. **Pre-approval checklist before handing to the owner:**
   - Canvas size exact `864×1152`; shoji/tatami lines align pixel-for-pixel with `measured_cut-locked.jpg`.
   - Head stays at standing height (`y ≈ 18–35 px`, zero crouch/squat).
   - Blade length measured against `00_lock_ref` (`~1.3×` fist, within ±10%).
   - Left hand cleanly separated from skirt and torso; zero extra limbs or second figures.
   - Flat cel outlines and warm sunset palette match `00_lock_ref` with zero colour grade shift.

---

## 3. Historical Take Reviews (Sprint 18 `lunge`/`parry` & Sprint 19 `compare_upright.png`)

### 3.1 Sprint 18 `lunge` and `parry` (Owner verdicts: both Reject)

Inspected `temp/renders/clips/measured-cut/compare_intent.png` and 6-frame `.ogv` extractions (`f0`, `f13`, `f26`, `f39`, `f52`, `f64` of `65`, `480×640` @ `16 fps`) in `temp/renders/clips/measured-cut/gemini_t101/{lunge,parry}_6frames.png`.

- **`measured-cut_blade-ready_lunge_seed7_fast.ogv` — Owner verdict: Reject ("why is she squatting??")**
  - Technically held identity and compact `~1.3×–1.4×` dagger and looped back cleanly (`travel 0.347`, `loop 0.097`), but the deep knee bend read to the owner as a **squat** rather than a knife attack. This verdict drove the T106 upright revision above.
- **`measured-cut_blade-ready_parry_seed7_fast.ogv` — Owner verdict: Reject**
  - `f13` hallucinated a **second character** (grey-robed figure in conical hat grappling her arm, `smeared=True:40`, flicker p95 `8.21`, drift `15.10`), then ended at `f64` with an elongated `~2.2×` sword. Confirmed the hard prompting rule: **never mention an opponent performing an action**.

### 3.2 Sprint 19 Upright Takes (`temp/renders/clips/measured-cut/compare_upright.png`, awaiting owner verdict)

- **`measured-cut_blade-ready_slash_seed7_fast.ogv` (`motion 2.17`, `p95 4.93`, `drift 13.06`, `travel 0.279`, `loop 0.140`):** Stays upright throughout; `t=20%`–`60%` executes a clear diagonal cross-body cut with strong torso rotation and a compact short dagger (`~1.3×–1.4×` fist). Minor right-sleeve artefact on `t=100%` recovery. **Strongest reference for the T105 upright Krita end still.**
- **`measured-cut_blade-ready_step-thrust_seed7_fast.ogv` (`motion 1.49`, `p95 5.76`, `drift 9.41`, `travel 0.290`, `loop 0.090`):** Stays upright and steps forward cleanly, but the dagger stretches to short-sword length (`~2×+`) at `t=60%` extension — reinforcing why pose guidance (`wan22-motion-guide-options.md`) or a locked FLF end still is needed to keep blade scale and trajectory under control.
