# Thread F: how a meta currency and a home base fit Rogue Play

Status: research, guidelines not rules. Nothing here is decided.

Question from the owner: a persistent between-runs meta currency plus an upgradeable home base (a much bigger "Tendrils" from Ship of Fools, with Fallout 4 / Riftbreaker-style base building). Source of this note: repo docs only, no web research. Where I infer, the text says **[infer]**. Estimates of cost are mine and marked **[est]**.

Not found (skipped as instructed): `docs/planning/research/romance/final.md` on `agent/grok` and `docs/planning/research/spire-codex/lessons.md` on `agent/gemini` do not exist yet. `docs/planning/research/meta-economy/` was empty when I started.

---

## 1. Takeaways first

1. **The docs have no base, no hub, no meta currency.** The only persistent layer is the pair relationship meter ([`game_design_document.md`](../../../design/game_design_document.md) §3.1; [`character_2_brief.md`](../../../design/characters/character_2_brief.md) §2.3: "a per-pair integer in the save profile"). A base is new design, not a fix to a documented gap, except for one real gap: pair scenes have no designed venue (section 4).
2. **Best fit is a small, slot-based hub, not free placement.** Free grid building (Fallout 4 / Riftbreaker style) has no support in any pillar or roadmap and breaks a solo-dev budget of 20-25 h/week ([`ROADMAP.md`](../../../moon/ROADMAP.md) §9 footer) **[infer]**.
3. **Thalassa cannot be a base resident.** Canon: "remade and not returning" ([`lore_bible.md`](../../../design/bibles/lore_bible.md) §8 item 8), "a boss and not a kept trophy" (§6.1), staying "because she wants to, never as coerced" (§6.1). Other defeated figures can be vendors only with a fiction that explains why they keep fighting you in later runs (open gap, section 11).
4. **Best vendor/trainer candidates:** Verity (alchemy), Aster (workshop), the Circlet Guard (sparring), Seraphine (archive). Weak fits: Prelate (reports to Nyx), Michiko (cold domination), the twins (final boss pair). All **[infer]**, reasons in section 3.
5. **Keep the meta currency out of the sim.** Marks stay run-only ([`run_structure.md`](../../../design/run_structure.md) §5.4). Meta effects must enter a run only as a frozen, serialised loadout in the replay header, or byte-identical replays break (section 7).
6. **Month 4 and the slice should not include any of it.** The docs already recommend no shop, no currency, no potions in the slice ([`run_structure.md`](../../../design/run_structure.md) §9, §10 row 8). Cheap prep that fits: the profile schema, the replay header, a T0 "camp" screen showing the pair meter (section 8).
7. **Adult content ships two ways in the docs.** Owner decision says explicit is allowed in the base game; the Steam research recommends T1 base plus T2 DLC. Base scenes need to work under both (section 6).
8. **Biggest scope multiplier is the roster:** 36 characters at launch ([`ROADMAP.md`](../../../moon/ROADMAP.md) D9) versus bespoke rooms per pair. Use shared room templates (section 9).

---

## 2. What the docs say today

