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
