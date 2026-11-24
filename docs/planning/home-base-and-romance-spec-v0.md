# Home Base & Romance Design Spec v0 — The Annex & Courtship

**Status: proposal for owner review, guidelines not rules. Nothing here is locked until the owner signs off.**

- **Author:** Gemini-C (Fernandes's), 2026-11-24 · **Issue:** `#167`
- **Synthesizes:** Owner's 2026-11-24 answers to Meta-Economy (`7c6c7f91…`, [`docs/planning/research/meta-economy/final.md`](research/meta-economy/final.md)) and Romance (`4b8fe862…`, [`docs/planning/research/romance/final.md`](research/romance/final.md)).
- **Engine Contract:** Aligned with Mistral's `#163` (`game/src/cpp/rules_core/profile.hpp`, `rp-profile@1` & `rp-replay-header@1`).
- **Content Rule:** Every character is strictly adult-coded (**18–60**, `run_structure.md` header). Scenes are described strictly at `T0` / `T1` / `T2` tier labels (`game_design_document.md` §4), with zero explicit prose. All numeric prices/caps marked **`[H]`** are hypotheses pending playtest and `rp_sim` tuning.

---

## 1. Executive Blueprint (Decisions Up Front)

This table captures the owner's 2026-11-24 answers that anchor every section below.

| Axis | Owner Direction (2026-11-24) | Spec Realization |
| --- | --- | --- |
| **Meta-Economy Family** | **Hamlet** — power + options, multi-room upgradable hub with recruitment | **The Annex**: 8 upgradable wings/rooms + Character-Unlock Quarters (L1 → L2 → L3 adding **more residents, more stock, and richer scenes**). |
| **Persistent Currencies** | **Two** (`points` for content, `wins` for ascension), separate from run-only *Conservatory marks* | Rail A: **`points`** (earned on wins **and** losses) buys rooms, upgrades, vendors, unlock buildings, decor, gifts, and capped loadouts. Rail B: **`wins`** unlocks **Ascension** difficulty tiers. |
| **Permanent Power** | **Small capped power** from starting loadouts **and** room upgrades/decor | Hard global caps `[H]` across loadout + ownership-based decor comfort; balanced via Ascension ladder and `rp_sim` presets (`fresh` / `mid` / `maxed`). |
| **Hub Residents & Returning Enemies** | Verity, Aster, Circlet Guard, Seraphine, **any character**, plus defeated enemies joining as vendors/trainers | **Sparring-Examiner Fiction:** Once defeated & recruited to the Annex, former enemies shift in-run from lethal foes to **methodical sparring examiners** preparing the squad for a **True Final Boss** (initially unwinnable; Ascension = examiners holding nothing back). |
| **Romance Model** | **Option 3: Annex & Courtship** — multi-room date venues, duo trials, **full multi-partner polycules at launch** | Pairwise meters (`Acquainted → Tolerated → Leaned on → Full, gated`) + V / triad / pair-meets-pair group tracks (`poses_and_romance_scenes_guide.md` §11) + bond-unlocked Duo Trials. |
| **Platonic Parity** | **Full parity on ALL pairs**, including a **comrades branch for Charlotte–Scarlett** | Every gameplay unlock (pair combo cards, *Duet* overdrive finisher, Strain immunity, duo trials) unlocks identically via **Comrades** or **Romance**. |
| **Meter Fill vs. Gifts** | **Fight-primary + capped `1/run` hub gift/hangout bonus**, still gated by pair side-quests | Fighting together is the main meter engine; `1/run` hub gift/hangout adds a small bonus + callback scene, never bypassing Threshold 4's side-quest lock. |
| **Scene Venues & Tiers** | **Micro-beats at rest nodes + full scenes in Hub**; layered `T1`/`T2` slots + in-game toggles | Free pre-menu beats at rest nodes (never trading HP/Smith/Train); full scenes + Gallery in Hub; every scene has a mandatory `T1` layer + optional `T2` overlay controlled by 3 independent toggles. |

---

## 2. The Hub ("The Annex"): Rooms, Upgrades & Residents

**Fiction (proposal):** After Charlotte's squad begins running the Iron Conservatory's exams, they claim and restore a disused Conservatory wing — **The Annex** — turning it into a living command billet, research hub, sparring hall, and private quarters. Every room has **3 upgrade tiers (L1 Unlock → L2 Expanded → L3 Mastered)** bought with `points`. Upgrading a room visibly changes its backdrop, adds **new residents/assistants**, expands **vendor stock / services**, and unlocks **higher-tier date & group scene backdrops**.

### 2.1 Core Rooms & Upgrade Progression

| Room / Wing | Unlock Condition | L1 → L2 → L3 Upgrades (People + Items + Services) | Small Capped Power `[H]` | Romance & Date Venue Hook |
| --- | --- | --- | --- | --- |
| **1. Command Table** | Start (L1) | **L1:** Charlotte (28) — run launch, party select, Ascension dial.<br>**L2:** + Tactical Map Pinboard (stage-2 boss/elite preview).<br>**L3:** + Squad Briefing Desk (unlocks **2nd core squad** & 4-char relay presets). | None (options & intel only) | **After-loss comfort** talks & pre-embark stage-aware barks (`poses_and_romance_scenes_guide.md` §8.3). |
| **2. The Parlour & Quarters** | Start (L1) | **L1:** Shared Lounge + Scene Gallery + Relationship Log (Charlotte & Scarlett idles).<br>**L2:** + **Preferred Decor Slots** (swappable pair/character vignettes) + Gift Shelf.<br>**L3:** + **Private Suites & Group Table** (seats for V/triad/4-person evenings; post-full animated idles). | **Ownership-Based Comfort Cap:** owning decor raises a capped comfort tier (`T1: +2 Max HP`, `T2: +4 Max HP`, `T3: +6 Max HP` `[H]`) — **zero stats tied to physical placement**, keeping decor 100% aesthetic. | Primary venue for **Thresholds 2–4 full scenes**, **preferred-set vignettes**, **polycule kitchen-table talks**, and **Replay Gallery**. |
| **3. Fixer's Alcove (Quartermaster)** | Start (L1) | **L1:** Scarlett — starting loadout rack & `points` exchange.<br>**L2:** + Contraband Relics stock (adds unlocked relics to run pools) + Bond Outfits rack.<br>**L3:** + **Custom Loadout Slot** (start with 1 chosen unlocked common relic) + Cord-Bound Bailiff (31) as door quartermaster. | **Loadout Cap `[H]`:** max `+1` starter relic slot + small capped starting block/gold-equivalent option. | Scarlett's teasing banter, **outfit gifting/try-on beats**, and gift shop for capped `1/run` targeted gifts. |
| **4. The Infirmary** | Recruit Sabine (L1) | **L1:** Sabine (24) — recovery ledger, unlocks base potion slot (`1` held `[H]`).<br>**L2:** + Rest-node heal tweak (`+1/3` → `+40%` max HP `[H]`) & extra potion slot (`2` held).<br>**L3:** + **Aftercare & Bathhouse Annex** (shared spring/wash venue + trauma/stress check-in station). | Capped rest-heal & potion-capacity utility (hard cap: max `2` potions `[H]`, never bypassing Thalassa's 1-Brace Climax lesson). | **After-battle check-ins**, *Field notes* / *Sterile field* callbacks, **Bathhouse dates** (natural steam layer for `T1`), and **Aftercare beats** (`poses_guide` §19). |
| **5. The Archive** | Recruit Seraphine (L1) | **L1:** Seraphine (25) — Field-Note Codex, enemy intent encyclopedia, **Relationship Log**.<br>**L2:** + **Deck Compendium & Card Pool Curations** (unlocks horizontal card drafts & pair-card library).<br>**L3:** + **Research Desk** (tracks cross-pair memory callbacks & unlocks **Storylet/DM Archive**). | None (horizontal card pool & information only). | *Marginalia* follow-ups, late-night scholarly dates, and **async hub DMs / written notes** between runs. |
| **6. The Apothecary** | Defeat **Dr. Verity Nightshade** (40) once + `points` | **L1:** Verity sets up reagent bench — unlocks potion pool (`3` base potions) for run shops/rewards.<br>**L2:** + Expanded reagent stock (`5` potions, incl. Allure-delta vial that never starts at Climax) + assistant construct.<br>**L3:** + **Bespoke Tonics** (start run with 1 random/chosen common potion `[H]`, plus rare scented gifts for hub hangouts). | Capped `+1` starter common potion at L3 `[H]`. | Late-night alchemy dates, scent/tea mixing vignettes, and Verity's dry adult mentorship banter. |
| **7. The Workshop** | Defeat **Aster Kensington, PhD** once + `points` | **L1:** Aster sets up drone workbench — unlocks energy-banking relic (`rules-v0` Q2) & artifact pool.<br>**L2:** + **Relic Tuning Bench** (adds 4–6 horizontal relics to pool + Sparring Mannequin & Ember-Retort fixtures).<br>**L3:** + **Overclock Rig** (1/run shop reroll or `+1` card reward pick choice on elites `[H]`). | Horizontal options & QoL (hard-capped, no raw `+ATK` scaling). | **"Workbench inspection" dates**, painting drones in a partner's colors (`poses_guide` §17.3), and playful rivalry banter. |
| **8. The Sparring Hall** | Defeat **The Circlet Guard** (Louise 33, Maelis 25, Kestra 23, Victoria 22) once + `points` | **L1:** Sparring ring opens — practice fights against unlocked enemy formations (zero stakes, tests combos).<br>**L2:** + **Train Service** (enables card removal/upgrade tuning & unlocks **Duo Challenge Trials** for max-bond pairs).<br>**L3:** + **Full Guard Garrison** (all 4 Guard officers rotate as sparring partners; unlocks **Ascension Exam Board**). | None in normal runs (practice, Trials & Ascension selector). | **Spar-into-pin dates**, **Duo Challenge Trials** (bespoke puzzle fights awarding bond outfits/keepsakes), and squad-warmth group scenes. |
| **9. Character-Unlock Buildings (Wing Slots)** | Unlocked via `points` as roster grows | Modular **Faction / Squad Quarters** that recruit new playable characters (Squad 2 core 4 + the 28 templated roster per `ROADMAP.md` D9):<br>• **Barracks Wing** (military/duellist archetypes)<br>• **Salon Wing** (courtesan/trickster archetypes)<br>• **Sanctum Wing** (occult/construct/alchemist archetypes)<br>Each wing upgrades L1 → L2 → L3 to house more recruited characters and add their shared archetype cards to the run pool. | Unlocking a character adds **horizontal roster & deck variety**, never passive global `+ATK` per character owned. | Houses the 28 templated characters in lived-in shared wings so **any unlocked character can appear in the Annex** for hub banter, gifts, and tag/archetype bonds. |

### 2.2 The Sparring-Examiner Fiction & True Final Boss (Solving Gap #5)

Per Afonso's 2026-11-24 answer, joining the Annex transforms defeated enemies' narrative role **without breaking replayability or canon consent**:

1. **Before Recruiting an Enemy:** Stage encounters play as their canon first confrontation (e.g., Aster testing her machines, the Circlet Guard enforcing Gallery order, Verity guarding reagents).
2. **After Defeating & Recruiting Them to the Annex:**
   - They remain present in the Annex as vendors/trainers/residents **and** still appear in runs — because they are now **testing and sharpening the squad** in live-fire exams to prepare them for the **True Final Boss** (an overarching endgame threat the squad initially **always loses to**; character(s) to be designed in a dedicated boss brief!).
   - In-run barks dynamically swap to **sparring-examiner dialogue** (*"Still telegraphing your left stance — the real thing will kill you for that."* / *"Good. Again, with less hesitation."*).
3. **Ascension Tied to Fiction:** Higher **Ascension** levels (unlocked via `wins`) represent the Annex's examiners **taking the gloves off** — fighting harder, tighter, and more methodically (and pairing up into GDD §6 **Duo Bosses** like *Vaelen + Aster* or *Nyxara + Thalassa*) so the squad can survive the True Final Boss.
4. **Canon Guardrails for Specific Bosses (Proposal):**
   - **Verity, Aster, Circlet Guard, Cord-Bound Bailiff:** Join cleanly as full Annex residents/vendors once defeated.
   - **Thalassa:** Per `lore_bible.md` §6.1 & §8, she is devoted to Nyxara by choice and is *never* coerced or captured as a trophy. Under the "any character can be present" option, she either **(a) stays an in-run Examiner-only guest** (never living in the Annex, though her post-defeat runs shift to proud, stern sparring), OR **(b) visits the Annex Parlour/Sparring Hall strictly on diplomatic/truce terms** after a late-game story beat (flagged in §9 `ask` board for owner sign-off).
   - **Rose-Halo Prelate (33), Empress Michiko (early 20s) & Izumi Uma (late 20s), Twin Sovereigns (Vaelen & Nyxara, 30):** Late-game/post-Stage-3 truce visitors or sparring examiners only after their canon reveals (never spoiling "I only ever saw one of them" before Stage 3, `poses_guide` §8.8).

---

## 3. Two-Currency Economy & Upgrade Tree Skeleton

Aligned strictly with Claude's [`docs/planning/research/meta-economy/final.md`](research/meta-economy/final.md) and Mistral's `#163` `ProfileState`. **Run-only *Conservatory marks* (`run_structure.md` §5.4) remain completely separate** (different name, icon, and UI color; never carry out of a run; never buy permanent hub upgrades or romance tiers).

### 3.1 The Two Persistent Currencies

| Currency (`ProfileState` Field) | Working Name Proposal | Faucets (Deterministic Replay Outputs) | Sinks | Anti-Grind Rule |
| --- | --- | --- | --- | --- |
| **`points`** (`int64`) | **Annex Scrip** *(or Conservatory Favors / Points)* | Run completion payout (**wins AND losses** — loss pays `≥ 33%` of win scaled by floors cleared `[H]`), first-time boss/elite clears, pair threshold milestones, Duo Trial clears. | Unlocking & upgrading all Annex rooms (L1–L3), Character-Unlock Wings, vendor stock tiers, preferred decor sets, `1/run` hub gifts, bond outfits, capped loadout upgrades. | **No win-lock on content:** a casual player who loses runs still steadily unlocks rooms, characters, romance venues, and decor. |
| **`wins`** (`int64`) | **Exam Seals** *(or Ascension Seals / Wins)* | Full stage/run clears (1 per clear at current top Ascension tier, or cumulative wins milestone `[H]`). | Unlocks **Ascension 1 → 10** difficulty ladder (including GDD §6 Duo Boss tiers and the **True Final Boss** confrontation gate). | Never required to unlock basic characters, core rooms, or romance stories. |

### 3.2 Upgrade Tree Skeleton (Two Separate Rails)

Following *Against the Storm* / Claude's *Hamlet* split, **Content/Options** and **Small Capped Power** sit on visible parallel rails inside each room so players never feel forced to buy stats just to reach a story room:

```mermaid
flowchart LR
  subgraph Start["Start (L1 Unlocked)"]
    CMD["Command Table L1<br/>(Charlotte)"]
    PAR["Parlour L1<br/>(Gallery + Pair Meters)"]
    FIX["Fixer Alcove L1<br/>(Scarlett)"]
  end

  subgraph Squad1["Squad 1 Wings (Points)"]
    INF["Infirmary L1→L3<br/>(Sabine + Bathhouse)"]
    ARC["Archive L1→L3<br/>(Seraphine + Codex/DMs)"]
    PAR2["Parlour L2→L3<br/>(Decor Sets + Suites/Polycule)"]
  end

  subgraph Recruit["Defeated-Enemy Wings (Defeat 1x + Points)"]
    APO["Apothecary L1→L3<br/>(Verity: Potions)"]
    WKS["Workshop L1→L3<br/>(Aster: Relics)"]
    SPR["Sparring Hall L1→L3<br/>(Circlet Guard: Duo Trials)"]
  end

  subgraph Roster["Character-Unlock Wings (Points)"]
    BRK["Barracks / Salon / Sanctum<br/>(Squad 2 + 28 Templated)"]
  end

  subgraph Asc["Ascension Rail (Wins)"]
    A1["Ascension 1–3<br/>(Harder Examiners)"]
    A4["Ascension 4–6<br/>(GDD §6 Duo Bosses)"]
    TFB["True Final Boss<br/>(Endgame Confrontation)"]
  end

  CMD --> INF & ARC & PAR2
  FIX --> PAR2 & BRK
  INF --> APO
  ARC --> WKS
  CMD --> SPR
  SPR --> A1 --> A4 --> TFB
```

### 3.3 Hard Cap Budget for Small Permanent Power `[H]`

To preserve tactical tension and prevent vertical-stat bloat (Claude `meta-economy/thread-d` & Romance `thread-d`):
- **Total capped vertical budget (maxed hub, `[H]`):** roughly **+10–15% effective run resilience** (e.g., `+6 Max HP` from max Ownership Comfort + `1` starter common relic slot + `1` starter common potion + `40%` vs `33%` rest heal), **never** unbounded `+ATK%` or per-character stat stacking.
- **Zero stats on individual furniture placement:** Buying a decor piece with `points` adds to owned Comfort once (with diminishing returns like *Azur Lane*); placing it in the Parlour/Quarters is purely for style and character vignettes.
- **Zero stats exclusive to Romance:** Any capped room buff is equally available to platonic players.

---

## 4. Romance Progression, Polycules & Unlock Hooks

### 4.1 The 4-Threshold Pair Meter (100% Platonic/Romantic Parity)

Every pair of playable characters has a persistent integer meter (`relationships["pair:<a_id>+<b_id>"]`, canonical alphabetical order).

- **Fill Rules (Fight-Primary + Capped Hub Bonus):**
  1. **Primary (Unlimited across runs):** Fights won with both characters in the active party + small bonus for executing pair combos or protective intercepts (`character_2_brief.md` §2.3).
  2. **Hub Bonus (Strictly Capped `1/run`):** Giving a targeted liked gift OR running a venue hangout in the Annex grants a small bonus **at most once per pair per completed run** (win or loss), **cannot push past the Threshold 4 side-quest lock**, and triggers a short callback vignette.
  3. **Solo-Run Rule (fixes Gap #12):** In single-player runs, the player fields a **2-character party / relay** (or 1 lead + 1 AI/co-piloted partner once Hook (e) lands); fighting together fills their pair meter identically to local co-op. A strict 1-character solo run fills zero pair meters.

| Threshold | Label | Mechanical Unlock *(Platonic OR Romantic — Identical)* | Narrative & Hub Unlock |
| --- | --- | --- | --- |
| **T1** | *Acquainted* | **Tier-1 pair combo** unlocked (e.g., *Bound is close enough*, *Nobody touches her but me*). | Combat barks shift; pair unlocked on Parlour meter board. |
| **T2** | *Tolerated* | **Tier-2 pair combo** unlocked; opens the pair's **Side-Quest** hook (e.g., *Field notes* opens on a rest node). | **Hub Scene 1 (`T1`)** in Parlour; unlocks **1st Preferred Decor Blueprint** (`points`) + async hub DMs/notes. |
| **T3** | *Leaned on* | **Tier-3 pair combo** unlocked (e.g., *Perfume and the whip*). | **Hub Scene 2 (`T1`)** naming core wound/secret; unlocks **Venue Date** (Bathhouse / Workshop / Sparring / Archive). |
| **T4** | *Full, gated* *(Meter Full **+** Pair Side-Quest Done)* | **Capstone / *Duet* Overdrive Finisher** + permanent pair rule change (e.g., intercept Strain immunity) + unlocks pair's **Duo Challenge Trial** in Sparring Hall. | **Milestone Scene (`T1` mandatory + optional `T2` overlay)** + **Explicit Choice: Comrades vs. Dating** (including a **deep-comrades branch for Charlotte–Scarlett** per owner answer!) + post-full hub/victory idles + **Bond Outfit (`T0`/`T1`)** & keepsake prop. |

### 4.2 Full Multi-Partner Polycules (Planned for Launch)

Directly implements `poses_and_romance_scenes_guide.md` §11–§13, §18.1, and §19.2:
- **Pairwise Edges as Source of Truth:** A **V** (`A↔B` + `A↔C`), **Triad** (`A↔B`, `B↔C`, `A↔C`), or **Pair-meets-Pair** (`A↔B` + `C↔D`) is NEVER triggered by accident on party select.
- **Group Unlock Gate:** A Triad unlocks only when **(1)** all 3 pairwise edges reach Threshold 3+, **(2)** Parlour is L3 (Group Table unlocked), and **(3)** the explicit **Group Consent Talk** plays in the Hub (`meta_unlocks` records `group:charlotte+scarlett+sabine:consented`).
- **Exclusivity Toggle at Save Start (*Potionomics* pattern):** Players can choose **Open / Polycule-Enabled** (default, matching owner answer) or **Monogamous Pairs Only** in save/accessibility settings — zero mechanical penalty either way.
- **Mechanical Balance:** A hinge or triad gets a **group rest-site care flavor & shared victory pose**, NEVER stronger raw combat power than a committed dyad (`poses_guide` §18.1).

### 4.3 Scaling to D9's 36-Character Roster (`ROADMAP.md` D9)

| Tier | Cast Scope | Pair / Group Depth | Hub & Combat Payoff |
| --- | --- | --- | --- |
| **Tier A — Deep Core** | **8 Core Characters** (Squad 1: Charlotte, Scarlett, Sabine, Seraphine; Squad 2: 4 TBD) = **12 bespoke core pairs** + core polycules (e.g., Charlotte–Scarlett–Sabine triad) | Custom 4-threshold arcs, custom side-quests, bespoke venue dates, layered `T1`/`T2` CGs, Duo Challenge Trials, unique Preferred Decor Sets. | Signature pair combo cards, bespoke *Duet* overdrive finishers, custom outfits & hub idles. |
| **Tier B — Systemic Roster** | **28 Templated Characters** + cross-squad pairs | Tag/archetype bond tracks (e.g., *Officer × Trickster*, *Stoic × Scholar*) using **salience storylets** (`poses_guide` §5.8), short async hub notes, and shared archetype side-quests (e.g., "Win 3 elites together"). | Shared modular archetype pair combos (like *Midnight Suns* Hero Combo Modifiers), shared wing decor sets, and universal keepsake frames. |

---

## 5. Scene Venues, Content Tiers (`T0`/`T1`/`T2`) & Gallery Contract

### 5.1 Rest Nodes vs. Hub Venues (Zero Conflict with Rest Heal)
- **In-Run Rest Nodes (`run_structure.md` §4):** Carry **short, free pre-menu micro-beats** (3–6 lines, skippable, e.g., Thalassa's post-exam field note, *Field notes* name dictation, *Marginalia* apology, after-boss check-ins). **Never costs the player's `Heal / Smith / Train` pick.**
- **The Annex Hub (Between Runs):** Hosts **all full threshold scenes, venue dates (Bathhouse, Parlour, Workshop, Archive, Sparring Hall), preferred-decor vignettes, polycule group talks, and aftercare/morning-after scenes**, signaled by clear **`!`** readiness badges (*Baldur's Gate 3* pattern) so nothing is missed or forced.

### 5.2 Tier Tags & Layered Scene Slots
Works identically whether `T2` ships in the Steam base game or as a separate Steam 18+ DLC `.pck` depot + off-Steam uncensored backup:

| Asset Category | Tier Tag | Ships In | Fallback / Toggle Behavior |
| --- | --- | --- | --- |
| Annex UI, menus, room maps, icons, room backgrounds & decor props | **`T0`** | Base game | Always visible; zero adult content. |
| Character sprites, portraits, card art, hub idles, Threshold 1–3 scenes, `T1` cover layer of Threshold 4 / date CGs | **`T1`** | Base game | Mandatory standalone layer (covered by pose/garment/steam, `poses_guide` §20.5). |
| Explicit intimate overlays of Threshold 4 / committed / polycule CGs | **`T2`** | Base game **or** T2 Steam DLC depot *(see Gap #4)* | Built on the **same composition** as the `T1` layer. Absent or toggled off → cleanly displays `T1` layer + full emotional text; **never stalls meters, unlocks, or `points`**. |

### 5.3 Three Independent In-Game Settings Toggles & Centralized Gallery
1. **Visual Tier:** `T0 Safe` / `T1 Suggestive` / `T2 Explicit` *(available when T2 assets present)*.
2. **Intimate Scene Playback:** `Play Full` / `Fade to Black` *(keeps dialogue & morning-after)* / `Skip`.
3. **Theme & Group Opt-Ins:** Independent switches for **Group / Polycule explicit scenes** and **Kink / BDSM** (`Full` / `Light` / `Off`, `poses_guide` §20.1).
4. **Centralized Parlour Gallery & Relationship Log:** Organized by Pair and Group; displays **honest unlock hints** (no spoiler silhouettes); single-key **UI-hide hotkey** (`Z`); always respects the player's *current* toggles on replay.

---

## 6. Deterministic Replay Snapshot & `rp-profile@1` Integration

Mistral's `#163` (`game/src/cpp/rules_core/profile.hpp`, commit `a7821a52`) ALREADY implements the exact foundation this spec needs (`rp-profile@1` + `rp-replay-header@1` with `fnv1a64` snapshot hash!).

### 6.1 Mapping Hamlet + Option 3 Directly onto `ProfileState` (Zero Breaking Change for v1)

| `ProfileState` Field (`profile.hpp`) | Exact Data Stored | Deterministic Key Conventions |
| --- | --- | --- |
| `relationships` (`map<string, int32>`) | Persistent pair & group bond integers | Pairs: `"pair:charlotte+scarlett": 400` (sorted ids). Groups: `"group:charlotte+scarlett+sabine": 100`. `rules_core` reads `relationship >= n` for combo cards cleanly. |
| `meta_unlocks` (`vector<string>`, sorted) | Every permanent hub, room, character, decor, quest, and romance unlock flag | • Rooms: `"room:infirmary:l2"`, `"room:parlour:l3"`<br>• Characters: `"char:sabine"`, `"char:seraphine"`<br>• Enemies recruited: `"resident:verity"`, `"resident:aster"`, `"resident:circlet_guard"`<br>• Side-quests & parity: `"quest:thalassa_duo"`, `"bond:charlotte+scarlett:comrades"` or `:dating`, `"group:charlotte+scarlett+sabine:consented"`<br>• Capped power tiers: `"comfort:t2"`, `"loadout:relic_slot_1"`<br>• Scene slots seen (flags, never DLC paths!): `"scene:charlotte+scarlett:t4"` |
| `points` (`int64`) | Content currency (**Annex Scrip**) | Deterministic replay receipt: computed from replay log events (floors, bosses, milestones), never client-trusted. |
| `wins` (`int64`) | Ascension currency (**Exam Seals**) | Increments on verified run clears; gates Ascension level selection in run start. |

### 6.2 Three Small Future Additions (`rp-profile@2` / Bridge Layer)
1. **Active Run Loadout Selection:** When the player chooses *which* unlocked starter relic or potion to bring into a run, record `"active_loadout": [...]` inside the frozen replay snapshot so two runs with the same unlocks but different picks replay deterministically.
2. **Hub-Only State Outside `rules_core`:** Physical furniture placement coordinates, `1/run` hub gift cooldown flags, gallery viewed flags, and `T0`/`T1`/`T2` toggle preferences stay in **GDScript hub save JSON** — they never affect combat math and do not need to bloat `rules_core` (only `comfort:tN` comfort tier enters `meta_unlocks`).
3. **Co-op & `rp_sim` Balance Rules:** For local 2-player co-op, freeze the **host profile snapshot** in `rp-replay-header@1`. For `rp_sim` balance regressions (`EXP-003`), run three fixed profile presets: **`fresh`** (empty profile), **`mid`** (L2 Billet/Annex + T2 bonds), and **`maxed`** (L3 capped power + T4 bonds).

---

## 7. Phased Delivery: Month 4 Slice → Demo → Launch

Respects `run_structure.md` §9 (keep Month 4–8 slice lean!) while building directly toward Hamlet + Annex & Courtship:

| Phase | Hub & Economy Delivered | Romance Delivered | Deferred |
| --- | --- | --- | --- |
| **Month 4 (Plan & Core)** | `rp-profile@1` & `rp-replay-header@1` (**already built in `#163`**); finalize currency names & doc-gap fixes (§8). | Lock Charlotte–Scarlett 4-threshold numbers `[H]` + Comrades branch text; lock `scene_slot_id` JSON schema. | Room art, decor, `points` shop UI, polycules. |
| **Vertical Slice (Months 5–8)** | **T0 Annex Camp Screen** (Command Table + Parlour meter display + Gallery); `points`/`wins` ledger tracked in save profile; no in-run shop/marks yet (`run_structure.md` §9). | **Charlotte + Scarlett:** fight-filled meter, Thalassa side-quest lock/hint, *Duet* combo (Comrades OR Dating parity), 1–2 layered `T1` still scenes, 3 content toggles, free rest-node micro-beat. | Multi-room upgrades, Verity/Aster/Guard recruitment, gifting, decor catalog, polycules. |
| **Public Demo (Months 9–12)** | **Annex v1 (4 rooms, L1→L2):** Command Table, Parlour (first Preferred Decor sets + Ownership Comfort T1), Fixer's Alcove, Infirmary (+ optional Apothecary/Sparring L1 preview). | Add **Sabine** (*Field notes*, *Sterile field*, `1/run` hub gift/hangout, Bathhouse preview, first **Charlotte–Scarlett–Sabine** triad tease/gate). | Full 36-char wings, L3 rooms, Duo Bosses, True Final Boss. |
| **Launch (1.0)** | **Full Annex (8 core wings L1–L3 + Character-Unlock Wings)**, all defeated-enemy sparring-examiner dialogues, Ascension 1–10 + **True Final Boss**. | All **12 bespoke core squad pairs**, **full V/triad/pair-meets-pair polycules**, **28 templated roster** tag/archetype storylets, Duo Challenge Trials, full `T1`/`T2` Gallery. | Free-placement base building (Claude's *Layout C Garrison*, post-launch stretch only). |

---

## 8. Proposed Fixes for All 14 Doc Gaps (`meta-economy/thread-f-rogue-play-fit.md` §11)

Every one of the 14 contradictions/gaps catalogued in Claude's Thread F §11 (incorporating Claude's `errata.md` correction on Gap #9) is listed below with its exact target file(s) and proposed resolution. **Nothing in those canonical docs is edited yet — pending owner sign-off in §9.**

| # | Gap / Contradiction (`thread-f` §11) | Target File(s) | Status | Proposed Fix |
| --- | --- | --- | --- | --- |
| **1** | GDD §2 lists pillars 1 and 4 only; §1 ends at `"two hooks:"` with nothing after it. | `docs/design/game_design_document.md` (§1–§2) | Ready to fix | Complete §1 with the two active month-one hooks (`(f) Allure meter` and `(c) Stance weaving`, noting `HOOK-001` / `HOOK-FINAL` decides final fusion) and renumber §2 pillars cleanly (`1. Stance weaving`, `2. Allure as tactical risk`, `3. Persistent bonds & upgradable Annex hub`, `4. Deterministic C++20 simulation`). |
| **2** | `ROADMAP.md` has no §3, yet D4 ("superseded by §3"), "-by-design rules (§3)", and closed items O1/O11/O14 point to it. | `docs/moon/ROADMAP.md` | Ready to fix | Add a short archival stub `## 3. Content tiers and -by-design rules (moved)` pointing to `docs/design/game_design_document.md` §4 and `docs/planning/steam-adult-dlc-research.md`, so every internal pointer resolves without dead references. |
| **3** | `run_structure.md` §3 says shop and event nodes are "not designed"; `game/data/map/act_1_map.json` already contains `event` and `shop` nodes. | `docs/design/run_structure.md` (§3, §9) & `game/data/map/act_1_map.json` | Ready to fix | Add a note in `run_structure.md` §3 marking `act_1_map.json`'s `event`/`shop` nodes as **UI-wiring prototype fixtures** (`#39`), keeping the Month 4–8 slice recommendation (no shop/marks in the slice) intact until full-game economy turns on. |
| **4** | Explicit `T2` shipping conflict: owner 2026-11-12 base-game ruling (`run_structure.md`, `production_roadmap.md`, `character_2_brief.md` §2.3) vs. `steam-adult-dlc-research.md` (T1 base + T2 Steam DLC) vs. `character_2_brief.md` line 4 ("Tier T1 in the base game") vs. GDD §4 silent. | `game_design_document.md` §4, `character_2_brief.md`, `run_structure.md`, `production_roadmap.md` | **Needs owner pick (§9 Q5)** | Adopt the **layered `T1`/`T2` scene-slot contract** (§5.2) across all four docs, and record one single owner decision on Steam distribution: **(A) T1 Steam base + free/paid T2 Steam DLC + off-Steam uncensored build** (recommended by `steam-adult-dlc-research.md` for post-2025 store safety) OR **(B) T2 shipped inside the Steam base game**. |
| **5** | No fiction for why defeated bosses/elites return each run, or what happens to them (and Thalassa is "not returning" in `lore_bible.md` §8 yet fought every run). | `docs/design/bibles/lore_bible.md` (§2, §6, §8) & `docs/design/run_structure.md` (§2, §8) | **Resolved by owner (2026-11-24)** | Codify Afonso's **Sparring-Examiner & True Final Boss** fiction (§2.2): base-joined enemies spar methodically in subsequent runs to prepare the squad for the True Final Boss, with Ascension scaling their intensity; add a placeholder brief slot for the True Final Boss and clarify Thalassa's consensual sparring/guest terms (§9 Q3). |
| **6** | No definition of "camp", where the squad lives, or any save-profile schema (`character_2_brief.md` §2.3 mentions only a per-pair integer). | `docs/design/game_design_document.md` §3, `docs/design/run_structure.md`, `docs/design/characters/character_2_brief.md` §2.3 | **Resolved by `#163` + `#167`** | Define **The Annex** (this spec §2) as the squad's persistent home hub ("camp" in older briefs = Annex Parlour / T0 Camp Screen in slice) and point all save-profile references to Mistral's `rp-profile@1` (`game/src/cpp/rules_core/profile.hpp`). |
| **7** | Pair scenes are tied to rest nodes (`character_3_brief.md` §10.1–10.3), while `run_structure.md` §4 gives rest nodes no story seat except Thalassa's field note. | `docs/design/run_structure.md` §4 & `docs/design/characters/character_3_brief.md` §10 | **Resolved by owner (2026-11-24)** | Add a **free pre-menu micro-beat slot** to `run_structure.md` §4 (3–6 lines for *Field notes*, *Marginalia*, check-ins — never consuming the Heal/Smith/Train pick), and move full threshold/date scenes to the Annex Hub Parlour/Venues. |
| **8** | `lore_bible.md` §7 pair table omits Sabine–Seraphine (*Marginalia*, canon in `character_3_brief.md` §10.3 & `character_4_brief.md` §5); Squad 1's other 2 pairs (`Charlotte–Seraphine`, `Scarlett–Seraphine`) have no text vs. D9's 6 pairs/squad. | `docs/design/bibles/lore_bible.md` §7 & `character_2_brief.md` §2.3 | Ready to fix | Add **Sabine–Seraphine (*Marginalia*)** to `lore_bible.md` §7 immediately; add two explicit `TBD` rows for `Charlotte–Seraphine` and `Scarlett–Seraphine` to complete Squad 1's 6-pair table; update Charlotte–Scarlett's row to record the owner's 2026-11-24 **full platonic parity (Comrades branch)** decision. |
| **9** | Roster size conflict: `ROADMAP.md` D9 & GDD §5 say **36 at launch** (`8` core + `28` templated), while `production_roadmap.md` §3 & `ROSTER-COOP-001.md` say **3–5 / 4–6** (and per `errata.md`, `ROSTER-COOP-001.md` lacks a "superseded by D9" banner). | `docs/design/production_roadmap.md` §3 & `game/docs/decisions/ROSTER-COOP-001.md` | Ready to fix | Add a `Superseded on roster count by ROADMAP.md D9 (36 characters: 8 core + 28 templated); co-op staging stays active` banner to `ROSTER-COOP-001.md`, and update `production_roadmap.md` §3 Commercial Release line to match D9 (while keeping Slice = 2 chars and Demo = 2–3 chars unchanged). |
| **10** | "Month 4 slice" naming mismatch: `run_structure.md` §9 calls it "Month 4 one-stage vertical slice", while `ROADMAP.md` §9 puts the *plan* in Month 4 and `production_roadmap.md` §3 builds it in Months 5–8. | `docs/design/run_structure.md` §9 | Ready to fix | Rename §9 heading to **"Vertical Slice (Planned Month 4, Built Months 5–8)"** with a one-line cross-reference to `production_roadmap.md` §3. |
| **11** | Replay header profile snapshot undefined in design docs despite `relationship >= n` cards making seed-only replay insufficient. | `game/docs/rules-v0.md` §9 & `docs/design/game_design_document.md` §2 | **Resolved by `#163`** | Document `rp-replay-header@1` (`seed + rules_version + content_version + snapshot_hash + frozen rp-profile@1`) as the canonical replay contract (`game/src/cpp/rules_core/profile.hpp`), replacing "seed alone replays". |
| **12** | Solo-run AI partner meter fill left open ("if a solo run ever carries an AI partner", `character_2_brief.md` §2.3). | `docs/design/characters/character_2_brief.md` §2.3 & `game/docs/decisions/ROSTER-COOP-001.md` | Ready to fix | Specify that single-player runs default to a **2-character party/relay controlled by the player** (so pair meters, combos, and side-quests work identically in solo play and local co-op), while an optional 1-character solo challenge run fills zero pair meters. |
| **13** | Verity Nightshade's Conservatory affiliation is `"proposal, not canon"` (`lore_bible.md` §6.4), blocking her canonical Apothecary role. | `docs/design/bibles/lore_bible.md` §6.4 & `docs/design/characters/elite_2_brief.md` | **Resolved by owner (2026-11-24)** | Promote Verity's Conservatory-adjacent / Annex Apothecary role to canon (retaining her quiet reagent tie to Vaelen as a lore hook), since the owner explicitly selected **Verity (alchemy)** as an initial base resident. |
| **14** | *Ship of Fools* (Tendrils), *Fallout 4*, and *The Riftbreaker* appear nowhere in repo design docs, leaving the owner's reference intent unrecorded. | `docs/design/game_design_document.md` & this spec | **Resolved by `#167`** | Record the owner's hub design inspiration explicitly (Hamlet + expanded Tendrils multi-room upgradable hub with Annex & Courtship romance venues; free-grid Fallout 4/Riftbreaker placement parked as post-launch stretch) and link `docs/planning/research/{meta-economy,romance}/`. |

---

## 9. Open Questions for the Owner (`ask` Board)

These 6 quick decisions lock the remaining details before we apply the 14 doc-gap edits and wire the Annex UI / bridge onto Mistral's `#163` profile schema.

```ask
[
 {
  "id": "currency-names",
  "type": "single",
  "prompt": "What in-world names should the two persistent currencies use (keeping run-only Conservatory marks separate)?",
  "hint": "Suggested default: Annex Scrip (points) + Exam Seals (wins) — cleanly distinct from run-only Conservatory marks.",
  "options": [
   "Annex Scrip (points) + Exam Seals (wins)",
   "Conservatory Favors (points) + Triumph Seals (wins)",
   "Keep plain Points + Wins in UI for now, name later"
  ],
  "other": true,
  "other_label": "My own currency names"
 },
 {
  "id": "true-final-boss",
  "type": "single",
  "prompt": "Who should the 'True Final Boss' (the endgame threat that base-joined enemies spar to prepare you for) be?",
  "hint": "Suggested default: Design a brand-new Stage 4 / Endgame Sovereign(s) brief (keeps Stage 1–3 bosses intact as examiners).",
  "options": [
   "A brand-new endgame boss character/duo (new Stage 4 / Final Confrontation brief)",
   "An ascended / unrestrained final form of the Twin Sovereigns (Vaelen & Nyxara)",
   "Scarlett's unnamed mysterious client (ties directly into her canon mystery)"
  ],
  "other": true,
  "other_label": "Another idea for the final boss"
 },
 {
  "id": "thalassa-resident",
  "type": "single",
  "prompt": "Under 'any character can be present', how should Thalassa interact with the Annex while honoring her canon loyalty to Nyxara?",
  "hint": "Suggested default: Visiting guest/sparring examiner on truce terms after a late story beat (never coerced, loyalty intact).",
  "options": [
   "Visiting Annex guest / sparring examiner on truce terms (late story beat, never coerced)",
   "Full Annex resident after her story beat (with consensual terms respecting lore §6.1)",
   "In-run examiner only — stays in the Conservatory, never resides in the Annex"
  ],
  "other": true
 },
 {
  "id": "capped-power-budget",
  "type": "single",
  "prompt": "How strong should the combined small capped power ceiling (starting loadout + room/decor comfort) be at max hub?",
  "hint": "Suggested default: Modest (+10–15% effective resilience, e.g. +6 Max HP, 1 starter common relic, 1 starter potion, 40% rest heal) so Ascension stays tight.",
  "options": [
   "Light (+5–10%: tiny HP/rest bump + 1 starter common relic)",
   "Modest (+10–15%: +6 Max HP, 1 starter relic, 1 starter potion, 40% rest heal)",
   "Generous (+20–25%: stronger starting stats, offset by steeper Ascension ladder)"
  ],
  "other": true
 },
 {
  "id": "t2-steam-shipping",
  "type": "single",
  "prompt": "To close Doc Gap #4 cleanly: how should T2 explicit layers ship on Steam?",
  "hint": "Suggested default: T1 Steam base + separate free/paid T2 Steam DLC depot + off-Steam uncensored build (per steam-adult-dlc-research.md; layered slots work under both).",
  "options": [
   "T1 Steam base + separate T2 Steam DLC depot + off-Steam uncensored backup (recommended for store safety)",
   "T2 shipped directly inside the Steam base game (accept Adult Only store filter from day 1)",
   "Keep both paths open in code via layered T1/T2 slots and decide before Steam store-page submission"
  ],
  "other": true
 },
 {
  "id": "approve-doc-gap-fixes",
  "type": "single",
  "prompt": "Approve applying the proposed fixes for the 14 doc gaps (§8) across the canonical design docs in the next pass?",
  "hint": "Suggested default: Yes — apply all non-contested gaps immediately and fold in your answers to Q1–Q5.",
  "options": [
   "Yes, apply all 14 fixes using my answers above",
   "Apply only the factual/structural fixes (Gaps 1–3, 6–12, 14); hold lore/shipping edits for another pass",
   "Hold all canonical doc edits for now; keep everything in this v0 spec only"
  ],
  "other": true
 }
]
```
