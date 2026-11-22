# P0-1 Shortlists & Pre-Check Template (`#109`)

Source: `docs/planning/video-assets-roadmap.md` (§6, ticket **P0-1 / #109**). No generation performed; all candidates inspected at full size and 1:1 zoomed crops. The owner picks one still per cell type and one first-sprite character.

---

## 1. Combat-card-with-weapon shortlist (Gemini — T77)

Locked stills under `game/art/concepts/cards/` with their `game/art/ai-register.csv` rows, ranked by visual consistency for a first 3–6s image-to-video pilot (single weapon, clean hand grip, low filigree/occlusion risk, clear 1-action motion). Inspection crops: `temp/renders/shortlists/t77/weapon_cards_crops.png`.

| Rank | Candidate | Path under `game/art/concepts/` | `ai-register.csv` row & sha256 | Size | Why it is a good first source (by-eye & crop notes) |
| --- | --- | --- | --- | --- | --- |
| **1 (Rec)** | **Measured Cut** | `game/art/concepts/cards/measured_cut-locked.jpg` | Row `51` (`2026-11-09`, `4edc7273…`) | `864×1152` | Single short straight blade with a plain round guard gripped cleanly in her right hand (well clear of face and hair, zero ornate filigree to shimmer in `.ogv`), relaxed free left hand, crisp cel silhouette against a warm tatami/shoji room; natural 1-action motion (subtle blade ready-shift, hair/skirt breeze, gentle camera push-in). |
| **2** | **Strike** | `game/art/concepts/cards/strike-locked.jpg` | Row `26` (`2026-11-06`, `aff5fa15…`) | `720×1280` | Single katana held over the shoulder with a plain square guard against a dark starry ground (maximum silhouette contrast, zero room clutter); natural motion (flowing crimson hair, subtle over-shoulder glance, drifting embers). Caveats: `9:16` aspect, blade tip exits top-right edge, dark gloved grip against black sky needs watching for finger melt. |
| **3** | **Advance** | `game/art/concepts/cards/advance-locked.jpg` | Row `32` (`2026-11-07`, `91de3343…`) | `864×1152` | Single sword lowered cleanly in her right hand completely clear of torso/hair/face, dramatic ember ground; natural motion (step forward, cape and hair billowing, embers rising). Caveat: zoomed crop shows fine ornate filigree on the crossguard and fullered blade crossing the glowing orange diamond line, raising shimmer risk under I2V and Theora `.ogv`. |

**Ruled out for the first pilot:** `focus-locked.jpg` (row `38`, complex mechanical sniper scope/receiver prone to warping), `feint-locked.jpg` (row `52`, finger pressed to lips + floating slash shards), `parry-locked.jpg` (row `53`, two crossing katanas + spark collision), `cross-locked.jpg` (row `50`, dual swords + shield + chains).

---

## 2. First sprite (`#105`, card browser) & later rig (`#103`, `#100`) shortlist (Gemini — T77)

Candidate full-figure characters for the first `BiRefNet` cutout in the card browser (`#105`) and the first manual Krita layer split + Godot `Skeleton2D` idle (`#103`, `#100`), ranked by alpha-edge cleanliness, minimal part overlap, and standard standing pose. Inspection crops: `temp/renders/shortlists/t77/sprite_rig_crops.png`.

| Rank | Candidate | Path under `game/art/concepts/` | Register status & row | Size | Why it fits `#105` / `#103` / `#100` (by-eye & crop notes) |
| --- | --- | --- | --- | --- | --- |
| **1 (Rec)** | **Character 1 — Charlotte (neutral)** | `game/art/concepts/character-1/neutral-locked.jpg` | **Locked** (`ai-register.csv` row `55`, `2026-11-08`, `fb36f3bb…`) | `864×1152` | Playable demo lead, already locked, pure black ground for the cleanest `BiRefNet` cutout, standard front standing pose with **arms hanging cleanly at her sides and zero held props**, short bob hair (no wispy tendrils), solid coat geometry for `Skeleton2D` weights, and all 6 ComfyUI expression faces (`character-1`) already pass for later face overlays. Watch: faint red/blue dust strokes in the dark ground near the navy coat hem need a 1:1 alpha-fringe check, and heels sit close to the bottom frame edge. |
| **2** | **Boss 2 — Aster Kensington** | `game/art/concepts/boss-2/boss_2-draft.jpg` | `owner_approved_draft` (`ai-register.csv` row `61`, `2026-11-12`, `886532ab…`) | `864×1152` | Strongest figure-vs-background contrast on pure black (bright white lab coat, orange twin braids, tan skin, red boots) → crispest automatic alpha edge; wide front stance with well-separated arms and twin braids ready for secondary hair sway. Caveats: 7 floating/ground drones are separate islands (easy to mask out or animate independently), coiled cable links the right gauntlet to the thigh battery (needs a rig constraint or clean cut), and still a draft (needs lock before shipping). |
| **3** | **Elite 2 — Dr. Verity Nightshade** | `game/art/concepts/elite-2/nightshade-draft.jpg` | `owner_approved_draft` (Art Bible §3.10; **no `ai-register.csv` row yet**) | `864×1152` | Pure black ground, bright white coat and crisp boots, clean front standing pose with arms clear of torso. Caveats: pouring purple liquid stream from the raised glass flask crosses her collarbone/chest (extra manual Krita repaint needed for `#103`), dark forest-green hair needs 1:1 dark-edge cleanup, and Art Bible §3.10 still has an open `TODO(owner)` on retinting the lime-green drips. |
| **4** | **Character 1 — Charlotte (teasing)** | `game/art/concepts/character-1/teasing-locked.jpg` | **Locked** (`ai-register.csv` row `54`, `2026-11-08`, `96c0c753…`) | `864×1152` | Second locked playable protagonist still with generous headroom/foot margin and crisp cel outlines. Caveats: detailed palace-corridor background with warm candelabra lighting (harder `BiRefNet` matting than `neutral-locked.jpg`) and right arm tucked behind her head / left hand resting over the hip zipper (more occluded skin/hair to repaint in Krita for `#103`). |

**Recommendation for the owner (`#109` part 1):**
- **Combat-card-with-weapon pilot cell:** **`measured_cut-locked.jpg`** (runner-up: `strike-locked.jpg`).
- **First sprite (`#105`) & later rig (`#103` / `#100`):** **`character-1/neutral-locked.jpg`** (already locked, playable demo lead, cleanest pose/silhouette for both `BiRefNet` and `Skeleton2D`).


---

## 3. Romance/allure shortlist (Grok — T78)

Locked stills for the romance/allure cell (`#109` / P0-1, decision 3). Inspected full size on 2026-11-21. No generation. `game/art/ai-register.csv` has no `tier` column. The words below are the tier words already written in that row's `use` or `notes`. A sentence that a card prompt file "stays the T0 pipeline recipe" is quoted as written and is not treated here as the still's content tier.

| Rank | Candidate | Path under `game/art/concepts/` | Register row | Tier words in that row | Why |
| --- | --- | --- | --- | --- | --- |
| **1 (Rec)** | **Afterglow** | `cards/afterglow-locked.jpg` | Row `35` (`2026-11-07`, `sha256 d56a0b0d…`), `864×1152` | No content-tier word. Notes say `card.afterglow.art.json` stays the T0 pipeline recipe. | One figure, nothing in her hands, one walking beat. Hair, braid, and the loose cloth are the parts that should move. |
| **2** | **Tempt** | `cards/tempt-locked.jpg` | Row `27` (`2026-11-06`, `sha256 290fbdfe…`), `720×1280` | No content-tier word. Notes say `card.tempt.art.json` stays the T0 pipeline recipe. | One figure and one held rose, so the face stays a single identity. Thorn lines over the body and the glowing rose are the shimmer risk. `9:16`. |
| **3** | **Sparring kiss** | `romance/seraphine-sabine/sparring-kiss.jpg` | Row `67` (`2026-11-21`, `sha256 fae47c3b…`), `1152×864` | `use` and `notes` both say **T1**. Status in the notes: `owner_approved_draft`. | The romance still whose row already says T1. One action (the kiss). Two faces meet, a hand rests on the other figure, a sword lies on the floor, and two vials sit on the belt. |

**Recommendation:** `afterglow-locked.jpg` for the first romance/allure cell. `sparring-kiss.jpg` is the pick if the cell has to be the two-character scene whose register row already says T1.

**Not shortlisted**

- `courtyard-aftermath.jpg` (row `66`; `use` and `notes` say T1) is already the source of the VC16-2 clip. The frame also holds a crowd, fire, a vial, and a sword.
- `soften-locked.jpg` (row `40`) hangs fine chains and a dripping cloth off one figure.
- `tease-locked.jpg` (row `29`) is two figures with chains, at `1296×1711`.
- `collar-chain.jpg` (row `68`) is owner-locked and has no tier word in the row. A fine chain runs between the two figures.
- The `*-allure-t1.jpg` concepts under `game/art/concepts/` have **no** `ai-register.csv` row, so they are not shortlisted as locked stills.

### For Kimi and Mistral (not decided here)

- The register has no `tier` column. A clip's tier is a link to its source still (roadmap decision 3). Rows `35` and `27` do not name a content tier. Their notes call the card prompt file a T0 pipeline recipe. That sentence needs a reading before a clip links to it.
- Row `67` already says T1 in `use` and `notes`. Row `68` says nothing. The filename `allure-t1` is not a register tier.
- Whether the romance/allure pilot cells may run on a hosted route is a tier question. This shortlist does not answer it.

---

## 4. Character-artist pre-check template (Grok — T78)

**Advisory. Not the gate.** Roadmap decision 11 and the Phase 1 checklist: the owner watches every frame of each take. This sheet is filled by a reviewer agent that did not generate the clip, before the batch is sent to the owner. A blank or a "pass" here does not lock the clip. Approved P0-6 numbers, when they exist, are gates on the file the engine loads. This sheet does not replace them.

Copy one block per take.

```
Clip:
  sheet / beat / seed:
  source still (path):
  ai-register.csv row:
  tier words copied from that row (or "none recorded"):
  route (local plain / hosted / first-and-last-frame):
  model or service, licence, seed (or "unknown"):
  import_path (.ogv):
  duration_s / fps:
  template the owner approved (length, framing, one action):

Four frames (start, about 1/3, about 2/3, end), each against the source still:
  Frame:
  Identity (face, hair, costume, palette):
  Hands:
  Props that must stay (present / duplicated / replaced / missing):
  Framing versus the approved template:
  Camera move that was not asked for (yes/no, what):
  Coverage versus the source still (same / slipped; describe, do not assign a tier):

Across the four frames:
  Flicker (line boil, hair, filigree, glow): 
  Loop seam (first vs last; or "not a loop"):
  Player size: watched in Godot on the .ogv, or at the size the player will see (not only the generator preview). What changed at that size:

Failures, in words:
Reviewer does not lock this take.
```

The four frame times are the A1 sample from `docs/planning/roadmap-proposals/grok.md`. If a frame breaks the lock the way a skipped boss pose did (a second weapon, a prop that leaves the hand, a gesture that is not the one named), write that and stop. Do not grade colour to hide it.

Filled dry-run copies for the two Phase 1 sheets (no frames sampled) are in `docs/planning/roadmap-proposals/clip-precheck-dry-run.md`.

---

## 5. Owner picks (2026-11-22)

Recorded from the owner's `#109` (P0-1) choices on 2026-11-22. The shortlists
in §1–§4 are unchanged.

- **Combat card with weapon:** `game/art/concepts/cards/measured_cut-locked.jpg`
  (register row `51`, locked).
- **Romance/allure:** `game/art/concepts/romance/seraphine-sabine/sparring-kiss.jpg`
  (register row `67`; the row already says T1).
- **First sprite character:** try **both**
  `game/art/concepts/character-1/teasing-locked.jpg` (register row `54`, locked)
  and `game/art/concepts/elite-2/nightshade-draft.jpg`.

**Follow-up (owner / Kimi and Mistral):** `nightshade-draft.jpg` is
`owner_approved_draft` and has no `ai-register.csv` row. It needs a register
row, and a lock status as the owner decides, before it is used as a source.
This section does not add that row or change its status.
