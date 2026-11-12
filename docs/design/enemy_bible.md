# Enemy Bible: Project Rogue Play

> **Status:** v1.1, 2026-11-12. v1.0 (2026-11-10) is the owner-approved roster and rules from round RP-37 (`docs/archive/enemies-SHARED-REPORT.md`). This file replaces the draft `enemy_design.md`. Numbers marked **[H]** are hypotheses from arithmetic on the current data; the simulator and the first human playtest own them. Nothing here is in game data yet.
> **v1.1 (owner, 2026-11-12):** the game is Steam-only. Suggestive and explicit content is part of the base game and may affect gameplay where it serves the Allure hooks. Humanoid enemies are clearly adult, aged 21–35. Boss 1's body, silhouette, palette and tier follow approved design draft v85c. Phase 2's wider tentacle unfurl and flame flare is an open item for the owner. Story, foil, mechanics and numbers stay.
> **Thalassa and Nyxara (owner, 2026-11-12):** relationship lore in §5.1 and §6.2. She defeated Vaelen, was branded by Nyxara, and stays by devotion. Phase 1 tattoos and brand glow purple/violet. Phase 2 they turn red, the same red as Nyxara's, and her tentacles gain a red glow like Nyxara's tentacle arm. That red is Nyxara's trust: full freedom and the power to defeat her opponents. Other phase-2 appearance is TBD. No numbers and no fight rules.
> **Boss 2 (owner, 2026-11-12):** **Aster Kensington, PhD** is this slot (Boss 2, stage 2, The Quicksilver Gallery). Short form Aster. She was formerly the Lady Séraphine slot. She is a doctor. The silver-haired mirror virtuoso and that personality are replaced by the machine-boss draft v18a: a mad scientist and engineer, cute-plus-hot, blue electricity, ground and aerial drones. Reflection, the phase ceilings, and the [H] numbers stay. The mirror picture does not. A stage may have more than one elite. A second stage elite, **Dr. Verity Nightshade**, is planned alongside the Rose-Halo Prelate. Design in progress. No image yet.
> **What this is:** the enemy equivalent of `character_1_brief.md` and `card_authoring.md`. It fixes who the enemies are, what each one teaches, the rules they all follow, how they look, how they are tested, and what was dropped so it is not carried forward.
> **How to change it:** propose in the shared report, test against §9, then edit here with a changelog bullet. Dropped ideas go to §12 and never into data, prompts or art.

## 1. World and tone

**Stage 1: The Iron Conservatory.** A nocturnal duelling academy and velvet salon where officers and courtesan-fencers test poise under pressure against each other and against clockwork sparring constructs. That is why faceless automata and adult duellists share a room. The three-stage arc, for later experiments: **The Iron Conservatory** (form, Charge, block discipline), **The Quicksilver Gallery** (stance reading), **The Sovereign Sanctum** (two targets, linked authority). The old "vanity" word on the Gallery was the mirror personality. That personality is replaced (§6.1).

**Palette of stage 1:** ash rose, cold iron, ember amber on a near-black ground. Every stage-1 enemy uses that family with one dominant named colour of its own. Royal blue, navy and gold are Charlotte's and are never an enemy's dominant colour.

**Allure in enemies is poise pressure.** Constructs ignore Allure and teach pure arithmetic. Human elites and bosses treat Allure, stance and Strain as duelling tempo: they bait, brace and read. Phase changes show as posture and one opened silhouette mass (tentacles unfurling, a halo lit, a machine mass on Boss 2). Boss 2's old mirror-crack read is replaced (§6.1). The new phase mass is still open. That mass may change coverage when the change serves the Allure hook.

**Adults only, Steam base game.** The game is Steam-only. Suggestive and explicit content is part of the base game and may affect gameplay where it serves the Allure and gameplay hooks. Constructs and other assets with no adult content carry the neutral T0 tag, which is a manifest tag and not a cut of the game (ROADMAP D8). Every humanoid or part-human enemy is a clearly adult character (21–35 by design, mature proportions, 1:7.5–1:8 head-to-body). No minor-coded traits, no school settings, no `chibi`, and the minor-related negative prompts stay as they are. Tentacle and bind imagery (Boss 1) is a combat threat in that same base game, and suggestive or explicit contact is allowed where it serves the Allure hook.

## 2. Run structure and economy

- **Full game:** three stages, each ending in a boss. **Demo:** one full stage with its boss (ROADMAP D7). All three bosses are developed so the three-stage loop can be tested; a boss that fails §9 is dropped to placeholder.
- **Stage 1 order:** Sparring Mannequin → Chime-Heart Bell → Verdigris Sabreur → Scissor-Glaive Dancer → Cord-Bound Bailiff, with an optional branch to the Rose-Halo Prelate (elite) → **Boss 1**. Encounters may pair two mobs once two bodies fit the 1–3 layout with distinct silhouettes (a construct beside a human, never two of the same shape).
- **Elites (owner, 2026-11-12):** a stage may have more than one elite. Alongside the Rose-Halo Prelate, a second stage elite is planned: **Dr. Verity Nightshade**, a green-haired alchemist-scientist. Design in progress. No image yet. Her cycle, lesson, and place in the stage order are not assigned (§5.0).
- **Recovery (owner, 2026-11-10):** rest stops are a staple of the genre and the stage has them. **One rest node per stage heals one third of max HP [H].** Reward nodes give cards as planned. Some characters will have abilities or cards that heal or protect, and run objects (artifacts, potions) give further help; those systems are not designed here and are open items for the run-structure document. Kimi's projection (stage exposure ≈ 5.4× player HP against ≈ 58% bot mitigation) is why recovery exists; the first human playtest overrides the projection.
- **Co-op** runs the same stage with the §7 scaling. Every enemy must work solo.

