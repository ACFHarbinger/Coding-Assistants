# Stage 4 final boss: v3 sheet plan (edits on the Codex v2 sheets)

**Status: PLAN ONLY. Nothing generated.** Owner request 2026-11-24, 22:02 Lisbon (WET).

- **Bases:** `boss-sheets-v2-codex/v2-{sel,ign,aub,lep,gla}.png`. All five are T1 per `boss-sheets-v2-codex/_review.md`. ign, aub and lep are T1 ⚠, which is still T1 and fine as an input. **No T2 inputs.** Target: T1.
- **Output (once approved):** `boss-sheets-v3/<row>.png`, with prompts in `boss-sheets-v3/_prompts/<row>.txt`. Afterwards, crop-check at 2.5x the same way `_review.md` did.
- **Tool caveat:** GenerateImage takes the base through `reference_image_paths`. That is a reference-guided re-render, not a pixel-locked inpaint. **Every gen can drift**: faces, coverage, pose and layout can all change. This is why the owner rule matters.
- **Owner rule:** do hard edits one change at a time. When fixes are combined, run each fix alone **plus** the combination.
- **Aspect:**
  - sel, ign, aub and gla bases are 1536×1024 (3:2). GenerateImage has no 3:2 option, so use **4:3**, which matches the v2 GenerateImage outputs. Expect some reframing.
  - lep (1219×1290) uses **1:1**.

## 1. Edit template (verbatim, one per row)

```
Edit the attached reference image [BASE]. It is an existing Project Rogue Play anime character-design sheet for a final-villain boss. Reproduce it as faithfully as possible: the same layout (dominant low-angle hero figure plus the right-hand insets), the same character(s), face, body proportions, pose, costume, coverage, palette, lighting, glossy anime cel shading, background and VFX. Make ONLY this one change: [CHANGE]. The change applies only to [REGION]; everything outside it stays as in the reference. Apply the change consistently wherever the same element appears (hero figure, face inset, turnaround inset): [CONSISTENCY].
Keep unchanged and do not redesign: [KEEP].
Keep [CHARACTERS] clearly adult women in their late twenties, with mature adult faces and figures, and keep the commanding, menacing headline-villain expression and presence.
Avoid the established roster looks: [EXCLUSIONS].
Target T1: alluring adult design with fully opaque coverage of every nipple and areola and of the genitals; no coverage may shrink, open, thin or turn sheer compared with the reference; sheer, translucent or wet-look material never substitutes for coverage; no nudity. Natural anatomy, five fingers per hand, no text, no watermark, no logos.
```

**Slot rules:**
- **[CHANGE]** holds exactly one fix from §2. A combination row lists the fixes it combines, and only after each fix has been run alone.
- **[REGION]** is as tight as possible, e.g. "the bottom edge background only" or "Cassia's hair only".
- **[KEEP]** always names the sheet's other known-good features and the fixes not being made in this row, e.g. "Selene's plum hair; Cassia's skin tone; the turnaround layout".
- **[EXCLUSIONS]** carries the per-sheet list from the look-alike table: Vaelen's silver-white straight hair, Nyxara's black hair and heart cups, Scarlett/Louise/Thrall blonde, Charlotte/Louise royal blue, and the mob list from v2 plan §1.
- **Squad-silhouette wording, reused wherever it appears:** "a row of four tiny featureless backlit adult duelist silhouettes along the bottom edge of the hero image, about one-tenth her height, facing her; generic shapes with no identifiable character".

## 2. Fix list and risk per sheet

**Risk classes:**
- **Soft:** additive or local, in empty background or a tiny inset, with no change to the character.
- **Hard:** recolouring a character, changing the face or anatomy, changing costume coverage, or changing the layout or framing.

| Sheet | Fix | Class | Risk note |
|---|---|---|---|
| sel | S1: Cassia hair distinct from Selene's plum. Proposal: **pale ash-lavender to pearl-pink** high ponytail; not silver-white (Vaelen), not blonde | Hard | Likely to bleed into Selene's hair, since they share the same hue family |
| sel | S2: Cassia skin distinct from Selene's deep warm-brown. Proposal: **light olive / fair porcelain** | Hard | Whole-figure recolour; can shift Cassia's face/identity and Selene's skin |
| sel | S3: add 4 tiny squad silhouettes | Soft | The stair foreground is busy and Cassia sits low, so the silhouettes may crowd her |
| sel | S4: add Cassia (front + side) to the turnaround inset | Hard | Layout change; the inset becomes four figures and may shrink or redraw Selene's |
| ign | I1: lava glow off the cup centres in the turnaround (move it to the seams/edges) | Soft-local | Tiny inset, but a re-render can redraw the cups. Clears the ⚠ |
| ign | I2: **ember-red streaks** in the black hair (Nyx distinction) | Hard | Hair recolour across 3 figures; may turn all-red or lose the black |
| ign | I3: add squad silhouettes | Soft | The gold hoard sits at the bottom edge; silhouettes must stand on or in front of it |
| ign | I4: uncrop the hero's feet (full legs and feet in frame) | Hard | Reframe/zoom-out shrinks the hero and may change the pose and spread-leg coverage |
| aub | A1: paint out the crease in the brief's crotch (smooth opaque fabric) | Soft-local | Low risk; clears the ⚠. Coverage must not shrink |
| aub | A2: hair **white-gold radiant** (platinum-white roots to luminous gold tips, glowing) instead of strawberry-blonde | Hard | 3 figures; may slide toward Vaelen's silver-white or plain blonde (Scarlett/Louise). Needs a warm-gold glow |
| aub | A3: add squad silhouettes | Already present | The base has 5 silhouettes. **Proposal: correct them to 4 only if the owner wants it** (soft); otherwise no row |
| lep | L1: close cup coverage (cups fully enclose the breasts, no open-frame centres) | Hard | Coverage-critical, which is why it comes first. Can restyle the whole bodice |
| lep | L2: compound/faceted insect eyes (gold, faceted iris, still expressive) | Hard | Face identity; risk of a creepy or non-alluring face, and of drift between the inset and the hero |
| lep | L3: fix the impossible buttocks + front-panel view (one coherent inverted pose, front view only) | Hard (highest) | Effectively a hero re-pose; expect cups, wings and composition to change. Isolate it |
| lep | L4: add squad silhouettes | Soft | Square frame, so there is little space; they may sit tiny at the bottom |
| gla | G1: hair **ice cyan** throughout (no silver-white base; deeper cyan tips) | Hard | 3 figures; the cyan could bleed into the crystal cups/VFX and flatten the palette |
| gla | G2: add squad silhouettes | Soft | Ice-spike foreground; low risk |

