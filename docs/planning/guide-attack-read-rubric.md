# Motion-Guide Attack vs. Step-Back Rubric & Round-2 Ranking (T122)

**Date:** 2026-11-22
**Reviewed candidates (7 total in `art-lab/temp/renders/clips/motions/`):**
- Round-1 baseline: `cmu-02_07-strike`
- Round-2 (Kimi T121, owner task `fe1190a61e36432484fe091812916d0a`): `cmu-02_07-strike-easein`, `cmu-02_07-strike-yaw30`, `cmu-13-17-counter-trimmed`, `cmu-02_05-thrust-yaw45`, `cmu-02_08-strike`, `cmu-135_02-parry-short`

**Scope:** Observable, frame-numbered rubric separating **attack**, **parry**, **aimless guard**, and **step-back retreat** (turning the owner's *"taking a step back"* complaint into a testable check for Mistral's T123), full ranking of all 7 round-2 candidates, recommended camera/yaw settings, and ready-to-use Fun Control prompts. **Docs only; GPU-free; no generation.**

---

## 1. Attack vs. Parry vs. Retreat Rubric (Viewer Test + T123 Numeric Spec)

### 1.1 Observable Frame-Numbered Signs (Human Viewer Test)

A candidate guide passes the viewer test only when its contact strip (`strip_skeleton.png`) and `composite.png` clearly show one of the two intended combat reads — never a retreat or aimless idle:

| Beat Read | Observable Frame-Numbered Signs (65-frame / 16 fps beat) | Fail Mode It Catches |
| --- | --- | --- |
| **ATTACK (Thrust / Slash)** | 1. **Wind-up (`f0`–`f12`):** Starts on or eases cleanly from the locked guard (`f0`–`f5`); hips/shoulders coil without dropping into a squat.<br>2. **Weapon hand leads (`f13`–`f36`):** `Rwr` accelerates **ahead of `Rsho` and `pelvis`** toward the target side (viewer-left or cross-body diagonal), reaching full athletic extension at `t_peak` (`f20`–`f42`, i.e. `30%–65%`).<br>3. **Forward weight transfer:** `pelvis` shifts **forward/into** the strike direction alongside the arm, feet stay planted.<br>4. **Head toward viewer:** `nose` stays inside frame (`y ∈ [0.08, 0.30]`) facing front or 3/4 toward the viewer.<br>5. **Hold & recover (`f37`–`f64`):** Readable peak settle, then controlled return without bouncing backward. | Catches `step-thrust-effort` ("step back"), `02_05` front-ortho (depth collapse), and `02_08` (aimless guard shift). |
| **PARRY (Defensive Deflection)** | 1. **Upright braced stance:** Knees stay athletic (`pelvis_y` sink `≤ 8%`, zero squat, zero vertical jump).<br>2. **Active cross-guard sweep (`f13`–`f36`):** `Rwr` sweeps **laterally across the chest/shoulder guard line** (`|ΔRwr_x| ≥ 0.12` frame width) at chest/shoulder height to deflect, rather than tucking down to the ribs.<br>3. **Controlled angle-off:** `pelvis` may shift slightly (`-0.02` to `-0.05` along facing axis) to turn the torso narrower, while feet stay grounded and head stays facing the viewer. | Separates an active blade parry from a passive retreat (`13_17` `f27–f64`) or off-frame kata hop (`135_01` / `135_02`). |
| **RETREAT / STEP-BACK (FAIL)** | 1. **Backward pelvis travel:** `pelvis` moves **away from the facing/strike direction** during `f0`–`t_peak` OR drifts backward after `t_peak` (`f35`–`f64`) while both elbows tuck tight to the ribs.<br>2. **Weapon hand trails torso:** `Rwr` stays behind or folded over `pelvis`/`neck` instead of leading out into open space. | Directly encodes the owner's *"looks like she is taking a step back with the knife, not attacking"* verdict. |
| **AIMLESS / BROKEN (FAIL)** | 1. **No commitment:** `Rwr` peak displacement `< 0.10` frame width or `t_peak < f5` (starts mid-move with zero anticipation).<br>2. **Framing/posture break:** `nose` exits top edge (`y < 0.05`), deep squat (`pelvis_y` sink `> 12%`), or 90° profile face loss. | Catches `cmu-02_08-strike` (aimless), `cmu-02_05-thrust-yaw45` (`t_peak = f1`), and `135_01` / `135_02` (top-edge head clip). |