## 3. Rules every enemy follows

1. **The intent is a promise.** The step shown during the player's turn is the step that resolves. Nothing that happens during the player's turn may rewrite it: not an HP threshold, not a stance flip, not a card. Changes take effect on the next published step.
2. **Publish the following step.** The snapshot shows the step that resolves this turn and the one after it ("Charge. Next: Attack 16"). Computed from the cycle, never authored by hand.
3. **Charge is an empty step.** Skipping it with Climax consumes nothing of value; the hit is the next step and still comes. The Bell exists to teach this.
4. **Phases.** A boss has an ordered list of phases, each with an HP ceiling (a fraction of max HP) or a turn ceiling, and its own cycle. When a hit crosses the ceiling the phase *arms*: the shown step still resolves, a phase badge appears, the following-step line already shows the new cycle. HP at 0 arms nothing.
5. **Brace, once per fight.** A boss owns one Brace. It sits on the first step of phase 2, is visible from the moment the phase arms, and is spent when that step resolves or when it absorbs a Climax skip. While Braced, Climax still fires, Allure still drops, every other living enemy still skips; only the braced step resolves. Brace never refreshes, never scales with player count, and never appears on mobs or elites.
6. **Targets.** Each intent action carries `target`. The only legal value today is `player`. When a player list exists: `all`, `lowest_hp`, and alternation by player index. Never random. Never ranked by Allure, which is a shared duel meter (rules-v0 §7 item 15).
7. **Weak** is always −25% outgoing damage for a stated number of the target's turns (rules-v0 §8). Enemy data states turns, 1 or 2; no other amount.
8. **Multi-hit** is one action with `times`; a skip eats the whole step, including a compound Block + Attack.
9. **Enemy block** is set on the enemy's turn and survives the player's next turn (Q21). The Bailiff teaches it.
10. **No summons.** Nothing adds a body mid-fight until phases, Brace, the stance table and the link all have fixtures, and then only with a telegraph turn, an index rule and a Climax rule written first.
11. **Everything is deterministic and data-driven:** pure `step(state, action)` over seeded streams, replay events for phase arm, brace spend, link damage and target choice.

## 4. Roster

| Slot | Name | Body | HP solo [H] | Cycle [H] | Teaches |
| --- | --- | --- | --- | --- | --- |
| Mob | **Sparring Mannequin** (was E1) | construct | 22 | Attack 6, Attack 8, Block 5 | attack / block timing |
| Mob | **Chime-Heart Bell** | construct | 26 | Charge, Attack 11, Block 6 | Charge is empty; the hit is next |
| Mob | **Verdigris Sabreur** (was E2) | adult human | 28 | Attack 7, Weak (1 turn), Attack 10 | Weak |
| Mob | **Scissor-Glaive Dancer** (was E3) | construct | 30 | Attack 5×2, Block 8, Attack 12 | two hits in one step |
| Mob | **Cord-Bound Bailiff** | adult human | 32 | Block 10, Attack 8, Weak (1 turn) | enemy block survives your turn |
| Elite | **Rose-Halo Prelate** (was Rival Adept) | adult human | 50 | Attack 9, Block 10 + Attack 6, Charge, Attack 16 | compound step and Charge, the mob lessons in one cycle |
| Boss 1 (demo) | **Grand Arbiter Thalassa, the Iron Tide** | adult woman, tentacles from the back | 110 | §5.1 | every lesson at once; one limited Climax |
| Boss 2 (experiment) | **Aster Kensington, PhD** (was Lady Séraphine) | adult woman, ground and aerial drones | 95 | §6.1 | stance exam |
| Boss 3 (experiment) | **The Twin Sovereigns: Vaelen and Nyxara** | construct and adult woman | 60 + 70 | §6.2 | target exam, co-op exam |

Human / non-human: mobs 2/3, elite human, bosses woman with back tentacles / woman with drones / construct-plus-human.

**Aster Kensington, PhD** on the Boss 2 row was formerly the Lady Séraphine slot. Short form Aster. The epithet "the Quicksilver Mirror" is retired with the old look (§6.1, §12). The second stage elite, Dr. Verity Nightshade, is not a roster row yet (§5.0).

Pressure bands [H] (unmitigated exposure ÷ player HP 40): mob 0.5–0.9, elite 1.0–1.4, boss 2.2–3.0. Fight length targets: mob 3–5 turns, elite 5–7, boss 8–12. Bot win-rate bands against the reference deck [H]: mob 75–90%, elite 55–75%, boss 40–60%. These are tuning hypotheses, not rejection gates (§9).

## 5. Stage 1 entries

### 5.0 Mobs and elites

