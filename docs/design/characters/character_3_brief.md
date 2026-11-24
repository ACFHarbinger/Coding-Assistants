# Character 3 Design Brief — Sabine — DRAFT

> **Status**: working draft. Owner sessions of 2026-11-11 and 2026-11-12. The decisions below are the owner's. The v37j JPEG is still a design draft, not a final picture lock. Items still marked `TODO(owner)` are not decided.
> **Scope**: §1 to §8 follow [`character_1_brief.md`](character_1_brief.md). §9 to §14 follow [`character_2_brief.md`](character_2_brief.md). The shared pass that produced these decisions is `character_3_report.md` §5.
> **Visual reference**: [`game/art/concepts/character-3/character_3-concept.jpg`](../../../game/art/concepts/character-3/character_3-concept.jpg) (owner-locked concept AH29-7, 2026-11-20; sha256 `36c69db6e5fef8b3c049526f3ed45b343b0bdbab193407b85ab5ddac359aaa64`, 864×1152 RGB JPEG, origin `conversation_concept`, tool `Cursor GenerateImage`, `pipeline_output` false). It shows her current look: pink twintails, a larger bust, heart nipple shields, potion vials and a brown leather pouch on her left hip, an open-front black pleated skirt over blue panties, navel jewellery, and a pink heart charm on her skin below the panties with a small silver ball above it and no chain. It is not a card, not a shipping asset, not a ComfyUI or Illustrious render, and not in `provenance.jsonl`. The earlier sketch v37j stays at [`character_3-draft.jpg`](../../../game/art/concepts/character-3/character_3-draft.jpg) as a superseded draft.
> **Who she is**: **Sabine**, an original character, 24. A literal masochist: she deliberately invites pain. Scarlett is the dominatrix. Charlotte is the officer. Sabine is the stitcher. She is not Thalassa.
> **Content tier**: **T1**. v37j's coverage is the ceiling: pasties, panties, coat, stockings. Anything past that coverage stays out of this brief.
> **Mechanics**: one meter, **Stitch**. She is the tank and the healer because the same hits fill the meter, and the two vials spend it (§12).

---

## 1. Proportions & Bearing

- **Stated age**: **24**. Younger than Charlotte, who is 28, and still her peer. The cat ears and the tail do not change how the age is said.
- **Original**: required. Anime cel-shaded finish, the same family as Thalassa and Scarlett. Never chibi. Never cutesy. The game and the barks use **Sabine**. They do not use a short form.
- **Anatomical canon**: the v37j draft is the proportion reference. No separate head-to-body ratio. The study frame's "very large bust" is not a spec (§2.1).
- **Non-human traits**: pink cat ears and a pink cat tail. No further non-human trait.
- **Bearing**:
  - **Neutral and flustered**: coat worn, crop at her side, small closed smile, stitches quiet. Clinical.
  - **Confident**: coat off the shoulders, crop at her side, she thanks the enemy for the hit.
  - **Teasing and `climax_adjacent`**: the v37j recline. Guard down. This is where the masochism shows.
  - **`defeated`**: she drops, crop on the ground, annoyed that the hitting stopped. Outfit stays on.

---

## 2. Hair, Face & Constant Signature Features [Tier: T1]

These stay in every state. Outfit, pose, and expression change. These do not.

- **Eyes**: pink, with **heart pupils**. The approved picture shows them. At `360×576` they do not have to resolve. They do on a portrait and on a face callout.
- **Hair**: long, voluminous, curly, magenta-pink, with two braids. Pink cat ears. A pink cat tail.
- **Skin**: white, fair. Owner, 2026-11-19: she is fair, not tan. The v37j draft reads as tan because its colours are washed out; it will be redone.
- **Marks**: stitched scar lines in every state. They are a zoom feature. They do not have to read at `360×576`. A little blood is allowed on guard-down (`teasing`, `climax_adjacent`) and on `defeated` only. Glowing pink cracks stay out. The thrown-up arm from v6d stays out.
- **Signature headwear**: none. The ears are the crown.
- **Jewelry constant**: the black choker with silver heart rings. The pasties, the navel heart, and the charm on the laces are the teasing outfit, not identity.