### 1.2 Numeric Definition for Mistral's T123 (`forward_travel` & `retreat` Checks)

For any 3D joint array (pre-projection) or 2D fitted OpenPose-18 sequence (`[0..1]` fractions, `x` right, `y` down):

1. **Facing / Strike Axis $\hat{f}$:**
   - **3D (preferred, view-independent):** Horizontal unit vector $\hat{f}_{3D} = \text{normalize}((\text{Lsho}_0 - \text{Rsho}_0) \times \hat{z}_{\text{up}})$ pointing out of the chest on frame 0 (or mean of `f0`–`f5`).
   - **2D fallback (fitted fractions):** Strike vector $\hat{f}_{2D} = \text{normalize}(\text{Rwr}_{\text{peak}} - \text{neck}_{\text{peak}})$ (for `measured_cut-locked.jpg`, viewer-left attack direction is approximately `[-0.85, +0.15]`).
2. **`forward_travel` (net forward progress to peak):**
   - `pelvis_forward_travel` $= (\text{pelvis}_{\text{peak}} - \text{pelvis}_0) \cdot \hat{f}$ (in 3D metres normalised by body height, or 2D frame-width fractions).
   - `wrist_forward_travel` $= (\text{Rwr}_{\text{peak}} - \text{Rwr}_0) \cdot \hat{f}$.
   - `weapon_hand_leads` $= \text{True}$ iff at `t_peak`, $(\text{Rwr}_{\text{peak}} - \text{Rsho}_{\text{peak}}) \cdot \hat{f} \ge +0.08$ **and** `wrist_forward_travel > pelvis_forward_travel`.
3. **`retreat` (step-back detector):**
   - `retreat = True` (FAIL for attack beats) if **either**:
     - **Strike-phase retreat:** `pelvis_forward_travel <= -0.04` during `f0 → t_peak` while `weapon_hand_leads` is `False`; **OR**
     - **Post-peak retreat:** $(\text{pelvis}_{\text{end}} - \text{pelvis}_{\text{peak}}) \cdot \hat{f} \le -0.06$ while `Rwr` pulls inward to within `0.10` of the torso midline (the `cmu-13-17-counter` `f27–f64` signature).
4. **`head_toward_viewer` & `head_in_frame`:**
   - `head_in_frame = True` iff `0.05 <= nose.y <= 0.35` and `0.15 <= nose.x <= 0.85` on all 65 frames (`135_02-parry-short` fails `nose.y >= 0.05` on `f43–f53`!).
   - `head_toward_viewer = True` iff `|Leye.x - Reye.x| >= 0.35 * spread_f0` on `>= 75%` of frames.

---

## 2. Round-2 Candidate Ranking (All 7 Guides in Owner Task `fe1190a6…`)

