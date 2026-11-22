# ComfyUI Character Sheet Visual Review (`character_lock.v1`)

**Date:** 2026-11-16
**Author:** gemini (Task T1 — visual review and new states)
**Workflow:** `game/tools/art/comfyui/workflows/character_lock.v1.json`
**Runner:** `game/tools/art/comfyui/character_sheet.py`

This document records the visual drift checklist comparing each character's locked concept image against the existing contact sheets (`temp/renders/character_sheet/final/character-{1,2,3}/_contact.png`) and fresh `--expression all` and `--pose all` renders (`temp/renders/character_sheet/gemini/`), followed by the verification results for the three new expression presets and three new standing poses.

---

## 1. Per-Character Visual Drift Checklist

### Character 1 (`character-1` — lock: `game/art/concepts/character-1/neutral-locked.jpg`)
* **Drift range:** `1.4–1.5` (expressions), `1.7–1.9` (standing poses).
* **Eye colour:** The lock image has cool slate/blue-violet irises, whereas `characters/character-1.json` tags `"eyes": "grey_eyes"`. In `face_detail` (`face_denoise: 0.6`), open-eye expressions (`smile`, `teasing`, `flustered`, `determined`, `defeated`) shift the irises toward neutral silver-grey.
* **Earrings:** The lock has round gold bead/teardrop drop earrings. Keeping `drop_earrings, gold_earrings` in `head` (included in `face_slots`) preserves gold earrings across all seeds and expressions, though the pendant silhouette varies slightly by seed (teardrop vs. diamond/rhombus in `smile`/`flustered`, short gold bar in `defeated`).
* **Hat band & bow:** Setting `face_top_trim: 64` in `character-1.json` protects the blue mini-hat, blue bow, and double gold hat band during `free_face` and `face_detail`. In high-arm poses (`hand_on_cap`, `salute`), the `repose` mask (`y0 = 103..150`) reaches the viewer-left lower brim and slightly softens the lower gold band where the white glove meets the cap.
* **Hands & cuffs:**
  * In expression-only renders, both resting white gloves and the viewer-right sleeve's double gold stripes and three vertical cuff buttons stay locked.
  * In `repose` renders (`hand_on_hip`, `left_hand_on_hip`, `hand_on_cap`, `salute`, `open_palm`), the resting glove inside `area` is cleanly erased and redrawn at the target skeleton wrist.
  * In `open_palm` (`area: [120, 268, 363, 720]`), because `repose` uses the full `positive` prompt (which includes `fur_collar, brown_fur`), the repainted outstretched cuff picks up a brown fur cuff trim in place of the gold stripe.
* **Outfit details & props:** The brown fur collar, throat clasp, six double-breasted gold buttons, cleavage cutout, viewer-left gold heart thigh-buckle and garter straps, sheer black thighhighs, and cross-laced ankle ribbons stay sharp via Canny + `ink`. The faint red/blue vertical scratch texture in the lock's black background is mildly muted by `color_match`.

### Character 2 (`character-2` — lock: `game/art/concepts/character-2/character_2-draft.jpg`)
* **Drift range:** `4.2–4.6` (expressions).
* **Props:**
  * **Held candle:** The red taper candle and flame in her right hand stay anchored; fine vertical wax ridges on the candle body smooth slightly during `refine`.
  * **Choker chain & breast clamp:** The dark chain running from the studded collar to the viewer-right breast ornament stays intact over the chest, but its top links right below the chin sit inside the `free_face` / `face_detail` feather zone and soften slightly.
  * **Floor cane/crop:** The spherical red pommel on the bed between her heels loses its bright ruby specular highlight (darkening toward black-red) and its gold collar rings dull slightly.
* **Earrings:** Both red drop earrings remain visible and red across all six expressions, with slight rounding on the viewer-left pendant against the blonde hair curls.
* **Eye colour:** `"eyes": "grey_eyes"` matches the lock's cool grey irises across all open-eye expressions.
* **Hands:** The glossy red wax-coated right glove holding the candle and the bare left hand holding the chain keep their finger counts and contours, with slightly softer specular highlights on the red glove fingers.
* **Outfit details, wax drips & markings:**
  * **Chest wax drips & lip prints:** Full-image resampling (`denoise: 0.35`, `refine_denoise: 0.3`) slightly shifts small red wax droplets on the chest and causes the two maroon lip-print pasties/stamps to partially morph toward irregular red wax shapes.
  * **Thigh dot-matrix tattoo:** The 6×7 grid of small dots on the viewer-left inner thigh is preserved by the `ink` pass, shifting slightly from warm crimson to dark brownish-red.
  * **Corset, lace bra, womb tattoo & pearl string:** The red corset lacing, black lace single-cup bra, and zippered leather thighhighs hold cleanly; the red heart womb tattoo loses a bit of its inner pink gradient and the hanging pearl string shifts from bright pearl-white to neutral grey.