### 2.1 Study reference (not canon, never a generation ref)

Owner, 2026-11-11. Copyrighted frames, for study only. Do not use them as generation references, locked references, prompt images, or a description of her.

The study was a fair-skinned woman, long wavy pink hair in loose curls, side ponytails tied with dark purple ribbons plus a small side braid, pinkish-violet eyes, a scornful half-lidded glare, a black choker, a very large bust, and a cream ribbed sleeveless turtleneck.

Where that list disagrees with v37j, v37j is the draft (except skin: fair, per the owner on 2026-11-19); two braids in voluminous curls, not side ponytails with purple ribbons; pink eyes with heart pupils, a heavy blush, and tongue out on the teasing pose, not a scornful glare; no cream turtleneck. The bust size and the ribbon details stay in the study. They are not canon.

---

## 3. Canonical Colour Palette (Named Colours Only — No Hex) [Tier: T1]

Named colours only. These are the lock for the draft.

- **Skin tone**: **Fair**, with dark stitch lines.
- **Primary hair colour**: **Magenta-Pink**. Cat ears and tail are the same pink.
- **Eye colour**: **Pink**, heart pupils.
- **Coat**: **Magenta**, worn as a column when guarded, open and off the shoulders when the guard is down.
- **Straps, belt, stockings, crop**: **Black**.
- **Metal**: **Silver** on the choker, the pasty settings, the buckle, the chain, and the heart charms.
- **Vials**: one **Purple**, one **Green**. They are the kit read.
- **Panties**: **Navy**, lace-up, with a silver heart charm.
- **Blood**, when present: a small amount on a stitch, guard-down and `defeated` only.
- **Teasing setting**: **Dark red** cushions.
- **Other portraits and the standing shots**: a **dark warm** empty ground. The cushion pattern is the teasing pose, not every card.

---

## 4. Silhouette & Readability Requirements [Tier: T1]

Target combat read is `360×576`, full body. Stitch lines and heart pupils are zoom features.

**Neutral and flustered**, three mass swaps away from the recline:

1. The coat is worn as one magenta column from shoulder to mid-thigh.
2. The crop is a thin line at her side, against the black legs.
3. Weight is on both bare feet. The tail is a side S-curve. The belt shows two vial dots, green and purple.

**Confident**, the combat state read:

1. Both ears break the curl crown. If they do not, she is one magenta puff.
2. The coat is one magenta trapezoid held off the shoulders by the elbows.
3. The belt cluster, pouch, two vial dots, and hanging chain, is the light accent on the black core.
4. Two skin-tone feet split the black stockings. The crop is one thin diagonal and also the facing cue. The tail is the S-curve behind the legs.

**Teasing**: the v37j recline. Spread knees, crop at the lips, cushions. That silhouette is not the standing sprite.

---

## 5. Core State & Expression Chart [Tier: T1]

| State id | Bearing & pose | Outfit read |
| --- | --- | --- |
| `neutral` | Standing. Coat worn. Crop at her side. Small closed smile. Stitches quiet. | Guarded column. Vials on the belt. |
| `flustered` | Same stance as `neutral`. Someone refused her the hit. | Same as `neutral`. |
| `confident` | Standing. Coat off the shoulders. She is taking the hit and she is pleased. | Off-shoulder trapezoid. Crop at her side. |
| `teasing` | v37j. Reclining, knees spread, crop at the lips, the other hand on the inner thigh, tongue out, heavy blush. | Open coat, strap web, pasties, navy lace-up panties, black stirrup stockings, bare feet. |
| `climax_adjacent` | Same pose family as `teasing`. Crop between the teeth. Stitches faintly pink. | Same pieces as `teasing`. Coverage does not drop. |
| `defeated` | Down. Crop on the ground. One ear folded. Annoyed the hitting stopped. | The outfit she was wearing stays on. A little blood on one stitch. |

---

## 6. Outfit States [Tier: T1]

One wardrobe. The coat and the crop change position. Coverage does not drop past v37j.

