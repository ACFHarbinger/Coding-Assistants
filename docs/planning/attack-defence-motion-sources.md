# Attack & Defence Motion Sources for Wan 2.2 Fun Control (T111)

**Date:** 2026-11-22
**Scope:** Research and recommendations only — **zero downloads, zero installs, zero GPU runs**.
**Goal:** Identify **permissively licensed, commercial-game-safe** sources of realistic human knife/short-blade attack and defence motion (thrust, cut, parry, dodge, step-and-counter) that convert cleanly into a 480×640 OpenPose-18 / DWPose skeleton video in **Blender 5.3 headless** (`.agent/skills/blender`) for **Wan 2.2 14B Fun Control** (`Wan22FunControlToVideo`, approved in Sprint 20).

**Hard licensing rule:** Only sources whose licence **explicitly allows commercial shipped games** AND **allows using the motion as an intermediate animation/video guide** are recommended. **Non-commercial, NoDerivatives, or unclear terms = NOT usable.**

---

## 1. Recommendations at a Glance

- **Primary (real optical mocap, native `.bvh`):** **CMU Graphics Lab Motion Capture Database** (`mocap.cs.cmu.edu`, BVH conversions via `una-dinosauria/cmu-mocap` or `Shriinivas/cmubvh`).
  - **Why:** Real human weight, anticipation, hip-shoulder torque, and follow-through; **native `.bvh`** that plugs straight into Kimi's T112 `pose_from_bvh.py` with zero conversion; **explicitly permits commercial games** with a one-line NSF attribution in credits.
- **Fallback (CC0 game-authored combat animations, `.blend`/`.glb`/`.fbx`):** **Quaternius — Universal Animation Library 1 & 2** (`CC0 1.0 Public Domain`, with **KayKit Character Animations**, also `CC0 1.0`, as a sibling option).
  - **Why:** Purpose-built for readable game combat silhouettes (1-handed slash, combo, block/parry, side-step/dodge, fighting idle); zero attribution or legal strings; opens natively in Blender 5.3 and exports to `.bvh` or projects directly to OpenPose-18.

---

## 2. Source & Licence Audit

| Source | Licence Text / Terms Summary | Shipped Commercial Game Allowed? | Format | Matching Clips (Attack / Parry / Dodge) | Blender 5.3 Import & Retarget Path | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| **CMU Graphics Lab Mocap** (`mocap.cs.cmu.edu`; BVH mirrors: `una-dinosauria/cmu-mocap`, `Shriinivas/cmubvh`) | *"This data is free for use in research and commercial projects... You may include this data in commercially-sold products, but you may not resell this data directly, even in converted form."* Requires acknowledgment: *"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."* | **YES** (do not resell raw BVH/FBX files standalone) | `.bvh` (converted from `.asf`/`.amc`) | **Attack:** `02_07`, `02_08`, `02_09` (swordplay cuts/thrusts), `02_05` (upright punch/thrust), `13_17`, `13_18` (boxing straight jabs/crosses). **Parry / Dodge / Counter:** `135_01` (*Bassai*), `135_02`, `135_03` (*Empi* — crisp upright blocks, parries, counters), `12_01`–`12_04` (Tai Chi weight shifts & evasions). | Direct `bpy.ops.import_anim.bvh()` → map CMU bones to OpenPose-18 → portrait camera projection (§3). | **PRIMARY** |
| **Quaternius Universal Animation Library 1 & 2** (`quaternius.com` / itch.io) | **CC0 1.0 Universal (Public Domain Dedication)** — copy, modify, distribute, and use commercially without permission or attribution. | **YES** (unrestricted) | `.blend`, `.glb`/`.gltf`, `.fbx` | **Attack:** 1-handed sword slashes, multi-hit combos, punches. **Parry / Dodge:** sword/shield blocks, side-steps, rolls, dodges, combat idles. | `bpy.ops.wm.open_mainfile()` (`.blend`) or `bpy.ops.import_scene.gltf()` (`.glb`) → either project armature directly or `bpy.ops.export_anim.bvh()` into `pose_from_bvh.py`. | **FALLBACK** |
| **KayKit Character Animations** (`kaylousberg.itch.io`) | **CC0 1.0 Universal (Public Domain Dedication)**. | **YES** (unrestricted) | `.blend`, `.glb`/`.gltf`, `.fbx` | **Attack:** `Attack 1h`, heavy attacks, combos. **Parry / Dodge:** weapon/shield blocks, 4-way dashes, rolls. | Same native Blender 5.3 `.blend`/`.glb` path as Quaternius. *(Note: stylised chibi proportions need bone-length normalisation during T112 retarget fit.)* | **Alt Fallback** |
| **ACCAD (Ohio State Univ.)** (`accad.osu.edu`) | **CC BY 3.0 Unported** — commercial use & adaptation allowed with attribution + licence link + change notice. | **YES** (with credit) | `.bvh` (general / `Female 1`), **`.c3d` marker clouds** (martial arts punches/kicks/stances) | `Male 2 Martial Arts Punches` (15), `Stances` (15), `Walks/Turns` (22) — **all `.c3d`**, not `.bvh`; `Female 1` (81 `.bvh` files) is general locomotion/gestures, not armed combat. | `.c3d` requires marker-to-skeleton solving (high friction vs CMU `.bvh`); skip unless we need general `Female 1` locomotion. | **Defer** (`.c3d` friction) |
| **Mixamo (Adobe)** | Free for compiled commercial games, **BUT** (1) prohibits redistributing raw `.fbx`/`.bvh` in repos/packs and (2) Adobe's terms restrict using Mixamo content with **machine-learning / generative AI** systems. | **UNCLEAR for AI motion-guide use → NOT USABLE** | `.fbx` (account-gated) | Rich sword/dagger/parry/dodge library, but legally blocked for our Wan 2.2 generative pipeline and repo hygiene. | Do not use. | **DO NOT USE** |
| **Bandai Namco Research Motion Dataset** | Research / Non-Commercial licence — explicitly **prohibits commercial use**. | **NO** | `.bvh` | Sword/action sets exist, but non-commercial only. | Do not download. | **DO NOT USE** |
| **SFU Motion Capture Database** | Academic / Research only — explicitly **prohibits commercial products**. | **NO** | `.bvh` / `.c3d` | Martial arts clips exist, but non-commercial only. | Do not download. | **DO NOT USE** |
| **LAFAN1 (Ubisoft)** | **CC BY-NC-ND 4.0** (Non-Commercial + NoDerivatives). | **NO** | `.bvh` | Combat/locomotion exists, but both NC and ND block commercial game & retargeted derivative use. | Do not download. | **DO NOT USE** |
| **AMASS (MPI / SMPL)** | Non-Commercial Scientific Research Purposes only (even though it repackages CMU/ACCAD!). | **NO** | `.npz` (SMPL) | Wraps CMU/ACCAD under a stricter NC umbrella — **never pull CMU via AMASS**; always pull CMU directly. | Do not download. | **DO NOT USE** |