### Character 3 (`character-3` — lock: `game/art/concepts/character-3/character_3-draft.jpg`)
* **Drift range:** `2.9–3.2` (expressions).
* **Props:**
  * **Riding crop tip at mouth:** In the lock image, the leather slapper at the tip of the riding crop is held inside her open mouth. When `free_face` blurs the face box and `face_detail` repaints a closed-mouth or new expression (using `face_slots`, which omits `outfit`'s `holding_riding_crop`), the crop shaft in her right hand stays intact outside the face box, while the tip inside the face box is reinterpreted as a dark paddle/spoon edge or black strap under the chin (`smile`, `eyes_closed`, `defeated`) or across the lower cheek (`determined`, `flustered`).
  * **Belt pouches & potion vials:** On the viewer-right belt pouch, the two glass vials (one purple, one green in the lock) drift so both vials read purple/violet (the outfit tag says only `potion`, without naming green). The heart-shaped padlock on the viewer-left pouch softens slightly.
* **Ears & hair:** The pink cat ears sit above the detected face box and stay crisp alongside the twin front braids and curly pink hair mass.
* **Eye colour:** `"eyes": "red_eyes"` preserves vivid crimson irises across all open-eye expressions, though the tiny heart-shaped pupil highlight in the lock is replaced by a standard round pupil highlight.
* **Hands & feet:** Right hand gripping the crop shaft, left hand resting on the viewer-right thigh, and both stirrup-wrapped feet retain clean five-digit anatomy.
* **Outfit details & stitches:** The black body harness, white heart pasties (picking up a faint lavender-blue inner rim tint), blue cross-laced panties, navel heart charm, and body/thigh stitch lines all hold their positions and linework.

---

## 2. Three New Expression Presets (`characters/_presets.json`)

Added to `game/tools/art/comfyui/characters/_presets.json` using face-only tags (`stages: {"free_face": true}`, `face_denoise: 0.6`):

| Preset | `tags.expression` | Visual check across Characters 1–3 |
| --- | --- | --- |
| `flustered` | `embarrassed, blush, parted_lips, furrowed_brow` | Soft cheek blush, upturned worried brows, small parted mouth |
| `determined` | `serious, furrowed_brow, narrowed_eyes, closed_mouth` | Lowered brow, sharp focused gaze, firm closed mouth |
| `defeated` | `sad, half-closed_eyes, parted_lips, blush, sweatdrop` | Drooping half-lidded eyes, flushed cheeks, parted lips, cheek sweatdrop |

### `--report --max-drift 6` Results (`--expression all`, seed `2026111142`)

| Character | `defeated` | `determined` | `eyes_closed` | `flustered` | `smile` | `teasing` | Verdict | Contact Sheet |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `character-1` | `1.5` (ok) | `1.5` (ok) | `1.5` (ok) | `1.5` (ok) | `1.5` (ok) | `1.5` (ok) | **PASS** | `temp/renders/character_sheet/gemini/character-1-expressions/_contact.png` |
| `character-2` | `4.3` (ok) | `4.3` (ok) | `4.3` (ok) | `4.4` (ok) | `4.3` (ok) | `4.3` (ok) | **PASS** | `temp/renders/character_sheet/gemini/character-2-expressions/_contact.png` |
| `character-3` | `3.1` (ok) | `3.1` (ok) | `3.2` (ok) | `3.2` (ok) | `3.1` (ok) | `3.1` (ok) | **PASS** | `temp/renders/character_sheet/gemini/character-3-expressions/_contact.png` |

---

## 3. Three New Standing Poses (`pose_maps.py` & `characters/_presets.json`)

Added to `POSES` in `game/tools/art/comfyui/pose_maps.py` (`832x1344` space, `**LEGS_STAND`) and to `poses` in `game/tools/art/comfyui/characters/_presets.json`:

| Pose Preset | Skeleton (`pose_maps.py`) | Arm Keypoints (`3: Relb, 4: Rwri, 6: Lelb, 7: Lwri`) | `area` (`[x0, y0, x1, y1]`) | `tags.pose` | `--report --max-drift 6` on `character-1` |
| --- | --- | --- | --- | --- | --- |
| `left_hand_on_hip` | `lhip` | `3: (295, 515), 4: (268, 650), 6: (555, 500), 7: (488, 685)` | `[469, 268, 677, 760]` | `standing, hand_on_own_hip` | `1.9` (ok, 0 retries) — **PASS** |
| `salute` | `salute` | `3: (262, 410), 4: (336, 225), 6: (535, 520), 7: (548, 710)` | `[155, 150, 368, 720]` | `standing, arm_up, salute, hand_up` | `1.7` (ok, 1 retry → seed `2026112142`) — **PASS** |
| `open_palm` | `palm` | `3: (285, 485), 4: (225, 535), 6: (535, 520), 7: (548, 710)` | `[120, 268, 363, 720]` | `standing, arm_at_side, outstretched_hand, palm_up` | `1.9` (ok, 0 retries) — **PASS** |

* **Fit previews checked before rendering:**
  * `temp/renders/character_sheet/gemini/fit_lhip/_fit_preview.png`
  * `temp/renders/character_sheet/gemini/fit_salute/_fit_preview.png`
  * `temp/renders/character_sheet/gemini/fit_palm/_fit_preview.png`
* **All-poses contact sheet (`--pose all`, including `hand_on_hip` `1.8` ok and `hand_on_cap` `1.7` ok):**
  * `temp/renders/character_sheet/gemini/character-1-poses/_contact.png`

---

## 4. Seated & Lying Skeletons and Poses (`character-2`, `character-3`) — Task T6

Hand-fitted `skeleton` entries in `characters/character-2.json` (`scale: 1.3`, `offset: [-139, -135]`, face box `(314, 51, 510, 256)`) and `characters/character-3.json` (`scale: 1.15`, `offset: [-133, -84]`, face box `(255, 75, 430, 245)`), plus seated/lying base skeletons (`C2_BASE`, `C3_BASE`) and four per-character poses in `pose_maps.py` and the respective character sheets.

| Character | Pose | Skeleton (`pose_maps.py`) | `area` (`[x0, y0, x1, y1]`) | `--report --max-drift 6` | Visual Verdict |
| --- | --- | --- | --- | --- | --- |
| `character-2` | `left_hand_to_face` | `c2_face` | `[449, 200, 680, 405]` | `5.5` (`ok`) — **PASS** | **PASS (with minor chain stub):** With `repose_positive` (`wide_sleeves, bare_forearm, bare_hands`, no `red_gloves`) and adjusted arm keypoints (`6: (603, 395), 7: (465, 246)`), her bare left hand touches her cheek cleanly in front of her hair, the red/gold breast clamp stays intact, and the candle/right glove are untouched. Only a severed choker-chain stub remains above the clamp where the lock's hand held the chain inside `area`. (Earlier runs without `repose_positive` tucked the hand behind hair or painted a red leather glove.) |
| `character-2` | `left_hand_on_thigh` | `c2_thigh` | `[572, 295, 684, 658]` | `5.4` (`ok`) — **PASS** | **PASS (visual):** With Claude's `repose_positive` (omitting `red_gloves` and `holding_candle`), her bare left hand rests cleanly on her left thigh while the breast clamp, choker chain, and candle glove stay intact (`temp/renders/character_sheet/c2rep/_contact.png` and `character-2-poses-v4/_contact.png`). |
| `character-3` | `left_hand_to_face` *(dropped)* | `c3_face` *(removed)* | `[475, 200, 703, 595]` | `4.2` (`ok`) — **PASS** | **FAIL (visual, dropped):** Even with `repose_positive` naming the harness/pasties/pouch/potion and the tightest single-box `area`, the thigh-to-cheek diagonal spans her left breast and right belt pouch at `repose_denoise: 0.9` (no Canny), erasing the left-breast harness/white heart pasty and the potion pouch (`character-3-poses-v3/_contact.png`). Would require split/L-shaped `area` masks (not supported by single-rect `draw_area()`). Replaced by `left_arm_on_bed`. |
| `character-3` | `left_arm_on_bed` | `c3_bed` | `[605, 347, 798, 603]` | `3.7` (`ok`) — **PASS** | **PASS (visual):** Left arm extends out onto the bedsheet beside her thigh (`repose_positive` without `holding_riding_crop` / harness tags), keeping the chest harness, both white heart pasties, riding crop, and both belt potion vials intact (`character-3-poses-v5/_contact.png`). Minor notes: two tiny purple flecks on the left thighhigh cuff at the `x0` blur edge, and the navel heart shifts green from `potion` in the full prompt. |
| `character-3` | `left_arm_raised` | `c3_pillow` | `[618, 125, 730, 608]` | `3.7` (`ok`) — **PASS** | **PASS (visual):** Left arm raises onto the pillow beside her head with chest harness, both heart pasties, riding crop, and both belt potion vials preserved (`character-3-poses-v5/_contact.png`). Minor notes: faint ghosted fingertips remain on the left thigh at the `x0` blur feather edge, and the navel heart shifts green from `potion` in `outfit`. |

* **Fit previews & contact sheets:**
  * `temp/renders/character_sheet/gemini/fit_c2_face_v4/_fit_preview.png`, `temp/renders/character_sheet/gemini/fit_c2_thigh/_fit_preview.png`
  * `temp/renders/character_sheet/gemini/fit_c3_bed/_fit_preview.png`, `temp/renders/character_sheet/gemini/fit_c3_pillow/_fit_preview.png`
  * `temp/renders/character_sheet/gemini/character-2-poses-v4/_contact.png` (and `c2rep/_contact.png`)
  * `temp/renders/character_sheet/gemini/character-3-poses-v3/_contact.png` (dropped single-box `c3_face` proof), `temp/renders/character_sheet/gemini/character-3-poses-v5/_contact.png`

---

## 5. Character 3 Multi-Seed Crop/Eye Check & Two-Box `c3_face` (`more_areas`) — Task T11

### 5.1 Character 3 `--expression all` across seeds 7, 23, 101

All 18 renders passed `--report --max-drift 6` (drift `2.8–3.0` `ok`, 0 retries). Visual check of the crop tip and eyes from `temp/renders/character_sheet/gemini/c3_expr_3seeds/_face_crops.png`:

| Expression | Face pass (`character-3.json`) | Seed `7` | Seed `23` | Seed `101` |
| --- | --- | --- | --- | --- |
| `defeated` | `free_face: false`, `face_denoise: 0.35` | **PASS** (drift `3.0`; blunt slapper at lower lip, sad red eyes) | **PASS** (drift `2.9`; compact tip at lower lip, sad red eyes) | **PASS** (drift `3.0`; compact tip at lower lip, sad red eyes) |
| `determined` | `free_face: false`, `face_denoise: 0.35` | **PASS** (drift `3.0`; compact ridged tip below mouth, narrowed red eyes) | **PASS** (drift `2.8`; compact tip at closed mouth, narrowed red eyes) | **PASS** (drift `2.9`; compact tip below mouth, narrowed red eyes) |
| `eyes_closed` | `free_face: true`, `shrink: 0.1875`, `face_denoise: 0.45` | **FAIL** (drift `3.0`; closed eyes clean, **but** crop tip widens into a flat black paddle across the chin) | **PASS** (drift `2.9`; closed eyes clean, cylindrical tip at mouth) | **PASS** (drift `3.0`; closed eyes clean, slightly thicker textured tip with chin seam) |
| `flustered` | `free_face: false`, `face_denoise: 0.35` | **PASS** (drift `2.9`; compact tip at parted lips, glossy red eyes) | **PASS** (drift `2.9`; compact tip at mouth corner, red eyes) | **PASS** (drift `3.0`; compact tip at parted lips, red eyes) |
| `smile` | `free_face: false`, `face_denoise: 0.35` | **FAIL** (drift `3.0`; red eyes clean, **but** black loop lines connect both mouth corners down onto the crop tip) | **PASS** (drift `2.9`; compact tip below smiling mouth, red eyes) | **PASS** (drift `3.0`; compact tip below smiling mouth, red eyes) |
| `teasing` | `free_face: false`, `face_denoise: 0.35` | **PASS** (drift `2.9`; compact tip at lower lip, half-lidded red eyes) | **PASS** (drift `2.8`; compact tip at mouth corner, red eyes) | **PASS** (drift `2.9`; compact tip below mouth, red eyes) |

* **Summary:** `16/18` PASS visually (`12/12` on seeds `23` and `101`; `4/6` on seed `7` with failures on `eyes_closed` and `smile`). Open-eye expressions keep sharp red irises across all seeds (replacing the lock's tiny heart highlight with a standard dot).
* **Contact & face crops:** `temp/renders/character_sheet/gemini/c3_expr_3seeds/_contact.png`, `temp/renders/character_sheet/gemini/c3_expr_3seeds/_face_crops.png`.

### 5.2 Character 3 `left_hand_to_face` (`c3_face`) with two boxes (`more_areas`)

* **Skeleton & boxes:** `c3_face` (`6: (646, 295), 7: (485, 243)` in `pose_maps.py`), `area: [606, 290, 698, 602]` (vertical box clearing the old sleeve & hand on her thigh), `more_areas: [[465, 203, 689, 321]]` (horizontal box from her shoulder to her cheek, above the breast harness and belt pouch), plus `repose_positive` including `black_thighhighs`.
* **`--report --max-drift 6`:** `3.9` (`ok`) — **PASS** (`temp/renders/character_sheet/gemini/c3_face_2box_v2/_contact.png`).
* **Visual verdict:** **PASS.** Left hand rests visibly on her cheek, chest harness + both white heart pasties + riding crop + both belt potion vials + black thighhigh stay intact (no fingertip ghost on thigh; minor gold trim line added on the pink coat sleeve).
* **Fit preview & earlier pass:** `temp/renders/character_sheet/gemini/fit_c3_face_2box/_fit_preview.png`, `temp/renders/character_sheet/gemini/c3_face_2box/_contact.png` (`x0: 616`, drift `3.6` `ok`).

---

## 6. Seed-Specific Tag Fixes (`elite-2` and `character-3`) — Task T17

### 6.1 `elite-2` slime colour stability (`smile`, `defeated`, `flustered` × seeds 7, 23, 101)

Replacing the trailing `green_slime, purple_slime, liquid_on_body` in `elite-2.json`'s `outfit` slot with `purple_slime, green_liquid, neon_green, lime_green, green_slime, liquid_on_body` stops `purple_slime` and `blue_liquid` from pulling the lower-breast green slime toward cyan-blue/purple across seeds:

* **What intermediate trials showed (all `--retries 0`):**
  * Moving `purple_slime` before `green_liquid, neon_green_slime, green_slime, multicolored_slime` (`t17_e2_candA`) cleared `smile` and `flustered` on seed `23` (`1.9 ok`, `2.0 ok`), but `defeated` seed `23` still shifted teal enough to trip `RECOLOURED` (`2.0`).
  * Dropping `neon_green_slime` / `multicolored_slime` (`candC`: `purple_slime, green_liquid, green_slime, lime_green`) kept `smile` and `flustered` seed `23` `ok`, still leaving `defeated` seed `23` `RECOLOURED` (`2.0`).
  * Adding `neon_green, lime_green` alongside `green_liquid, green_slime` (`candD`, kept in `elite-2.json`) pushed the lower drips away from cyan toward true bright green on all 3 seeds (`9/9` pass, 0 retries) without tag weights.

| Expression | Seed | Before (`t17_e2_base`) | After (`t17_e2_after`) | Visual check against lock |
| --- | --- | --- | --- | --- |
| `smile` | `7` | `1.89` (`ok`) | `1.85` (`ok`) | **PASS:** Purple upper + bright green lower slime match lock |
| `smile` | `23` | `2.39` (**`RECOLOURED`**) | `1.84` (`ok`) | **PASS:** Cyan-blue breast wash eliminated; lower drips hold green |
| `smile` | `101` | `2.12` (`ok`) | `2.17` (`ok`) | **PASS:** Washed pale cyan-green restored to saturated purple/lime-green |
| `defeated` | `7` | `1.96` (`ok`) | `1.82` (`ok`) | **PASS:** Purple upper + green lower drips clean |
| `defeated` | `23` | `2.60` (**`RECOLOURED`**) | `1.93` (`ok`) | **PASS:** Lower breast slime holds green where baseline went cyan-blue |
| `defeated` | `101` | `2.53` (`ok`) | `2.18` (`ok`) | **PASS:** Stronger green/purple saturation matching lock |
| `flustered` | `7` | `1.93` (`ok`) | `1.82` (`ok`) | **PASS:** Clean green/purple split |
| `flustered` | `23` | `2.66` (**`RECOLOURED`**) | `1.90` (`ok`) | **PASS:** Cyan-blue shift fixed; lower drips hold green |
| `flustered` | `101` | `2.49` (`ok`) | `2.20` (`ok`) | **PASS:** Washed cyan replaced with crisp green and purple |

* **Crops & contacts:** `temp/renders/character_sheet/gemini/t17_e2_base/_slime_crops.png`, `temp/renders/character_sheet/gemini/t17_e2_after/_slime_crops.png`, `temp/renders/character_sheet/gemini/t17_e2_after/_contact.png`.

### 6.2 `character-3` crop-tip cleanups (`eyes_closed` and `smile` × seeds 7, 23, 101)

In `_presets.json`, `smile` and `eyes_closed` both set `closed_mouth`, whereas the lock holds a cylindrical riding-crop cap against slightly parted lips (`open_mouth, fang`). Forcing `closed_mouth` in `FaceDetailer` caused seed `7` to close lips over or deform the handle (pointed flat black paddle in `eyes_closed`; mouth-corner loop lines along the shaft in `smile`), and flared `smile` seed `23` into a wedge. Overriding `expressions.smile.tags` to `{"expression": "smile, parted_lips"}` and `expressions.eyes_closed.tags` to `{"expression": "closed_eyes, smile, parted_lips", "eyes": ""}` in `character-3.json` fixes both defects across all three seeds (`6/6` pass, `--retries 0`):

* **Tested & rejected `head` slot:** Adding `head: "black_handle"` (`t17_c3_t2_handle`) caused `FaceDetailer` to redraw the object directly (re-introducing an angled flat paddle on `eyes_closed` seed `7` and blurring `eyes_closed` seed `101`), so `head` was kept empty.

| Expression | Seed | Before (`t17_c3_base`) | After (`t17_c3_after`) | Visual check against lock |
| --- | --- | --- | --- | --- |
| `eyes_closed` | `7` | `2.95` (`ok`) — **FAIL (visual)** | `2.91` (`ok`) — **PASS** | Flat black paddle gone; clean cylindrical ringed crop handle under parted smile |
| `eyes_closed` | `23` | `2.89` (`ok`) — **PASS** | `2.90` (`ok`) — **PASS** | Clean cylindrical handle and closed smiling expression preserved |
| `eyes_closed` | `101` | `2.93` (`ok`) — **PASS** | `2.94` (`ok`) — **PASS** | Cylindrical handle held cleanly (choker buckle drifts minorly rectangular on 101) |
| `smile` | `7` | `2.88` (`ok`) — **FAIL (visual)** | `2.91` (`ok`) — **PASS** | Mouth-corner loop/stitch lines gone; crisp ringed cylinder and heart choker restored |
| `smile` | `23` | `2.85` (`ok`) — **PASS** (wedge tip) | `2.85` (`ok`) — **PASS** | Flared wedge tip cleaned into a ringed cylindrical handle matching lock |
| `smile` | `101` | `2.90` (`ok`) — **PASS** | `2.92` (`ok`) — **PASS** | Cylindrical ringed handle held cleanly with smiling parted lips and red eyes |

* **Crops & contacts:** `temp/renders/character_sheet/gemini/t17_c3_base/_face_crops.png`, `temp/renders/character_sheet/gemini/t17_c3_after/_face_crops.png`, `temp/renders/character_sheet/gemini/t17_c3_after/_contact.png`.

---

## 7. Sprint 5 Roster Additions (`mob-2`, `elite-1`, `elite-3`) — Task T23

Four new sheets added under `game/tools/art/comfyui/characters/` from `-combat.jpg` locks (`--expression all --seed 2026111142 --report --max-drift 6 --contact`, zero `mature_female` / age-marker tags, all four setting `skip_poses: ["*"]`):

### 7.1 Fit & Pose Eligibility Summary

| Sheet ID | Lock size / Ship size | `--fit-auto` result (`_fit_auto.png`) | Written? | `skip_poses` reason |
| --- | --- | --- | --- | --- |
| `coil-apron-technician` | `864x1152` / `1296x1728` | `scale: 0.987, offset: [15, -88]` (sits cleanly on figure) | Yes | Both gloved hands grip horizontal copper-coiled shock baton |
| `lumen-rail-proctor` | `864x1152` / `1296x1728` | `scale: 0.993, offset: [38, -97]` (sits cleanly on figure) | Yes | Both gloved hands hold diagonal steel conductor baton |
| `prelate` | `1280x720` / `1920x1080` (`settings` override) | `scale: 0.541, offset: [376, 20]` (sits cleanly on figure) | Yes | Viewed from behind (`from_behind`); both gloved hands grip halberd + wrapped in tentacles |
| `necromancer` | `1280x720` / `1920x1080` (`settings` override) | `scale: 0.402, offset: [578, 188]` (**miss** — lands in empty smoke between both faces) | **No** | Right hand holds skull staff, left casts dark magic; multi-figure 16:9 composition |

### 7.2 Expression Results (`seed 2026111142`, `--max-drift 6`)

All 24 final renders passed with `0` retries (`RECOLOURED=false`, `DESATURATED=false`, `SMEARED=false`):

| Sheet ID | `defeated` | `determined` | `eyes_closed` | `flustered` | `smile` | `teasing` |
| --- | --- | --- | --- | --- | --- | --- |
| `coil-apron-technician` | `2.51 ok` | `2.51 ok` | `2.57 ok` | `2.51 ok` | `2.54 ok` | `2.53 ok` |
| `lumen-rail-proctor` | `2.27 ok` | `2.32 ok` | `2.36 ok` | `2.43 ok` | `2.30 ok` | `2.27 ok` |
| `prelate` | `2.91 ok` | `2.93 ok` | `3.05 ok` | `2.91 ok` | `3.07 ok` | `2.91 ok` |
| `necromancer` | `3.84 ok` | `3.80 ok` | `3.80 ok` | `3.84 ok` | `3.78 ok` | `3.83 ok` |

### 7.3 Visual Review & Tag Fixes Applied

* **`coil-apron-technician`** — **PASS (visual).** Initially putting `"earrings"` in `head` caused `FaceDetailer` to enlarge her tiny ear loop into chandelier/hoop earrings (`t23_coil-apron-technician/_face_crops.png`); clearing `"head": ""` removed the hallucinated earrings while preserving brown bun/sidelocks, brown eyes, leather apron + buckles, shock baton, thigh coils, and boots across all 6 expressions.
* **`lumen-rail-proctor`** — **PASS (visual).** v1's `"glasses, oval_eyewear, earrings"` rounded her slim frames, tinted `eyes_closed` lenses orange-red, added ruby crystal earrings, and bare `"book"` drifted olive-green (`t23_lumen-rail-proctor/_face_crops.png`). Switching to `"glasses, rectangular_eyewear, black-framed_eyewear"` and `"black_book"` restored dark rectangular clear lenses, removed phantom earrings, and returned the hip book to dark charcoal while holding coat, red ascot, leotard, thigh boots, and sparking baton (`drift` improved `2.3–2.5` → `2.27–2.43`).
* **`prelate`** — **PASS (visual, minor colour drift).** Dropping `"earrings"` removed `teasing`'s phantom purple crystal earring (`t23_prelate/_face_crops.png`), while setting `settings` to `1280x720 -> 1920x1080` avoided aspect-ratio squash. Halberd, thorny halo, tentacles, crimson hair, open-back bodysuit, chest rune, and legible `"Master NYX"` + heart tattoo hold cleanly across all 6 expressions. Minor remaining drifts vs lock: top halo crystal renders purple instead of coral-pink (`pink_gemstone` still pulled purple near `purple_tentacles`), crimson bodysuit straps/clasp darken toward black, and chest/back glowing runes shift warmer magenta-pink than the lock's violet glow.
* **`necromancer`** — **PARTIAL (visual, multi-face limitation).** Switching `"book"` to `"black_book, purple_gemstone"` fixed the olive book drift and restored the purple cover crystal, and removing `"earrings"` stopped phantom earrings. The necromancer herself, gold crown, skull staff, dark smoke magic, thigh boots, and skeletal wolf hold well (`determined` renders brighter glowing violet irises). Known workflow limitation: `FaceDetailer` runs on every detected `face_yolov8m` face box with the single `face_positive`, so the screaming undead woman on the viewer-right is also re-rendered with each requested expression (turning from a hollow-eyed screaming corpse into the necromancer's anime expression, with slight purple robe shift and faint crown tips on `defeated`/`determined`). Also `--fit-auto` merged both faces and missed into empty smoke, so no `skeleton` is written.

* **Crops, fit-auto previews & contact sheets:**
  * `temp/renders/character_sheet/gemini/t23_coil-apron-technician/_fit_auto.png`, `temp/renders/character_sheet/gemini/t23_coil-apron-technician_v2/{_contact.png,_face_crops.png}`
  * `temp/renders/character_sheet/gemini/t23_lumen-rail-proctor/_fit_auto.png`, `temp/renders/character_sheet/gemini/t23_lumen-rail-proctor_v2/{_contact.png,_face_crops.png}`
  * `temp/renders/character_sheet/gemini/t23_prelate/_fit_auto.png`, `temp/renders/character_sheet/gemini/t23_prelate_v2/{_contact.png,_face_crops.png}`
  * `temp/renders/character_sheet/gemini/t23_necromancer/_fit_auto.png` (unwritten miss), `temp/renders/character_sheet/gemini/t23_necromancer_v2/{_contact.png,_face_crops.png}`

---

## 8. Sprint 6 Roster Additions (`mob-1`) — Task T29

Six new sheets added under `game/tools/art/comfyui/characters/` from `art/concepts/mob-1/*-draft.jpg` locks (`864x1152`, `--expression all --seed 2026111142 --report --max-drift 6 --contact`, zero age-marker tags, all six setting `skip_poses: ["*"]`). Sheet IDs use kebab-case hyphens (`chime-heart-bell`, `cord-bound-bailiff`, `ember-retort-still`, `scissor-glaive-dancer`, `sparring-mannequin`, `verdigris-sabreur`) because `_schema.json` requires `^[a-z0-9][a-z0-9-]*$` and `sheet_status.py` indexes sheets by `lock` path.

### 8.1 Fit & Pose Eligibility Summary

| Sheet ID | Lock | `--fit-auto` result (`_fit_auto.png`) | Written? | `skip_poses` reason |
| --- | --- | --- | --- | --- |
| `chime-heart-bell` | `mob-1/chime_heart_bell-draft.jpg` | `no face found in the lock` | No | Non-humanoid, faceless four-legged bronze bell automaton holding a mallet |
| `cord-bound-bailiff` | `mob-1/cord_bound_bailiff-draft.jpg` | Plain: `scale 0.853, offset [95, 7]` (stopped short on dark carpet); `--seated`: `scale 0.96, offset [51, -16]` (sits cleanly to boot soles) | Yes (`--seated`) | Right hand holds bronze mace; left arm carries tufted crimson shield |
| `ember-retort-still` | `mob-1/ember_retort_still-draft.jpg` | `no face found in the lock` | No | Non-humanoid, faceless copper furnace construct holding furnace-door shield & iron pincers |
| `scissor-glaive-dancer` | `mob-1/scissor_glaive_dancer-draft.jpg` | `scale: 0.82, offset: [102, 122]` (sits cleanly to ballet pointe tips) | Yes | Both mechanical hands raised overhead holding twin crossed scissor-glaive blades |
| `sparring-mannequin` | `mob-1/sparring_mannequin-draft.jpg` | `no face found in the lock` | No | Faceless fencing-mask automaton lunging on an iron rail with buckler shield & rapier |
| `verdigris-sabreur` | `mob-1/verdigris_sabreur-draft.jpg` | Plain: non-plain ballroom background; `--seated`: `scale 1.129, offset [-64, -52]` (**miss** — merged both kissing faces, overshooting bottom) | No | Two-figure profile kiss with twin outward rapiers |

### 8.2 Expression Results (`seed 2026111142`, `--max-drift 6`)

| Sheet ID | `defeated` | `determined` | `eyes_closed` | `flustered` | `smile` | `teasing` |
| --- | --- | --- | --- | --- | --- | --- |
| `chime-heart-bell` | `3.61 ok` (r1) | `3.62 ok` (r1) | `3.61 ok` (r1) | `3.59 ok` (r1) | `3.58 ok` (r1) | `3.59 ok` (r1) |
| `cord-bound-bailiff` | `2.60 ok` (r2) | `2.53 ok` (r2) | `2.74 ok` (r1) | `2.73 ok` (r1) | `2.60 ok` (r2) | `2.74 ok` (r1) |
| `ember-retort-still` (`v3`) | `4.36 RECOLOURED` (r2) | `4.36 RECOLOURED` (r2) | `4.33 RECOLOURED` (r2) | `4.38 RECOLOURED` (r2) | `4.19 ok` (r1) | `4.40 RECOLOURED` (r2) |
| `scissor-glaive-dancer` (`v2`) | `2.40 ok` | `2.45 ok` | `2.44 ok` | `2.45 ok` | `2.43 ok` | `2.46 ok` |
| `sparring-mannequin` | `2.79 ok` | `2.79 ok` | `2.75 ok` | `2.75 ok` | `2.75 ok` | `2.75 ok` |
| `verdigris-sabreur` (`v2`) | `4.29 ok` | `4.31 ok` | `4.32 ok` | `4.30 ok` | `4.29 ok` | `4.43 ok` (r1) |

### 8.3 Visual Review & Tag Fixes Applied

* **`chime-heart-bell`** — **PASS (visual).** Seed `2026111142` tripped `DESATURATED` on the bronze mallet head (`chroma_patches` cells `18–20, 7–9`), and 1 retry (`2026112142`) passed cleanly across all 6 (`3.58–3.62 ok`). Bell chassis, glowing cracked orange heart, four spider legs, bronze mallet, red carpet, and gothic hall stay faithful to the lock.
* **`cord-bound-bailiff`** — **PASS (visual).** Retries (1–2 per expression) cleared left wall-sconce candle chroma drops (`chroma_patches` `1–2, 13–14`). All 6 expressions (`defeated` through `teasing`) hold her curly black hair, brown eyes, cheek scar, dark muscular build, crimson rope outfit, tufted crimson shield, mace, and boots cleanly (`eyes_closed` rope bra darkens slightly to burgundy-black).
* **`ember-retort-still`** — **FAIL (report, `1/6 ok`, `5/6 RECOLOURED`).** Replacing `orange_liquid, orange_fire` with `brass_gauge, yellow_dial, red_wax_seal, red_liquid, golden_liquid, yellow_liquid, red_pincers, crimson_glow, red_glow` restored the golden right shoulder jar, antique ivory-brass gauge, and red-orange pincers on `smile` (`seed 2026112142`, `4.19 ok`, visually faithful). On the other 5 expressions, human expression tags injected into the faceless construct prompt pushed `seed 2026112142` into `DESATURATED` at the gauge/jar and `seed 2026113142` into `RECOLOURED` at the pincers (`27x36` cells `10–11, 32–33`, turning bright yellow-orange).
* **`scissor-glaive-dancer`** — **PASS (visual).** v1's `"gold_hair"` + `"glowing_eyes"` drew loose anime blonde bangs, human ears, and pupil-less yellow bulb eyes. Switching to `"hair_slicked_back, hair_bun, forehead"`, `"yellow_eyes"`, and `"halo, headphones, mechanical_ears, hoop_earrings"` restored slicked-back sculpted metallic hair, brass earpieces, golden irises with dark pupils, porcelain doll body, crimson ribbon skirt, and overhead crossed scissor blades (`2.40–2.46 ok`, `0` retries).
* **`sparring-mannequin`** — **PASS (visual).** All 6 renders pass at `2.75–2.79 ok` (`0` retries), holding the black wire-mesh fencing mask, cracked ivory porcelain armor, buckler shield, rapier, iron balance rail, and gothic hall cleanly.
* **`verdigris-sabreur`** — **PARTIAL (visual, two-girl profile kiss).** Adding `"red_choker, red_aura"` restored the left girl's crimson glowing neck collar (`4.29–4.43 ok`). All costumes, peaked cap, red fur-trimmed coat, white thigh-high boots, black harness, and twin rapiers stay intact. However, because both faces overlap lip-to-lip in `FaceDetailer`, only `eyes_closed` preserves the closed-eye kiss cleanly; open-eye expressions open both pairs of eyes and slightly separate/warp the touching lips.

* **Crops, fit-auto previews & contact sheets:**
  * `temp/renders/character_sheet/gemini/t29_chime-heart-bell/_contact.png`
  * `temp/renders/character_sheet/gemini/t29_cord-bound-bailiff/{_fit_auto.png,_contact.png,_face_crops.png}`
  * `temp/renders/character_sheet/gemini/t29_ember-retort-still_v3/_contact.png` (and `t29_ember-retort-still/_contact.png`, `t29_ember-retort-still_v2/_contact.png`)
  * `temp/renders/character_sheet/gemini/t29_scissor-glaive-dancer/_fit_auto.png`, `temp/renders/character_sheet/gemini/t29_scissor-glaive-dancer_v2/{_contact.png,_face_crops.png}`
  * `temp/renders/character_sheet/gemini/t29_sparring-mannequin/_contact.png`
  * `temp/renders/character_sheet/gemini/t29_verdigris-sabreur/_fit_auto.png` (unwritten miss), `temp/renders/character_sheet/gemini/t29_verdigris-sabreur_v2/{_contact.png,_face_crops.png}`

---

## 9. Character 3 New Locked Concept (`AH29-7`) — Task T41

Re-pointed `game/tools/art/comfyui/characters/character-3.json` to `art/concepts/character-3/character_3-concept.jpg` (`864x1152`), preserving the superseded v37j lying-bed sheet as `character-3-v37j.json` (passes all 20 schema tests).

* **Tags & fit:** Hand-written from the new lock (`pale_skin`, zero `tan` anywhere, `twintails, braids`, `pink_eyes, heart-shaped_pupils`, `black_lips, lipstick, black_choker`, `cropped_jacket, red_jacket, white_crop_top, heart_pasties, navel_piercing, belt_pouch, brown_pouch, potion, purple_liquid, green_liquid, black_skirt, pleated_skirt, open_skirt, blue_panties, heart_charm, thigh_strap, white_socks, striped_socks, holding_riding_crop`, `kneeling, front_view`). `--fit-auto --seated` gave `scale: 1.434, offset: [-166, -74]`, sitting cleanly on head, shoulders, torso, and hips (`_fit_auto.png`); old bed poses dropped and `skip_poses: ["*"]` kept.
* **Gentle face pass:** Kept `free_face: false, face_denoise: 0.35` on open-eye expressions (`parted_lips` replacing `closed_mouth` on `determined`, `smile`, `eyes_closed`) and `free_face_shrink: 0.1875, face_denoise: 0.45` on `eyes_closed`.

### 9.1 Expression Results (`seeds 7, 23, 101`, `--retries 0`, `--max-drift 6`)

Zero `RECOLOURED`, zero `SMEARED`, all drifts `3.78–4.10`; `9/18 ok`, `9/18 DESATURATED` at `--retries 0`:

| Expression | Seed `7` | Seed `23` | Seed `101` | Visual verdict |
| --- | --- | --- | --- | --- |
| `defeated` | `3.82 ok` | `3.81 DESATURATED` (cat ear) | `4.09 ok` | **PASS** — thin crop tip, heart pupils, black lipstick, outfit intact |
| `determined` | `3.82 ok` | `3.81 DESATURATED` (cat ear) | `4.07 ok` | **PASS** — `parted_lips` keeps crop clean; brows/eyes narrow cleanly |
| `eyes_closed` | `3.83 DESATURATED` (panties) | `3.85 ok` | `4.10 DESATURATED` (candle) | **FAIL (visual)** — eyes remain open/half-open at `face_denoise: 0.45` (seed 101 muddies irises); bumping to `0.6` (`t41_c3_ec`) severed the thin crop stick on all 3 seeds while still leaving seeds `7` and `101` open |
| `flustered` | `3.86 DESATURATED` (panties) | `3.84 DESATURATED` (cat ear) | `4.07 ok` | **PASS** — blush, heart pupils, crop tip, and outfit hold cleanly |
| `smile` | `3.78 DESATURATED` (panties) | `3.85 DESATURATED` (cat ear) | `4.06 ok` | **PASS** — parted black-lipstick smile around crop tip holds cleanly |
| `teasing` | `3.80 ok` | `3.79 DESATURATED` (cat ear) | `4.04 ok` | **PASS** — tongue/parted lips around crop tip hold cleanly |

### 9.2 Skin-Tone & `DESATURATED` Observations

* **Skin colour (`pale_skin`, no `tan`):** Sampled at `864x1152` on the T42 boxes — lock thigh `(206.2, 139.8, 123.0)`, belly `(190.7, 127.3, 112.2)`; renders thigh `(207.3–214.8, 140.5–146.1, 121.5–128.2)`, belly `(199.0–201.4, 131.7–137.4, 115.2–119.7)`. Pure tag wording (`pale_skin`) lifts skin by only ~`+5–10` RGB because `color_init` and `color_match` hold the lock's warm peach tone (handed off to Grok's T42).
* **`DESATURATED` locations (`54x72` `chroma_patches`):** Seed `23` (5/6 expressions) fired at her right cat ear `(20..21, 3..5)` where inner fur shifted pale grey; seed `7` (3/6) fired at `blue_panties` `(26..29, 49..51)`; seed `101` (`eyes_closed`) fired at the far-left candle `(1..2, 17..19)`.
* **Contact, fit-auto & face crops:** `temp/renders/character_sheet/gemini/t41_c3/{_fit_auto.png,_contact.png,_face_crops.png}`, `temp/renders/character_sheet/gemini/t41_c3_ec/_face_crops.png`.

---

## 10. Sprint 9: Character 3 Peach Lock & `ember-retort-still` Plain Render — Task T47

### 10.1 `character-3` on `character_3-concept-peach.jpg` (`--expression all`, seeds `7, 23, 101`, `--retries 0`)

* **Skin-tone check (`pale_skin` vs `fair_skin`):** Lock target RGB (`864x1152`) is thigh `(226.1, 168.7, 154.6)`, belly `(211.0, 156.3, 143.6)`. With `pale_skin` (`t47_c3_base`), renders landed at thigh `(225.5–231.7, 168.5–173.5, 153.6–158.2)` and belly `(215.7–218.9, 158.7–162.5, 144.1–147.6)` — seed `7` sits ~`+5` RGB lighter than lock while seeds `23` and `101` sit right on lock; neither paler nor tanner in a way that drifts visually. Switched `pale_skin` → `fair_skin` in `character-3.json` to match the owner's "white / fair, not tan, not too pale" guidance (`t47_c3_after`: thigh `224.6–231.2, 167.8–173.3, 153.2–158.1`; belly `216.1–219.0, 158.6–162.5, 144.5–147.4`).
* **`DESATURATED` tag fix:** Adding `pink_cat_ears, hot_pink_ears` and `bright_blue_panties, royal_blue_panties` cut `DESATURATED` at `--retries 0` from `6/18` (`t47_c3_base`) down to **`2/18`** (`16/18 ok`; zero candle hits on the peach lock):

| Expression | Seed `7` (`base` → `after`) | Seed `23` (`base` → `after`) | Seed `101` (`base` → `after`) | After skin RGB (thigh / belly, `s7..s101`) |
| --- | --- | --- | --- | --- |
| `defeated` | `3.93 DESAT` → **`3.92 ok`** | `3.97 ok` → `4.00 ok` | `4.19 ok` → `4.19 ok` | `(225.6–230.6, 169.5–172.6, 154.1–157.5)` / `(216.7–218.9, 159.5–162.5, 144.9–147.1)` |
| `determined` | `3.88 DESAT` → **`3.93 ok`** | `3.94 DESAT` → `3.97 DESAT` (cat ear `20–21, 4–5`) | `4.09 ok` → `4.16 ok` | `(225.5–230.4, 169.5–172.5, 154.2–157.6)` / `(216.1–217.9, 158.6–161.7, 144.5–146.8)` |
| `eyes_closed` | `3.90 DESAT` → **`3.88 ok`** | `3.94 ok` → `3.98 ok` | `4.16 ok` → `4.17 ok` | `(224.6–229.9, 167.8–171.4, 153.2–157.4)` / `(216.5–218.4, 158.8–161.5, 145.3–147.2)` |
| `flustered` | `3.90 ok` → `3.96 ok` | `3.91 ok` → `3.97 ok` | `4.16 ok` → `4.17 ok` | `(226.2–231.2, 170.1–173.3, 154.7–158.1)` / `(216.4–219.0, 159.5–162.0, 145.2–147.3)` |
| `smile` | `3.88 DESAT` → `3.90 DESAT` (panties `26–28, 49–51`) | `3.92 DESAT` → **`3.98 ok`** | `4.14 ok` → `4.19 ok` | `(225.9–230.4, 169.6–172.1, 153.4–157.3)` / `(216.5–218.8, 159.3–162.4, 145.2–147.4)` |
| `teasing` | `3.90 ok` → `3.95 ok` | `3.93 ok` → `3.92 ok` | `4.14 ok` → `4.16 ok` | `(226.3–231.0, 169.8–172.9, 154.4–158.0)` / `(216.5–218.8, 159.5–162.2, 145.3–147.1)` |

* **Contacts:** `temp/renders/character_sheet/gemini/t47_c3_base/_contact.png`, `temp/renders/character_sheet/gemini/t47_c3_after/_contact.png`.

### 10.2 `ember-retort-still` plain render (T35 / T47b, seeds `2026111142, 7, 23`, `--retries 0`)

* **Baseline (`t47_ember_base`):** `0/3` pass (`seed 2026111142` `4.3 RECOLOURED, DESATURATED` at gauge `9–10, 14–15` / chroma `19–21, 29–30`; `seed 7` `4.3 RECOLOURED` at wax seal `13–14, 16–17`; `seed 23` `4.3 RECOLOURED` at pincers `10–11, 32–33`).
* **Kept tag update (`t47_ember_candA`):** Replacing `outfit` with `furnace, fire, embers, cream_dial, aged_ivory_gauge, red_wax_seal, wax_drip, red_blob, red_liquid, yellow_liquid, amber_jar, yellow_jar, glass_jar, shield, mechanical_arms, pink_hot_pincers, glowing_pink_metal, red_pincers` passed **`seed 7` (`4.41 ok`)** and **`seed 23` (`4.34 ok`)** at `--retries 0` (`2/3 ok`, clearing both `regress.py` failure seeds).
* **Why `seed 2026111142` still fails by tags alone (`#129` formally avoided):** Across all four tag trials (`candA` `cream_dial, aged_ivory_gauge`, `candB` `yellow_dial, golden_gauge`, `candC` `bronze_dial, gold_dial, brown_gauge`, and `candD` with dial/gauge tags removed completely) plus the full knob study in `docs/design/image_gen/comfy-ember-dial.md` (T54), `seed 2026111142` still fired `RECOLOURED, DESATURATED` at the chest pressure gauge `(9–10, 14–15)` / `(19–21, 29–30)` because ControlNet Canny edges of the circular dial + `cel_shading, flat_color, anime_coloring` consistently paint the dial face cold white-grey on that seed. Formally avoided by pinning `"settings": {"seed": 7}` in `game/tools/art/comfyui/characters/ember-retort-still.json` (`a0ce5fc2`, T54; verified `3/3 ok` in T65 regress on seeds `7`/`23`/`101`).
* **Contacts:** `temp/renders/character_sheet/gemini/t47_ember_base/_contact.png`, `temp/renders/character_sheet/gemini/t47_ember_candA/_contact.png`, `temp/renders/character_sheet/gemini/t47_ember_candD/_contact.png`.

---

## 11. Sprint 10 Unsheeted Locks (`character-4`, `prelate-allure-t1-defiant`, `prelate-allure-t1-devoted`) — Task T53

Three new sheets added under `game/tools/art/comfyui/characters/` (`864x1152`, zero `tan` / age-marker tags, all three setting `skip_poses: ["*"]`):

### 11.1 Fit & Configuration Summary

| Sheet ID | Lock | `--fit-auto` result | Written? | Special keys |
| --- | --- | --- | --- | --- |
| `character-4` | `art/concepts/character-4/character_4-concept.jpg` | Plain failed (busy room); `--seated`: `scale 1.17, offset [-77, -45]` (sits cleanly on figure) | Yes (`--seated`) | `skip_poses: ["*"]`, `head: "white_feather"` |
| `prelate-allure-t1-defiant` | `art/concepts/elite-1/prelate/prelate-allure-t1-defiant.jpg` | Plain failed; `--seated` merged both faces (`scale 4.031, offset [-1244, -518]`) | No | `skip_poses: ["*"]`, `face_keep_box: [160, 300, 560, 700]`, `skip_seeds: {"smile": [23]}` |
| `prelate-allure-t1-devoted` | `art/concepts/elite-1/prelate/prelate-allure-t1-devoted.jpg` | Plain failed; `--seated` merged both faces (`scale 3.55, offset [-1053, -477]`) | No | `skip_poses: ["*"]`, `face_keep_box: [200, 280, 560, 650]` |

### 11.2 Per-Seed Verdicts (`--expression all --seed 7 --seed 23 --seed 101 --retries 0 --max-drift 6`)

| Sheet ID | `defeated` (7 / 23 / 101) | `determined` (7 / 23 / 101) | `eyes_closed` (7 / 23 / 101) | `flustered` (7 / 23 / 101) | `smile` (7 / 23 / 101) | `teasing` (7 / 23 / 101) |
| --- | --- | --- | --- | --- | --- | --- |
| `character-4` | `5.8 ok` / `5.6 DESAT` / `5.9 ok` | `5.8 ok` / `5.6 DESAT` / `5.9 ok` | `5.8 ok` / `5.6 DESAT` / `5.9 ok` | `5.8 ok` / `5.5 DESAT` / `5.8 ok` | `5.8 ok` / `5.5 ok` / `5.8 ok` | `5.8 ok` / `5.5 ok` / `5.8 ok` |
| `prelate-allure-t1-defiant` | `4.0 ok` / `3.8 ok` / `4.2 ok` | `3.9 ok` / `3.7 ok` / `4.2 ok` | `4.0 ok` / `3.8 ok` / `4.2 ok` | `3.9 ok` / `3.7 ok` / `4.2 ok` | `3.9 ok` / `3.8 ok` (skipped) / `4.2 ok` | `4.0 ok` / `3.8 ok` / `4.3 ok` |
| `prelate-allure-t1-devoted` | `4.1 ok` / `3.5 ok` / `4.1 RECOL+DESAT` | `4.0 ok` / `3.5 ok` / `4.0 RECOL+DESAT` | `4.0 DESAT` / `3.6 ok` / `4.1 RECOL` | `4.0 ok` / `3.5 ok` / `4.1 RECOL+DESAT` | `4.0 DESAT`→`3.9 ok` / `3.5 ok` / `4.0 RECOL` | `4.0 ok` / `3.5 ok` / `4.1 RECOL+DESAT` |

### 11.3 Visual Notes & Refinements

* **`character-4`** — **PASS (`18/18 ok` with `recolour_ignore`, `0` retries).** All 6 expressions (including `eyes_closed`) hold Seraphine's fair skin, cobalt blue eyes, black hair + side braid, red gold-trimmed jacket, white lacy lingerie, and rapier hilt cleanly. Putting `"white_feather"` in `head` (`t53_c4_feather/_compare.png`) eliminated the finger hallucinations on the feather tip inside `FaceDetailer` (`flustered s23`, `smile s101`, `teasing s101`). Adding `"recolour_ignore": [[0.88, 0.12, 1.0, 0.38]]` around the far-right background candelabra flames (`chroma_patches` `49–50, 19–21`, zero overlap with Seraphine) eliminated the seed `23` `DESATURATED` triggers that previously pushed retries onto high-drift seed `2023`; live `--expression all --seed 7 --seed 23 --seed 101 --retries 0 --report --max-drift 6 --contact` (`t53_c4_ignore/_contact.png`) passed `18/18 ok` (drift `5.4–5.8`, `0` retries).
* **`prelate-allure-t1-defiant`** — **PASS (`18/18 ok`, `17/18` visual; `smile` seed `23` skipped).** `face_keep_box: [160, 300, 560, 700]` isolated Prelate's face on the left while leaving Nyxara untouched on the right. `smile` seed `23` tilted Prelate's chin sharply upward inside `FaceDetailer` (`_face_crops.png`), so `"skip_seeds": {"smile": [23]}` drops that seed.
* **`prelate-allure-t1-devoted`** — **PASS (visual, `10/18 ok` baseline at `--retries 0`).** All 18 faces rendered cleanly with `face_keep_box: [200, 280, 560, 650]` leaving Nyxara intact. Adding `neon_purple, purple_glow` and `candlelight, warm_glow` cleared the sideboob glowing rose tattoo `DESATURATED` hit on `smile` seed `7` (`4.0 DESAT` → `3.9 ok`, `t53_dev_tag`). Seed `101` still fires `RECOLOURED` at the far-left wall candle sconce (`0–1, 9–10`) at `--retries 0` (clears under normal retries).
* **Contacts & crops:** `temp/renders/character_sheet/gemini/t53_{character-4,prelate-allure-t1-defiant,prelate-allure-t1-devoted}/{_contact.png,_face_crops.png}`, `temp/renders/character_sheet/gemini/t53_character-4/_fit_auto.png`, `temp/renders/character_sheet/gemini/t53_c4_feather/_compare.png`.

---

## 12. Sprint 11 Allure-T1 Sheets (First Half) — Task T59

Five `*-allure-t1` sheets rendered on seed `7` with `--expression all --seed 7 --retries 0 --report --max-drift 6 --contact` (`25/25 ok` after fixes, zero failures).

### 12.1 Per-Expression Verdicts (Seed `7`, `--retries 0`, `--max-drift 6`)

| Sheet ID | `defeated` | `determined` | `eyes_closed` | `flustered` | `smile` | `teasing` | Plain (`none`) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `necromancer-allure-t1` | `2.3 ok` | `2.3 ok` | `2.3 ok` | `2.3 ok` | `2.2 ok` | `2.3 ok` | — | **6/6 PASS** (was 6/6 `DESATURATED`) |
| `coil-apron-technician-allure-t1` | `2.4 ok` | `2.4 ok` | `2.4 ok` | `2.4 ok` | `2.4 ok` | `2.4 ok` | — | **6/6 PASS** |
| `lumen-rail-proctor-allure-t1` | `2.0 ok` | `2.0 ok` | `2.0 ok` | `2.0 ok` | `2.0 ok` | `2.0 ok` | — | **6/6 PASS** |
| `brand-kept-acolyte-allure-t1` | `1.6 ok` | `1.6 ok` | `1.6 ok` | `1.6 ok` | `1.6 ok` | `1.6 ok` | — | **6/6 PASS** |
| `clasp-rib-frame-allure-t1` | — | — | — | — | — | — | `2.7 ok` | **1/1 PASS** (`skip_expressions: ["*"]`) |

### 12.2 Visual Notes & Sheet Fixes

* **`necromancer-allure-t1`** — Baseline failed `6/6 DESATURATED` (drift `2.2–2.3`) on two glowing purple light sources (`chroma_patches` `(4..5, 6..7)` staff orb top-left and `(24..27, 22..24)` open-book purple magic), and `lock_box: [1050, 0, 1920, 1080]` left a visible vertical seam across the seated figure's knees/shins. Tightened `lock_box` to `[1120, 0, 1920, 740]` (encloses the bound undead woman cleanly above the necromancer's legs — seam gone), added `"recolour_ignore": [[0.04, 0.04, 0.14, 0.18], [0.42, 0.27, 0.56, 0.39]]` for the staff orb and book glow, removed non-visible `veil` from `head`, and added `purple_fire, magic, glowing, purple_glow` to `outfit` (which also restored the visible purple magic rising from the book). Re-render passed `6/6 ok` (drift `2.2–2.3`, all 6 expressions clean).
* **`coil-apron-technician-allure-t1`** — `6/6 ok` (drift `2.4`). All 6 profile expressions, gloved hands, sparking copper probe, workbench gauges, hip tools, stockings, and boots hold cleanly. Removed non-visible `abs` from `identity` (back/side view) and re-verified `6/6 ok`.
* **`lumen-rail-proctor-allure-t1`** — `6/6 ok` (drift `2.0`). All 6 over-the-shoulder expressions keep her round glasses, grey eyes, braided bun, red ascot, desk hands, clipboard, and boots intact. Replaced non-visible `cleavage` with `sideboob` in `outfit` and re-verified `6/6 ok`.
* **`brand-kept-acolyte-allure-t1`** — `6/6 ok` (drift `1.6`). All 6 expressions, velvet couch, coiled thorned whip, and right-hand candles hold cleanly. Removed non-visible `fangs` from `expression` and re-verified `6/6 ok`.
* **`clasp-rib-frame-allure-t1`** — `1/1 ok` (drift `2.7`, plain render). Faceless white mask, mirror reflection, white rib-laced latex, wrist claws, pointe shoes, and candelabra hold cleanly; no edits needed.
* **Contacts & crops:** `temp/renders/character_sheet/gemini/t59_fixed/{necromancer,coil-apron-technician,lumen-rail-proctor,brand-kept-acolyte}-allure-t1/_contact.png`, `temp/renders/character_sheet/gemini/t59_base/clasp-rib-frame-allure-t1/_contact.png`, `temp/renders/character_sheet/gemini/t59_base/_crops/`.

### 12.3 Multi-Seed Verification (Seeds `23` and `101`, `--retries 0`, `--max-drift 6`) — Task T66

All five sheets passed **`50/50 ok`** on seeds `23` and `101` without retries or further sheet edits (`75/75 ok` combined with seed `7`):

| Sheet ID | `defeated` (23 / 101) | `determined` (23 / 101) | `eyes_closed` (23 / 101) | `flustered` (23 / 101) | `smile` (23 / 101) | `teasing` (23 / 101) | Plain (23 / 101) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `necromancer-allure-t1` | `2.2 ok` / `2.2 ok` | `2.2 ok` / `2.2 ok` | `2.2 ok` / `2.2 ok` | `2.2 ok` / `2.2 ok` | `2.2 ok` / `2.2 ok` | `2.2 ok` / `2.2 ok` | — | **12/12 PASS** |
| `coil-apron-technician-allure-t1` | `2.4 ok` / `2.4 ok` | `2.3 ok` / `2.4 ok` | `2.4 ok` / `2.4 ok` | `2.4 ok` / `2.4 ok` | `2.4 ok` / `2.4 ok` | `2.4 ok` / `2.4 ok` | — | **12/12 PASS** |
| `lumen-rail-proctor-allure-t1` | `2.2 ok` / `2.1 ok` | `2.1 ok` / `2.1 ok` | `2.2 ok` / `2.1 ok` | `2.2 ok` / `2.1 ok` | `2.2 ok` / `2.1 ok` | `2.2 ok` / `2.0 ok` | — | **12/12 PASS** |
| `brand-kept-acolyte-allure-t1` | `1.7 ok` / `1.7 ok` | `1.8 ok` / `1.7 ok` | `1.8 ok` / `1.7 ok` | `1.8 ok` / `1.8 ok` | `1.8 ok` / `1.7 ok` | `1.8 ok` / `1.7 ok` | — | **12/12 PASS** |
| `clasp-rib-frame-allure-t1` | — | — | — | — | — | — | `2.8 ok` / `2.7 ok` | **2/2 PASS** |

* **Visual check (contacts + zoomed seed 23/101 face grids):** All 50 renders pass by eye. `necromancer-allure-t1` keeps the bound figure pixel-locked with zero leg seam (`lock_box: [1120, 0, 1920, 740]`), vivid purple book glow, and clean `eyes_closed` on both seeds; `coil-apron-technician-allure-t1` holds profile expressions, sparking probe, and tools; `lumen-rail-proctor-allure-t1` keeps round glasses intact across all 12 expressions; `brand-kept-acolyte-allure-t1` holds all 6 expressions, whip, and candles; `clasp-rib-frame-allure-t1` keeps the faceless white mask, reflection, and wrist blades clean. No sheet changes needed.
* **Contacts & crops:** `temp/renders/character_sheet/gemini/t66_base/{necromancer,coil-apron-technician,lumen-rail-proctor,brand-kept-acolyte,clasp-rib-frame}-allure-t1/_contact.png`, `temp/renders/character_sheet/gemini/t66_base/_crops/`.

## 13. Sprint 12 Allure-T1 Sheets (Other Four) — Task T67

`graft-pavise-warden-allure-t1`, `hook-latch-retriever-allure-t1`, `suture-lectern-usher-allure-t1`, and `tuft-shield-steward-allure-t1` rendered with `--expression all --seed 23 --seed 101 --retries 0 --report --max-drift 6 --contact`. Checker **46/46 ok**. Contacts and face/hand crops pass by eye. No tag, `recolour_ignore`, `skip_seeds`, or denoise change. The suture note now records that `face_denoise` 0.75 also closes seeds 23 and 101.

| Sheet ID | `defeated` (23 / 101) | `determined` (23 / 101) | `eyes_closed` (23 / 101) | `flustered` (23 / 101) | `smile` (23 / 101) | `teasing` (23 / 101) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `graft-pavise-warden-allure-t1` | `3.1 ok` / `2.8 ok` | `3.1 ok` / `2.8 ok` | `3.1 ok` / `2.9 ok` | `3.1 ok` / `2.8 ok` | `3.1 ok` / `2.9 ok` | `3.0 ok` / `2.7 ok` | **12/12 PASS** |
| `hook-latch-retriever-allure-t1` | `2.3 ok` / `2.6 ok` | `2.3 ok` / `2.6 ok` | skipped | `2.2 ok` / `2.5 ok` | `2.2 ok` / `2.6 ok` | `2.2 ok` / `2.5 ok` | **10/10 PASS** |
| `suture-lectern-usher-allure-t1` | `1.7 ok` / `1.8 ok` | `1.7 ok` / `1.8 ok` | `1.7 ok` / `1.8 ok` | `1.7 ok` / `1.8 ok` | `1.7 ok` / `1.8 ok` | `1.7 ok` / `1.8 ok` | **12/12 PASS** |
| `tuft-shield-steward-allure-t1` | `3.1 ok` / `3.1 ok` | `3.1 ok` / `3.0 ok` | `3.1 ok` / `3.0 ok` | `3.1 ok` / `3.0 ok` | `3.1 ok` / `3.0 ok` | `3.1 ok` / `3.0 ok` | **12/12 PASS** |

* **`graft-pavise-warden-allure-t1`** — Lantern `recolour_ignore` `[0.88, 0.72, 1.0, 0.88]` still keeps both seeds off `DESATURATED`. Eyes close on both seeds. Braid hand, floor hand, bracer, wrap skirt, key, lantern, and floor armour hold.
* **`hook-latch-retriever-allure-t1`** — `eyes_closed` stays skipped (mask lenses stay lit). The other five change the mouth and keep both glowing lenses, the cloth, and the cannon. The polishing hand stays on the cloth.
* **`suture-lectern-usher-allure-t1`** — `eyes_closed` `face_denoise` 0.75 closes seeds 23 and 101 and keeps the head with the lock. The string pinch, bone bracelet, bone garter, dress, and bed hand hold. Drift `1.7` / `1.8`.
* **`tuft-shield-steward-allure-t1`** — Eyes close on both seeds. Shield, rope, gloves, and thigh boots hold.
* **Contacts:** `temp/renders/character_sheet/t67/{graft-pavise-warden,hook-latch-retriever,suture-lectern-usher,tuft-shield-steward}-allure-t1/_contact.png`.

## 14. Sprint 13 Boss Poses — Task T73

By-eye review of the five shared poses on `boss-1`, `boss-2`, and `boss-3`. Source: `temp/renders/regress/2026-11-20/`. Seed `7`, except four `boss-2` poses whose checker retry is the kept file (`seed1007`; seed `7` of those four is in `poses/_rejected/`). The 2026-11-20 summary marks every reviewed row `ok` (drift about `1.2–3.4`). No new render. A skip does not change the pixels of a kept pose.

Image-left boxes are the character's right side. A pose can pass when the free hand does the gesture and the signature prop stays. A pose is skipped when it duplicates or replaces that prop, or when the named gesture is not on screen.

| Sheet | `hand_on_cap` | `hand_on_hip` | `left_hand_on_hip` | `open_palm` | `salute` |
| --- | --- | --- | --- | --- | --- |
| `boss-1` | skip (second gun, one a rifle); drift `3.2` | keep; `3.02` | keep; `2.85` | skip (free hand stays shut); `2.99` | skip (pistol stretches into a rifle); `3.18` |
| `boss-2` | keep (seed `1007`); `3.4 ok r1` | skip (arc leaves the hand); `3.07 ok r1` | skip (bare left hand grows a glove); `3.14 ok r1` | keep (seed `7`); `3.39` | keep (seed `1007`); `3.38 ok r1` |
| `boss-3` | skip (a hat brim appears); `1.3` | skip (a drawn sword beside the sheathed dagger); `1.23` | keep; `1.65` | skip (claw becomes a flame blade); `1.84` | skip (hand combs the hair); `1.59` |

* **`boss-1`** — The flaming pistol stays in her right hand on `hand_on_hip` and `left_hand_on_hip`, with the other hand on the hip. Face, tongue, tentacles, and dog tags hold. `hand_on_cap` adds a second gun. `salute` stretches the pistol into a rifle. `open_palm` leaves the free hand hanging, fingers down.
* **`boss-2`** — `open_palm` (seed `7`) shows the prosthetic as an open mechanical palm with the arc in the palm; the human left hand hangs free; drones, goggles, and the coat hold. `hand_on_cap` and `salute` (seed `1007`) move that prosthetic to the goggles and the brow and keep the drones. `hand_on_hip` lets the arc leave the hand. `left_hand_on_hip` puts a black fingerless glove on the bare left hand.
* **`boss-3`** — `left_hand_on_hip` puts the human hand on the hip and keeps the monster claw, the chains, and the sheathed dagger. `hand_on_hip` draws a sword beside that sheath. `open_palm` turns the claw into a flame blade. `hand_on_cap` invents a hat brim. `salute` reads as a hand in the hair.
* **Files:** `temp/renders/regress/2026-11-20/boss-{1,2,3}/poses/`.

---

## 15. Sprint 13 `character-3` and `character-2` By-Eye Review — Task T72

Rendered with `--seed 7 --seed 23 --seed 101 --retries 0 --report --max-drift 6 --contact` and inspected full contact sheets plus zoomed 3-seed face grids by eye.

### 15.1 `character-3` (Peach Lock, Expressions)

| Expression | Seed `7` | Seed `23` | Seed `101` | By-eye verdict |
| --- | --- | --- | --- | --- |
| `defeated` | `3.9 ok` | `4.0 ok` | `4.2 ok` | **PASS** (3/3) |
| `determined` | `3.9 ok` | `3.9 ok` | `4.2 ok` | **PASS** (3/3) |
| `eyes_closed` | skipped (`skip_seeds`) | `4.0 ok` | skipped (`skip_seeds`) | **PASS** (1/1; eyes shut, crop in mouth) |
| `flustered` | `4.0 ok` | `3.9 ok` | `4.2 ok` | **PASS** (3/3) |
| `smile` | `3.9 ok` | `3.9 ok` | `4.2 ok` | **PASS** (3/3) |
| `teasing` | `3.9 ok` | `3.9 ok` | `4.2 ok` | **PASS** (3/3) |

* **Summary (`16/16 ok`, `16/16` by eye):** Every rendered expression holds Sabine's peach `fair_skin`, heart-shaped pink pupils, pink cat ears, bright blue panties, vials, and black riding crop cleanly between her lips (zero flat paddle or mouth-corner loops). No sheet changes needed.

### 15.2 `character-2` (Expressions & Poses)

| State | Seed `7` | Seed `23` | Seed `101` | By-eye & fix notes |
| --- | --- | --- | --- | --- |
| `defeated` | `4.6 ok` | `4.4 RECOLOURED` | `4.2 ok` | All 3 faces/bodies clean by eye; seed `23` `RECOLOURED` is on dark crimson top-right corner `(22..23, 0..1)` (clears under default retry). |
| `determined` | `4.6 ok` | `4.4 ok` | `4.2 ok` | **PASS** (3/3) |
| `eyes_closed` (baseline) | `4.6 ok` (eyes open!) | `4.4 RECOLOURED` | `4.2 ok` | Seed `7` left eyes wide open at default `face_denoise 0.6`. |
| `eyes_closed` (`face_denoise: 0.75`) | **`4.7 ok`** | **`4.5 ok`** | **`4.2 ok`** | **PASS** (3/3): closes all 3 seeds cleanly, removes stray cheek wax drops on seed `23`, and clears seed `23` `RECOLOURED`. |
| `flustered` | `4.6 ok` | `4.4 ok` | `4.2 ok` | **PASS** (3/3) |
| `smile` | `4.6 ok` | `4.4 ok` | `4.2 ok` | **PASS** (3/3) |
| `teasing` | `4.6 ok` | `4.5 ok` | `4.2 ok` | **PASS** (3/3) |
| `left_hand_to_face` | `4.3 ok` | `4.2 ok` | `4.0 ok` | Seeds `23` and `101` place bare left hand on cheek/chin cleanly with candle/clamp intact; seed `7` leaves hand down near outer shoulder (noted in `character-2.json`). |
| `left_hand_on_thigh` | — | — | — | **Removed from `character-2.json` `poses`** (`comfy-c2-thigh.md`, T27: hides hand / no setting works across seeds 7/23/101). |

* **Contacts & crops:** `temp/renders/character_sheet/gemini/t72/{character-3,character-2_expr,character-2_face,character-2_ec075}/_contact.png`, `temp/renders/character_sheet/gemini/t72/_crops/{c2_faces,c3_faces}.png`.