### 6.1 Teasing — the v37j draft

The approved JPEG. Open magenta coat off the arms, black strap web, white heart pasties in silver settings, black choker, navel heart, belt with the heart-padlock pouch and the purple and green vials, hanging silver chain, navy lace-up panties with a silver heart charm, black stirrup thigh-highs, bare feet. Crop at the lips. Tongue out. This is the ceiling.

### 6.2 Guarded — `neutral` and `flustered`

The same pieces, with the coat worn as the column in §4. The chest hardware is not the read. The vials stay visible. The crop is at her side.

### 6.3 Confident

The coat is off the shoulders, as in §4. The crop stays at her side until a card puts it on the collar (§11).

### 6.4 `climax_adjacent` and Open

Same pieces as §6.1. Stitches faintly pink. Crop between the teeth. In a fight, Open uses this recline, the v37j pose. The confident stance stays the standing combat read when she is not Open. Pose and blush do the work.

### 6.5 `defeated`

No wardrobe change. Crop dropped. A little blood on one stitch.

---

## 7. Expression Sheet Requirements [Tier: T1]

| State | Brows & eyes | Mouth | Blush & ears | Pose |
| --- | --- | --- | --- | --- |
| `neutral` | Level. Heart pupils present. | Small closed smile. Tongue in. | Blush low. Ears up. | Coat column. Crop at the side. |
| `flustered` | Inner brows knit and lifted. Eyes rounder. Heart pupils small. | Tongue pulled in. | Blush to the ears. Both ears tipped outward. | Same body as `neutral`. The face is a request refused. |
| `confident` | Half-lidded, pleased. Heart pupils wide. | Small closed smile. Tongue at the corner. | Blush high and hard-edged. Ears up. | Coat off the shoulders. |
| `teasing` | The v37j face. | Tongue out. Crop at the lips. | Heavy blush. | The recline. |
| `climax_adjacent` | Same family as `teasing`, softer from the pleasure of the hit. | Crop between the teeth. | Heavy blush. Stitches faintly pink. | The v37j recline, including when Open happens in a fight. Coverage unchanged. |
| `defeated` | Eyes half open and dull. Heart pupils small and dark. | Flat line. | One ear folded flat. Cheek down. | Crop on the ground. |

---

## 8. Turnaround & Detail Requirements [Tier: T1]

None of these shots exist yet. When they are drawn, the state is fixed as follows. Full body unless noted.

| Shot | State | Must read |
| --- | --- | --- |
| 01 Front | `confident` | Ears, off-shoulder coat, vial dots, bare feet, crop diagonal. |
| 02 Three-quarter | `confident` | Tail starting, coat as one trapezoid. |
| 03 Side | `confident` | Coat depth, crop, one ear. |
| 04 Rear | `confident` | Tail as an S-curve. Both ears still break the hair. |
| 05 Front | `neutral` | Coat column, crop at the side, vials. |
| 06 Front | `flustered` | Same body as 05. The face from §7. |
| 07 | `climax_adjacent` | v37j pieces, pink stitches, crop in the teeth. |
| 08 Portrait | `neutral` | Heart pupils and the silver heart choker. |

---

## 9. Owner's concept

- **Name**: **Sabine**.
- **Age**: 24.
- **Who she is**: the stitcher who stayed with the wounded on the mission Thalassa was lost on. She joins because this party lets her stand in the way of the hit. She wants the blow, and she closes what it leaves.
- **The meter**: **Stitch**. It fills when she is hit, including a hit she pulls off an ally. The green vial and the purple vial spend it.
- **The crop**: a taunt prop. She puts it to her own collar to invite the next hit. It is not a blade and it does not strike the enemy.
- **Lane**: literal masochist. Scarlett holds the dominatrix lane. Sabine does not give orders the way Scarlett does, and she does not carry Charlotte's guilt.

### 9.1 Backstory

She was on the mission Thalassa was lost on, as the one who stayed with the wounded. She kept their names. Charlotte has not heard that list. Sabine's own stitch lines are the work of that staying, and of every hit she has invited since. She is not the mentor and she is not the boss of that stage.