---

## 3. Blender 5.3 Headless → DWPose / OpenPose-18 Retarget Path (for T112)

Per `.agent/skills/blender/SKILL.md`, run Blender 5.3.0 headless with factory startup (CPU-only projection, zero GPU lock needed):

```bash
B=$(.agent/tools/find-tool.sh blender)
"$B" -b --factory-startup --python pipeline/src/assets/animation/pose_from_bvh.py -- \
  --bvh path/to/clip.bvh --start 40 --end 104 --fps 16 --out-dir temp/renders/clips/motions/<id>
```

1. **Import:**
   - **CMU `.bvh`:** `bpy.ops.import_anim.bvh(filepath=..., axis_forward='-Z', axis_up='Y', use_fps_scale=True)` (CMU is recorded at `120 fps`; resample to our `16 fps` / `65 frames` = 4 s beat, or trim a tight 1.5–2.5 s strike slice `25–41 frames` + hold/return).
   - **Quaternius / KayKit `.glb`/`.blend`:** `bpy.ops.import_scene.gltf(filepath=...)` or `bpy.ops.wm.open_mainfile(filepath=...)`; optionally export an Action to `.bvh` via `bpy.ops.export_anim.bvh(...)` so `pose_from_bvh.py` has one uniform input format.
2. **CMU BVH → OpenPose-18 Joint Mapping** (matches Kimi's `clips/motions/README.md` joint order):
   - `neck` ← `Neck1` (or `Neck` head); `Rsho`/`Relb`/`Rwr` ← `RightArm`/`RightForeArm`/`RightHand` heads; `Lsho`/`Lelb`/`Lwr` ← `LeftArm`/`LeftForeArm`/`LeftHand` heads; `Rhip`/`Rknee`/`Rank` ← `RightUpLeg`/`RightLeg`/`RightFoot` heads; `Lhip`/`Lknee`/`Lank` ← `LeftUpLeg`/`LeftLeg`/`LeftFoot` heads.
   - `nose`, `Leye`, `Reye`, `Lear`, `Rear` ← deterministic local-space offsets on the `Head` bone (forward `+Z`/face axis for `nose`, ±X/+Y for eyes and ears) so head turn and gaze direction track the real mocap head rotation.
3. **Camera & 480×640 Portrait Projection:**
   - Place a static perspective camera (`50 mm` lens, `480×640` 3:4 portrait matching `measured_cut-locked.jpg`) facing the actor's front-3/4 attack direction; project every bone's world-space head per frame via `bpy_extras.object_utils.world_to_camera_view(scene, cam, world_pt)`.
4. **Retarget Fit to `measured_cut-locked.jpg` (T112):**
   - Compute scale `(sx, sy)` and offset `(dx, dy)` on frame 0 so `neck`, hip midpoint, and standing height (`nose.y` → `ankles.y`) match the locked still's joint fractions (`clips/motions/README.md`), then apply that **same rigid transform** across all frames so real mocap dynamics, weight shift, and standing height are preserved without distorting limb proportions.
   - Render OpenPose-18 ControlNet-colour limbs on black + labelled contact strip → **file dashboard owner task to approve the guide preview before any Fun Control GPU run**.

---

## 4. Exact Owner Approval List (Nothing Downloaded Yet)

To start real-motion testing with `pose_from_bvh.py` (T112) and register each source in Mistral's T113 motion-source register, the owner needs to approve downloading **only these small files**:

### Primary Approval — CMU Mocap BVH Starter Set (~6 files, < 5 MB total, Commercial-OK + NSF attribution)
Source repo: `una-dinosauria/cmu-mocap` (raw BVH conversions of `mocap.cs.cmu.edu`):
1. **Short-blade attacks (slash / thrust / step-strike):**
   - `02_07.bvh`, `02_08.bvh`, `02_09.bvh` (Subject 2 — Swordplay)
   - `02_05.bvh` (Subject 2 — Upright punch/strike, clean straight-thrust body mechanics)
   - `13_17.bvh` (Subject 13 — Upright boxing jab/cross combination)
2. **Parry / block / counter:**
   - `135_01.bvh` (*Bassai*) and `135_02.bvh` (*Empi*, Subject 135 — Upright martial arts blocks, parries, and step-counters)
- **Required credit line for game credits & T113 register:** *"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."*

### Optional Fallback Approval — Quaternius Universal Animation Library 1 & 2 (CC0 1.0, ~20–50 MB)
- Only needed if the CMU clips' sword/karate silhouettes feel too wide or require too much trimming for a tight pocket-dagger beat. Zero attribution required; record URL + sha256 + `CC0-1.0` in the T113 motion-source register.

---

## 5. Ten-Line Animation-Principles Checklist (Knife Thrust & Parry)

Test every motion-guide contact strip (and every generated Fun Control clip) against these 10 checks before asking the owner to review:

1. **Anticipation (coil before strike):** Visible brief wind-up (rear weight load + ~10–15° shoulder coil, `~15–20%` of beat) before the arm accelerates — never teleport straight into extension.
2. **Upright height lock (no squat):** Head/nose `y` stays within `±3%` of standing height through the entire beat; knees brace athletically (`≤ 15°` flex) without dropping into a crouch.
3. **Weight transfer (grounded feet):** Clear shift from rear foot to lead foot on thrust/cut (or back/angled step on parry/dodge) with planted boots — no ice-skating or floating ankles.
4. **Hip-to-shoulder sequencing (kinetic chain):** Hips rotate first, ribcage/shoulders follow `2–4` frames later, then elbow and wrist snap last — never move the arm as a stiff mannequin hinge.
5. **Fast strike, readable peak (timing contrast):** Acceleration into extension/parry is crisp (`~6–10` frames at `16 fps`), followed by a deliberate `6–10` frame **hold/settle** at the peak so the player reads the move.
6. **Eyes and head lead the action:** Head stays oriented toward the viewer-front target and leads any torso turn by `1–2` frames; gaze never wanders off-target mid-strike.
7. **Thrust vs. parry silhouette clarity:** A **thrust** drives the right wrist straight along the target line at chest height with left arm counter-balancing back; a **parry** sweeps the forearm cleanly across the guard line to deflect, with torso angled slightly away to present a narrower target.
8. **Clear counterbalance arm (silhouette separation):** The free left arm stays visibly separated from the torso and skirt on every frame — never tucked behind the back or merged into the hip.
9. **Follow-through and overlap:** Ponytail, blazer tails, and skirt hem lag `2–4` frames behind the torso turn and settle smoothly during the hold instead of freezing on the exact peak frame.
10. **Clean recovery (loop readiness):** Return path reverses weight back onto the neutral stance smoothly (slower than the strike) so the final frame aligns with the locked guard pose without arm-snap or elbow contortion.