| Topic | Source | What it says |
| --- | --- | --- |
| Pillars | [`game_design_document.md`](../../../design/game_design_document.md) §2 | Only pillars 1 (stance weaving) and 4 (deterministic simulation) are present. Numbers 2 and 3 are missing. |
| Persistent layer | GDD §3.1 | One relationship meter per pair, persistent across runs, filled by fighting together. Thresholds unlock pair combos and story scenes. Full meter plus pair side-quest unlocks the strongest combos. |
| Meta-progression | [`character_2_brief.md`](../../../design/characters/character_2_brief.md) §2.3 | Meter is "persistent across runs (meta-progression), never reset by a lost run", "Nothing fills it in a solo run", lives as "a per-pair integer in the save profile". |
| Run economy | [`run_structure.md`](../../../design/run_structure.md) §5.4 | Option 1: "Conservatory marks (salon script) as a run-only currency", shops sell cards, potions, occasional artifact. Option 2 (recommended for slice): no shop, no currency. All prices [H]. |
| Between-run layer | `run_structure.md` §6 last paragraph | "Relationship meters are a different layer: they are persistent across runs." |
| Rest node | `run_structure.md` §4 | Heal one third [H]; proposal adds Smith (upgrade) or Train (remove card). No story-scene seat except the Thalassa field note. |
| Content tiers | GDD §4 | T0 safe (UI, menus, icons, environments); T1 suggestive, no nudity; T2 explicit, nudity and sex between consenting adults. "Every asset carries a tier tag." |
| Duo bosses | GDD §6 | Proposal only: Nyxara with Thalassa, Vaelen with Aster. Tiers and stages TBD. |
| Roster | [`ROADMAP.md`](../../../moon/ROADMAP.md) D9 | 36 characters, 8 core in two squads of about 4, 28 templated; deep pair content is "the 6 pairs inside each squad". No Early Access. |
| Slice | `ROADMAP.md` §9; [`production_roadmap.md`](../../../design/production_roadmap.md) §3 | Month 4 plans the slice (2 characters, ~25 cards each, 1 stage); months 5-8 build it; demo months 9-12 (2-3 characters, 1 stage). |
| Determinism | `ROADMAP.md` Gate G2; [`rules-v0.md`](../../../../game/docs/rules-v0.md) §9 | Byte-identical replay logs; run seed derives per-fight seeds via SplitMix64, "one seed replays the whole run". |
| Ship of Fools | [`enemy_design.md`](../../../design/enemy_design.md) header (superseded) | Mentioned only as a run-loop model. Tendrils, Fallout 4, Riftbreaker appear nowhere in the repo **(grep)**. |

---

## 3. Who could live at the base

Constraints that apply to everyone: every character is 18-60 ([`run_structure.md`](../../../design/run_structure.md) header, owner 2026-11-13); relationships are "willing and consensual" ([`lore_bible.md`](../../../design/bibles/lore_bible.md) §2); no new minor-adjacent characters.

### 3.1 Playable cast (natural residents)

| Character | Source | Possible base role **[infer]** |
| --- | --- | --- |
| Charlotte (28) | lore §5.1 | Commander's desk: run launch, difficulty, party select. |
| Scarlett | lore §5.2; character_2 §2.3 | Black-market / "fixer" stall (candles, perfume, contraband relics). Her post-full idles ("camp... idles", character_2 §2.3) already imply a camp. |
| Sabine (24) | lore §5.3 | Infirmary: heals, potion slots (supports the potion proposal in run_structure §5.3). |
| Seraphine (25) | lore §5.4; [`character_4_brief.md`](../../../design/characters/character_4_brief.md) | Archive: field notes, lore codex, ledger of stolen stats. |

### 3.2 Defeated bosses and elites as vendors or trainers

| Figure | Canon constraint | Fit | Role if used **[infer]** |
| --- | --- | --- | --- |
| Thalassa | Not returning; not a trophy; stays by choice (lore §6.1, §8) | **No.** | Appears only as a portrait or the field note (run_structure §7). |
| Verity Nightshade (40) | "Proposal, not canon": Conservatory-affiliated reagent supplier to Vaelen (lore §6.4). Random elite. | Good | Apothecary: potions, Allure-delta consumables. Needs owner call on affiliation. |
| Aster Kensington | Conservatory employee; collaborates with Vaelen (lore §6.2); "will do anything for knowledge" | Good, with a leak risk | Workshop: relic upgrades. Vaelen link means she may pass info to the enemy; could be a story hook, or a conflict with the GDD §6 duo plan. |
| Circlet Guard (Louise 33, Maelis 25, Kestra 23, Lady Victoria 22) | Quicksilver Gallery officers; "unit's warmth" (lore §6.2a). Rotates with Aster at stage 2. | Good | Sparring hall: practice fights, card-remove "Train" service. Four bodies means four portraits. |
| Rose-Halo Prelate (33) | Nyx's willing pet, spies for her, envious of Thalassa (lore §6.4) | Weak | Could be an informant who sells intel (also a spy risk). |
| Cord-Bound Bailiff (31) | Salon enforcer (enemy_bible §5.0) | Fair | Quartermaster or door guard; low story cost. |
| Michiko, Izumi, Tsuki | Revolutionary, cold domination, raises the dead (lore §6.4) | Weak | Late-game guest at best. |
| Vaelen, Nyxara | Final bosses; captor and brander (lore §6.3) | No | None. |
| Constructs (Sparring Mannequin, Chime-Heart Bell, Ember-Retort Still) | Exam apparatus (lore §3.2) | Good, cheap | Fixtures: training dummy, alarm bell, brazier/alchemy still. No dialogue, no tier issue. |