### 9.2 Hook and arc

She joins to be hit in someone else's place, and to turn that wound into medicine. The arc with Charlotte is whether Charlotte can trust that pleasure and still give an order. The arc with Scarlett is the offer and the refusal. Sabine is pleased when Scarlett will not touch her. Scarlett is offended that the boundary was enjoyed.

She can accept a romance with Charlotte, with Scarlett, or with both. Declining one leaves that pair as comrades. Charlotte and Scarlett's own dating ending stays on their meter. It is specified in [`character_2_brief.md`](character_2_brief.md) §2.3. Sabine does not replace it.

### 9.3 Arsenal

See §11. The crop, the green vial, and the purple vial are the kit. The silver hearts are costume.

### 9.4 Core mechanic

See §12.

### 9.5 Foil

See §13.

### 9.6 Overdrive — Open

- **Entry**: Stitch full.
- **Look**: §6.4.
- **While it lasts**: the purple vial hardens her and spends no Stitch. The green vial heals its target and one extra ally. Hits she takes still fill Stitch.
- **Feed**: at the end of a turn she was not hit, Stitch falls. She cannot hold Open by staying safe.
- **End**: Open ends when Stitch is no longer full. Spending the green vial spends the meter and ends it. The free purple vial does not.
- **No Resonance**: she does not use Charlotte's Resonance or Scarlett's. There is no joint finisher in this brief.

### 9.7 `defeated` recovery

- Triggered by low HP.
- A hit she takes while `defeated` adds **two** Stitch instead of one.
- When Stitch reaches full while she is `defeated`, she enters Open and leaves `defeated`. Open is the recline in §6.4. She does not get up by dealing damage.
- No HP number in this draft. TODO(owner): the defeated threshold, at playtest.

### 9.8 Still open

- Stitch cap, vial amounts, and the harden amount. Playtest tuning.
- The defeated HP threshold (§9.7).
- The eight turnaround drawings (§8).

---

## 10. Hook and arc

§9.2 is the arc. The pair gates are below. Each pair has a relationship meter that fills while they fight together, on the same shape as Charlotte and Scarlett: the full fighting benefit needs the meter full and the side-quest done. Romance is a separate yes after that gate.

> **Where pair scenes play (fix 7, owner decision 2026-11-24).** In 10.1–10.3, any "at the next rest" beat is a **free pre-menu micro-beat** of 3–6 lines at a rest node (it never costs the Heal / Smith / Train pick; [`run_structure.md`](../run_structure.md) §4). Full threshold and date scenes play in the Annex hub (Parlour and venues, [`docs/planning/home-base-and-romance-spec-v0.md`](../../planning/home-base-and-romance-spec-v0.md) §5.1). Every unlock is identical for Comrades and for romance (platonic parity, owner decision 2026-11-24).

### 10.1 With Charlotte — "Field notes"

From Cursor's proposal, under the name Sabine. Owner, 2026-11-12, after the shared pass.

The quest opens at the second threshold, Tolerated, on a rest node. Sabine dictates the names of the wounded she stayed with. Charlotte writes them in her field book. The list does not include Thalassa. Once Seraphine has written Thalassa's name in the margin of Sabine's list (§10.3), Charlotte can read it (owner, 2026-11-20). If Charlotte is in the party, that list is the one in her field book, so the margin note is in Charlotte's own book.

It completes when, in three later fights, Charlotte lets one of Sabine's intercepts resolve without cancelling it, and speaks one of those written names as a bark. A roll-call, not a confession.

**Either way**, after the third name, hits Sabine intercepts for Charlotte stop feeding Charlotte's Strain.

**Romance, optional.** At the next rest, Charlotte can close the book and stay. If she stays, that pair is dating. Sabine does not thank her for the wound. If Charlotte leaves it as the book and the order, they stay officer and stitcher, and the Strain rule has still changed. No Thalassa gate. T1: a list, three barks, and a closed book.

### 10.2 With Scarlett — "Sterile field"