**Sparring Mannequin.** Faceless wrought-iron and cracked-porcelain fencing dummy: T-bar peg shoulders, narrow pedestal base, blank visor. Dominant colour cracked ivory with dark iron. No carved face, so no age reading. Drop test: if testers call it a toy or ignore its block lesson, replace with a shield-rack construct.

**Chime-Heart Bell.** A hollow bronze bell hung in an iron frame, wider than its post, with an amber striker. Charge shows as the bell glowing ember and the striker drawing back; the badge reads "Charge. Next: Attack 11". Dominant colour charcoal iron with ember bronze. Drop tests: reference-deck win rate under 75% lowers Attack 11 to 9; if testers still describe Charge as "a hit Climax cancels" after the follow line is shown, the lesson is failing and the Bell goes.

**Verdigris Sabreur.** A 27-year-old duellist in a verdigris tailored waistcoat, charcoal breeches and a heavy brass parrying gauntlet, hooked disarming sabre, dark auburn hair tied back. S-curve fencing stance; the raised gauntlet is the unique mass. Weak is a wrist-bind and a mocking salute. Drop test: beside Charlotte at 360×576, if hue reads too close, shift the cloth to burgundy-plum.

**Scissor-Glaive Dancer.** One porcelain-and-carmine automaton with two interlocking scissor-glaive arms raised in an X above the shoulders and a rotating janus mask; mature proportions, no doll styling. Dominant colour burnt carmine with gunmetal and bone porcelain. The badge groups "5 × 2" as one action. Drop test: if the X is not the first shape named at ship size, thicken the blades.

**Cord-Bound Bailiff.** A 31-year-old salon enforcer, tall and broad-shouldered, behind an iron-rimmed upholstered pavise shield, thick braided ash-rose velvet barrier ropes looped over the shoulders, opaque corset-cuirass. Wide rectangular silhouette. The shield art must not imply permanent armour: the Block number lives on the badge and expires like any enemy block. Drop tests: fight length p90 over 6 turns lowers Block 10 to 8, then moves Weak to step 1; if testers already learn block retention from the Mannequin, the Bailiff is cut and the mob pool is four.

**Rose-Halo Prelate (elite).** A 29-year-old senior instructor in oxblood crimson and blackened steel, framed by a narrow **broken iron ring** set with a rose-quartz gem (the ring stays with her; Boss 1 has none). Charge fills the ring with ember. No phases, no Brace: the elite is where a well-timed Climax visibly eats the whole Block 10 + Attack 6 step, and that is a success, not a bug. Co-op: HP 85 [H], the Attack 16 becomes `all` at 10 each. Drop tests: if she is beaten in under 4 turns with Attack 16 unseen in more than half of runs, HP 50 → 58 before any cycle change; if she is confused with the boss at ship size, restyle the ring before anything else.

**Dr. Verity Nightshade (elite, planned).** Owner, 2026-11-12. A second stage elite, planned alongside the Rose-Halo Prelate. A green-haired alchemist-scientist. Design in progress. No image yet. No HP, cycle, lesson, age, or encounter-order slot is assigned. The stage-1 order above still names only the Prelate.

- **Visual draft (2026-11-12):** [`game/art/concepts/nightshade/nightshade-draft.jpg`](../../game/art/concepts/nightshade/nightshade-draft.jpg).

### 5.1 Boss 1: Grand Arbiter Thalassa, the Iron Tide (demo boss)

