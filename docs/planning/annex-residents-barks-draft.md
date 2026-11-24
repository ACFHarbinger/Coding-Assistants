# First Four Annex Residents — T0 Barks & Service Lines Draft (`#188`)

**Status: draft file for owner review only. `game/i18n/strings.csv` and `game/i18n/GLOSSARY.md` are NOT edited.**

- **Author:** Gemini-C (Fernandes's), 2026-11-24 · **Issue:** `#188`
- **Built From:** [`lore_bible.md`](../design/bibles/lore_bible.md) (§5.4, §6.2, §6.2a, §6.4), [`elite_2_brief.md`](../design/characters/elite_2_brief.md) (Dr. Verity Nightshade, 40), [`boss_2_brief.md`](../design/characters/boss_2_brief.md) (Aster Kensington, PhD), [`boss_4_brief.md`](../design/characters/boss_4_brief.md) (The Circlet Guard: Louise 33, Maelis 25, Kestra 23, Lady Victoria 22), [`character_4_brief.md`](../design/characters/character_4_brief.md) (Seraphine, 25), [`run_structure.md`](../design/run_structure.md) (§2 sparring-examiner fiction), and [`annex_wings.json`](../../game/data/hub/annex_wings.json).
- **Draft Contract:**
  - **Content tier:** Strictly **`T0`** across all 64 lines (clean base hub UI text; zero suggestive or explicit phrasing; safe under every visual/content toggle).
  - **Coverage:** **4 short `T0` barks per category** (`greeting`, `service`, `upgrade`, `bond-gated`) for each of the four residents = **16 barks per resident** (**64 total keys**).
  - **Key Naming:** Proposed `ui.annex.<resident>.<category>.<1..4>` keys formatted for direct import into `game/i18n/strings.csv`, `game/i18n/GLOSSARY.md`, and `docs/localization/TRANSLATOR_BRIEF.md` once the owner approves.
  - **Platonic Parity:** Every `bond` line reads naturally for both Comrades and Romance players (zero romantic assumptions).
  - **Adult-Coded Canon Guardrails:** Every character is 18–60. Verity's hair is her only green (cobalt-violet draughts and amber toxins, never green reagents); Aster uses technology, drones, blue electricity, and stance calibration (zero retired mirror/vanity lore); the Circlet Guard's four distinct voices reflect willing, warm camaraderie and rebellion against *The Anointed Hand*; Seraphine stays composed and precise day-to-day, teasing on the floor, and clinical whenever Rose comes up.

---

## 1. Dr. Verity Nightshade (40) — The Apothecary (`verity`)

- **Wing / Service:** `apothecary` (`room:apothecary:l1..l3`) — base & expanded potion pools, Allure-delta vial, starter common potion, scented hub gifts.
- **Voice Anchor (`elite_2_brief.md` §9.2):** Clinical, amused, unhurried, lightly condescending; lab, titration, and dosage metaphors. Conservatory-affiliated senior alchemist with a quiet reagent tie to Vaelen (never a Flesh-Smith); runs post-defeat runs as a practical field trial. *No green reagents or green flames.*

| Proposed Key | Category | Tier | Draft English Line | Context / Translator Note |
| --- | --- | --- | --- | --- |
| `ui.annex.verity.greet.1` | Greeting | `T0` | Don't fidget. You're letting dust near my stoppers. | Standard Apothecary arrival (`room:apothecary:l1`). |
| `ui.annex.verity.greet.2` | Greeting | `T0` | Back in one piece? Good. I hate rewriting a dosage chart. | Post-run greeting (win or loss). |
| `ui.annex.verity.greet.3` | Greeting | `T0` | Mind the amber flasks on the left. Those are for the floor, not tea. | Casual lab greeting; keeps amber-toxin palette accurate. |
| `ui.annex.verity.greet.4` | Greeting | `T0` | You interrupted my simmer last run. Let's see if you learned anything. | Post-defeat sparring-examiner greeting. |
| `ui.annex.verity.service.1` | Service | `T0` | Cobalt-violet for your nerves, amber for theirs. Read the labels. | Opening the Apothecary potion stock (`base_potion_pool`). |
| `ui.annex.verity.service.2` | Service | `T0` | A proper draught never rushes. Pack what you can actually carry. | Selecting potions / checking slot cap. |
| `ui.annex.verity.service.3` | Service | `T0` | Measured doses beat an assassin's drop every time. Even Scarlett knows it. | Buying/browsing toxins or vials (optional Scarlett nod). |
| `ui.annex.verity.service.4` | Service | `T0` | One clean sample in, one reliable vial out. Take your pick. | Confirming a starter potion (`starter_common_potion`). |
| `ui.annex.verity.upgrade.1` | Upgrade | `T0` | Real glassware at last. Now I can separate the draughts from the toxins. | Unlocking `room:apothecary:l1`. |
| `ui.annex.verity.upgrade.2` | Upgrade | `T0` | More bench space means finer mixtures—and a steadier Allure vial. | Upgrading to `room:apothecary:l2` (`allure_delta_vial`). |
| `ui.annex.verity.upgrade.3` | Upgrade | `T0` | Bespoke tonics are online. Start your next exam with a flask in hand. | Upgrading to `room:apothecary:l3` (`starter_common_potion`). |
| `ui.annex.verity.upgrade.4` | Upgrade | `T0` | Keep funding the burners and I may stop complaining about this wing. | General Apothecary upgrade / decor reaction. |
| `ui.annex.verity.bond.1` | Bond-gated | `T0` | I set aside the fresh tea tray for you. No reagents in it—promise. | Mid-bond warmth (`decor:verity_tea` or trust milestone). |
| `ui.annex.verity.bond.2` | Bond-gated | `T0` | Most clients only ask what kills fastest. You actually ask how it works. | Quiet senior-colleague respect (platonic-parity safe). |
| `ui.annex.verity.bond.3` | Bond-gated | `T0` | Even my quietest Conservatory contacts don't keep a lab this steady. | High-trust line nodding to her Conservatory/Vaelen ties without breaking canon. |
| `ui.annex.verity.bond.4` | Bond-gated | `T0` | Sit down for five minutes before you embark. Doctor's orders. | High-bond caretaking line (Comrades or Romance). |

---

## 2. Aster Kensington, PhD (adult) — The Workshop (`aster`)

- **Wing / Service:** `workshop` (`room:workshop:l1..l3`) — energy-banking relic pool, horizontal relic tuning, sparring fixtures, `1/run` overclock reroll & Turn 1 energy rig.
- **Voice Anchor (`boss_2_brief.md` §9.1–§9.2):** High-energy, grinning mad-scientist/engineer who will do anything for knowledge; Conservatory employee with a canon scientific collaboration with Vaelen; speaks in voltage, calibration, drones, and stance-reading experiments. *Zero mirror or vanity phrasing.*

| Proposed Key | Category | Tier | Draft English Line | Context / Translator Note |
| --- | --- | --- | --- | --- |
| `ui.annex.aster.greet.1` | Greeting | `T0` | Hey! Watch your boots—ground drone three is still calibrating! | Standard Workshop arrival (`room:workshop:l1`). |
| `ui.annex.aster.greet.2` | Greeting | `T0` | Don't touch the blue coil unless you want your hair standing up like mine! | Energetic lab greeting (blue electricity cue). |
| `ui.annex.aster.greet.3` | Greeting | `T0` | Awesome timing! Your last stance readout broke two of my sensors! | Post-run sparring-examiner greeting (stance exam reference). |
| `ui.annex.aster.greet.4` | Greeting | `T0` | Goggles down, voltage up. Ready to test something irresponsible? | Pre-run upbeat greeting. |
| `ui.annex.aster.service.1` | Service | `T0` | Leftover energy is wasted data—let's bank it in a proper cell. | Opening the Workshop relic bench (`energy_bank_relic_pool`). |
| `ui.annex.aster.service.2` | Service | `T0` | Every relic here passed at least one explosion test. Mostly! | Browsing horizontal relics (`horizontal_relic_tuning`). |
| `ui.annex.aster.service.3` | Service | `T0` | Don't like your reward draft? Hit the overclock switch once per run. | Using/explaining `overclock_reroll_once`. |
| `ui.annex.aster.service.4` | Service | `T0` | Pick a rig and go break my telemetry on the Gallery floor. | Confirming a Workshop loadout/service pick. |
| `ui.annex.aster.upgrade.1` | Upgrade | `T0` | A whole annex bench! Way more elbow room than the Gallery basement! | Unlocking `room:workshop:l1`. |
| `ui.annex.aster.upgrade.2` | Upgrade | `T0` | Tuning bench is wired! Even the aerial drones stop wobbling now. | Upgrading to `room:workshop:l2` (`horizontal_relic_tuning`). |
| `ui.annex.aster.upgrade.3` | Upgrade | `T0` | Overclock rig at full charge! Turn one's gonna feel like lightning! | Upgrading to `room:workshop:l3` (`turn_1_energy_rig`). |
| `ui.annex.aster.upgrade.4` | Upgrade | `T0` | Keep bringing Annex Scrip and I'll have these drones juggling spanners. | General Workshop upgrade reaction. |
| `ui.annex.aster.bond.1` | Bond-gated | `T0` | I painted one of the aerial drones in your squad colors. Aerodynamic, right? | Mid-bond line (`decor:aster_drones` / `poses_guide` §17.3 nod). |
| `ui.annex.aster.bond.2` | Bond-gated | `T0` | Vaelen sends me wild notes, sure—but you're way more fun to field-test with. | High-trust line nodding to her canon Vaelen collaboration. |
| `ui.annex.aster.bond.3` | Bond-gated | `T0` | You actually read my schematics instead of nodding politely. I noticed! | Genuine warmth beneath the mad-scientist grin. |
| `ui.annex.aster.bond.4` | Bond-gated | `T0` | Come back in one piece, okay? Nobody else survives my control group. | High-bond send-off (Comrades or Romance). |

---

## 3. The Circlet Guard — The Sparring Hall (`circlet_guard`)

- **Wing / Service:** `sparring` (`room:sparring:l1..l3`) — practice fights (Louise at L1), Train card-remove preview & Duo Challenge Trials (Maelis & Kestra at L2), full 4-officer garrison & Ascension Exam Board (Lady Victoria at L3).
- **Voice Anchors (`boss_4_brief.md` §1, §6.2, §9.1):** Four distinct Quicksilver Gallery officers — rivals who became devoted lovers; warm, protective unit; chains off = trust; rebelled against banished Conservatory zealot offshoot *The Anointed Hand* (Louise never brands anyone unwillingly). Each line below tags its speaker so the UI/VO pass can route portraits directly (`louise` 33, `maelis` 25, `kestra` 23, `victoria` 22).

| Proposed Key | Category | Tier | Draft English Line | Speaker & Context / Translator Note |
| --- | --- | --- | --- | --- |
| `ui.annex.circlet_guard.greet.1` | Greeting | `T0` | Louise: Look who wandered into my ring. Ready to earn your bruises? | **Louise (33)** — bratty, smug commander (`room:sparring:l1`). |
| `ui.annex.circlet_guard.greet.2` | Greeting | `T0` | Maelis: Step inside the circle. My foxfire is banked low for practice. | **Maelis (25)** — composed, slightly smug support caster (`room:sparring:l2`). |
| `ui.annex.circlet_guard.greet.3` | Greeting | `T0` | Kestra: Finally! Warm up fast—I've been itching for a real spar! | **Kestra (23)** — aggressive, focused blade duellist (`room:sparring:l2`). |
| `ui.annex.circlet_guard.greet.4` | Greeting | `T0` | Victoria: Keep your posture upright in this hall, and we will get along splendidly. | **Lady Victoria (22)** — cool, regal mid-range officer (`room:sparring:l3`). |
| `ui.annex.circlet_guard.service.1` | Service | `T0` | Louise: Pick a formation and step in. Practice fights cost you nothing but pride. | **Louise** — launching `practice_fights`. |
| `ui.annex.circlet_guard.service.2` | Service | `T0` | Maelis: Trim the dead weight from your deck before the real floor trims it for you. | **Maelis** — opening `train_card_preview`. |
| `ui.annex.circlet_guard.service.3` | Service | `T0` | Kestra: Bring a partner you trust for the Duo Trials—solo fighters fold fast. | **Kestra** — selecting `duo_challenge_trials`. |
| `ui.annex.circlet_guard.service.4` | Service | `T0` | Victoria: Higher Exam Seals mean all four of us fight at full Gallery tempo. | **Victoria** — opening `ascension_exam_board`. |
| `ui.annex.circlet_guard.upgrade.1` | Upgrade | `T0` | Louise: Decent floor, heavy beams—my hammer won't crack the stone on swing one. | **Louise** — unlocking `room:sparring:l1`. |
| `ui.annex.circlet_guard.upgrade.2` | Upgrade | `T0` | Maelis: Two more officers on the roster. Your drills just got a lot smarter. | **Maelis** — upgrading to `room:sparring:l2` (+Maelis/Kestra). |
| `ui.annex.circlet_guard.upgrade.3` | Upgrade | `T0` | Victoria: Full garrison assembled. The Ascension board is now open for inspection. | **Victoria** — upgrading to `room:sparring:l3` (+Victoria, Exam Board). |
| `ui.annex.circlet_guard.upgrade.4` | Upgrade | `T0` | Kestra: New practice rack's up! Last one to blunt a blade buys supper! | **Kestra** — general Sparring Hall upgrade / `decor:guard_rack`. |
| `ui.annex.circlet_guard.bond.1` | Bond-gated | `T0` | Louise: Chains stay on the rack off duty. You've earned a seat on our side of the rope. | **Louise** — high-trust warmth (chains off = trust, `boss_4_brief.md` §6.2). |
| `ui.annex.circlet_guard.bond.2` | Bond-gated | `T0` | Maelis: Louise never marks anyone who didn't choose it. Respecting that matters to us. | **Maelis** — bond-gated trust referencing Louise's code (`boss_4_brief.md` §9.1). |
| `ui.annex.circlet_guard.bond.3` | Bond-gated | `T0` | Kestra: I pulled Victoria out of a bad fight once—I'd pull your squad out too. | **Kestra** — bond-gated loyalty (`boss_4_brief.md` §6.2). |
| `ui.annex.circlet_guard.bond.4` | Bond-gated | `T0` | Victoria: Rivals make the sharpest allies. Pour a glass with us after your next clear. | **Victoria** — warm unit bond line (Comrades or Romance). |

---

## 4. Seraphine (25) — The Archive (`seraphine`)

- **Wing / Service:** `archive` (`room:archive:l1..l3`) — Field-Note Codex, Enemy Intent Index, Relationship Log, horizontal card-pool curations, Pair Card Library, Storylet/DM Archive, `+1` card reward choice bonus.
- **Voice Anchor (`character_4_brief.md` §2–§5; `lore_bible.md` §5.4):** Composed, polite, precise scholar day-to-day; smug and teasing when duelling or exposing openings; cold and clinical whenever Rose Halo comes up. Carries rapier-and-quill (*"The pen is mightier than the sword, but why not use both?"*); former Conservatory classmate and rival to Sabine (*Marginalia*).

| Proposed Key | Category | Tier | Draft English Line | Context / Translator Note |
| --- | --- | --- | --- | --- |
| `ui.annex.seraphine.greet.1` | Greeting | `T0` | Good evening. Please keep ink away from the field notes on the right desk. | Standard Archive arrival (`room:archive:l1`). |
| `ui.annex.seraphine.greet.2` | Greeting | `T0` | Welcome back. Your last engagement yielded three fascinating intent patterns. | Post-run scholarly greeting. |
| `ui.annex.seraphine.greet.3` | Greeting | `T0` | The pen is mightier than the sword, though I prefer keeping both within reach. | Signature rapier-and-quill greeting (`character_4_brief.md` §4). |
| `ui.annex.seraphine.greet.4` | Greeting | `T0` | Mind the margins if you browse the ledger. I just finished indexing Stage 1. | Everyday Archive greeting. |
| `ui.annex.seraphine.service.1` | Service | `T0` | Every published enemy step is logged here. Read before you improvise. | Opening `field_note_codex` / `enemy_intent_index`. |
| `ui.annex.seraphine.service.2` | Service | `T0` | A sharper card pool beats raw force. Let us curate what you draft next. | Opening `card_pool_curations`. |
| `ui.annex.seraphine.service.3` | Service | `T0` | Pair combos require timing, not sentiment. Review the library before embarking. | Opening `pair_card_library`. |
| `ui.annex.seraphine.service.4` | Service | `T0` | Correspondence and hub notes are filed chronologically. Nothing goes missing here. | Opening `storylet_dm_archive`. |
| `ui.annex.seraphine.upgrade.1` | Upgrade | `T0` | Proper shelving at last. A cluttered archive is an invitation to error. | Unlocking `room:archive:l1`. |
| `ui.annex.seraphine.upgrade.2` | Upgrade | `T0` | The Pair Card Library is catalogued. Your squad's drafting options just widened. | Upgrading to `room:archive:l2` (`pair_card_library`). |
| `ui.annex.seraphine.upgrade.3` | Upgrade | `T0` | Research desk complete. Expect an extra card option when the pressure climbs. | Upgrading to `room:archive:l3` (`card_reward_choice_bonus`). |
| `ui.annex.seraphine.upgrade.4` | Upgrade | `T0` | Fine lighting, clean ledgers—almost as orderly as the Conservatory used to be. | General Archive upgrade / `decor:seraphine_shelf`. |
| `ui.annex.seraphine.bond.1` | Bond-gated | `T0` | Sabine still leaves bandage lint on my margins, yet I find I no longer mind. | Mid-bond line nodding to Sabine (*Marginalia* / classmate warmth). |
| `ui.annex.seraphine.bond.2` | Bond-gated | `T0` | Rose burned the courtyard alone—I proved it in ink. I will not hide files from you. | Clinical, high-trust line referencing her Rose Halo investigation (`character_4_brief.md` §2). |
| `ui.annex.seraphine.bond.3` | Bond-gated | `T0` | You expose an opening almost as cleanly as I do. Almost. | Playful duellist-scholar teasing once trust is established. |
| `ui.annex.seraphine.bond.4` | Bond-gated | `T0` | Stay a moment after the briefing. My notes can wait five minutes for good company. | High-bond warmth (Comrades or Romance). |

---

## 5. Translator-Brief & `strings.csv` Readiness Summary

- **Total proposed keys:** **64** (`16` × `4` residents), all strictly `T0`, single-line, zero printf placeholders needed (keeps localization word-order flexible across languages), zero explicit or suggestive content.
- **Namespace alignment:** All keys follow `ui.annex.<resident>.<greet|service|upgrade|bond>.<1..4>`, cleanly extending the existing `ui.annex.*` prefix in `game/i18n/strings.csv` (`ui.annex.verity.*`, `ui.annex.aster.*`, `ui.annex.circlet_guard.*`, `ui.annex.seraphine.*`).
- **Speaker prefix note for Circlet Guard:** The `Louise:` / `Maelis:` / `Kestra:` / `Victoria:` prefixes in §3 are included so the draft works even in a single-label bark banner; if the future Annex bark UI renders a dedicated speaker nameplate, those prefixes can be stripped cleanly before importing into `game/i18n/strings.csv` and `game/i18n/GLOSSARY.md`.
- **Not wired yet:** Per Issue `#188`, `game/i18n/strings.csv`, `game/i18n/GLOSSARY.md`, and `docs/localization/TRANSLATOR_BRIEF.md` remain untouched until the owner approves the lines.
