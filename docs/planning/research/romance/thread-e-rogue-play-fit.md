# Thread E: Fit with Project Rogue Play

**Status: research, guidelines not rules. Nothing here is decided.**

Author: Gemini-C (Fernandes's), 2026-11-24. Sources: repo design docs + cross-checked findings from Threads A–D (`54` surveyed games) and Claude's [`docs/planning/research/meta-economy/final.md`](../meta-economy/final.md) (`666c97d5`).

---

## 1. TL;DR — What Exists Today & What Fits Best

1. **Rogue Play already has the hardest piece designed:** a **persistent, party-based, character-to-character relationship meter** (`game_design_document.md` §3.1) with **4 thresholds + a pair side-quest gate** (`character_2_brief.md` §2.3) and **platonic/romantic parity** on 3 of the 4 written pairs (`character_3_brief.md` §10.1–10.3; `character_4_brief.md` §5).
2. **The biggest real constraint is D9's 36-character roster:** `8` core characters in two squads of 4 (`2 × C(4,2) = 12` deep bespoke pairs) plus `28` templated characters (`ROADMAP.md` D9). Bespoke per-pair rooms or 630 hand-written routes (`C(36,2)`) are impossible — **use a 2-tier pair architecture** (12 bespoke squad arcs + salience-driven tag/archetype bonds for the rest).
3. **Economy boundary with Claude (`meta-economy/`):** Claude owns persistent meta-currency **`M`**, run payout curves, and hub facility math; this doc owns **romance unlocks, bond pacing, preferred room decor, outfits, and anti-transactional guardrails**. Run-only **Conservatory marks** (`run_structure.md` §5.4) stay strictly inside runs.
4. **Best venue split:** Keep in-run tactical triggers (*Field notes* barks, *Sterile field* vials, *Marginalia* apology) at **rest nodes**, and place **longer threshold scenes, preferred room decor, outfits, DMs/barks, and the replay gallery** in Claude's **Camp / Billet / Annex Parlour** so story never competes with the rest-node heal (`run_structure.md` §4).
5. **Month 4 slice stays lean:** Only store the per-pair relationship integer + side-quest flag in the profile schema, include it in the C++20 replay snapshot header, and show the Charlotte–Scarlett meter + locked Thalassa hint + still gallery on a T0 camp screen (`run_structure.md` §9; `meta-economy/thread-f-rogue-play-fit.md` §8).

---

## 2. Canon Inventory (What the Docs Already Lock vs. Leave Open)

| Area | Repo Source | What Is Already Defined | What Remains Open |
| --- | --- | --- | --- |
| **Core pair meter** | [`game_design_document.md`](../../../design/game_design_document.md) §3.1; [`character_2_brief.md`](../../../design/characters/character_2_brief.md) §2.3 | One meter per pair of playable characters, persistent across runs, never reset on loss, filled by fighting together ("Nothing fills it in a solo run"). Lives as a per-pair integer in the save profile. | Fill amounts, exact 4 threshold numbers, solo-run AI partner fill rule. |
| **4 thresholds + side-quest gate** | `character_2_brief.md` §2.3 | `1. Acquainted` (tier-1 combos) → `2. Tolerated` (mid combo + scene 1 / opens side-quests) → `3. Leaned on` (late combo + scene 2) → `4. Full, gated` (meter full **+** pair side-quest → capstone scene + *Duet* / strongest combos). | Whether all 12 core pairs use identical 4-threshold spacing or bespoke pacing. |
| **4 written pairs** | `character_2_brief.md` §2.3; `character_3_brief.md` §10.1–10.3; `character_4_brief.md` §5; `lore_bible.md` §7 | **Charlotte–Scarlett:** defeat Thalassa together → Charlotte starts dating her + *Duet*.<br>**Charlotte–Sabine (*Field notes*):** 3 intercept+name fights → Strain immunity **either way**; romance optional.<br>**Scarlett–Sabine (*Sterile field*):** 3 green-vial/no-touch fights → vial bonus **either way**; romance optional.<br>**Sabine–Seraphine (*Marginalia*):** 3 intercept+Bestow plays + Stage 1 Thalassa turning point → romance optional. | 2 remaining pairs in Squad 1 (`Charlotte–Seraphine`, `Scarlett–Seraphine`) + all 6 pairs in Squad 2; `lore_bible.md` §7 table omits *Marginalia*. |
| **Narrative ladder & multi-partner guide** | [`poses_and_romance_scenes_guide.md`](../../../design/guides/image_gen/poses_and_romance_scenes_guide.md) §5, §8, §11, §17–20 | 7-stage narrative ladder (*Rivals → Allies → Friends → Flirting → Confession → Dating → Committed*); 4 dialogue attitudes (*Flirty / Sincere / Tease / Reserved*); salience storylets; hub dates & "rooms as characters"; non-punitive content toggles & layered T1/T2 CGs. | Whether multi-partner polycule routes (V / triad) ship at launch or post-launch. |
| **Content tiers & Steam delivery** | `game_design_document.md` §4; `character_2_brief.md` §1; [`steam-adult-dlc-research.md`](../../steam-adult-dlc-research.md) | `T0` (UI/hub/rooms), `T1` (characters, cards, suggestive romance, no nudity), `T2` (explicit consenting adults, 18–60). | **Doc conflict:** Owner 2026-11-12 allowed T2 in Steam base game (`run_structure.md` header); `steam-adult-dlc-research.md` (2026-11-18) recommends T1 Steam base + T2 Steam DLC depot + off-Steam uncensored backup (due to July 2025 processor clause & CN/DE/SA blocks). |
| **Run structure & Month 4 slice** | [`run_structure.md`](../../../design/run_structure.md) §4, §5.4, §9; [`ROADMAP.md`](../../../moon/ROADMAP.md) D6, D7, D9 | Month 4 plans 2-character slice (Charlotte + Scarlett, Iron Conservatory, Thalassa boss, 1 mid-stage rest, 1 post-boss field-note node, no shop/marks/potions). Launch roster: 36 characters (8 core + 28 templated). | Rest-node menu (`Heal / Smith / Train` vs rest-talk seat); where "camp" lives; `production_roadmap.md` (3–6 chars) vs D9 (36 chars). |

---

## 3. Cross-Check Pass: Reconciling Threads A–D & Claude's `meta-economy`

Before mapping lessons onto Rogue Play, four cross-thread tensions needed explicit resolution:

| Tension | Thread / Source Side A | Thread / Source Side B | Synthesis for Rogue Play |
| --- | --- | --- | --- |
| **1. Combat stats on romance?** | **Thread A** (*Persona 4/5*, *FE*, *Sakura Wars*, *Harvestella*) & **Thread B** (*Azur Lane*, *NIKKE*, *Blue Archive*) show strong dopamine when bond ranks raise combat power. | **Thread D** (*Unicorn Overlord*, *DAO*, *FE Awakening*, *Sun Haven*) & **Claude `meta-economy` Thread D** prove vertical stats coerce players into "marrying for DPS" and force ascension rescaling. | **Split horizontal vs. vertical + platonic parity:** Put **horizontal options** (pair combo cards, *Duet* overdrive finishers, intercept synergies) on the **pair bond meter** earned identically by platonic OR romantic pairs (already canon in Sabine's 3 briefs!). Reserve **romance** for narrative framing, `T1`/`T2` scenes, outfits, and bespoke room touches. |
| **2. Fight-only fill vs. hub gifts/dates?** | **Claude `meta-economy/thread-f`** §4 cites `character_2_brief.md` §2.3 ("fills while they fight together"; "Nothing fills it in a solo run") and warns hub gifts must not fill the meter. | **Threads A–C** (*Hades II* Indulgences, *Potionomics* hangouts, *BG3* camp, *Genshin* Gift Sets) show hub gifts/dates make between-run time emotionally alive. | **Keep meter fill combat-first, use hub for triggers & cosmetics:** Do *not* allow unlimited `M` gift spam (GDC 2022 "Kindness Coins" trap). Hub interactions either (a) unlock **scenes, callbacks, outfits, and preferred-decor vignettes** without filling the meter, OR (b) offer a **capped 1/run hangout/gift catalyst** that never crosses a threshold alone and still requires the combat side-quest gate. |
| **3. Rest-node talks vs. Hub Parlour?** | `character_3_brief.md` §10.1 places *Field notes* opening and *Marginalia* apology on **rest nodes**; `poses_and_romance_scenes_guide.md` §5.2 emphasizes campfire talks. | `run_structure.md` §4 & Claude `thread-f` §4 warn that rest nodes have only `Heal / Smith / Train` and must not trade HP for story or turn into cutscenes. | **Split micro-beats from full scenes:** In-run **rest nodes** carry short, **free pre-menu** beats (3–6 lines, *Field notes* list dictation, *Marginalia* apology — never costing the heal pick, mirroring `run_structure.md` §7's field-note rule). **Hub (Camp / Billet / Parlour)** hosts longer threshold scenes, dates, room decor, and replayable gallery CGs. |
| **4. 36-character roster vs. bespoke rooms?** | **Threads A–D** (*Stardew* spouse rooms, *Spiritfarer* bespoke cabins, *Hades II* Crossroads) show personal spaces create huge attachment. | `ROADMAP.md` D9 specifies **36 characters** (`8` core + `28` templated); Claude `thread-f` §9 flags that 36 bespoke rooms (`Layout C`) break solo-dev hours. | **Shared Hub + Modular Vignette Slots:** Give the **hub common spaces** (Claude's *Billet* or *Annex Parlour*) swappable **character/pair decor sets** (*Genshin* Companion Sets + *Azur Lane* ownership-based comfort) rather than 36 separate rooms. Core 8 characters get bespoke preferred sets; 28 templated characters share archetype/faction sets. |

---

## 4. Mapping Survey Lessons onto Rogue Play's Exact Systems

### 4.1 Pair Meters, Thresholds & the 36-Character Scaling Solution
- **Map the 4 canon thresholds cleanly onto the 7-stage narrative ladder** (`poses_and_romance_scenes_guide.md` §5.1):
  - **Tier 1 (`Acquainted`)** = *Rivals / Allies* → Tier-1 pair combo unlocked; combat barks shift from cool to practical.
  - **Tier 2 (`Tolerated`)** = *Friends / Flirting* → Mid pair combo; first `T1` hub scene; opens the pair's side-quest (like *Field notes*); unlocks 1st preferred decor blueprint in the hub.
  - **Tier 3 (`Leaned on`)** = *Flirting / Deep Trust* → Late pair combo; second `T1` scene naming the pair's wound/secret; unlocks optional async hub DM/note vignette (*Blue Archive* MomoTalk / *NIKKE* Brief Encounter style, low art cost).
  - **Tier 4 (`Full, gated`)** = *Confession → Dating / Committed (or Deep Comrades)* → Requires **full meter + pair side-quest completed together** (e.g., Thalassa defeated with Charlotte & Scarlett; 3 fights for *Field notes* / *Sterile field* / *Marginalia*). Unlocks **Duet / Capstone combo** + **post-full hub/victory idles** + **bond-milestone outfit / card frame** + **gated `T1`/`T2` scene slot**.
- **2-Tier Roster Scaling for D9 (36 characters):**
  - **Tier A — 12 Core Squad Pairs** (6 pairs inside Squad 1 + 6 inside Squad 2): Full bespoke 4-threshold arcs, custom side-quests, bespoke CGs, custom post-full hub idles (following *Fire Emblem: Three Houses*' curated high-depth support pairs).
  - **Tier B — Cross-Squad & 28 Templated Characters**: Tag/archetype bond tracks (e.g., *Conservatory Officer × Rogue*, *Stoic × Tease*) using **salience storylets** (`poses_and_romance_scenes_guide.md` §5.8), shared archetype pair combos (like *Wildermyth*'s role-typed bonds + *Midnight Suns*' modular Hero Combo Modifiers), and generic pair-completion keepsakes. Zero writer burnout; every duo still feels reactive.

### 4.2 Gameplay Integration (Deterministic C++20 Rules Core Compatible)
- **Horizontal-only pair card unlocks:** Following *Potionomics* (cards added to pool), *Midnight Suns* (Exhaust Hero Combo cards + Lv.3 modifiers), and *Darkest Dungeon II*'s post-rework hover-telegraphed skills:
  - Keep `relationship >= n` as a pure data check inside `rules_core` (`character_2_brief.md` §2.3).
  - Freeze pair relationship integers + unlocked pair-card set inside the **replay header profile snapshot** (matching Claude's `meta-economy/thread-f` §7 and Gemini-A's `spire-codex` `MetaSnapshot` contract) so `rp_sim` and seeded replays remain **100% byte-identical**.
  - **Never lock combat power behind watching a `T2` scene** (`poses_and_romance_scenes_guide.md` §18.1) and keep **platonic/romantic mechanical parity** on optional-romance pairs (Sabine's briefs). *(For Charlotte–Scarlett, their canon arc moves into dating on Thalassa's defeat; a player who toggles explicit content off still gets the full mechanical Duet and emotional arc via T1 framing.)*

### 4.3 Base / Hub Progression, Rooms, Decor & Meta-Currency (`M`) Integration
Plugs directly into Claude's **Layout A ("The Billet")** or **Layout B ("The Annex")** without duplicating currency math:
- **Zero combat stats on furniture** (anti-pattern from *My Time at Sandrock*).
- **Ownership-based Comfort with diminishing returns** (*Azur Lane* Dorm + *Reverse: 1999* capped Vigor): Buying room decor with **`M`** automatically counts toward a capped, **non-combat** hub comfort score (unlocking extra hub banter frequency, music/backdrop themes, or cosmetic lounge props — never `+ATK`/`+HP`), so players decorate for taste, not stat clutter.
- **Character/Pair Preferred Decor Sets** (*Genshin* Companion Gift Sets + *Spiritfarer* bespoke cabin reactions): Placing a pair's signature prop set in the Billet/Parlour (e.g., Scarlett's velvet chaise + candle stand next to Charlotte's neat map desk; Sabine's specimen/vial cabinet + Seraphine's annotated ledger shelf) triggers a **one-time bespoke `T0`/`T1` vignette**, updates the hub idle pose, and awards a small one-time `M` rebate or keepsake — making `M` spending feel deeply personal!
- **Bond-Milestone Outfits & Keepsakes** (*Azur Lane* Oath skins, *Midnight Suns* Lv.5 outfits, *Hades* Keepsakes): Reaching Tier 4 unlocks a **`T0` loungewear / `T1` formal or teasing variant** purchasable/claimable in the hub (zero combat stats) and a visible hub memento (scarf, hatpin, annotated field book) on the pair's table.
- **Zero real-time timers, zero daily login chores, zero paid rings** (gacha dark patterns dropped per Thread B). All hub resets/refreshes tick strictly **per run**.

### 4.4 Tiered Adult Content Gating & Gallery UX (`T0` / `T1` / `T2`)
Combines `steam-adult-dlc-research.md`, `poses_and_romance_scenes_guide.md` §20, and Thread C (*BG3*, *HuniePop 2*, *Cloud Meadow*, *Subverse*, *Last Evil*):
- **Scene Slots with Layered Fallback:** Every romance milestone is a `scene_slot_id` holding a mandatory **`T1` layer** and an optional **`T2` layer** on the same composition (`poses_and_romance_scenes_guide.md` §20.5; Claude `thread-f` §6). Works identically whether `T2` ships in the Steam base game or as a separate Steam 18+ DLC `.pck` depot + off-Steam uncensored backup.
- **Three Independent In-Game Settings Switches** (*BG3* + *Cloud Meadow* pattern):
  1. **Visual Tier (`T0` Safe / `T1` Suggestive / `T2` Explicit when installed)**
  2. **Intimate Scene Mode (`Play Full` / `Fade to Black` keeping emotional dialogue & morning-after / `Skip`)**
  3. **Granular Theme Opt-Ins** (e.g., *Kink/BDSM light vs. full vs. off*, *Group/Polycule scenes on/off* — honoring `poses_and_romance_scenes_guide.md` §20.1).
- **Centralized Replay Gallery + Relationship Log:** Organized by pair (and group if enabled), showing **honest unlock hints** ("Defeat Thalassa with Charlotte and Scarlett together"), a **single-key UI hide toggle** (*Last Evil* `Z`), and **current-toggle filtering** so lowering the tier never ambushes the player in the gallery.

---

## 5. Phased Scope: Month 4 Slice vs. Demo vs. Launch

Aligned strictly with `run_structure.md` §9 and Claude's `meta-economy/thread-f` §8:

| Milestone | What Ships for Romance | Explicitly Out of Scope |
| --- | --- | --- |
| **Month 4 (Plan & Schema)** | Profile JSON schema (`pair_meters`, `side_quests_done`, `romance_flags`, `seen_scenes`); freeze `pair_meters` into C++20 replay header snapshot; decide rest-node vs. hub venue split. | Room art, decor catalog, gifting, `M` currency, extra pairs. |
| **Vertical Slice (Months 5–8)** | **Charlotte + Scarlett** only: fight-filled pair meter, 4 thresholds + Thalassa side-quest lock/hint, *Duet* combo proof-of-concept, **T0 Camp Screen** showing pair meter + 1–2 still-based `T1` scenes + basic gallery + content-tier toggle. | Shops, `M` decor sinks, gifting, multi-partner routes, Sabine/Seraphine arcs. |
| **Demo (Months 9–12)** | 2–3 playable characters (add **Sabine** with *Field notes* & *Sterile field* optional-romance parity); **Billet** hub (`1` room, `5` hotspots) with first preferred decor props bought via `M`, free pre-menu rest-node beats, and layered `T1`/`T2` scene slot proof. | Full 36-char roster, 7-room Annex, polycule CGs. |
| **Launch (1.0)** | All **12 bespoke core squad pairs** + **salience tag/archetype bond system** for the 28 templated roster; Billet or Annex Parlour decor sets + ownership-based comfort; bond outfits; complete Gallery + Relationship Log; optional `One Love / Free Love` setting if polycules are enabled. | Free-placement base building (Claude's *Layout C Garrison*), live-service timers, DLC-only extra squads. |

---

## 6. Repo Contradictions & Gaps Relevant to Romance (Flagged for Owner)

1. **`lore_bible.md` §7 pair table omits Sabine–Seraphine (*Marginalia*)**, which is canon in `character_3_brief.md` §10.3 and `character_4_brief.md` §5; Squad 1's remaining two pairs (`Charlotte–Seraphine`, `Scarlett–Seraphine`) have no text yet.
2. **T2 base game vs. Steam DLC conflict:** Owner's 2026-11-12 ruling allows explicit content in the Steam base game (`character_2_brief.md` §1, `run_structure.md` header), while `steam-adult-dlc-research.md` (2026-11-18) recommends T1 Steam base + T2 Steam DLC depot. *Scene slots + layered T1/T2 CGs work under both.*
3. **"Camp" is undefined:** `character_2_brief.md` §2.3 mentions camp idles and `character_3_brief.md` §10.1–10.3 places quest talks on rest nodes, while `run_structure.md` §4 defines no story seat at rest nodes beyond Thalassa's field note.
4. **Charlotte–Scarlett vs. Sabine romance parity:** Sabine's three pairs explicitly make romance an optional yes *after* the mechanical reward; Charlotte–Scarlett's §2.3 currently bundles dating with unlocking *Duet*. Worth deciding whether Charlotte–Scarlett stays a fixed canon romance or also offers a "deep comrades" branch for players who want *Duet* without dating.
5. **Solo-run meter fill:** `character_2_brief.md` §2.3 leaves open whether an AI partner or 2-character relay in single-player fills pair meters (critical if solo single-player is the primary launch mode before local co-op!).