Open question, not answered in the docs: why would a defeated examiner help the party and still fight it next run? See section 11, gap 5.

---

## 4. Relationship meter and pair side-quests

What exists: thresholds Acquainted, Tolerated, Leaned on, Full-gated ([`character_2_brief.md`](../../../design/characters/character_2_brief.md) §2.3). Charlotte and Scarlett have touch scenes at thresholds 2 and 3 and a guilt scene at 4. Charlotte and Sabine ("Field notes") open "at the second threshold... on a rest node" ([`character_3_brief.md`](../../../design/characters/character_3_brief.md) §10.1). Romance is a separate optional yes.

**Real gap:** scenes are tied to "a rest node" (character_3 §10.1) or "camp, map and victory-screen idles" (character_2 §2.3), but run_structure §4 only defines heal / Smith / Train for rests, and "camp" is defined nowhere. A base solves this, but it can also duplicate rest-node scenes. The owner needs to pick one venue per scene.

| Meter feature | Possible base hook **[infer]** |
| --- | --- |
| Threshold reached | Unlocks a room prop or idle (a shared table, a hammock) and a replayable scene in a gallery. |
| Full meter, side-quest not done | Show the "locked mark and a one-line hint" UI already specified (character_2 §2.3). |
| Side-quest done (e.g. Thalassa killed with both) | Scene fires at the next base visit; room gets its post-full idle set. |
| Marginalia, Field notes, Sterile field | Scenes stay at in-run rest nodes (current text) and are replayable from the base. |
| Meter fill | Must stay fight-only: "fills while they fight together"; "Nothing fills it in a solo run". A base date or gift must not fill it, unless the owner changes the rule. |

Scope warning: D9 says 6 deep pairs per squad (12 total); only 4 pairs have any text (C+S, C+Sab, S+Sab, Sab+Ser). Per-pair rooms do not scale.

---

## 5. Meta currency kept separate from run marks

| Currency | Scope | Source | Status |
| --- | --- | --- | --- |
| Conservatory marks | Run only | Fights, shops (run_structure §5.4 option 1) | Proposal, not canon |
| Meta currency | Profile, survives death | Not defined | This note: placeholder name `M` |

Guidelines **[infer]**:
- Two wallets, two names, two UI colours. Never reuse the word "marks".
- Marks left at run end are lost (or convert at a fixed lossy rate, owner call). No `M`-to-marks conversion inside a run.
- `M` buys only things that are frozen into the run start (loadout, unlocks, services), never run-time purchases.
- Pay `M` on events the docs already define: boss defeat, first-time defeats, pair threshold crossings. These are deterministic outputs of a replay, so `M` earned can be recomputed from a replay.
- Slice recommendation stands: no currency and no shop ([`run_structure.md`](../../../design/run_structure.md) §5.4 option 2).

---

## 6. Tier tags and shipping (T0 / T1 / T2; core vs DLC)

| Base element | Suggested tag **[infer]** | Ships in |
| --- | --- | --- |
| Hub screen, menus, build/upgrade UI, vendor stock lists | T0 (GDD §4: UI, menus, icons, environments) | Core |
| Room backgrounds, props | T0 | Core |
| Character portraits and idles | T1 (characters start at T1, GDD §4) | Core |
| Pair threshold scenes (suggestive) | T1 | Core |
| Explicit scene variants | T2 | See below |