**Where more than one change per sheet is risky:**
- **All five sheets need more than one change**, and each includes at least one hard fix. So the default runs **one fix per sheet**, picked by priority:
  1. tier ⚠ fixes first (ign, aub, lep);
  2. then identity fixes (sel, gla).
- The rest are optional singles. Combinations are optional rows and only valid once both singles pass, per the owner rule.
- **Combine-safe exception:** soft background silhouette rows may be stacked onto an approved hard-fix output as a follow-up single (chain edits), rather than bundled into it.

## 3. Generation table

### 3.1 Default rows (5 gens, one per villain)

| Row | Base | [CHANGE] | Why default | Refs | Tier | Default |
|---|---|---|---|---|---|---|
| v3-sel-S1 | v2-sel | Cassia hair → pale ash-lavender to pearl-pink, all figures she appears in | Biggest identity read in the duo | v2-sel.png (T1) | T1 | **yes** |
| v3-ign-I1 | v2-ign | Turnaround cup-centre glow moved to the seams/edges | Clears the ⚠ | v2-ign.png (T1 ⚠) | T1 | **yes** |
| v3-aub-A1 | v2-aub | Paint out the brief crease (smooth opaque) | Clears the ⚠ | v2-aub.png (T1 ⚠) | T1 | **yes** |
| v3-lep-L1 | v2-lep | Close the cup coverage | Clears the ⚠ (riskiest sheet) | v2-lep.png (T1 ⚠) | T1 | **yes** |
| v3-gla-G1 | v2-gla | Hair → ice cyan | Vaelen clash | v2-gla.png (T1) | T1 | **yes** |

**Owner alternative:** for aub, swap the default to **A2 (hair)** if distinctness matters more than the crease. Then A1 becomes an optional single.

### 3.2 Optional singles (default no)

| Row | Base | [CHANGE] | Tier | Default |
|---|---|---|---|---|
| v3-sel-S2 | v2-sel | Cassia skin → light olive/porcelain | T1 | no |
| v3-sel-S3 | v2-sel | Add 4 squad silhouettes | T1 | no |
| v3-sel-S4 | v2-sel | Add Cassia front + side to the turnaround | T1 | no |
| v3-ign-I2 | v2-ign | Ember-red hair streaks | T1 | no |
| v3-ign-I3 | v2-ign | Add 4 squad silhouettes | T1 | no |
| v3-ign-I4 | v2-ign | Uncrop the hero's feet | T1 | no |
| v3-aub-A2 | v2-aub | Hair → white-gold radiant | T1 | no |
| v3-aub-A3 | v2-aub | Silhouettes 5 → 4 (only if wanted) | T1 | no |
| v3-lep-L2 | v2-lep | Compound/faceted eyes | T1 | no |
| v3-lep-L3 | v2-lep | Coherent inverted front pose (remove the buttocks + front contradiction) | T1 | no |
| v3-lep-L4 | v2-lep | Add 4 squad silhouettes | T1 | no |
| v3-gla-G2 | v2-gla | Add 4 squad silhouettes | T1 | no |

### 3.3 Optional combinations (default no; each requires both singles to pass first, from the v2 base)

| Row | Combines | Note | Default |
|---|---|---|---|
| v3-sel-S1+S2 | Cassia hair + skin | The owner's "distinct hair/skin" ask in one gen | no |
| v3-ign-I1+I2 | Glow fix + ember streaks | | no |
| v3-aub-A1+A2 | Crease + hair | | no |
| v3-lep-L1+L3 | Cups + pose fix | Very high drift; prefer chaining L3 onto the approved L1 output | no |
| v3-lep-L1+L2 | Cups + eyes | | no |
| v3-gla-G1+G2 | Hair + silhouettes | Lowest-risk combo | no |
| v3-*-chain | Each further fix applied as a single edit onto the last approved output for that sheet | The recommended path to a final sheet; one change per gen | no |

**Count:**
- Default: 5 gens.
- Optional: 12 singles + 6 combos (plus chain steps as needed).