The quest is three fights in which Sabine's green vial clears Scarlett's Soiled, and no touch card is played on Scarlett. Scarlett is pleased the rule was kept and offended that Sabine enjoyed keeping it.

**Either way**, after the third vial, a thrown green vial clears Scarlett's Soiled and Sabine gains one Stitch.

**Romance, optional, after that gate.** Scarlett offers the bare hand once, for a stitch Sabine needs on herself. Sabine waits if Scarlett takes the hand back. If the player accepts, that pair is dating, and the touch is the one Scarlett chose. If the player declines, the refusal joke continues and the thrown-vial reward still stands. No scene past that offer. T1.

### 10.3 With Seraphine — "Marginalia"

Owner, 2026-11-19. Sabine and Seraphine studied in the same Conservatory class, Sabine on the surgery track and Seraphine on the duelling and investigation track, and were rivals for top student. On the day of Rose's courtyard fire, Sabine treated Seraphine's wounds and they grew closer. Afterwards Sabine left for the military as the squad's stitcher.

The quest completes when Seraphine bestows stolen stats on Sabine three times, each right after Sabine intercepts a hit.

**Turning point (owner, 2026-11-20).** At the stage-1 Thalassa fight, Sabine learns that Seraphine already knew Thalassa was alive, from examining her Nyx tattoos to prove Rose acted alone. At the next rest they have it out, and Seraphine apologises: precise, clumsy, and for once not polite. Then Seraphine writes Thalassa's name in the margin of the list Sabine kept from that mission, the one name Sabine left out. This is the Marginalia moment.

**Romance, optional, after the gate and the margin note.** Their relationship can then progress to romance. If the player declines, they stay rivals who trust each other. T1.

### 10.4 What she does not inherit

She does not use Strain, Command, Invitation, or Quiet. She does not date Charlotte on Scarlett's clock. Beating Thalassa is the Charlotte–Scarlett gate, not Sabine's.

---

## 11. Arsenal

| Piece | Role |
| --- | --- |
| Riding crop | The **Offer** card. She taps her own collar with it and marks one enemy. If that enemy's next step is an attack the fight already allows to aim at her, the attack lands on her and Stitch fills double. If the step is blocked or taken away, nothing fills. The crop deals no damage. |
| Green vial | **Close the Wound**. Spends Stitch. Heals a chosen party member, including herself. |
| Purple vial | **Set the Seam**. Spends Stitch. Hardens her against the next hit. During Open this vial is free. |

She does not carry a whip, a cane-blade, or a pistol.

---

## 12. Core mechanic — Stitch

- One meter. It fills when she takes damage, including damage she pulls off an ally.
- Two spends: Close the Wound, Set the Seam. Offer fills it and does not spend it.
- Numbers are TODO(owner), at playtest.
- She is the party's soak. Scarlett intercepts so Charlotte does not have to feel the hit. Sabine intercepts so the wound becomes a vial.

### Co-op

Offer pulls one legal hit onto her. Close the Wound is the party heal. She does not clear Strain by herself. The Strain change is the Charlotte side-quest reward (§10.1), and only for hits she intercepts for Charlotte.

---

## 13. Foil

- **Charlotte** feels guilty for wounds. Sabine enjoys the one she takes and then closes it. The field book is how Charlotte is allowed to hear the names without Sabine turning them into a joke.
- **Scarlett** will not be touched. Sabine offers the hit and is pleased by the no. The bare hand, if it happens, is Scarlett's choice, and Sabine does not grab it.
- **Thalassa** is the lost mentor and the stage-1 boss. Sabine was the stitcher who stayed. She does not replace either role.

---

## 14. Open decisions

- Stitch cap, heal amount, harden amount, and the defeated HP threshold.
- The eight drawings in §8.

Decided 2026-11-12: the name is Sabine, the age is 24, the tier is T1, the meter is Stitch, the cards are Offer, Close the Wound, and Set the Seam, the overdrive is Open and uses the v37j recline in a fight, and the two pair gates are Field notes and Sterile field, with romance optional on either or both. Stitch amounts stay for playtest.