Conflict in the docs:
- Owner decision 2026-11-12: "explicit adult content is allowed in the Steam/PC base game" ([`run_structure.md`](../../../design/run_structure.md) header; [`production_roadmap.md`](../../../design/production_roadmap.md) §3; [`character_2_brief.md`](../../../design/characters/character_2_brief.md) §2.3 "may both be in the base game (owner)").
- [`steam-adult-dlc-research.md`](../../steam-adult-dlc-research.md) Recommendation: "T1 Steam base game plus a separate T2 Steam DLC, with T2 assets kept out of the base depot", because the Content Survey needs all uploaded adult content disclosed "even if that content is locked". That file calls itself a guideline and says chat decisions can supersede it. The DLC is "often unavailable in China, Germany, and Saudi Arabia".

Design consequence for the base, valid under either choice:
1. **Scene slots, not scenes.** A base scene is a slot with a T1 variant and an optional T2 variant. If the T2 asset is absent (DLC not owned or region-blocked), the slot plays T1. Quests, meters and `M` rewards never depend on the T2 variant.
2. **Profile stores flags, not asset ids.** Save data records "scene X unlocked", not a path into the DLC depot.
3. **Replay gallery respects the same fallback.**
4. **Tier of a clip follows its source still** ([`video-assets-roadmap.md`](../../video-assets-roadmap.md) P0-3). Tier decisions for romance content route to Kimi and Mistral (same file, P1-A2); protected filter files are not touched by this work.
5. **Video is not ready.** The owner rejected all six pilot takes (video-assets-roadmap §2 items 33-34) and set "rigs by default for characters; a few video clips for presented moments" (item 8). Base scenes should be stills and rigs first.

---

## 7. Conflicts with the deterministic seeded engine

Facts: pure `step(state, action)`, seeded streams, replay log ([`ROADMAP.md`](../../../moon/ROADMAP.md) Week 2, G2); run seed to fight seeds by SplitMix64 ([`rules-v0.md`](../../../../game/docs/rules-v0.md) §9); "each subsystem owns its own stream; do not share" (`game/src/cpp/rules_core/rng.hpp`); relationship check is "a `relationship >= n` requirement on combo cards" (character_2 §2.3).

| Risk | Why it matters | Mitigation **[infer]** |
| --- | --- | --- |
| Same seed, different result | Unlocked card pools, starting relics and HP bonuses change draws and rewards. | Replay header holds a **profile snapshot** (loadout list, relationship integers, content version, rules version). Replay = seed + snapshot. |
| Relationship integers already break "seed alone replays" | Combo cards read `relationship >= n`. | Treat as precedent: snapshot is required anyway. |
| Meta effects that bypass rules | A base bonus applied in GDScript would not be in the log. | Meta bonuses are data modifiers applied at run init, in canonical sort order, by `rules_core`. |
| Hub randomness | Vendor stock rolled with run RNG contaminates streams. | Hub uses its own stream, seeded from a profile counter, rolled once and persisted. |
| Bot simulation and seed checker (ROADMAP §6, `rp_sim`) | Mixed profiles pollute balance data. | Fixed profile presets for sims: "fresh", "mid", "maxed". Balance on "fresh". |
| Co-op | Two players, two profiles; lockstep on the core ([`ROSTER-COOP-001.md`](../../../../game/docs/decisions/ROSTER-COOP-001.md) staging 4). | Host snapshot or intersection of unlocks. Open question for local co-op: whose base? |
| Save corruption or edits | A bad profile makes replays unreproducible. | Hash the snapshot in the replay header. |

Nothing in the base needs the C++ core except the snapshot inputs. The hub itself can be GDScript plus JSON, outside the sim **[infer]**.

---

## 8. Month 4 and slice versus later

