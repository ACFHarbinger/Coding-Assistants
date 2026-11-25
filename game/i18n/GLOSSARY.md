# Translation glossary

**Status:** English source only. Translations are not in this change. **Owner, 2026-11-12:** explicit content is in the Steam/PC base game and may affect gameplay. Rows below copy `strings.csv` and were not rewritten. Some English cells still say the older depot wording.

Each row copies one key and its English text from `game/i18n/strings.csv`. The note column is blank. English cells use one padding space on each side; additional spaces belong to the value. This file does not add card names, mechanics, or other player-facing strings, and it does not translate any of them.

Prefixes present: `ui.` (289), `card.` (89), `battle.` (79). Total keys: 457.

## ui.

Menus, the card browser, and settings. These are the `ui.` keys already in `strings.csv`.

| key | English | note |
| --- | --- | --- |
| ui.title | Rogue Play | |
| ui.version | Version: %s | |
| ui.tier.m | M-Rated Prototype | |
| ui.first_run.title | Adult content notice | |
| ui.first_run.age | You must be 18 or older to play. This notice cannot be skipped. | |
| ui.first_run.tier | This base build is T0/T1. T2 is not in this build. | |
| ui.first_run.telemetry | Telemetry is local and stays off until the Settings toggle is on. | |
| ui.first_run.confirm | I am 18 or older | |
| ui.first_run.decline | I am under 18 | |
| ui.first_run.settings | Open Settings | |
| ui.first_run.continue | Continue | |
| ui.back | Back | |
| ui.menu.card_browser | Card Browser | |
| ui.menu.settings | Settings | |
| ui.menu.quit | Quit | |
| ui.menu.return_menu | Return to Menu | |
| ui.menu.prototype_pa | P-A Allure | |
| ui.menu.prototype_pb | P-B Stance | |
| ui.menu.annex | The Annex | |
| ui.card_browser.title | Card Browser | |
| ui.card_browser.count | %d cards | |
| ui.card_browser.filter.all | All Cards | |
| ui.card_browser.filter.shared | Shared Primitives | |
| ui.card_browser.filter.allure | Allure Hook Cards | |
| ui.card_browser.filter.stance | Stance Cards | |
| ui.card_browser.filter.cost_all | Cost: All | |
| ui.card_browser.filter.cost_0 | 0 | |
| ui.card_browser.filter.cost_1 | 1 | |
| ui.card_browser.filter.cost_2 | 2 | |
| ui.card_browser.filter.n | %s (%d) | |
| ui.card_browser.filter.on | ● %s | |
| ui.card_browser.target_mode | Target: %s | |
| ui.card_browser.tier | Content Tier: %s | |
| ui.card_browser.tier.t0 | T0 (Clean Base) | |
| ui.card_browser.tier.t1 | T1 (Suggestive) | |
| ui.card_browser.tier.t2 | T2 (Explicit) | |
| ui.card_browser.cost | Cost: %d Energy | |
| ui.card_browser.effect.primary | Primary Effect: %s | |
| ui.card_browser.effect.secondary | Secondary Effect: %s | |
| ui.card_browser.condition | Condition: | |
| ui.card_browser.condition.none | None | |
| ui.card_browser.stance_flip | Stance Flip: | |
| ui.card_browser.stance_flip.none | None (Shared primitive) | |
| ui.card_browser.stance_flip.yes | Flips stance | |
| ui.card_browser.face.composure | Composure: | |
| ui.card_browser.face.abandon | Abandon: | |
| ui.card_browser.manifest | Manifest ID: %s | |
| ui.card_browser.deck.start | Starting deck: %d | |
| ui.card_browser.deck.full | Full deck: %d | |
| ui.card_browser.clip.title | Idle Clip | |
| ui.card_browser.clip.pause | Pause | |
| ui.card_browser.clip.play | Play | |
| ui.card_browser.clip.variant | Take: %s | |
| ui.card_browser.clip.meta | %dx%d · %df @ %dfps · loop | |
| ui.card_browser.clip.id | Clip: %s | |
| ui.settings.title | Settings | |
| ui.settings.display | Display | |
| ui.settings.audio | Audio | |
| ui.settings.gameplay | Gameplay | |
| ui.settings.resolution | Resolution | |
| ui.settings.resolution.1280 | 1280 x 720 | |
| ui.settings.resolution.1920 | 1920 x 1080 (16:9 Native) | |
| ui.settings.fullscreen | Window Mode | |
| ui.settings.scale | UI Scaling | |
| ui.settings.scale.100 | 100% (Default) | |
| ui.settings.scale.125 | 125% | |
| ui.settings.scale.150 | 150% | |
| ui.settings.language | Language | |
| ui.settings.content_tier | Content Tiers | |
| ui.settings.percent | %d%% | |
| ui.settings.tab.on | ● %s | |
| ui.settings.tier.base | Base game: T0, T1 and T2 content. | |
| ui.settings.tier.explicit | Explicit (T2) content ships in the base game. There is no separate DLC. | |
| ui.settings.telemetry | Telemetry folder | |
| ui.settings.telemetry.path | %s | |
| ui.settings.telemetry.open | Open telemetry folder | |
| ui.settings.telemetry.toggle | Record local telemetry | |
| ui.settings.telemetry.notice | Local JSONL telemetry stays on this machine and is off until you opt in. | |
| ui.settings.tier.adults | This build carries the T0/T1 content tags. | |
| ui.settings.log.path | Engine log: %s | |
| ui.settings.telemetry.latest | Telemetry: %s | |
| ui.settings.build.stamp | Build %s · Godot %s · %s · %s · %s | |
| ui.settings.build.unknown | unknown | |
| ui.settings.defaults | Restore Defaults | |
| ui.settings.master | Master Volume | |
| ui.settings.bgm | BGM / Music | |
| ui.settings.sfx | SFX / Combat Cues | |
| ui.settings.reduced_motion | Reduced motion | |
| ui.settings.confirm_end_turn | Confirm end turn | |
| ui.settings.window.windowed | Windowed | |
| ui.settings.window.fullscreen | Exclusive Fullscreen | |
| ui.apply | Apply | |