| Rank | Candidate | Source / Window / Yaw / Ease-in | `fit_err` | `nose_y` range | Rubric Read (Attack / Parry / Retreat / Aimless) | Key Strengths & Flaws |
| --- | --- | --- | --- | --- | --- | --- |
| **1** | **`cmu-02_07-strike-easein`** | `02_07.bvh` `f1686–2045`, `yaw 0°`, **`ease_in 6`** | `49.5 px` (raw) / **`~0 px` at `f0`** | `0.116` | **ATTACK (PASS)** — zero step-back | **Best overall.** `f0` locks onto `measured_cut-locked.jpg` (wide A-stance + extended viewer-left dagger arm); smooth 6-frame blend into `f11–f21` advance → `f27–f37` diagonal slash (`peak f33`) → `f43–f48` upright settle. |
| **2** | **`cmu-02_07-strike`** | `02_07.bvh` `f1686–2045`, `yaw 0°`, `ease_in 0` | `49.5 px` | `0.116` | **ATTACK (PASS)** — zero step-back | Same strong strike arc as #1, but `f0` snaps boots narrow and folds right forearm across belly (strictly dominated by `easein` variant). |
| **3** | **`cmu-02_07-strike-yaw30`** | `02_07.bvh` `f1686–2045`, `yaw 30°`, `ease_in 0` | `51.2 px` | `0.114` | **ATTACK (PASS)** — zero step-back | Slightly cleaner 3/4 separation on `f32–f43` diagonal cut, but higher `f0` mismatch (`51.2 px`) without `ease_in`. Worth testing only if paired with `--ease-in 6`. |
| **4** | **`cmu-13-17-counter-trimmed`** | `13_17.bvh` `f536–687` (`1.27 s`), `yaw 0°`, `ease_in 0` | `56.5 px` | `0.096` | **ATTACK (CONDITIONAL)** — retreat FIXED! | Trimming at `f687` **eliminated the `f27–f64` step-back retreat**! `f27–f37` (`peak f30`) fires a crisp upright strike right onto her locked dagger line and holds wide front-facing. **Flaws:** `1.27 s` stretched to 65 frames (`4 s`) plays at `~0.32×` slow-mo, and `f0–f21` starts in 75° side-profile with scissored legs (needs `--ease-in 6` + shorter 33-frame duration). |
| **5** | **`cmu-02_05-thrust-yaw45`** | `02_05.bvh` `f1186–1545`, `yaw 45°`, `ease_in 0` | `57.8 px` | `0.060` | **ATTACK (PARTIAL / MIS-WINDOWED)** | `--yaw 45` successfully revealed the straight punch (`f5` and `f37` extend cleanly!). **Flaws:** `peak = f1` (zero anticipation — starts mid-punch!), punches toward **viewer-right** (opposite her locked viewer-left dagger hand), and drops arms between punches (`f16–f27`). |
| **6** | **`cmu-02_08-strike`** | `02_08.bvh` `f40–399`, `yaw 0°`, `ease_in 0` | `40.5 px` | **`0.023`** | **AIMLESS / GUARD-IDLE (FAIL)** | Only clip passing `upright_within_3pct`, **because she barely attacks**: `f11–f21` turns narrow profile with tucked elbows, `f37–f53` lifts both hands in a tiny shoulder-height shrug (`pelvis_x` only `0.038`). High risk of owner's *"aimless"* verdict. |
| **7** | **`cmu-135_02-parry-short`** | `135_02.bvh` `f2427–2606` (`1.5 s`), `yaw 0°`, `ease_in 0` | `58.7 px` | `0.138` | **BROKEN / JUMP-CROP (REJECT)** | Starts frozen in a wide bent-knee horse stance (`f0–f21`), then hops upward so **head/face clips the very top edge of the frame (`f43–f53`)** while stepping sideways. Do not run in Fun Control. |

---

## 3. Recommended Camera / Yaw Strategy (Handling CMU Front-View Depth Limits)

CMU optical mocap is 3D, so front orthographic (`yaw = 0°`) hides forward-Z punches (`02_05`), while overly steep yaw (`yaw ≥ 45°`) twists the skeleton's `f0` stance away from `measured_cut-locked.jpg`'s front-facing A-stance:

1. **For lateral / diagonal slashes (`02_07`):** Keep **`yaw = 0°` to `15°`** + **`--ease-in 6`**. Diagonal slashes already have strong 2D horizontal travel (`f11–f37`), so `yaw = 0°` preserves maximum face/wardrobe identity parity with `measured_cut-locked.jpg`, while `ease_in = 6` eliminates the frame-0 stance snap. (`cmu-02_07-strike-easein` is ready to run as soon as the owner gives `keep`.)
2. **For straight depth thrusts (`02_05`):** Use **`yaw = -30°` to `-40°`** (negative yaw so the punch extends toward **viewer-left** — matching her locked dagger hand — instead of viewer-right as in `+45°`), shift the window ~20 frames earlier so anticipation precedes the punch (`t_peak ≈ 35%–45%`), and add **`--ease-in 6`**.
3. **For upright snap counters (`13_17` trimmed):** Keep **`yaw = 0°`**, add **`--ease-in 6`** to smooth out the 75° side-profile start, and render at **`33` frames (`2.0 s` @ 16 fps)** instead of `65` frames so the `1.27 s` counter-strike stays snappy rather than `0.32×` slow-motion.
4. **Parry gap:** Neither `135_01` nor `135_02` yields an upright, head-in-frame 3 s dagger parry. Keep focus on **attack** first (`cmu-02_07-strike-easein`); if a parry beat is needed later, request owner approval for the CC0 Quaternius fallback (`docs/planning/attack-defence-motion-sources.md` §4).