Docs baseline: Month 4 is hook pair 4, `HOOK-FINAL.md`, slice plan, hot-seat test ([`ROADMAP.md`](../../../moon/ROADMAP.md) §9). Slice build months 5-8 (production_roadmap §3). Demo months 9-12 with 2-3 characters and 1 stage. Slice recommendation: no shop, currency, potions, events, or full artifact pool ([`run_structure.md`](../../../design/run_structure.md) §9, §10 row 8).

| When | Fits | Does not fit |
| --- | --- | --- |
| Month 4 | Write the profile schema (relationship ints only). Decide the replay header (seed + snapshot hash). Paper note on who owns the camp venue for scenes. | Any currency, vendor, room art. |
| Slice (months 5-8) | A T0 "camp" screen: run start, shows the Charlotte-Scarlett meter and its locked hint, a still-based scene gallery. Optional: 1 vendor stall, if the owner reverses the slice recommendation. | Shop economy, potions, base upgrades. |
| Demo (months 9-12) | The same camp, 2-3 characters, a handful of presented scenes. Tendril-style first unlocks (2-3 services) only if the slice test passes. | Free placement, wave defence. |
| Launch | Slot-based hub from layouts A or B. | Layout C, unless post-launch. |
| Post-launch | Layout C, extra squads, DLC rooms. | n/a |

Note: the prototype `game/data/map/act_1_map.json` already contains `event` and `shop` node kinds even though run_structure §3 says they are "not designed"; check intent before building on it.

---

## 9. Scope cost per option **[est]**

Unit: one still or rig asset set = 1 art unit. Cost depends on the 20-25 h/week budget (ROADMAP §9 footer) and the clip pipeline not yet shipping (video-assets-roadmap §2).

| Option | Art units | Systems | Writing | Relative size |
| --- | --- | --- | --- | --- |
| Profile schema + replay header only | 0 | Small (JSON, hash) | None | S |
| T0 camp screen (menu, meter display, gallery) | 3-6 UI + 1 background | Small | Hints only | S |
| Layout A, "Billet" | ~6 (1 room, 5 hotspots) + roster idles | Medium (loadout, services) | Short barks per host | M |
| Layout B, "Annex" | ~10-14 (7 rooms) + 4-6 NPC portrait sets | Medium-large (unlock tree, `M` ledger, services) | Per-NPC barks, defeat-unlock lines | L |
| Layout C, "Garrison" | 25+ (grid pieces, 3 tiers each, bunks for 36) | Large (placement, save, upgrade, passive output) | Large | XL |
| Per extra pair scene (T1) | 1-3 stills + text | Small | Medium | S each, 12 pairs minimum |
| T2 variant per scene | +1-3 stills | DLC depot, fallback logic | Same | +S each, plus Steam review time |

---

## 10. Three candidate layouts (proposals, not decisions)

All three assume: the hub is T0 UI, `M` separate from marks, meta effects enter runs only through the frozen loadout.

### Layout A: "The Billet" (small, slot-based)

Fiction **[infer]**: the squad's own quarters. Fits lore §4.1 (squad exists, home undefined).

| Room / hotspot | Who | Service |
| --- | --- | --- |
| Map table | Charlotte | Start run, party, difficulty tier |
| Quartermaster | Scarlett | Starting relic loadout; spend `M` |
| Infirmary cot | Sabine | Potion slot, starting-HP tweak |
| Archive shelf | Seraphine | Field-note codex, scene gallery |
| Yard | Sparring Mannequin (fixture) | Practice fights |

Upgrades: 3 levels per hotspot, bought with `M`. No defeated figure appears. Size M. Best fit for the slice and demo.

### Layout B: "The Annex" (Tendril-style hub; defeated figures unlock)

Fiction **[infer]**: the party commandeers a disused Conservatory wing, using the exam fiction that stages are "exams" (lore §2, §3). Each first defeat unlocks a room.