- **Identity (owner, 2026-11-10; body revised 2026-11-12):** the Conservatory's chief examiner, a fully human-bodied adult woman and tomboyish ex-soldier, with violet suckered kraken tentacles fanning from her back. The tentacles are a staple of ecchi anime and make her the game's first clearly non-human-but-human boss. Working name **Thalassa** (Greek, the sea; first letter T, distinct from Aster Kensington, Vaelen and Nyxara). Aster was formerly Séraphine. Alternatives if the owner prefers: Ondine, Calypso, Morwenna.
- **Visual draft (2026-11-11, adopted in v1.1):** [`game/art/concepts/thalassa/thalassa-draft.jpg`](../../game/art/concepts/thalassa/thalassa-draft.jpg) (owner-approved conversation sketch v85c; the standing body in this section follows it; phase 2's exact read is an open item). Written description also in [`art_bible.md`](art_bible.md) §3.6.
- **Story (owner, 2026-11-10):** Thalassa was **Charlotte's mentor and teammate**. On the mission before the game starts she saved Charlotte, and the team, not knowing she was alive, left her for dead. The enemy captured her and remade her into the hybrid she is now, and the perceived betrayal turned her against the team. She is the teammate Scarlett was contracted to kill and the empty seat Scarlett fills (`character_2_brief.md` §2). She comes back, as the stage-1 boss. **Who took her (owner):** the Twin Sovereigns (§6.2). She thought she was fighting one enemy, beat that one, and was struck from behind by the other; she fell, or so it seemed. She lost to the exact thing stage 3 teaches, two targets with linked authority, and she is the first voice in the game to hint at it ("I only ever saw one of them"). Who placed Scarlett's contract is open: the owner has not decided whether the client is a recurring character or a one-off plot device, so the client stays unnamed in every bark until then. Why she did not return to that squad, and what she is to Nyxara, is **Thalassa and Nyxara** below.

#### Thalassa and Nyxara

- **Lore (owner, 2026-11-12).** Design lore only. No numbers and no fight rules. The body, palette, and silhouette lines in this entry are not rewritten. The 2026-11-10 story and the foil stay. This is the bond those lines did not yet name. The same account is in §6.2, [`boss_1_brief.md`](boss_1_brief.md) §9.8, and [`boss_3_brief.md`](boss_3_brief.md) §9.8.
- **The officer, and Vaelen.** Thalassa was a military officer, loyal to the death to her old squad. She is the ex-soldier, and Charlotte's mentor, in the story above. She defeated Nyxara's sister Vaelen. No one had ever done that. The story's "she beat one" is Vaelen. Wounded, struck from behind by the other twin, she was captured. That other twin is Nyxara.
- **The tentacles and the brand.** The twins gave her the tentacles. Nyxara branded her. The brand reads "Master NYX", Nyxara's glowing heart brand, the mark already described on the body. On her other pets the brand binds them so they cannot rebel against her.
- **Why she stayed.** Nyxara saw that Thalassa was strong enough to become her most powerful pet. While she tended the wounds she treated Thalassa with extraordinary care, and she showed Thalassa that she would be loyal to her. In Thalassa's view her old squad had never given her that loyalty. The team left her not knowing she was alive. The grievance in the foil is that reading, and the betrayal did not happen as she believes. It is not why she stayed. Once she had recovered she did not go back to them. She had come to feel an extreme affection and loyalty toward Nyxara, and she wanted to remain with her. She is willing and devoted. Write her as someone who stays because she wants to. Do not write the bond as coercion, or her as dragged, broken, or fighting the brand.

##### Thalassa's Reward

Both women are adults. Thalassa is eager, willing, and devoted. The nights below are hers to want.

After every mission Thalassa completed, Nyxara took her down to a candlelit dungeon to play, and called that night her reward. At first Thalassa refused anything sexual. She had lived her whole life as a full-time military officer, buttoned-up and repressed, and she had never allowed herself pleasure. One night she saw Nyxara at that same kind of play with another of her pets. The curiosity would not leave her, so she asked to try one night of light BDSM play, and Nyxara agreed. It undid her. A life of holding herself in made the release feel like the first time she could express herself fully, and she loved leaving her pleasure entirely in the hands of someone as experienced as Nyxara. One night became every night she earned. She quickly grew addicted to defeating Nyxara's enemies, because the prize she wanted was another night with her, and she went to those nights eagerly. After many nights of fighting and of that play together, Thalassa became Nyxara's favorite, in battle and in the dungeon. She endured far more of it than any other pet, and she enjoyed it. Nyxara came to see her as the perfect sex pet as well, and played with her more and more, giving less of those nights to the others.

Part 2 is the night Thalassa gives that pleasure back. Until then she was Nyxara's sex pet, even as the favourite. Nyxara was experienced at giving pleasure, and she had never liked anyone touching her. Thalassa was the first she allowed to. Both women are adults, and the touch is wanted on both sides. The repression Thalassa had just set down comes back the other way: Nyxara becomes deeply addicted to Thalassa's touch. From that night she desires Thalassa, and Thalassa's body, every night, whether or not a reward is owed. That night is the true beginning of Nyxara seeing her as a love interest.

Approved scene illustrations, stored as provided. Not locks.

- **Part 1.** Nyxara rewarding Thalassa in the dungeon: [`game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-1.jpg`](../../game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-1.jpg).
- **Part 2.** Thalassa gives back, because she wants to give pleasure too, not only receive it: [`game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-2.jpg`](../../game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-2.jpg).

- **The red glow.** The look of the two phases is not fully decided (**Phases, appearance** below). One change is confirmed. In phase 1 her tattoos and her brand glow purple/violet. In phase 2 they turn red, the same red as Nyxara's, and her tentacles gain a red glow similar to Nyxara's tentacle arm. That red is Nyxara's trust. She is granting Thalassa full freedom and the power to defeat her opponents, even the freedom to kill Nyxara herself. The bind on Nyxara's other pets stays. On Thalassa it does not. She remains willing and devoted. Every other phase-2 appearance change is TBD. The body bullet still names a violet scales tattoo and a pink heart on the v85c sheet. That sheet is not rewritten here. It reads as the phase-1 glow.
- **A match for the twins.** Over time she grows into a powerful opponent in her own right, a match for the twins. That is why she is a boss, and not a kept trophy of the stage-3 pair. Nyxara comes to feel true affection for her. Thalassa is the greatest and most loyal of anyone Nyxara has ever branded, and the two of them share a bond Nyxara does not give the others she has marked. Nyxara is incredibly rough with pets who betray her, and surprisingly gentle with those who stay loyal. Thalassa is the loyal one.

- **Foil to Charlotte (owner direction).** The examiner is the woman who taught Charlotte the line she holds. Everything the fight tests, Charlotte learned from her, which is why "every lesson at once" is personal. Charlotte's danger brought out a second self she is afraid of; Thalassa's danger had a second self forced on her, and she is not afraid of it. Charlotte carries guilt for a wound she did not cause; Thalassa carries a grievance for a betrayal that never happened. The cap on Charlotte's head is a promise kept to the dead; the mantle on Thalassa's shoulders is the uniform of the living who left her. Keep the fight framed as an exam she still runs, not a rant: the examiner's bearing is the foil, and the bitterness is one or two lines at the phase change. With Scarlett in the party, one bark: the contract was on this woman, and Scarlett now stands between her and Charlotte. The second self in that contrast is the remaking. Her bond with Nyxara is willing (**Thalassa and Nyxara** above).
- **Role in one line:** the stage exam: every mob lesson in one fight, and the one fight where Climax is refused once.
- **Hook it tests:** Charge literacy, block against a telegraphed spike, Weak, two hits in one step, and spending or holding Allure around a single announced Brace.
- **Body and silhouette (v85c).** Fully human-bodied, tomboyish ex-soldier. A modest number of violet suckered kraken tentacles fan from her back. She stays confident and in control of them. The tentacles act as her bust cups and as full-coverage panties. Tongue tendrils sit at her mouth. She wears small dogtags on a neck chain, a neck heart mark, black combat boots and fingerless gloves, and holds a raised pistol wreathed in green flame. A violet scales-of-justice tattoo under the collarbone is the Arbiter mark. Below the navel the text reads "Master NYX" with a pink heart. Phase 1 on this sheet: tall and in control, the tentacle fan gathered at that modest width. The standing figure is approved design draft v85c. How the two phases differ, beyond the confirmed glow below, is TBD.
- **Palette:** violet and purple tentacles with a violet glow, green flame as the accent, dark skin, near-black ground. No blue and no gold as a dominant colour. The phase-2 red is the confirmed exception (**Phases, appearance**).
- **Phases, appearance (owner, 2026-11-12).** The visual change from phase 1 to phase 2 is not fully decided. One change is confirmed. In phase 1 her tattoos and her brand glow purple/violet. In phase 2 they turn red, the same red as Nyxara's, and her tentacles gain a red glow similar to Nyxara's tentacle arm. In the world, that red is Nyxara granting Thalassa full freedom and the power to defeat her opponents. It is the same trust as **The red glow** above. She stays willing and devoted. Every other phase-2 appearance change is TBD, including a wider tentacle unfurl and a green-flame flare. v85c stays the standing-body draft.
- **Phase 1 cycle [H]:** Attack 8 (pistol), Block 8, Charge, Attack 16 (the green-flame shot). The Charge telegraphs the 16; the badge reads "Charge. Next: Attack 16".
- **Phase 2 [H], arms at 55 HP (50% of max):** Attack 8 ×2 (two tentacle strikes) with the **Brace** on this first step, Weak 1 turn (an ink-black bind across the arms), Attack 16. The shown phase-1 step still resolves on the crossing turn.
- **Turn ceiling [H]:** from turn 14 the following step becomes Attack 12 and loops, an honest enrage so stalls end.
- **Exposure [H]:** ≈ 95 over 10–12 turns, ratio ≈ 2.4.
- **Co-op [H]:** HP 187; the two Attack 16s become `all` at 10 each; Attack 8 ×2 becomes 5 ×2 to each player; Brace stays one; the ceiling stays 50%.
- **Rules support:** following step (§3.2), phases (§3.4), Brace (§3.5). No new status: the bind is Weak.
- **Later hook:** if a bind or lock status is ever added (the `enemy_design` draft listed one for Charlotte's Arc Whip), the tentacles are its natural owner. Not in this version.
- **Visual drafts:** full standing figure at 5:8 (832×1344), one per phase, from the v85c master. Phase 2 must still read as the same character. The confirmed phase change is the red glow (**Phases, appearance**). Every other phase-2 appearance change is TBD, including a wider unfurl and a green-flame flare. If a wider fan is ever drawn and testers take it for a different enemy, keep the unfurl and shrink the tentacle mass.
- **Drop tests:** fights ending before 55 HP in more than half of seeded runs raise HP by 15 and re-run; turn ceiling firing before half HP in most seeds drops the ceiling row; Brace unseen by testers in more than 30% of runs fixes the badge before any stat moves; if Brace is still mistaken for ordinary Block after one revision, the boss becomes a phase-only placeholder.
- **Tier:** Steam base game. Suggestive and explicit content is allowed where it serves the Allure and gameplay hooks. v85c is the approved design draft for the standing figure.

## 6. Bosses developed for the three-stage experiments

### 6.1 Boss 2: Aster Kensington, PhD (stage 2, The Quicksilver Gallery)

- **Name (owner, 2026-11-12):** **Aster Kensington, PhD**. Full name Aster Kensington. She is a doctor. Short form Aster. She was formerly the Lady Séraphine slot. That working name is retired. The epithet "the Quicksilver Mirror" is retired with the old appearance.
- **Identity (owner, 2026-11-12):** Boss 2, the stage-2 experiment. An original adult woman, a doctor, a mad scientist and engineer, the machine boss. She fights with technology. Blue electricity. Ground drones and aerial drones. Cute-plus-hot: freckles and a big grin, plus a curvy figure. Cute is welcome. Nothing `chibi`, and nothing that could appeal to children. She must clearly read as adult. This replaces the silver-haired glass-rapier virtuoso, the levitating mercury mirror, the opaque silver-and-amethyst fencing dress, and that personality. The old sentence's age of 30 is not carried forward. Age stays inside 21–35. `TODO(owner): a single age.`
- **Slot:** stage 2, **The Quicksilver Gallery**. Boss number 2. The stance exam stays the lesson. The stage name stays.
- **Visual draft (2026-11-12):** [`game/art/concepts/boss-2/boss_2-draft.jpg`](../../game/art/concepts/boss-2/boss_2-draft.jpg) (owner-approved conversation sketch v18a). Design draft, not a final lock. Written notes in [`art_bible.md`](art_bible.md) §3.9 and [`boss_2_brief.md`](boss_2_brief.md). v18a is full-body: orange hair in twin braids, freckles, blue eyes, a big confident grin, lab goggles pushed up on the forehead, an open white lab coat slipped off the shoulders, red combat boots, denim cutoff shorts with an open fly over fishnet, a control gauntlet crackling with blue electricity, a battery cell on the thigh with a coiled cable, a small yellow high-voltage warning triangle sticker on her upper left breast, X-tape on the chest, and the drones. Ground and aerial. The drone design is settled. Lineage: v15e, then v16b (goggles and the thigh battery), then v17a (coat off the shoulders), then v18a (the sticker). A shorter micro-denim was explored and not adopted.
- **Contrast:** technology, against Thalassa's living kraken tentacles (§5.1) and the Twin Sovereigns' flesh-grafting (§6.2).
- **Mechanic, Reflection (owner: option B).** Her step is a two-row function of the stance the player **ended their last turn in**, read when the intent is published and written on the badge ("Reflects: Composure"). Composure → Block 10 + Weak 1 turn. Abandon → Attack 9 ×2. The shown step never moves during the player's turn; flipping stance now changes her *next* published step. Stance is always Composure or Abandon in the rules core, so the table always has a row. The badge is not a mercury mirror. That prop is the old look.
- **Phases [H]:** HP 95; ceilings at 66% and 33%. Phase 2 adds one Charge before the Abandon row's attack. Phase 3 (≤ 33%): **one Brace** on its first step (§3.5), not on every step. The shattered mirror and the orbiting crown of glass blades are the old phase-3 picture and are replaced. `TODO(owner): the phase-3 mass on the v18a body.` §3.5 also says the one Brace sits on the first step of phase 2. Which sentence owns the Brace step is unchanged by this rewrite and stays for the owner.
- **Co-op:** reads the stance of the player who acted last and names them on the badge. Solo-only until the party model exists; not a demo fight.
- **Drop tests:** a legal deck with no stance-flip cards must have a viable route (sim, paired seeds); if she needs guaranteed flips, Reflection is archived and she keeps the v18a look over a fixed alternating cycle. Comprehension screen: five fresh readers predict which stance she is reading; 9 of 10 correct or revise once, then drop.

### 6.2 Boss 3: The Twin Sovereigns, Vaelen and Nyxara (stage 3)

- **Identity:** **Vaelen, the Ivory Reliquary**, a wide blocky construct of carved bone-porcelain and oxidised bronze that shields and anchors; **Nyxara, the Obsidian Thorn**, a slender 31-year-old sovereign in dark emerald and obsidian velvet with twin whip-swords. Extreme shape contrast, left and right, joined by an emerald-amber tether line.
- **Visual drafts (2026-11-12):** Nyxara solo [`game/art/concepts/twin-sovereigns/nyxara-draft.jpg`](../../game/art/concepts/twin-sovereigns/nyxara-draft.jpg) (owner-approved conversation sketch v17a) and the pair [`game/art/concepts/twin-sovereigns/twin_sovereigns-duo-draft.jpg`](../../game/art/concepts/twin-sovereigns/twin_sovereigns-duo-draft.jpg) (owner-approved conversation sketch v3d). Design drafts, not final locks. Written notes in [`art_bible.md`](art_bible.md) §3.8 and [`boss_3_brief.md`](boss_3_brief.md). Vaelen's approved v9c look is described in the brief; that solo image is not in the repo. The identity sentence above is unchanged. Where it conflicts with the Flesh-Smiths concept, the brief holds the TODO and this file is not rewritten.
- **Story (owner, 2026-11-10):** the Sovereigns are the pair that took Thalassa (§5.1). She beat one and was struck from behind by the other; they captured her and remade her into the stage-1 boss. The two-target lesson of this fight is the one she failed, so the player arrives already warned by her. The bond between Nyxara and Thalassa is **Thalassa and Nyxara** below.

#### Thalassa and Nyxara

- **Lore (owner, 2026-11-12).** Design lore only. No numbers and no fight rules. The identity sentence, the drafts, and the tether in this entry are unchanged. The 2026-11-10 capture beat stays. This is the bond that beat did not yet name. The same account is in §5.1, [`boss_1_brief.md`](boss_1_brief.md) §9.8, and [`boss_3_brief.md`](boss_3_brief.md) §9.8.
- **The officer, and Vaelen.** Thalassa was a military officer, loyal to the death to her old squad. She is the ex-soldier, and Charlotte's mentor, in §5.1. She defeated Nyxara's sister Vaelen. No one had ever done that. The story's "she beat one" is Vaelen. Wounded, struck from behind by the other twin, she was captured. That other twin is Nyxara.
- **The tentacles and the brand.** The twins gave her the tentacles. Nyxara branded her. The brand reads "Master NYX", Nyxara's glowing heart brand, the mark already described on Thalassa's body in §5.1. On her other pets the brand binds them so they cannot rebel against her.
- **Why she stayed.** Nyxara saw that Thalassa was strong enough to become her most powerful pet. While she tended the wounds she treated Thalassa with extraordinary care, and she showed Thalassa that she would be loyal to her. In Thalassa's view her old squad had never given her that loyalty. The team left her not knowing she was alive. The grievance in the §5.1 foil is that reading, and the betrayal did not happen as she believes. It is not why she stayed. Once she had recovered she did not go back to them. She had come to feel an extreme affection and loyalty toward Nyxara, and she wanted to remain with her. She is willing and devoted. Write her as someone who stays because she wants to. Do not write the bond as coercion, or her as dragged, broken, or fighting the brand.

##### Thalassa's Reward

Both women are adults. Thalassa is eager, willing, and devoted. The nights below are hers to want. The same account is in §5.1.

After every mission Thalassa completed, Nyxara took her down to a candlelit dungeon to play, and called that night her reward. At first Thalassa refused anything sexual. She had lived her whole life as a full-time military officer, buttoned-up and repressed, and she had never allowed herself pleasure. One night she saw Nyxara at that same kind of play with another of her pets. The curiosity would not leave her, so she asked to try one night of light BDSM play, and Nyxara agreed. It undid her. A life of holding herself in made the release feel like the first time she could express herself fully, and she loved leaving her pleasure entirely in the hands of someone as experienced as Nyxara. One night became every night she earned. She quickly grew addicted to defeating Nyxara's enemies, because the prize she wanted was another night with her, and she went to those nights eagerly. After many nights of fighting and of that play together, Thalassa became Nyxara's favorite, in battle and in the dungeon. She endured far more of it than any other pet, and she enjoyed it. Nyxara came to see her as the perfect sex pet as well, and played with her more and more, giving less of those nights to the others.

Part 2 is the night Thalassa gives that pleasure back. Until then she was Nyxara's sex pet, even as the favourite. Nyxara was experienced at giving pleasure, and she had never liked anyone touching her. Thalassa was the first she allowed to. Both women are adults, and the touch is wanted on both sides. The repression Thalassa had just set down comes back the other way: Nyxara becomes deeply addicted to Thalassa's touch. From that night she desires Thalassa, and Thalassa's body, every night, whether or not a reward is owed. That night is the true beginning of Nyxara seeing her as a love interest.

Approved scene illustrations, stored as provided. Not locks.

- **Part 1.** Nyxara rewarding Thalassa in the dungeon: [`game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-1.jpg`](../../game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-1.jpg).
- **Part 2.** Thalassa gives back, because she wants to give pleasure too, not only receive it: [`game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-2.jpg`](../../game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-2.jpg).

- **The red glow.** The look of Thalassa's two phases is not fully decided (§5.1, **Phases, appearance**). One change is confirmed. In phase 1 her tattoos and her brand glow purple/violet. In phase 2 they turn red, the same red as Nyxara's, and her tentacles gain a red glow similar to Nyxara's tentacle arm. That red is Nyxara's trust. She is granting Thalassa full freedom and the power to defeat her opponents, even the freedom to kill Nyxara herself. The bind on Nyxara's other pets stays. On Thalassa it does not. She remains willing and devoted. Every other phase-2 appearance change is TBD. The §5.1 body bullet still names a violet scales tattoo and a pink heart on the v85c sheet. That sheet is not rewritten here. It reads as the phase-1 glow.
- **A match for the twins.** Over time she grows into a powerful opponent in her own right, a match for the twins. That is why she is a boss, and not a kept trophy of this pair. Nyxara comes to feel true affection for her. Thalassa is the greatest and most loyal of anyone Nyxara has ever branded, and the two of them share a bond Nyxara does not give the others she has marked. Nyxara is incredibly rough with pets who betray her, and surprisingly gentle with those who stay loyal. Thalassa is the loyal one.

- **Mechanic, Sovereign Tether.** Two bodies in the enemy list with their own HP and cycles. While both live, damage that gets through one body's block applies **one hop** of half (floor) to the other, then that body's block; the hop never hops again. Direct hit and linked hit are previewed separately. When one falls, the tether breaks and the survivor arms a heavy cycle (§3.4). No extra immediate action on a death.
- **Cycles [H]:** Vaelen HP 60: Block 8, Attack 8, Weak 1 turn. Nyxara HP 70: Attack 7 ×2, Charge, Attack 14. Combined ≈ 130, ratio ≈ 2.5.
- **Co-op:** each body tags a player; the link stays.
- **Layout:** two standing sprites at half width or staggered depth. If both cannot plant feet at 1280×720 without badges overlapping, ship a merged single sovereign and mark the true pair as placeholder.
- **Focus variance** (win-rate spread across target orders) is recorded as a diagnostic. The gate is that no focus order is unwinnable, not that orders match: a readable best order is a puzzle.
- **Drop tests:** one page of fixtures (source death, destination death, both, overkill, block on both, skip, survivor transition); if the hop needs a special case the badge cannot say, drop the link and keep two bodies plus survivor phase.

### 6.3 Duo bosses on higher difficulty (proposal)

> **Status:** proposal from Afonso, 2026-11-12. Not a roster row, not encounter data, and not a §9 result. The same note is in [`game_design_document.md`](game_design_document.md) §6. Sentences he did not state are marked **proposal** or **TBD**. No numbers are set. §6.1 and §6.2 are unchanged.

**Goal.** Higher difficulty should change what you fight. Afonso: "in harder difficulty runs, some (or all) end stages have bosses which combine earlier-difficulty bosses, so harder runs aren't just stat changes, which is something I felt was a limitation in games like Slay the Spire." The contrast is with pure stat-scaling ascension in Slay the Spire, where the same fights return and only the numbers move.

**Rule.** On higher difficulty tiers, some or all stage-end boss fights become duo fights pairing bosses the player met on lower tiers or in earlier stages. Which stages, and how many of those fights, is **TBD per tier**. The tier list is **TBD**.

**Template and candidates (proposal).** Vaelen and Nyxara, the Twin Sovereigns (§6.2), are already a native duo. **Proposal:** that fight could serve as the template. **Proposal:** lore-linked pairs are good candidates. One example is Nyxara with Thalassa, her branded pet (the "Master NYX" brand, [`boss_1_brief.md`](boss_1_brief.md) §9.1; the capture is in §5.1 and §6.2). Which pairs are used is **TBD**.

**Open questions.** Questions only:

- How do HP and intent pacing work for two bosses?
- Do they share phases, or does each keep her own?
- Do partners have synergy or combo mechanics?
- Do rewards change?
- How are pairings chosen?
- How does the duo stay readable on screen?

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
3. Kimi's metric pack over the existing replay log, then the first sims of the five mobs and the elite.
4. Phases and Brace (decision record, parser, bridge, fixtures), then Boss 1's rows and the turn ceiling.
5. Boss 1 visual drafts: standing master per phase, three crops, the bake-off.
6. Target tag with `player` as the only legal value; the stance table; the link. Bosses 2 and 3 as solo experiments.
7. Rest node and reward values with the run-structure document.

Record hours for Boss 1 and reset the §2 budget from them, as `ROSTER-COOP-001` does for characters.

## 11. Data and tooling (the lens mistral left empty)

- **Encounter JSON fields**, named as in the rules: `phases[]` (`hp_ceiling` or `turn_ceiling`, `intent_cycle`, `brace`), `target` on each intent action, `link_id` / `link_num` / `link_den` on linked bodies, `stance_table` for Boss 2 (Aster Kensington, formerly Lady Séraphine), `turns` on every `weak`. Each field lands with a decision record and fixtures, after the week-3 prototypes.
- **Validator** rejects: a `target` other than `player` until the party model exists; `phases` on a non-boss; `brace` on more than one step; `weak` without `turns`; any enemy id or asset name that matches §12.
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
| Boss 2 as the Quicksilver Mirror: silver hair, glass rapier, levitating mercury mirror, opaque silver-and-amethyst fencing dress, mirror-crack phase silhouette, the epithet "the Quicksilver Mirror", the stated age 30 | owner, 2026-11-12: same slot and the same Reflection rules; draft v18a replaces that appearance and that personality |
| Three separate illustrations per enemy for the form factors | one master, three crops |

## 13. Open items

1. Final names: Thalassa (or an alternative) and the rest of Gemini's working names. Boss 2 is **Aster Kensington, PhD** (formerly Lady Séraphine).
2. Rest-node heal value, reward values, artifacts and potions: run-structure document.
3. Character 2's kit against every boss; each hook test is Charlotte-only until then.
4. Party model (`ROSTER-COOP-001`): until it exists, Boss 2 and Boss 3 are solo experiments and `target` accepts only `player`.
5. Form factor: decided by the bake-off, not before it.
6. Boss 1 phase appearance (owner, 2026-11-12): the change between phases is not fully decided. Confirmed: phase 1 tattoos and brand glow purple/violet; phase 2 they turn red, and her tentacles gain a red glow similar to Nyxara's tentacle arm (§5.1, **Phases, appearance**). That red is Nyxara's trust. Every other phase-2 appearance change, including a wider unfurl and a green-flame flare, is TBD. v85c remains the standing-body draft.
7. Elites (owner, 2026-11-12): a stage may have more than one elite. **Dr. Verity Nightshade**, a green-haired alchemist-scientist, is planned alongside the Rose-Halo Prelate. Design in progress. No image yet. Cycle, lesson, and encounter order are still open (§5.0).
8. Boss 2 phase-3 silhouette on the v18a body. The mirror crown is dropped (§12). Which sentence owns the one Brace, §3.5 or §6.1, is still both on file.
9. Higher-difficulty duo bosses (proposal, Afonso, 2026-11-12): §6.3 and [`game_design_document.md`](game_design_document.md) §6. Not a roster change.
