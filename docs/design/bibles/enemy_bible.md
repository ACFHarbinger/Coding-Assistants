# Enemy Bible: Project Rogue Play

> **Status:** v1.11. The live enemy roster, fight rules and enemy looks. Stage-1 mob drafts are linked from §5.0; other drafted looks are in [`art_bible.md`](art_bible.md) §3.6–§3.10. Story and relationships: [`lore_bible.md`](lore_bible.md). Map, rest and rewards: [`run_structure.md`](../run_structure.md). Voice drafts: [`boss_voice_lines.md`](../boss_voice_lines.md). **[H]** marks a hypothesis from arithmetic on current data; the simulator and the first human playtest own it. Nothing here is in game data yet.
> **How to change it:** propose in the shared report, test against §9, then edit here with a changelog bullet. Dropped ideas go to §12 and never into data, prompts or art.

## 1. World and tone

**Stage 1: The Iron Conservatory.** A nocturnal duelling academy and velvet salon where officers and courtesan-fencers test poise against each other and against clockwork sparring constructs, which is why automata and duellists share a room. The three-stage arc: **The Iron Conservatory** (form, Charge, block discipline), **The Quicksilver Gallery** (stance reading), **The Sovereign Sanctum** (two targets, linked authority).

**Stage 1 palette:** ash rose, cold iron, ember amber on a near-black ground. Every stage-1 enemy uses that family with one dominant named colour of its own. Royal blue, navy and gold are Charlotte's and are never an enemy's dominant colour.

**Allure in enemies is poise pressure.** Constructs ignore Allure and teach pure arithmetic. Human elites and bosses treat Allure, stance and Strain as duelling tempo: they bait, brace and read. A phase change shows as posture and one opened silhouette mass (tentacles unfurling, a halo lit, a machine mass on Boss 2), which may change coverage when that serves the Allure hook.

**Content.** Enemies, constructs included, are at least T1. Humanoid and part-human enemies are 18–60 with mature proportions (1:7.5–1:8 head-to-body); no `chibi`, no school settings, and the minor-related negative prompts stay. Tentacle and bind imagery (Boss 1) is a combat threat, and suggestive or explicit contact is allowed where it serves the Allure hook.

## 2. Run structure and economy

- **Full game:** three stages, each ending in a boss. **Demo:** one full stage with its boss (ROADMAP D7). All three bosses are developed so the three-stage loop can be tested; a boss that fails §9 drops to placeholder.
- **Stage 1 order:** Sparring Mannequin → Chime-Heart Bell → the Sabreur Pair (Verdigris Sabreur + Thrall) → Scissor-Glaive Dancer → Cord-Bound Bailiff → Ember-Retort Still, with an optional branch to the Rose-Halo Prelate (elite) → **Boss 1**. Encounters may pair two mobs once two bodies fit the 1–3 layout with distinct silhouettes (a construct beside a human, never two of the same shape). The Sabreur Pair is a designed two-human encounter. After Boss 1, a post-exam field note tells Thalassa's capture before stage 3 ([`lore_bible.md`](lore_bible.md) §8).
- **Elites:** a stage may have more than one. **Dr. Verity Nightshade** is a random elite encounter, not a fixed step in the order (§5.0). She and the Rose-Halo Prelate can also appear after stage 1; how a later-stage roll is made is open in [`run_structure.md`](../run_structure.md) §3.
- **Stage 2 and 3 orders [H]:** Gallery — Pivot-Post Dummy → Capacitor Spindle → Coil-Apron Technician → Two-Pan Calibrator → Lumen-Rail Proctor → **Boss 2**. Sanctum — Clasp-Rib Frame → Brand-Kept Acolyte → Suture-Lectern Usher → the Latch Pair (Graft-Pavise Warder + Hook-Latch Retriever) → **Boss 3**. Entries in §6.0. These are teaching order, not a floor count. Later hallway pairs follow the stage-1 silhouette rule.
- **Recovery:** **one rest node per stage heals one third of max HP [H].** Reward nodes give cards. Healing abilities, artifacts and potions are drafted in [`run_structure.md`](../run_structure.md). Kimi's projection (stage exposure ≈ 5.4× player HP against ≈ 58% bot mitigation) is why recovery exists; the first human playtest overrides it.
- **Co-op** runs the same stage with the §7 scaling. Every enemy must work solo.

## 3. Rules every enemy follows

1. **The intent is a promise.** The step shown during the player's turn is the step that resolves. Nothing during the player's turn may rewrite it: not an HP threshold, a stance flip, or a card. Changes take effect on the next published step.
2. **Publish the following step.** The snapshot shows this turn's step and the next ("Charge. Next: Attack 16"), computed from the cycle, never authored. When the next step depends on stance and the player can still switch, the preview shows both branches ("Next: Block 8 if Composure, Attack 9 if Abandon"). The current step stays a snapshot of the stance the player ended their last turn in. Applies to Aster and every stance-table enemy.
3. **Charge is an empty step.** Skipping it with Climax consumes nothing of value; the hit is the next step and still comes. The Bell exists to teach this.
4. **Phases.** A boss has an ordered list of phases, each with an HP ceiling (a fraction of max HP) or a turn ceiling, and its own cycle. When a hit crosses the ceiling the phase *arms*: the shown step still resolves, a phase badge appears, and the following-step line already shows the new cycle. HP at 0 arms nothing.
5. **Brace, once per fight.** A boss owns one Brace. It sits on the first step of phase 2, is visible from the moment the phase arms, and is spent when that step resolves or when it absorbs a Climax skip. While Braced, Climax still fires, Allure still drops, every other living enemy still skips; only the braced step resolves. Brace never refreshes, never scales with player count, and never appears on mobs or elites.
6. **Targets.** Each intent action carries `target`. The only legal value today is `player`. When a player list exists: `all`, `lowest_hp`, and alternation by player index. Never random, never ranked by Allure (a shared duel meter, rules-v0 §7 item 15).
7. **Weak** is always −25% outgoing damage for 1 or 2 of the target's turns (rules-v0 §8), stated in data.
8. **Multi-hit** is one action with `times`; a skip eats the whole step, including a compound Block + Attack.
9. **Enemy block** is set on the enemy's turn and survives the player's next turn (Q21). The Bailiff teaches it.
10. **No summons** until phases, Brace, the stance table and the link all have fixtures, and then only with a telegraph turn, an index rule and a Climax rule written first.
11. **Deterministic and data-driven:** pure `step(state, action)` over seeded streams, with replay events for phase arm, brace spend, link damage and target choice.
12. **Stance tables are the exception.** Mobs use a fixed `intent_cycle`. Only the **Two-Pan Calibrator** and the **Lumen-Rail Proctor** have a `stance_table`, with Aster's mapping (Composure → defence, Abandon → offence), no phases and no Brace. No other mob or elite gets one without a new owner decision.

## 4. Roster