| ui.format.separator |  ·  | |
| ui.format.effect_line | %s %s | |
| ui.format.version | %s · %s | |
| ui.icon.hp | HP | |
| ui.icon.energy | Energy | |
| ui.icon.energy_next | Next energy | |
| ui.icon.deck | Deck | |
| ui.icon.discard | Discard | |
| ui.icon.draw | Draw | |
| ui.icon.block | Block | |
| ui.icon.stance_flip | Stance flip | |
| ui.icon.face_composure | Composure | |
| ui.icon.face_neutral | Neutral | |
| ui.icon.face_abandon | Abandon | |
| ui.icon.allure | Allure | |
| ui.icon.allure_down | Allure down | |
| ui.icon.cost | Cost | |
| ui.icon.damage | Damage | |
| ui.icon.multi_hit | Multi-hit | |
| ui.icon.debuff | Debuff | |
| ui.icon.buff | Buff | |
| ui.icon.attack_block | Attack + Block | |
| ui.icon.charge | Charge | |
| ui.icon.target_single | Single target | |
| ui.icon.target_all | All targets | |
| ui.annex.title | The Annex (camp) | |
| ui.annex.scrip | Annex Scrip: %d | |
| ui.annex.seals | Exam Seals: %d | |
| ui.annex.meter | Charlotte and Scarlett: bond | |
| ui.annex.meter_hint | Fight together to reach level %d. | |
| ui.annex.meter_full | Bond complete for now. | |
| ui.annex.gallery | Scenes | |
| ui.annex.slot_locked | Locked: bond level %d | |
| ui.annex.slot_available | Unlocked | |
| ui.annex.scene.command_table.briefing_checkin | Briefing check-in | |
| ui.annex.scene.charlotte_scarlett.t2_touch | First touch | |
| ui.annex.scene.charlotte_scarlett.t3_guilt | Unspoken guilt | |
| ui.annex.scene.charlotte_scarlett.t4_duet | Duet | |
| ui.annex.scene.charlotte_scarlett.aftercare | Quiet recovery | |
| ui.annex.scene.charlotte_sabine.t4_book | Field notebook | |
| ui.annex.scene.scarlett_sabine.t4_hand | A steady hand | |
| ui.annex.scene.sabine_seraphine.t4_margin | In the margins | |
| ui.annex.scene.triad_c_s_sab.consent | An agreement | |
| ui.annex.scene.triad_c_s_sab.night | Night at the hearth | |
| ui.annex.scene.triad_c_s_sab.aftercare | Morning at the hearth | |
| ui.annex.scene.verity.apothecary_tea | Apothecary tea | |
| ui.annex.scene.aster.workshop_bench | At the workbench | |
| ui.annex.scene.circlet_guard.sparring_bout | Practice bout | |
| ui.annex.slot_fallback | Still pending (T1 slot) | |
| ui.annex.slot.field_notes | Field notes | |
| ui.annex.slot.marginalia | Marginalia | |
| ui.annex.slot.rest_hours | Rest hours | |
| ui.annex.slot.duet | Duet | |
| ui.annex.wings | Annex Wings | |
| ui.annex.ascension | Ascension dial | |
| ui.annex.ascension.entry | Level %d · %d%% enemy stats | |
| ui.annex.wing.locked | Locked | |
| ui.annex.wing.level | Level %d / %d | |
| ui.annex.wing.residents | Residents: %s | |
| ui.annex.wing.services | Services: %s | |
| ui.annex.wing.none | None | |
| ui.annex.wing.category.core | Core | |
| ui.annex.wing.category.recruited | Recruited | |
| ui.annex.wing.category.roster | Roster | |
| ui.annex.wing.command | Command Table | |
| ui.annex.wing.parlour | Parlour and Quarters | |
| ui.annex.wing.fixer | Fixer Alcove | |
| ui.annex.wing.infirmary | Infirmary and Bathhouse | |
| ui.annex.wing.archive | The Archive | |
| ui.annex.wing.apothecary | The Apothecary | |
| ui.annex.wing.workshop | The Workshop | |
| ui.annex.wing.sparring | The Sparring Hall | |
| ui.annex.wing.wing_barracks | Barracks Wing | |
| ui.annex.wing.wing_salon | Salon Wing | |
| ui.annex.wing.wing_sanctum | Sanctum Wing | |
| ui.annex.resident.charlotte | Charlotte | |
| ui.annex.resident.scarlett | Scarlett | |
| ui.annex.resident.sabine | Sabine | |
| ui.annex.resident.seraphine | Seraphine | |
| ui.annex.resident.verity | Dr. Verity Nightshade | |
| ui.annex.resident.aster | Aster Kensington, PhD | |
| ui.annex.resident.louise | Louise Chevallier | |
| ui.annex.resident.maelis | Maelis | |
| ui.annex.resident.kestra | Kestra | |
| ui.annex.resident.victoria | Lady Victoria | |
| ui.annex.resident.bailiff | Cord-Bound Bailiff | |
| ui.annex.service.run_launch | Run Launch | |
| ui.annex.service.ascension_dial | Ascension Dial | |
| ui.annex.service.stage_intel_pinboard | Stage Intel Pinboard | |
| ui.annex.service.squad_2_briefing | Squad 2 Briefing | |
| ui.annex.service.relay_presets | Relay Presets | |
| ui.annex.service.scene_gallery | Scene Gallery | |
| ui.annex.service.relationship_log | Relationship Log | |
| ui.annex.service.preferred_decor_slots | Preferred Decor Slots | |
| ui.annex.service.gift_shelf | Gift Shelf | |
| ui.annex.service.private_suites | Private Suites | |
| ui.annex.service.polycule_group_table | Polycule Group Table | |
| ui.annex.service.scrip_exchange | Scrip Exchange | |
| ui.annex.service.loadout_rack | Loadout Rack | |
| ui.annex.service.contraband_relics | Contraband Relics | |
| ui.annex.service.bond_outfits_rack | Bond Outfits Rack | |
| ui.annex.service.starter_relic_slot | Starter Relic Slot | |
| ui.annex.service.recovery_ledger | Recovery Ledger | |
| ui.annex.service.potion_slot_1 | Potion Slot 1 | |
| ui.annex.service.potion_slot_2 | Potion Slot 2 | |
| ui.annex.service.rest_heal_upgrade | Rest Heal Upgrade | |
| ui.annex.service.bathhouse_annex | Bathhouse Annex | |
| ui.annex.service.aftercare_station | Aftercare Station | |
| ui.annex.service.field_note_codex | Field Note Codex | |
| ui.annex.service.enemy_intent_index | Enemy Intent Index | |
| ui.annex.service.card_pool_curations | Card Pool Curations | |
| ui.annex.service.pair_card_library | Pair Card Library | |
| ui.annex.service.storylet_dm_archive | Storylet Archive | |
| ui.annex.service.card_reward_choice_bonus | Card Reward Choice Bonus | |
| ui.annex.service.base_potion_pool | Base Potion Pool | |
| ui.annex.service.expanded_potion_pool | Expanded Potion Pool | |
| ui.annex.service.allure_delta_vial | Allure Delta Vial | |
| ui.annex.service.starter_common_potion | Starter Common Potion | |
| ui.annex.service.scented_hub_gifts | Scented Hub Gifts | |
| ui.annex.service.energy_bank_relic_pool | Energy Bank Relic Pool | |
| ui.annex.service.horizontal_relic_tuning | Horizontal Relic Tuning | |
| ui.annex.service.sparring_fixtures | Sparring Fixtures | |
| ui.annex.service.overclock_reroll_once | Overclock Reroll | |
| ui.annex.service.turn_1_energy_rig | Turn 1 Energy Rig | |
| ui.annex.service.practice_fights | Practice Fights | |
| ui.annex.service.train_card_preview | Train Card Preview | |
| ui.annex.service.duo_challenge_trials | Duo Challenge Trials | |
| ui.annex.service.ascension_exam_board | Ascension Exam Board | |
| ui.annex.service.roster_batch_military_1 | Military Roster I | |
| ui.annex.service.roster_batch_military_2 | Military Roster II | |
| ui.annex.service.roster_batch_military_3 | Military Roster III | |
| ui.annex.service.roster_batch_courtesan_1 | Salon Roster I | |
| ui.annex.service.roster_batch_courtesan_2 | Salon Roster II | |
| ui.annex.service.roster_batch_courtesan_3 | Salon Roster III | |
| ui.annex.service.roster_batch_occult_1 | Sanctum Roster I | |
| ui.annex.service.roster_batch_occult_2 | Sanctum Roster II | |
| ui.annex.service.roster_batch_occult_3 | Sanctum Roster III | |
| ui.annex.purchase.unlock | Unlock Lv. %d (%s) | |
| ui.annex.purchase.level_up | Level Up to Lv. %d (%s) | |
| ui.annex.purchase.max_button | Max Level | |
| ui.annex.purchase.cost_free | Free | |
| ui.annex.purchase.cost_scrip | %d Scrip | |
| ui.annex.purchase.cost_seals | %d Seals | |
| ui.annex.purchase.cost_both | %d Scrip, %d Seals | |
| ui.annex.purchase.maxed | Max level reached. | |
| ui.annex.purchase.need_scrip | Need %d more Scrip. | |
| ui.annex.purchase.need_seals | Need %d more Seals. | |
| ui.annex.purchase.need_both | Need %d more Scrip and %d more Seals. | |
| ui.annex.bark.speaker | %s: %s | |
| ui.annex.bark.bond | Bond — %s | |
| ui.annex.verity.greet.1 | Don't fidget. You're letting dust near my stoppers. | |
| ui.annex.verity.greet.2 | Back in one piece? Good. I hate rewriting a dosage chart. | |
| ui.annex.verity.greet.3 | Mind the amber flasks on the left. Those are for the floor, not tea. | |
| ui.annex.verity.greet.4 | You interrupted my simmer last run. Let's see if you learned anything. | |
| ui.annex.verity.service.1 | Cobalt-violet for your nerves, amber for theirs. Read the labels. | |
| ui.annex.verity.service.2 | A proper draught never rushes. Pack what you can actually carry. | |
| ui.annex.verity.service.3 | Measured doses beat an assassin's drop every time. Even Scarlett knows it. | |
| ui.annex.verity.service.4 | One clean sample in, one reliable vial out. Take your pick. | |
| ui.annex.verity.upgrade.1 | Real glassware at last. Now I can separate the draughts from the toxins. | |
| ui.annex.verity.upgrade.2 | More bench space means finer mixtures—and a steadier Allure vial. | |
| ui.annex.verity.upgrade.3 | Bespoke tonics are online. Start your next exam with a flask in hand. | |
| ui.annex.verity.upgrade.4 | Keep funding the burners and I may stop complaining about this wing. | |
| ui.annex.verity.bond.1 | I set aside the fresh tea tray for you. No reagents in it—promise. | |
| ui.annex.verity.bond.2 | Most clients only ask what kills fastest. You actually ask how it works. | |
| ui.annex.verity.bond.3 | Even my quietest Conservatory contacts don't keep a lab this steady. | |
| ui.annex.verity.bond.4 | Sit down for five minutes before you embark. Doctor's orders. | |
| ui.annex.aster.greet.1 | Hey! Watch your boots—ground drone three is still calibrating! | |
| ui.annex.aster.greet.2 | Don't touch the blue coil unless you want your hair standing up like mine! | |
| ui.annex.aster.greet.3 | Awesome timing! Your last stance readout broke two of my sensors! | |
| ui.annex.aster.greet.4 | Goggles down, voltage up. Ready to test something irresponsible? | |
| ui.annex.aster.service.1 | Leftover energy is wasted data—let's bank it in a proper cell. | |
| ui.annex.aster.service.2 | Every relic here passed at least one explosion test. Mostly! | |
| ui.annex.aster.service.3 | Don't like your reward draft? Hit the overclock switch once per run. | |
| ui.annex.aster.service.4 | Pick a rig and go break my telemetry on the Gallery floor. | |
| ui.annex.aster.upgrade.1 | A whole annex bench! Way more elbow room than the Gallery basement! | |
| ui.annex.aster.upgrade.2 | Tuning bench is wired! Even the aerial drones stop wobbling now. | |
| ui.annex.aster.upgrade.3 | Overclock rig at full charge! Turn one's gonna feel like lightning! | |
| ui.annex.aster.upgrade.4 | Keep bringing Annex Scrip and I'll have these drones juggling spanners. | |
| ui.annex.aster.bond.1 | I painted one of the aerial drones in your squad colors. Aerodynamic, right? | |
| ui.annex.aster.bond.2 | Vaelen sends me wild notes, sure—but you're way more fun to field-test with. | |
| ui.annex.aster.bond.3 | You actually read my schematics instead of nodding politely. I noticed! | |
| ui.annex.aster.bond.4 | Come back in one piece, okay? Nobody else survives my control group. | |
| ui.annex.circlet_guard.greet.1 | Louise: Look who wandered into my ring. Ready to earn your bruises? | |
| ui.annex.circlet_guard.greet.2 | Maelis: Step inside the circle. My foxfire is banked low for practice. | |
| ui.annex.circlet_guard.greet.3 | Kestra: Finally! Warm up fast—I've been itching for a real spar! | |
| ui.annex.circlet_guard.greet.4 | Victoria: Keep your posture upright in this hall, and we will get along splendidly. | |
| ui.annex.circlet_guard.service.1 | Louise: Pick a formation and step in. Practice fights cost you nothing but pride. | |
| ui.annex.circlet_guard.service.2 | Maelis: Trim the dead weight from your deck before the real floor trims it for you. | |
| ui.annex.circlet_guard.service.3 | Kestra: Bring a partner you trust for the Duo Trials—solo fighters fold fast. | |
| ui.annex.circlet_guard.service.4 | Victoria: Higher Exam Seals mean all four of us fight at full Gallery tempo. | |
| ui.annex.circlet_guard.upgrade.1 | Louise: Decent floor, heavy beams—my hammer won't crack the stone on swing one. | |
| ui.annex.circlet_guard.upgrade.2 | Maelis: Two more officers on the roster. Your drills just got a lot smarter. | |
| ui.annex.circlet_guard.upgrade.3 | Victoria: Full garrison assembled. The Ascension board is now open for inspection. | |
| ui.annex.circlet_guard.upgrade.4 | Kestra: New practice rack's up! Last one to blunt a blade buys supper! | |
| ui.annex.circlet_guard.bond.1 | Louise: Chains stay on the rack off duty. You've earned a seat on our side of the rope. | |
| ui.annex.circlet_guard.bond.2 | Maelis: Louise never marks anyone who didn't choose it. Respecting that matters to us. | |
| ui.annex.circlet_guard.bond.3 | Kestra: I pulled Victoria out of a bad fight once—I'd pull your squad out too. | |
| ui.annex.circlet_guard.bond.4 | Victoria: Rivals make the sharpest allies. Pour a glass with us after your next clear. | |
| ui.annex.seraphine.greet.1 | Good evening. Please keep ink away from the field notes on the right desk. | |
| ui.annex.seraphine.greet.2 | Welcome back. Your last engagement yielded three fascinating intent patterns. | |
| ui.annex.seraphine.greet.3 | The pen is mightier than the sword, though I prefer keeping both within reach. | |
| ui.annex.seraphine.greet.4 | Mind the margins if you browse the ledger. I just finished indexing Stage 1. | |
| ui.annex.seraphine.service.1 | Every published enemy step is logged here. Read before you improvise. | |
| ui.annex.seraphine.service.2 | A sharper card pool beats raw force. Let us curate what you draft next. | |
| ui.annex.seraphine.service.3 | Pair combos require timing, not sentiment. Review the library before embarking. | |
| ui.annex.seraphine.service.4 | Correspondence and hub notes are filed chronologically. Nothing goes missing here. | |
| ui.annex.seraphine.upgrade.1 | Proper shelving at last. A cluttered archive is an invitation to error. | |
| ui.annex.seraphine.upgrade.2 | The Pair Card Library is catalogued. Your squad's drafting options just widened. | |
| ui.annex.seraphine.upgrade.3 | Research desk complete. Expect an extra card option when the pressure climbs. | |
| ui.annex.seraphine.upgrade.4 | Fine lighting, clean ledgers—almost as orderly as the Conservatory used to be. | |
| ui.annex.seraphine.bond.1 | Sabine still leaves bandage lint on my margins, yet I find I no longer mind. | |
| ui.annex.seraphine.bond.2 | Rose burned the courtyard alone—I proved it in ink. I will not hide files from you. | |
| ui.annex.seraphine.bond.3 | You expose an opening almost as cleanly as I do. Almost. | |
| ui.annex.seraphine.bond.4 | Stay a moment after the briefing. My notes can wait five minutes for good company. | |