---

## 4. Fun Control Prompts (Per Ranked Viable Guide)

All prompts follow `docs/planning/clip-lessons.md` (opponent **only as direction** *"toward the viewer"*, upright posture, small pocket dagger firmly gripped shorter than her hand, explicit **effort face**, static camera, flat 2D anime cel parity).

### Rank 1–3 (`cmu-02_07-strike-easein` / `cmu-02_07-strike` / `cmu-02_07-strike-yaw30`) — Upright Advance & Diagonal Slash

> Same woman and same room. Flat 2D anime cel shading with the same crisp dark ink lines and the same warm flat sunset colours. Starting smoothly from her standing guard, she advances and attacks toward the viewer with a small pocket dagger gripped firmly in her right fist, fingers tightly closed around the dark hilt so the blade never floats or clips through her hand. She drives forward and sweeps the small dagger in one fast, decisive diagonal slash across her front, her hips and shoulders rotating powerfully behind the cut while staying upright without crouching. Her face shows physical effort and fierce focus—brows knitted together, eyes locked straight toward the viewer, jaw set during the slash—then eases slightly as she recovers to her guard. Her free left hand stays open and separate for balance, never touching the blade. The dagger stays the exact same short pocket length, shorter than her hand, throughout every frame. Her purple ponytail, mustard blazer tails, and high-slit navy skirt swing naturally with the turn. The camera stays completely still.

### Rank 4 (`cmu-13-17-counter-trimmed`) — Upright Snap Counter-Thrust (No Retreat)

> Same woman and same room. Flat 2D anime cel shading with the same crisp dark ink lines and the same warm flat sunset colours. She stands upright and unleashes a sharp, committed counter-thrust toward the viewer with a small pocket dagger gripped firmly in her right fist, knuckles closed tightly around the dark hilt with zero floating or clipping. She snaps her hips and shoulders open into a wide upright athletic stance, driving her right arm straight out at chest height in one crisp offensive strike, then holds her ready combat stance firmly without stepping back or crouching. Her face shows sudden physical effort—brows drawn, intense determined glare toward the viewer during the strike—then holds steady focus. Her free left hand stays visibly separate near her left side for balance. The dagger stays the exact same short pocket length, shorter than her hand, on every frame. Her purple ponytail, mustard blazer, and navy slit skirt shift cleanly with her footwork. The camera stays completely still.

### Rank 5 (`cmu-02_05-thrust-yaw45`, or future `-yaw35` re-window) — Upright Straight Dagger Thrust

> Same woman and same room. Flat 2D anime cel shading with the same crisp dark ink lines and the same warm flat sunset colours. She stands upright and drives a quick, straight dagger thrust forward toward the viewer, holding a small pocket dagger firmly in her right fist with fingers wrapped tightly around the dark hilt so the blade never floats or clips through her skin. Her hips and right shoulder rotate cleanly behind the straight chest-height thrust while her feet stay planted upright without crouching. Her face shows crisp physical effort—brows drawn together, focused eyes locked toward the viewer, determined expression on the thrust—then relaxes slightly on recovery. Her free left hand stays open and clear of her torso for balance. The dagger stays the exact same short pocket length, shorter than her hand, on every frame. Her purple ponytail, mustard blazer, and navy slit skirt move naturally with her weight transfer. The camera stays completely still.