| Slot | Name | Body | HP solo [H] | Cycle [H] | Teaches |
| --- | --- | --- | --- | --- | --- |
| Mob | **Sparring Mannequin** | construct | 22 | Attack 6, Attack 8, Block 5 | attack / block timing |
| Mob | **Chime-Heart Bell** | construct | 26 | Charge, Attack 11, Block 6 | Charge is empty; the hit is next |
| Mob (pair) | **Verdigris Sabreur** | human | 28 | Attack 7, Weak (1 turn), Attack 10 | Weak |
| Mob (pair) | **Thrall** | human | 20 | Attack 5, Block 5, Attack 7 | a second body; chip if left alive |
| Mob | **Scissor-Glaive Dancer** | construct | 30 | Attack 5×2, Block 8, Attack 12 | two hits in one step |
| Mob | **Cord-Bound Bailiff** | human | 32 | Block 10, Attack 8, Weak (1 turn) | enemy block survives your turn |
| Mob | **Ember-Retort Still** | construct | 34 | Block 8 + Attack 6, Attack 11, Block 6 | Block and a hit in one step |
| Elite | **Rose-Halo Prelate** (was Rival Adept) | adult human | 50 | Attack 9, Block 10 + Attack 6, Charge, Attack 16 | compound step and Charge, the mob lessons in one cycle |
| Elite (random) | **Dr. Verity Nightshade** | adult woman | 52 **[H]** | §5.0 | brew telegraph, Toxin, and a Draught-buffed hit |
| Boss 1 (demo) | **Grand Arbiter Thalassa, the Iron Tide** | adult woman, tentacles from the back | 110 | §5.1 | every lesson at once; one limited Climax |
| Mob (stage 2) | **Pivot-Post Dummy** | construct | 30 | Attack 8, Block 7, Attack 11 | a stance flip does not rewrite the shown step |
| Mob (stage 2) | **Capacitor Spindle** | construct | 33 | Charge, Attack 14, Attack 8 | Charge is still empty at Gallery numbers |
| Mob (stage 2) | **Coil-Apron Technician** | adult woman, 34 | 35 | Attack 8, Weak (1 turn), Charge, Attack 14 | pick a stance for the turn after Weak, before the spike |
| Mob (stage 2) | **Two-Pan Calibrator** | construct | 36 | stance table: Composure → Block 8; Abandon → Attack 9 | first published stance read |
| Mob (stage 2) | **Lumen-Rail Proctor** | adult woman, 47 | 38 | stance table: Composure → Block 8 + Weak 1; Abandon → Attack 6×2 | Aster's table, smaller numbers, no phases |
| Boss 2 (experiment) | **Aster Kensington, PhD** | adult woman, ground and aerial drones | 95 | §6.1 | stance exam |
| Mob (stage 3) | **Clasp-Rib Frame** | construct | 36 | Attack 6×2, Block 9, Attack 13 | multi-hit and block at Sanctum numbers |
| Mob (stage 3) | **Brand-Kept Acolyte** | adult woman, 28 | 38 | Attack 9, Charge, Attack 16 | a branded spike; Climax the 16, not the Charge |
| Mob (stage 3) | **Suture-Lectern Usher** | adult woman, 46 | 40 | Block 12, Attack 10, Weak (1 turn), Attack 13 | enemy block retention under Sanctum pressure |
| Mob (stage 3, pair) | **Graft-Pavise Warder** | adult woman, 37 | 28 | Block 8, Weak (1 turn), Attack 5 | the support half of the target exam |
| Mob (stage 3, pair) | **Hook-Latch Retriever** | construct | 30 | Attack 8, Charge, Attack 14 | the spike half of the target exam |
| Boss 3 (experiment) | **The Twin Sovereigns: Vaelen and Nyxara** | two adult women | 60 + 70 | §6.2 | target exam, co-op exam |

Human / non-human: stage-1 mobs 3/4 (the Sabreur Pair is two humans), Gallery mobs 2/3, Sanctum mobs 3/2 (the Latch Pair is one human and one construct), elites both human, bosses woman with back tentacles / woman with drones / two adult women.

Pressure bands [H] (unmitigated exposure ÷ player HP 40): mob 0.5–0.9, elite 1.0–1.4, boss 2.2–3.0. Fight length targets: mob 3–5 turns, elite 5–7, boss 8–12. Bot win-rate bands against the reference deck [H]: mob 75–90%, elite 55–75%, boss 40–60%. Tuning hypotheses, not rejection gates (§9).

## 5. Stage 1 entries

### 5.0 Mobs and elites

**Sparring Mannequin.** Cracked-ivory porcelain fencing automaton with a feminine body, exposed iron joints, a black mesh mask, a round cracked buckler and a foil, standing en garde on a narrow iron rail. Dominant colour cracked ivory with dark iron. No face, so no age reading. Drop test: if testers call it a toy or ignore its block lesson, replace with a shield-rack construct. Visual draft: [`game/art/concepts/mob-1/sparring_mannequin-draft.jpg`](../../../game/art/concepts/mob-1/sparring_mannequin-draft.jpg), not a lock.

**Chime-Heart Bell.** A walking bronze bell golem on four spiked iron legs, with mechanical arms; the right hand holds a heavy mallet. A window in the bell shows a cracked ember-amber heart, with a clapper above it. Charge: the heart glows ember and the striker draws back; badge "Charge. Next: Attack 11". Dominant colour charcoal iron with ember bronze. Drop tests: reference-deck win rate under 75% lowers Attack 11 to 9; if testers still describe Charge as "a hit Climax cancels" after the follow line is shown, the lesson is failing and the Bell goes. Visual draft: [`game/art/concepts/mob-1/chime_heart_bell-draft.jpg`](../../../game/art/concepts/mob-1/chime_heart_bell-draft.jpg), not a lock.

**Verdigris Sabreur.** A 27-year-old duellist with long crimson-red hair, a white peaked cap with a gold badge, an open crimson coat with white fur and gold embroidery, a gold body-chain, white thigh-high heeled boots with gold scrollwork, and a rapier. Weak is a wrist-bind and a mocking salute. **HP solo [H]:** 28. **Cycle [H]:** Attack 7, Weak (1 turn), Attack 10.

**Thrall.** The Sabreur's partner: short blonde hair, an open white coat, black leather strap-web lingerie, a glowing red collar, black boots, and a rapier. **Lesson [H]:** a second combatant; her attacks chip if she is left standing. **HP solo [H]:** 20. **Cycle [H]:** Attack 5, Block 5, Attack 7.