## card.

Card names, rules text, targets, and effect labels. These are the `card.` keys already in `strings.csv`.

| key | English | note |
| --- | --- | --- |
| card.target.single_enemy | Single Enemy | |
| card.target.self | Self | |
| card.target.all_enemies | All Enemies | |
| card.effect.damage | Damage | |
| card.effect.block | Block | |
| card.effect.draw | Draw | |
| card.effect.energy | Energy | |
| card.effect.status_damage_mod | Weak | |
| card.effect.heal | Heal | |
| card.effect.exhaust | Exhaust | |
| card.effect.allure | Allure | |
| card.effect.discard | Discard | |
| card.effect.focus_next_attack | Focus | |
| card.effect.remove_block | Remove Block | |
| card.effect.flip_stance | Flip Stance | |
| card.effect.gain_energy_next_turn | Energy next turn | |
| card.strike | Strike | |
| card.block | Block | |
| card.draw | Draw | |
| card.energy | Energy | |
| card.weak | Weak | |
| card.feint | Feint | |
| card.parry | Parry | |
| card.advance | Advance | |
| card.withdraw | Withdraw | |
| card.focus | Focus | |
| card.pressure | Pressure | |
| card.recover | Recover | |
| card.tempt | Tempt | |
| card.tease | Tease | |
| card.hold_back | Hold Back | |
| card.escalate | Escalate | |
| card.soften | Soften | |
| card.break_point | Break Point | |
| card.afterglow | Afterglow | |
| card.mutual_gaze | Mutual Gaze | |
| card.strike.text | Deal 6 damage to one enemy | |
| card.block.text | Gain 5 block | |
| card.draw.text | Draw 2 cards | |
| card.energy.text | Gain 1 energy this turn | |
| card.weak.text | Apply 1 Weak to one enemy (deal 25% less for 2 of their turns) | |
| card.feint.text | Deal 4 damage. Draw 1 | |
| card.parry.text | Gain 4 block. If you took no hit last enemy phase, gain 2 more block | |
| card.advance.text | Deal 9 damage. Gain 1 Allure on the duel meter (P-A) or flip stance if played from Composure (P-B face note) | |
| card.withdraw.text | Gain 6 block. Discard 1 card | |
| card.focus.text | Next attack this turn deals +3 | |
| card.pressure.text | Deal 4 to all enemies | |
| card.recover.text | Heal 4. Exhaust (remove from fight) | |
| card.tempt.text | Deal 5. +2 Allure | |
| card.tease.text | +1 Allure. Draw 1 | |
| card.hold_back.text | Gain 6 block. -1 Allure (min 0) | |
| card.escalate.text | Deal 4. +3 Allure. If Allure ≥ 7, deal +4 more | |
| card.soften.text | Apply 1 Weak. +1 Allure | |
| card.break_point.text | If Allure ≥ 7, deal 12; else deal 5 and +2 Allure | |
| card.afterglow.text | If Climax/Break fired this fight, heal 6 and draw 1; else +1 Allure | |
| card.mutual_gaze.text | +2 Allure. Enemy loses 3 block. If Abandon, also deal 6 | |
| card.weave_strike | Weave Strike | |
| card.weave_strike.text | Composure: Deal 5. Flip. Abandon: Deal 8 | |
| card.weave_strike_composure.text | Deal 5. Flip | |
| card.weave_strike_abandon.text | Deal 8 | |
| card.weave_guard | Weave Guard | |
| card.weave_guard.text | Composure: Gain 7 block. Abandon: Gain 4 block. Deal 3 | |
| card.weave_guard_composure.text | Gain 7 block | |
| card.weave_guard_abandon.text | Gain 4 block. Deal 3 | |
| card.pivot | Pivot | |
| card.pivot.text | Composure: Flip. Draw 1. Abandon: Flip. Gain 1 energy | |
| card.pivot_composure.text | Flip. Draw 1 | |
| card.pivot_abandon.text | Flip. Gain 1 energy | |
| card.measured_cut | Measured Cut | |
| card.measured_cut.text | Composure: Deal 10. Gain 3 block. Abandon: Deal 14 | |
| card.measured_cut_composure.text | Deal 10. Gain 3 block | |
| card.measured_cut_abandon.text | Deal 14 | |
| card.lunge | Lunge | |
| card.lunge.text | Composure: Deal 4. Flip. Abandon: Deal 6 to all enemies | |
| card.lunge_composure.text | Deal 4. Flip | |
| card.lunge_abandon.text | Deal 6 to all enemies | |
| card.anchor | Anchor | |
| card.anchor.text | Composure: Gain 5 block. If Composure, retain this. Abandon: Deal 5. Flip to Composure | |
| card.anchor_composure.text | Gain 5 block. If Composure, retain this | |
| card.anchor_abandon.text | Deal 5. Flip to Composure | |
| card.tempo | Tempo | |
| card.tempo.text | Composure: Draw 2. Discard 1. Abandon: Draw 1. +1 energy next turn | |
| card.tempo_composure.text | Draw 2. Discard 1 | |
| card.tempo_abandon.text | Draw 1. +1 energy next turn | |
| card.cross | Cross | |
| card.cross.text | Composure: Deal 6. Flip. Gain 4 block. Abandon: Deal 11. Flip | |
| card.cross_composure.text | Deal 6. Flip. Gain 4 block | |
| card.cross_abandon.text | Deal 11. Flip | |