| Room | Resident | Unlock | Service |
| --- | --- | --- | --- |
| Command room | Charlotte | start | Run launch, difficulty |
| Parlour | Pair scenes | pair thresholds | Scene gallery, post-full idles |
| Infirmary | Sabine | start | Potions, heal bonuses |
| Archive | Seraphine | start | Field notes, codex |
| Apothecary | Verity | defeat her once | Consumables (subject to owner call on affiliation) |
| Workshop | Aster | defeat her once | Relic upgrades, energy-bank style artifacts |
| Sparring hall | Circlet Guard | defeat once | Train (remove card), practice |
| Back door | Bailiff or a construct | defeat once | Security, intel on elite rolls |

Not included: Thalassa (canon), the twins, Michiko. Size L. Needs the section 11 fiction fix.

### Layout C: "The Garrison" (base-building lite, Riftbreaker/Fallout 4 inspired)

Fiction **[infer]**: a fortified wing with build slots, bunks for the roster.

| Layer | Content |
| --- | --- |
| Grid | 12-16 build slots, 3 tiers each |
| Roster | Bunks for up to 36 characters; core pairs get quarters, templated characters share barracks by tag/archetype (matches D9 "share bonds by tag or archetype [S]") |
| Production | Salvaged construct parts from defeated mobs become `M` or crafting inputs |
| Services | All of A and B, plus a recruiter and per-squad rooms |
| Pressure | None; no wave defence. Raids are the runs themselves. |

Size XL; conflicts with solo-dev hours and the card pillar. Treat as post-launch stretch **[infer]**.

---

## 11. Contradictions and gaps found in the docs

1. GDD §2 lists pillars 1 and 4 only; §1 ends at "two hooks:" with nothing after it ([`game_design_document.md`](../../../design/game_design_document.md)).
2. [`ROADMAP.md`](../../../moon/ROADMAP.md) has no §3, but D4 ("superseded by §3"), the content-tier "-by-design rules (§3)" and the closed items O1/O11/O14 all point to it.
3. [`run_structure.md`](../../../design/run_structure.md) §3 says shop and event nodes are "not designed"; `game/data/map/act_1_map.json` has `event` and `shop` nodes.
4. Explicit content: base game by owner decision (run_structure header, 2026-11-12; production_roadmap §3) versus T1 base plus T2 DLC in `steam-adult-dlc-research.md`. [`character_2_brief.md`](../../../design/characters/character_2_brief.md) line 4 says "Tier T1 in the base game". GDD §4 does not say where T2 ships.
5. No fiction for why defeated bosses and elites return in each run, or what happens to them in the world. Canon says Thalassa is "not returning" (lore §8) yet she is fought every run.
6. No definition of "camp", where the squad lives, or any save-profile schema (character_2 §2.3 only says "per-pair integer in the save profile").
7. Pair scenes are tied to rest nodes, but run_structure §4 gives rests no story function except the Thalassa note.
8. Lore §7 pair table omits Seraphine and Sabine ("Marginalia"), documented in character_3 §10.3 and character_4 §5. D9's "6 pairs inside each squad" is far above the 4 pairs written.
9. Roster size: D9 and GDD §5 say 36 at launch; [`production_roadmap.md`](../../../design/production_roadmap.md) §3 and [`ROSTER-COOP-001.md`](../../../../game/docs/decisions/ROSTER-COOP-001.md) say 3-5 at first paid release and 4-6 at 1.0 (ROSTER-COOP-001 says roster size is "superseded by D9").
10. "Month 4 slice": run_structure §9 is titled Month 4, but production_roadmap §3 builds it in months 5-8 and ROADMAP §9 puts only the plan in month 4.
11. Whether replays include a profile snapshot is undefined, though relationship-gated cards already make seed-only replay insufficient.
12. Who fills the meter in a solo run with an AI partner is left open ("if a solo run ever carries an AI partner", character_2 §2.3).
13. Verity's Conservatory affiliation is "proposal, not canon" (lore §6.4), which blocks using her as a vendor.
14. Ship of Fools, Tendrils, Fallout 4 and Riftbreaker are referenced nowhere in the repo, so the owner's intent for those references is not captured in any doc.