**The Sabreur Pair.** One encounter, two bodies. They start together. Nothing is summoned. They stay independent and unlinked. They do not share HP, hop damage, or grant each other block. When one falls, the survivor continues its cycle. No extra action on a death. The draft shows them kissing on guard. Visual draft: [`game/art/concepts/mob-1/verdigris_sabreur-draft.jpg`](../../../game/art/concepts/mob-1/verdigris_sabreur-draft.jpg), not a lock. **Pair math [H], both alive, sequential (Sabreur then Thrall):** turn 1 deals 12; turn 2 is Weak + Block 5; turn 3 deals 17. Three-turn exposure 29, five-turn 41 if both still live. Combined HP 48. Focus the Thrall first to cut the chip, or the Sabreur first to end Weak sooner. Both orders should be winnable.

**Scissor-Glaive Dancer.** A porcelain automaton with a human-like woman's face, amber-gold eyes, a brass hair bun and a brass halo ring. Two scissor-glaives cross in an X above the head. Torn carmine drapery at the arms and hips; exposed iron joints; ballet stance. Dominant colour burnt carmine with gunmetal and bone porcelain. The badge groups "5 × 2" as one action. Drop test: if the X is not the first shape named at ship size, thicken the blades. Visual draft: [`game/art/concepts/mob-1/scissor_glaive_dancer-draft.jpg`](../../../game/art/concepts/mob-1/scissor_glaive_dancer-draft.jpg), not a lock.

**Cord-Bound Bailiff.** A 31-year-old salon enforcer, lean, tan skin, short dark wavy hair, a scar under the left eye, and a white-taped right hand on a spherical stanchion mace. Crimson rope plunge outfit and hip wrap, a dark collar, tall brown boots with knee cops, and a battered iron-rimmed tufted crimson velvet shield. Dominant colour crimson. Wide rectangular silhouette. The shield art must not imply permanent armour: the Block number lives on the badge and expires like any enemy block. Drop tests: fight length p90 over 6 turns lowers Block 10 to 8, then moves Weak to step 1; if testers already learn block retention from the Mannequin, the Bailiff is cut and the mob pool is four. Visual draft: [`game/art/concepts/mob-1/cord_bound_bailiff-draft.jpg`](../../../game/art/concepts/mob-1/cord_bound_bailiff-draft.jpg), not a lock.

**Ember-Retort Still.** A bronze alchemical-still construct. A grated furnace in the torso, with a pressure gauge and a red wax seal, burns behind the opening. One hand holds a grated furnace-door shield; the other holds glowing crucible tongs. Two glass retorts, one red and one amber, sit on the shoulder under a bent condenser pipe. Dominant colour burnished bronze with ember. **Lesson [H]:** Block and a hit resolve in one step; a skip eats both. **HP solo [H]:** 34. **Cycle [H]:** Block 8 + Attack 6, Attack 11, Block 6. The badge groups "Block 8 + Attack 6" as one action. **Exposure [H]:** 17 in three turns, 34 in five; ratio about 0.43–0.85. **Counterplay:** Climax the compound step or the 11, not the Block 6. Visual draft: [`game/art/concepts/mob-1/ember_retort_still-draft.jpg`](../../../game/art/concepts/mob-1/ember_retort_still-draft.jpg), not a lock.

**Rose-Halo Prelate (elite).** A 29-year-old senior instructor in oxblood crimson and blackened steel, framed by a narrow **broken iron ring** set with a rose-quartz gem (the ring stays with her; Boss 1 has none). Charge fills the ring with ember. No phases, no Brace: the elite is where a well-timed Climax visibly eats the whole Block 10 + Attack 6 step, and that is a success, not a bug. Co-op: HP 85 [H], the Attack 16 becomes `all` at 10 each. Drop tests: if she is beaten in under 4 turns with Attack 16 unseen in more than half of runs, HP 50 → 58 before any cycle change; if she is confused with the boss at ship size, restyle the ring before anything else.

**Dr. Verity Nightshade (elite, random).** A **40-year-old** senior alchemist-scientist, not a duelling instructor and not a Flesh-Smith. Look: [`art_bible.md`](art_bible.md) §3.10. The cobalt-violet flask is the draught, often tipped as if to drink; the amber flask is the thrown toxin. **Proposal, not canon:** Conservatory-affiliated; quiet reagent supplier to Vaelen; not a member; no Nyxara brand. Brief: [`elite_2_brief.md`](../characters/elite_2_brief.md).

**Lesson [H]:** a brew is a published multi-step telegraph. The player gets two turns to rush her down, or to cleanse, before the flask is thrown. A well-timed Climax that eats the Throw or the Draught-buffed attack is a success. A Climax that skips a Brew is wasted, the same literacy the Bell teaches for Charge. The kit *shape* (drink to self-buff, throw a DoT and a debuff, brew builds over a few turns) is decided; the amounts are **[H]**.

**Role in one line:** the tempo elite: interrupt the brew, or live with the tick.

**Hook it tests:** following-step literacy on a two-step Brew; a sticky Toxin tick that rewards a short fight; a self-buff Draught that makes the later hit larger; Weak as the thrown debuff; Climax spent on a valuable step, not on the simmer.