| card.format.cost_default | 0 | |

## battle.

Fight screen labels: HUD, outcomes, intents, Allure, and Stance. These are the `battle.` keys already in `strings.csv`.

| key | English | note |
| --- | --- | --- |
| battle.open_fight | Grey-box fight | |
| battle.turn | Turn %d | |
| battle.encounter.name | Sparring Partner | |
| battle.encounter.e2 | Street Duelist | |
| battle.encounter.e3 | Twin Blades | |
| battle.fight_index | Fight %d / %d | |
| battle.next_fight | Next fight | |
| battle.outcome.run_win | Run complete | |
| battle.energy | Energy | |
| battle.hp | HP | |
| battle.block | Block | |
| battle.feedback.damage | -%d | |
| battle.feedback.block_gain | +%d | |
| battle.feedback.block_loss | -%d | |
| battle.allure | Allure | |
| battle.allure.band.composure | Composure | |
| battle.allure.band.neutral | Neutral | |
| battle.allure.band.abandon | Abandon | |
| battle.allure.band.mark.composure | I ◆ | |
| battle.allure.band.mark.neutral | II ● | |
| battle.allure.band.mark.abandon | III ▲ | |
| battle.tick.filled | ■ | |
| battle.tick.empty | □ | |
| battle.tick.active | ● %s | |
| battle.climax | Climax | |
| battle.outcome.win | Victory | |
| battle.outcome.loss | Defeat | |
| battle.restart | Restart | |
| battle.result.turns | Turns elapsed: %d | |
| battle.result.allure | Final Allure: %d | |
| battle.result.payout_win | Run complete: +%d Annex Scrip, +%d Exam Seals | |
| battle.result.payout_loss | Run over: +%d Annex Scrip | |
| battle.stance | Stance | |
| battle.stance.composure | Composure | |
| battle.stance.abandon | Abandon | |
| battle.stance.mark.composure | ◆ | |
| battle.stance.mark.abandon | ▲ | |
| battle.stance.passive.composure | Block +%d | |
| battle.stance.passive.abandon | Damage +%d | |
| battle.end_turn | End turn | |
| battle.end_turn.confirm | End the turn with energy left? | |
| battle.end_turn.confirm_yes | End turn | |
| battle.end_turn.confirm_no | Keep playing | |
| battle.pile.title | Piles | |
| battle.pile.draw | Draw | |
| battle.pile.discard | Discard | |
| battle.pile.exhaust | Exhaust | |
| battle.pile.empty | Empty | |
| battle.pile.unknown | Card | |
| battle.pile.close | Close | |
| battle.log.title | Combat log | |
| battle.log.turn_started | Turn %d started | |
| battle.log.drawn | Drew %s | |
| battle.log.played | Played %s | |
| battle.log.discarded | Discarded %s | |
| battle.log.exhausted | Exhausted %s | |
| battle.log.ended | Turn ended | |
| battle.log.climax | Climax | |
| battle.log.healed | Healed %d | |
| battle.log.skipped | Enemy %d skipped | |
| battle.log.damage | %s took %d | |
| battle.log.block | %s gained %d block | |
| battle.log.block_lost | %s lost %d block | |
| battle.actor.you | You | |
| battle.actor.enemy | Enemy %d | |
| battle.hand | Hand | |
| battle.card.unplayable | 🔒 | |
| battle.enemies | Enemies | |
| battle.enemy | Enemy | |
| battle.target.living | [TARGET] | |
| battle.target.invalid | × | |
| battle.draw_pile | Draw | |
| battle.discard_pile | Discard | |
| battle.intent.none | Intent none | |
| battle.intent.attack | Intent attack | |
| battle.intent.block | Intent block | |
| battle.intent.weak | Intent weak | |
| battle.intent.charge | Intent charge | |
| battle.error | Rules core unavailable | |

| battle.format.game_state | %s %d · %s %d · %s %d · %s %d %s · %s %s | |
| battle.format.pile_counts | %s %d · %s %d | |

## Later

Roadmap look-ahead (months 5–8, localization; issue #59) still not done. Each item below is **not started**:

- Per-language glossaries (card names, keywords, and statuses) — not started
- Pseudo-localization — not started
- CJK fonts — not started
- MT — not started