**HP solo [H]:** 52 (a little sturdier than the Prelate's 50, so the first brew can complete once under a reference rush; her immediate damage is lower, and the rest of the pressure is delayed in Toxin ticks).

**Cycle [H]:** Brew (1/2); Brew (2/2) + Block 8; Throw (Attack 6 + Toxin 5 for 3 turns + Weak 1 turn); Drink (Draught +4 damage for 2 of her turns + Block 8); Attack 10, published as 14 while Draught is up. The Brew steps follow §3.3: (1/2) is empty, badge "Brew (1/2). Next: Brew (2/2)"; (2/2) holds Block 8 and already shows "Next: Attack 6 + Toxin 5 (3 turns) + Weak 1". If Drink is skipped, the following Attack publishes as 10, not 14.

**Exposure [H]:** 6 + 14 immediate plus Toxin 5 × 3 ticks = 35 over a five-step cycle, ratio about 0.9 in five turns and about 1.1–1.2 if a 6–7 turn elite fight starts a second brew. Inside the elite band 1.0–1.4 when the ticks land; below it if she dies during the first brew, which is the intended rush reward.

**Allure (human elite):** she baits, she does not Brace. Climax still skips her next step and every other living enemy's. High Allure is bark and presentation only in this version.

**Co-op [H]:** HP 88 (×1.7, floored in line with §7 and the Prelate's 85 from 50). The Throw's Attack 6 and the buffed Attack 14 become `all` at 65% floored (3 and 9). Toxin 5 becomes Toxin 3 to `all` for 3 turns; Weak 1 stays 1 turn to `all`. Draught stays self, one drink. No Brace.

**Drop tests:** if the first Throw is unseen in more than half of seeded runs, HP 52 → 58 before any cycle change; if testers Climax a Brew and describe that as cancelling the Throw, revise the badge (and, if needed, show the step after next on Brew 1/2) before any stat move, then shorten the brew to a single Charge-like step; if fight-length p90 is over 8 turns or reference-deck win rate falls under 55%, lower Toxin 5 → 4 or Draught +4 → +3; if she is confused with Aster Kensington at 360×576 (both open white coats, both scientists), restyle nothing about Aster — thicken Verity's hip-vial racks, the two flasks, and the dark-green hair first; if lime-green reagent stains remain in a shipped crop, retint them before lock.

- **Visual draft:** [`game/art/concepts/elite-2/nightshade-draft.jpg`](../../../game/art/concepts/elite-2/nightshade-draft.jpg), not a lock ([`art_bible.md`](art_bible.md) §3.10). Voice: [`boss_voice_lines.md`](../boss_voice_lines.md) §8. Encounter id when data is added: `elite_verity_nightshade` (not `elite_rival_adept`). No Toxin, Draught or cleanse intent verbs in encounter JSON until they have a decision record.

### 5.1 Boss 1: Grand Arbiter Thalassa, the Iron Tide (demo boss)

- **Identity:** the Conservatory's chief examiner: a fully human-bodied, tomboyish ex-soldier with violet suckered kraken tentacles fanning from her back (the tentacles are the non-human part, not a kraken body below the waist). Charlotte's former mentor, captured and remade by the Twin Sovereigns, and Nyxara's willing favourite. Story, foil and the bond with Nyxara: [`lore_bible.md`](lore_bible.md) §6.1.
- **Presentation:** frame the fight as an exam she still runs, not a rant. Bitterness is one or two lines at the phase change. Every party hears "I only ever saw one of them". With Scarlett in the party, one bark: the contract was on this woman, and Scarlett now stands between her and Charlotte.
- **Role in one line:** the stage exam: every mob lesson in one fight, and the one fight where Climax is refused once.
- **Hook it tests:** Charge literacy, block against a telegraphed spike, Weak, two hits in one step, and spending or holding Allure around a single announced Brace.
- **Body and silhouette (draft v85c, [`game/art/concepts/boss-1/thalassa-draft.jpg`](../../../game/art/concepts/boss-1/thalassa-draft.jpg), not a lock; also [`art_bible.md`](art_bible.md) §3.6).** She also wears a cropped tactical or field jacket. Phase 1 stands tall with the fan gathered.
- **Palette:** violet and purple tentacles with a violet glow, green flame as the accent, near-black ground, **tan skin**. No blue or gold as a dominant colour.
- **Phases, appearance:** two phases. Phase 1 is the pistol: her own body and the green-flame pistol; her tattoos and brand glow purple/violet. Phase 2: her own body and a few tentacles; tattoos and brand turn to Nyxara's red, and the tentacles gain a red glow like Nyxara's tentacle arm. That red is Nyxara's trust: full freedom and the power to defeat her opponents, even Nyxara herself. Every other phase-2 change (a wider unfurl, a green-flame flare, a kraken vehicle in some form) is TBD.
- **Phase 1 cycle [H]:** Attack 8 (pistol), Block 8, Charge, Attack 16 (the green-flame shot). Badge: "Charge. Next: Attack 16".
- **Phase 2 [H], arms at 55 HP (50% of max):** Attack 8 ×2 (two tentacle strikes) with the **Brace** on this first step, Weak 1 turn (an ink-black bind across the arms), Attack 16. The shown phase-1 step still resolves on the crossing turn.
- **Turn ceiling [H]:** from turn 14 the following step becomes Attack 12 and loops, an honest enrage so stalls end.
- **Exposure [H]:** ≈ 95 over 10–12 turns, ratio ≈ 2.4.
- **Co-op [H]:** HP 187; the two Attack 16s become `all` at 10 each; Attack 8 ×2 becomes 5 ×2 to each player; Brace stays one; the ceiling stays 50%.
- **Rules support:** following step (§3.2), phases (§3.4), Brace (§3.5). No new status: the bind is Weak.
- **Later hook:** if a bind or lock status is ever added, the tentacles are its natural owner.
- **Visual drafts:** full standing figure at 5:8 (832×1344), one per phase, from the v85c master. Phase 2 must read as the same character; if a wider fan is ever drawn and testers take it for a different enemy, keep the unfurl and shrink the tentacle mass.
- **Drop tests:** fights ending before 55 HP in more than half of seeded runs raise HP by 15 and re-run; a turn ceiling firing before half HP in most seeds drops the ceiling row; Brace unseen by testers in more than 30% of runs fixes the badge before any stat moves; if Brace is still mistaken for ordinary Block after one revision, the boss becomes a phase-only placeholder.

## 6. Bosses developed for the three-stage experiments

Names, ages and HP in §6.0 are **[H]**. Live intents only (`attack`, `block`, `weak`, `charge`); no phases, Brace, new status or summons.

### 6.0 Mobs of the Gallery and the Sanctum

These pools raise the stage-1 numbers, then add the stage exam: stance reading in the Gallery, target priority in the Sanctum. Solo HP sits above the Conservatory hallway (20–34) and well under the elites (Prelate 50; Verity 52 **[H]**).

#### The Quicksilver Gallery

The lesson is the stance exam; a theme word is `TODO(owner)`. Gallery staff (the Coil-Apron Technician and the Lumen-Rail Proctor) are Conservatory exam crew. Gallery machines are exam apparatus, not Aster's fight drones.

**Palette [H], not a lock.** No stage-2 set is locked. Proposal: cold quicksilver, slate, and copper on a near-black Gallery ground. Electric blue may appear as a small charge accent and is never a cloth dominant. No orange hair, no open white lab coat as the main silhouette, no green as a glow, reagent, or power colour. Each mob has one dominant named colour of its own.

**Pivot-Post Dummy.** A faceless slate-and-pewter calibration dummy on a short rail, with a T-bar that locks in one of two pose plates — an open striking post or a closed guard plate. The plates change only when its own step resolves, never during the player's turn. Dominant colour pale pewter with dark slate. No carved face, so no age reading. **Lore:** Conservatory Gallery trainer, an earlier cousin of the Sparring Mannequin. Not one of Aster's fight drones. **Lesson [H]:** a stance flip this turn does not rewrite the shown step; the Attack 11 is already promised. **HP solo [H]:** 30. **Cycle [H]:** Attack 8, Block 7, Attack 11. **Exposure [H]:** 19 in three turns, 27 in four or five; ratio about 0.48–0.68. **Counterplay:** bank block for the published 11; Climax the 11, never the Block 7; flip only to set up the *next* published step. **Drop tests:** if testers flip during the Block step and describe the 11 as cancelled, revise the badge before any stat move; if fight-length p90 is over 6 turns, lower Attack 11 to 10; if it is confused with the Sparring Mannequin at 360×576, thicken the rail and the two pose plates.

**Capacitor Spindle.** A hollow vertical coil in an iron cage, with a copper winding and a rising charge ring. Charge shows as the ring filling with a small electric-blue accent; the badge reads "Charge. Next: Attack 14". Dominant colour burnished copper with charcoal iron. **Lore:** Gallery apparatus for overloading a subject's guard. Not a drone body, and not a summon. **Lesson [H]:** Charge is still empty at Gallery numbers. **HP solo [H]:** 33. **Cycle [H]:** Charge, Attack 14, Attack 8. **Exposure [H]:** 14 in three turns, 22 in four, 36 in five; ratio about 0.35–0.90. **Counterplay:** do not Climax the Charge; rush during the empty step, or hold Composure and block for the 14. **Drop tests:** reference-deck win rate under 75% lowers Attack 14 to 12 before any HP change; if testers still describe Charge as a hit Climax cancels, the Spindle goes, because the Bell already spent that test; if the blue ring reads as Charlotte's royal blue at ship size, keep it as a thin accent on copper, or retint the glow to pale mercury.

**Coil-Apron Technician.** A **34-year-old** Conservatory lab technician **[H]**, curvy mature proportions, warm-olive skin, dark chestnut hair in a short practical knot (not orange, not green, not twin braids). A heavy rubberized charcoal apron with oxidised-copper trim over a fitted sleeveless dark top, insulated gloves, and mid-calf work boots. The unique mass is the apron and a long volt-suture wand (not a control gauntlet, not a thigh battery, not an open white coat). Dominant colour oxidised copper. **Lore:** Conservatory exam staff on Aster's floor. She maintains the calibrators; she is not a second mad scientist and not a Flesh-Smith. **Lesson [H]:** Weak lands, then a Charge, then a 14; pick a stance on the Weak turn for the spike that follows. No `stance_table` on this row. **HP solo [H]:** 35. **Cycle [H]:** Attack 8, Weak (1 turn), Charge, Attack 14. **Exposure [H]:** 8 in three turns, 22 in four or five; ratio about 0.55–0.75 in the mob window. **Allure:** she baits, she does not Brace. Climax the 14, never the Charge. **Drop tests:** if she is confused with Aster or Verity at 360×576, restyle nothing about those two — thicken the rubber apron, lose any hint of a white coat, and keep the chestnut knot and volt-wand; if fight-length p90 is over 7 turns, move Weak to step 1 or lower Attack 14 to 12; if testers never spend a stance decision here, the Technician can be cut, leaving the Calibrator as the first stance test.

**Two-Pan Calibrator.** A wide tin-white balance on a dark post: one pan is a shield plate, the other a compact striker. The pans tip to the published row and stay there for the whole player turn. Dominant colour tin-white with charcoal fittings. No face, no age reading. **Lore:** Gallery exam apparatus, the first machine that reads the subject. A calibration balance, not a mercury mirror, and not a drone. **Lesson [H]:** the published step is a function of the stance the player ended their last turn in. Composure tips the shield; Abandon tips the striker. Flipping now changes only the next published step. One of the two exception `stance_table` mobs (§3.12). **HP solo [H]:** 36. **Cycle [H]:** Composure → Block 8; Abandon → Attack 9. The badge names the stance. **Exposure [H]:** staying in Abandon is 9 a turn (ratio 0.68–1.13 over 3–5 turns, elite at the top, as punishment). Mixed play sits around 0.45–0.70. **Counterplay:** end a turn in Composure when the next step must be Block; Climax an Attack 9, never a Block 8. **Drop tests:** a legal deck with no stance-flip cards must still have a viable route; if testers think flipping now cancels the shown step, revise the badge before any stat move; if win rate is over 90% because players turtle, raise Attack 9 to 11 or HP 36 → 40 before adding Weak to the Composure row; if it reads as the retired mercury mirror, thicken the two pans and lose any glass disc.

**Lumen-Rail Proctor.** A **47-year-old** Conservatory examiner assigned to the Gallery **[H]**, tall, curvy mature proportions, fair skin with a cool undertone, iron-grey hair in a controlled updo, smoked-glass spectacles. A long mercury-grey Gallery coat, closed, over a dark slate waistcoat and trousers; black heeled boots. The unique mass is a lumen-rail staff: a straight smoked-glass rod with a short mercury slide that ticks to the published row. Dominant colour quicksilver-grey. Not a white lab coat, not a high-necked fencing dress, not silver hair in the virtuoso cut. **Lore:** Conservatory exam staff, senior to the Technician, junior to the Grand Arbiter. She runs mid-floor stance trials. She is not Aster, not Verity, and not a Flesh-Smith. **Lesson [H]:** Aster's mapping, smaller numbers, no phases, no Brace. This is the other exception `stance_table` mob (§3.12). **HP solo [H]:** 38. **Cycle [H]:** Composure → Block 8 + Weak (1 turn); Abandon → Attack 6×2. The badge groups "6 × 2" as one action and names the stance. **Exposure [H]:** staying in Abandon is 12 a turn; the intended path flips after the first double hit, eats Weak, and returns to finish her, ratio about 0.30–0.70. **Allure:** she baits, she does not Brace. Climax the 6×2. **Drop tests:** if testers finish her and say they have already sat the stance exam, point to the missing phases, Charge-before-Abandon, Brace, and 38 HP against Aster's 95 before restyling; if that still collapses the boss, drop her table to the Calibrator's simpler rows or cut her; if she is confused with Aster at 360×576, restyle nothing about Aster — close the coat, thicken the lumen-rail, keep the iron-grey updo, and lose any goggles, drones, or orange; a no-flip deck must still have a route.

#### The Sovereign Sanctum

The stage teaches the target exam. The player arrives warned by Thalassa and the post-exam field note. The Brand-Kept Acolyte is one of Nyxara's other branded pets; the brand still binds her against rebellion; she is not the favourite and not a match for the twins. Write Sanctum attendants as willing or dutiful, not as captured portraits, and not as a declared Sovereign front. No green. Violet kraken flesh stays with Thalassa and with Nyxara's grafted arm. No shared-face twins, no bone claw as a hand, no multi-tail flogger.

**Palette [H].** Sit in the twins' family — deep crimson / oxblood and black — with one named colour of each mob's own.

**Clasp-Rib Frame.** A bone-porcelain surgical sparring frame, faceless, with an open rib-cage chassis closed by oxblood suture clasps, two hook-ended arms, and a narrow pedestal. Mature proportions, no doll styling. Dominant colour bone-ivory with oxblood clasps, distinct from the Sparring Mannequin's cracked ivory. **Lore [H]:** a practice frame from Vaelen's rooms. It is not Vaelen, not the dropped Ivory Reliquary construct body, and not a mid-fight summon. **Lesson [H]:** multi-hit and a held block at Sanctum numbers, so the later pair is not also teaching basic timing. **HP solo [H]:** 36. **Cycle [H]:** Attack 6×2, Block 9, Attack 13. **Exposure [H]:** 25 in three turns, 37 in four or five; ratio about 0.63–0.93. **Counterplay:** Climax the 13 or the whole 6×2, not the Block 9; rush during the Block step, or bank block for the 13. **Drop tests:** if the open rib cage is not the first shape named at 360×576, thicken the clasps and the hooks; if testers call it Vaelen or a broken twin, lose any silver hair-piece or claw-hand silhouette; if fight-length p90 is over 6 turns, lower Block 9 to 7, then Attack 13 to 12.

**Brand-Kept Acolyte.** A **28-year-old** branded attendant **[H]**, curvy mature proportions, warm tan skin, wine-dark hair falling loose down the back (not Nyxara's black blunt bangs, not Vaelen's silver/white). Black leather harness and a short oxblood wrap skirt, fishnet, and dark heels. A glowing **crimson** heart brand sits below the navel — Nyxara's mark, red, not violet, and not green. The unique mass is a short barbed single lash on a hip strap, not a multi-tail flogger, and not a tentacle arm. Dominant colour burgundy. **Lore:** one of Nyxara's other branded pets. The brand still binds her against rebellion. She is dutiful and sharp, not the favourite. No capture portrait. Do not spend Scarlett's client mystery on her. **Lesson [H]:** a Sanctum-sized Charge spike. **HP solo [H]:** 38. **Cycle [H]:** Attack 9, Charge, Attack 16. **Exposure [H]:** 9 in three turns, 25 in four or five; ratio about 0.23–0.85. **Allure:** she baits, she does not Brace. Climax the 16, not the Charge. **Drop tests:** if she is confused with Nyxara at ship size, restyle nothing about Nyxara — lose any feathered coat and any tentacle, keep the wine hair and the single lash, and make the crimson brand a smaller mark; if the first 16 is unseen in more than half of seeded runs, HP 38 → 42 before any cycle change; if testers read her as minor-coded, the body goes back before any number is touched.

**Suture-Lectern Usher.** A **46-year-old** sanctum registrar **[H]**, tall and broad-shouldered, deep brown skin, black hair with a narrow silver streak in a coiled bun (a streak, not Vaelen's full silver/white). A long mahogany coat with an oxblood lining, opaque high-necked dress black beneath, and a bone-inlaid lectern-pavise bound in suture thread. Dominant colour mahogany. The shield art must not imply permanent armour: the Block number lives on the badge and expires like any enemy block. **Lore [H]:** a long-serving attendant of the Sanctum, closer to Vaelen's surgical order than to Nyxara's brand-play. Not a twin, not a construct, not branded in this draft. **Lesson [H]:** enemy block still survives your turn, now in front of a 13. **HP solo [H]:** 40, the highest solo mob in this pool, still ten below the Prelate. **Cycle [H]:** Block 12, Attack 10, Weak (1 turn), Attack 13. **Exposure [H]:** 10 in three turns, 23 in four, 33 in five; ratio about 0.25–0.83. **Allure:** she baits, she does not Brace. **Drop tests:** fight length p90 over 7 turns lowers Block 12 to 9, then moves Weak to step 1; if testers already treat enemy block as solved and ignore her, she can be cut and the pair can follow the Acolyte; if she reads as the Bailiff or as Vaelen, thicken the lectern lip and lose any claw or full head of silver hair.

**The Latch Pair (Graft-Pavise Warder and Hook-Latch Retriever).** One encounter, two bodies, distinct silhouettes: a broad human beside a lean construct. They start together. Nothing is summoned. They stay independent and unlinked until the twins' mechanic is confirmed. They do not share HP, they do not hop damage, and they do not grant each other block. When one falls, the survivor continues its cycle. No extra action on a death. **Role:** the two-target hallway: kill the Weak, or kill the spike. **Layout [H]:** two standing sprites, staggered, badges not overlapping at 1280×720. If they cannot plant feet without stacking, this pair does not ship. Focus variance is a diagnostic (§6.2): no order is unwinnable.

**Graft-Pavise Warder.** A **37-year-old** sanctum guard **[H]**, tall and broad, curvy mature proportions, light-olive skin, dark auburn hair shaved on one side and tied back on the other. An oxblood graft-scarred pavise, a dark cuirass with visible suture seams over the shoulder (a repaired body, not a bone claw), heavy boots. Dominant colour oxblood. Wide rectangular silhouette. **Lore [H]:** a rebuilt attendant from Vaelen's table, kept on the door. Not branded in this draft, so the pair does not show two Nyxara marks. **HP solo [H]:** 28. **Cycle [H]:** Block 8, Weak (1 turn), Attack 5. **Allure:** she baits, she does not Brace. A Climax meant for the Retriever's 14 also skips her published step, which is correct and should be visible on both badges.

**Hook-Latch Retriever.** A lean blackened-steel construct with two long hook-latch arms and a narrow visored head, a single crimson suture thread wrapped at one wrist as a maker's mark, not a claw hand. Dominant colour blackened steel with that one crimson thread. **Lore [H]:** a recovery frame from Vaelen's rooms, built to hook a body and bring it back. It is not a drone, not a summon, and not the Clasp-Rib Frame with a second paint. **HP solo [H]:** 30. **Cycle [H]:** Attack 8, Charge, Attack 14. Badge on the Charge already reads "Charge. Next: Attack 14".

**Pair math [H], both alive, sequential (Warder then Retriever):** turn 1 deals 8; turn 2 is Weak + Charge; turn 3 deals 5 + 14 = 19. Three-turn exposure 8, five-turn 27, six-turn 46. Combined HP 58 is near Verity's 52, but a correct focus should end one body inside the mob window. A split-damage fight that lets both loop may touch the elite band; that is the punishment. **The puzzle [H]:** kill the Warder first if you want your damage intact for the construct, especially before turn 2 publishes Weak; kill the Retriever first if you would rather never see the 14 and can accept chip plus Weak from the survivor. Both orders should be winnable. Climax is strongest on the turn the 14 is published, because it also skips the Warder. **Drop tests:** fixtures for Warder-first, Retriever-first, both on the same turn, overkill, and skip while both live; if any order is unwinnable, lower Attack 14 to 12 or Warder HP 28 → 24 before adding a link; if both orders are trivial, raise Attack 14 to 16 or give the Warder Weak (2 turns); if testers cannot tell the bodies apart in one second at 1280×720, broaden the pavise and lengthen the hooks before any stat move; if testers look for a tether and ignore focus, the badges need a "no link" read — do not add a hop until the twins' mechanic is confirmed.

### 6.1 Boss 2: Aster Kensington, PhD (stage 2, The Quicksilver Gallery)

- **Identity:** an original adult woman (age `TODO(owner)`, inside 18–60), a doctor, mad scientist and engineer, a wild PhD who will do anything for knowledge. The machine boss: technology, blue electricity, ground and aerial drones. Cute-plus-hot: freckles, a big grin, a curvy figure; nothing `chibi`. Employed by the Conservatory; canon collaboration with Vaelen. Story: [`lore_bible.md`](lore_bible.md) §6.2. She replaces the retired Lady Séraphine / Quicksilver Mirror slot (§12).
- **Slot:** Boss 2, stage 2. The stance exam is the lesson. `TODO(owner): a stage theme word` ([`boss_2_brief.md`](../characters/boss_2_brief.md) §9.6).
- **Visual draft v18a:** [`game/art/concepts/boss-2/boss_2-draft.jpg`](../../../game/art/concepts/boss-2/boss_2-draft.jpg), not a lock ([`art_bible.md`](art_bible.md) §3.9, [`boss_2_brief.md`](../characters/boss_2_brief.md)). Drone design is settled.
- **Contrast:** technology, against Thalassa's living tentacles and the Twin Sovereigns' flesh-grafting.
- **Mechanic, Reflection.** Her step is a two-row function of the stance the player **ended their last turn in**, written on the badge ("Reflects: Composure"). Composure → Block 10 + Weak 1 turn. Abandon → Attack 9 ×2. Flipping stance now changes only her *next* step, and the following-step line shows both branches (§3.2). Stance is always Composure or Abandon in the rules core, so the table always has a row.
- **Phases [H]:** HP 95; ceilings at 66% and 33%. Phase 2 adds one Charge before the Abandon row's attack. Phase 3 (≤ 33%): **one Brace** on its first step. `TODO(owner): the phase-3 mass on the v18a body`, and whether §3.5 (Brace on phase 2) or this line owns the Brace.
- **Co-op:** reads the stance of the player who acted last and names them on the badge. Solo-only until the party model exists; not a demo fight.
- **Drop tests:** a legal deck with no stance-flip cards must have a viable route (sim, paired seeds); if she needs guaranteed flips, Reflection is archived and she keeps the v18a look over a fixed alternating cycle. Comprehension: five fresh readers predict which stance she is reading; 9 of 10 correct or revise once, then drop.

### 6.2 Boss 3: The Twin Sovereigns, Vaelen and Nyxara (stage 3)

- **Identity:** twin adult women, both **30**, who share a face; collectively **The Flesh-Smiths** in the lore, individually **Vaelen, the Ivory Reliquary** and **Nyxara, the Obsidian Thorn** on fight cards. Vaelen is the tall, stoic surgeon who rebuilds captives' bodies; Nyxara the playful sadist who brands them. They captured Thalassa, and the two-target lesson here is the one she failed. Story: [`lore_bible.md`](lore_bible.md) §6.3.
- **Visual drafts (not locks):** Nyxara solo v17a [`game/art/concepts/boss-3/nyxara-draft.jpg`](../../../game/art/concepts/boss-3/nyxara-draft.jpg) and the pair v3d [`game/art/concepts/boss-3/twin_sovereigns-duo-draft.jpg`](../../../game/art/concepts/boss-3/twin_sovereigns-duo-draft.jpg); Vaelen's v9c is described in [`boss_3_brief.md`](../characters/boss_3_brief.md) (image not in the repo); notes in [`art_bible.md`](art_bible.md) §3.8. **No green** (Thalassa's power colour); Vaelen's claw is a hand, not a construct body.
- **Mechanic, Sovereign Tether** (on file, not locked; [`boss_3_brief.md`](../characters/boss_3_brief.md) §9.3, §9.7). Two bodies with their own HP and cycles. While both live, damage that gets through one body's block applies **one hop** of half (floor) to the other, then that body's block; the hop never hops again. Direct and linked hits are previewed separately. When one falls, the tether breaks and the survivor arms a heavy cycle (§3.4); no extra immediate action on a death. Tether colour is TBD and not green.
- **Cycles [H]:** Vaelen HP 60: Block 8, Attack 8, Weak 1 turn. Nyxara HP 70: Attack 7 ×2, Charge, Attack 14. Combined ≈ 130, ratio ≈ 2.5.
- **Co-op:** each body tags a player; the link stays.
- **Layout:** two standing sprites at half width or staggered depth. If both cannot plant feet at 1280×720 without badges overlapping, ship a merged single sovereign and mark the true pair as placeholder.
- **Focus variance** (win-rate spread across target orders) is a diagnostic. The gate is that no focus order is unwinnable: a readable best order is a puzzle.
- **Drop tests:** one page of fixtures (source death, destination death, both, overkill, block on both, skip, survivor transition); if the hop needs a special case the badge cannot say, drop the link and keep two bodies plus survivor phase.

### 6.3 Duo bosses on higher difficulty (proposal)

The rule, pairings and open questions are in [`game_design_document.md`](../game_design_document.md) §6.

> **Proposal (not canon) — how Vaelen and Aster might fight together.**
>
> 1. Aster's drones tag or "sample" a target; Vaelen's next step spends that sample as a surgical Weak, a graft, or a heavier hit.
> 2. Aster overclocks (more electricity, more drone hits) while Vaelen holds a Block or Brace to keep the experiment standing.
> 3. When one falls, the survivor "finishes the paper": Aster dumps the remaining charge, or Vaelen switches to a heavier cycle. Machines versus the stoic surgeon should help readability.

## 7. Co-op scaling [H]

- Enemy HP ×1.7 for two players, tuned so boss time-to-kill stays within ±15% of solo.
- `all` hits each player for 65% of the solo amount, floored, multiplicity preserved ("5 ×2 to each player").
- Phase ceilings are fractions of max HP, so phases arrive in the same turn window.
- Brace is one pip in every mode; co-op gains no second skip and Allure stays the shared meter.
- No single-target intent exceeds 50% of one player's HP unless it sat on a badge for a full turn; threat is summed per target across all bodies and hits.
- Targeting by visible rule only (§3.6). If the formula misses after two adjustments, co-op numbers go per-boss by hand.

## 8. Visual direction

- **Form-factor bake-off.** Every enemy is drawn once as a full standing figure on a 5:8 canvas (832×1344 master, 360×576 ship). Three crops come from that master: standing arena sprite (BiRefNet cutout), bust in a tactical frame, tarot plate with intent badges outside the art. One form ships; the other two crops are archived with a reason. Decided by a 1280×720 grey-box with two enemies: if testers cannot tell the foes apart from silhouette alone within a second, bust-only is out; if badges hide the Charge glow, tarot is out for that tier. The owner's Grok drafts follow the same 5:8 standing rule.
- **Card traits that carry over:** near-black ground, one jewel accent, one geometric emblem behind the figure for the intent family, heavy outer ink, weapon as a second silhouette mass. **Not carried over for mobs:** midriff couture and body chains on every foe; frames baked into the sprite (the UI owns frames).
- **Body telegraphs.** Charge is a visible build on weapon or body (ember along an edge, a ring filling, the Bell's striker drawing back). A phase changes one silhouette mass and one accent, never the whole wardrobe. Badges stay; art agrees with them and is never the only telegraph.
- **Bosses** get a portrait for the fight header, one standing sprite per phase, and two portrait expressions (collected, then provoked).
- **Pipeline:** `enemy_sprite` and `character_card` ComfyUI workflows for drafts; human and hybrid drafts use the `character_clean.v1` adult-only negatives.

## 9. Evidence and keep/drop

Three gates, in order; a bot win rate never proves comprehension.

1. **Correctness:** headless fixtures per mechanic (follow line equals the next step; phase crossing keeps the shown step; a skipped boundary step still advances the phase; Brace absorbs one skip while the other enemy logs `IntentSkipped`; stance snapshot; link hop ordering). Zero failures to promote.
2. **Comprehension:** five fresh readers predict two critical turns after one explanation; 9 of 10 correct on target, hit count and skip. One revision, then the confusing feature is dropped.
3. **Balance:** 1,000+ paired seeds per mode, deck and policy on the RP-30E harness, with holdout seeds. Metric pack per trial: win rate and HP lost; fight-length p50/p90 against the tier band; skip value (share of enemy steps eaten by Climax, and how many were big steps; target under 50% on a braced boss); danger density (max unmitigated damage one enemy phase can deal, summed per target); focus variance (diagnostic); Weak uptime and block efficiency; telegraph fidelity asserted by construction. Numbers enter the bible only with their metric row.
4. **Search:** each new enemy is tuned by coordinate descent (HP, amounts, order) against the reference deck inside the §4 bands; report the feasible region, not one point. Re-run on every card balance patch.

Pre-register draft version, deck, policy, seeds, player count and pass criteria before a trial. One revision before a failing feature goes to §12.

## 10. Build order (Phase B)

1. Following-step line (`follow_kind`, `follow_amount`, `follow_times` on `EnemyState`, copied to the bridge) with a Charge-then-Attack fixture.
2. Encounter rows for the Bell and the Bailiff on today's vocabulary; rename E1–E3 in data and prompts.
3. Kimi's metric pack over the existing replay log, then the first sims of the stage-1 mobs and the elite.
4. Phases and Brace (decision record, parser, bridge, fixtures), then Boss 1's rows and the turn ceiling.
5. Boss 1 visual drafts: standing master per phase, three crops, the bake-off.
6. Target tag with `player` as the only legal value; the stance table, including the dual-branch following-step preview (§3.2); the link. Bosses 2 and 3 as solo experiments. Hallway rows for the §6.0 pools can follow once stage 1's mobs have fixtures.
7. Rest node and reward values with the run-structure document.

Record hours for Boss 1 and reset the §2 budget from them, as `ROSTER-COOP-001` does for characters.

## 11. Data and tooling

- **Encounter JSON fields**, named as in the rules: `phases[]` (`hp_ceiling` or `turn_ceiling`, `intent_cycle`, `brace`), `target` on each intent action, `link_id` / `link_num` / `link_den` on linked bodies, `stance_table` for Aster and the two exception mobs (§3.12), `turns` on every `weak`. Each field lands with a decision record and fixtures, after the week-3 prototypes.
- **Validator** rejects: a `target` other than `player` until the party model exists; `phases` on a non-boss; `brace` on more than one step; `weak` without `turns`; `stance_table` on any id other than Aster and the two exception mobs (§3.12); any enemy id or asset name that matches §12.
- **Cheap prototype path:** data row first, grey-box with badges, sim, then a sprite. No art before a row has passed gate 1.
- **Drop mechanism:** §12 is the only place a dropped idea lives. A test asserts that no encounter id, prompt id or asset name in the repo matches an archived id.

## 12. Dropped (do not carry forward)

| Dropped | Reason |
| --- | --- |
| Boss 1 as pure human (Vespera) or pure construct (Rose-Iron Censer / Ash Warden body) | owner chose a woman-and-kraken hybrid; the name Vespera clashed with Vaelen's initial |
| Brace once per phase; Brace on every step of a final phase | one Brace per fight; a phase that ignores Climax tests nothing |
| Cursor's Charge Meter pierce on Boss 1 | double-counts with Charge and Brace |
| Reflection that rewrites the shown step the instant stance flips | breaks the intent promise; snapshot at publication kept |
| Targeting by highest Allure or Command | Allure is a shared duel meter; no per-player rank exists |
| Second Cut (two Attack steps on the Dancer shell) | same shell, invisible difference; the Bell already teaches two steps |
| Mannequin and Bell as one shell with a glow variant | variants that differ by a glow are not read; two bodies instead |
| Focus variance ≤ 15 pp as a gate | a readable best order is a puzzle; kept as a diagnostic |
| Summons | no telegraph turn, index rule or Climax rule; deferred by grok-12 |
| Boss 2 as the Quicksilver Mirror: silver hair, glass rapier, levitating mercury mirror, opaque silver-and-amethyst fencing dress, mirror-crack phase silhouette, the epithet "the Quicksilver Mirror", the stated age 30 | replaced by Aster (v18a); the slot and Reflection rules stay |
| Boss 3 Vaelen as a bone-porcelain and oxidised-bronze construct (Ivory Reliquary body); Nyxara in dark emerald and obsidian velvet with twin whip-swords; an emerald-amber tether line; the stated age 31 | replaced by two adult women who share a face, no green (v9c / v17a / v3d). The epithets, the collective name and the Tether mechanic stay |
| A mantle on Thalassa as the foil costume, "the uniform of the living who left her" | v85c gives her a cropped tactical or field jacket |
| Three separate illustrations per enemy for the form factors | one master, three crops |

## 13. Open items

1. Rest-node heal, reward values, artifacts and potions: draft in [`run_structure.md`](../run_structure.md); numbers **[H]**.
2. Character 2's kit against every boss; each hook test is Charlotte-only until then ([`character_2_brief.md`](../characters/character_2_brief.md)).
3. Party model (`ROSTER-COOP-001`): until it exists, Boss 2 and Boss 3 are solo experiments and `target` accepts only `player`.
4. Form factor: decided by the bake-off (§8).
5. Boss 1: every phase-2 appearance change beyond the red glow (§5.1, **Phases, appearance**); tentacle light (violet glow vs violet-flaming; proposals in [`lore_bible.md`](lore_bible.md) §11.3).
6. Dr. Verity Nightshade: HP and cycle amounts, Toxin, Draught and cleanse, the lime-green retint, her Conservatory / Vaelen lore, and how a later-stage roll is made ([`run_structure.md`](../run_structure.md) §3). A validator fixture should reject `phases` and `brace` on her.
7. Boss 2: phase-3 silhouette on v18a; which line owns the one Brace (§3.5 or §6.1); the Gallery theme word ([`lore_bible.md`](lore_bible.md) §11.2).
8. Duo bosses: stages, tiers, pacing, synergy, rewards, readability ([`game_design_document.md`](../game_design_document.md) §6).
9. Twins: lock the Sovereign Tether and [H] cycles; tether colour (not green). Card rewards and music for all bosses.
10. Stage 2 and 3 mobs (§6.0): names, the five human ages, every HP and cycle amount, the Gallery palette. A soft link on the Latch Pair waits for the twins' mechanic.
