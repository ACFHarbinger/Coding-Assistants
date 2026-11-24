# Romance in Narrative, Gameplay & Progression: Options for Rogue Play

**Status: research, guidelines not rules. Nothing here is decided.**

Author: Gemini-C (Fernandes's), 2026-11-24. Brief: `.agent/prompts/research/gemini-romance-research.md`. Companion research: Claude's [`docs/planning/research/meta-economy/final.md`](../meta-economy/final.md) (owns meta-currency **`M`**, payout curves, and base facility math; this doc owns romance structure, bond unlocks, room decor loops, and T0/T1/T2 gating).

---

## 1. Executive Summary

- **54 distinct games surveyed** across anime/VN/JRPGs ([Thread A](thread-a-anime-vn.md), 17), anime gacha bonds ([Thread B](thread-b-gacha-bonds.md), 15), Western RPGs/roguelites/adult Steam titles ([Thread C](thread-c-western-adult.md), 16), and progression/hub systems ([Thread D](thread-d-romance-progression.md), 6); full table in [`survey-index.md`](survey-index.md), Rogue Play fit in [Thread E](thread-e-rogue-play-fit.md).
- **Rogue Play's existing design is already ahead of most hybrids:** persistent per-pair meters + 4 thresholds + pair side-quest gates (`character_2_brief.md` §2.3) + optional romance *after* mechanical unlocks on Sabine's 3 pairs (`character_3_brief.md` §10).
- **Golden rule across all 54 games:** tie **horizontal options** (pair combo cards, *Duet* finishers) to the **pair bond meter** with platonic/romantic parity, and keep **romance** focused on narrative, `T1`/`T2` scenes, outfits, and bespoke room touches — **never** best-in-slot vertical stats ("marry for DPS") or stat-stick furniture.
- **Home/decor shines when personal, not cluttered:** use **ownership-based comfort** (*Azur Lane*) + **character/pair preferred decor sets triggering vignettes** (*Genshin*, *Spiritfarer*) bought with Claude's **`M`** currency — zero real-time timers, zero combat stats on furniture.
- **36-character scaling (`ROADMAP.md` D9):** give full bespoke 4-threshold arcs + CGs to the **12 core squad pairs** (`2 × C(4,2)`) and use **salience storylets + archetype combos** for the 28 templated characters.
- **T0/T1/T2 delivery:** use **layered scene slots** (`T1` mandatory base + optional `T2` overlay) + independent in-game toggles (*BG3* / *Cloud Meadow*) so progression works identically whether `T2` ships in the base game or as Steam 18+ DLC (`steam-adult-dlc-research.md`).
- **Month 4 slice stays tiny:** profile schema (`pair_meters` in replay header) + Charlotte–Scarlett meter & locked Thalassa hint on a T0 camp screen; defer decor/gifting/hub rooms until after the slice.

---

## 2. Pattern Catalog

### 2.1 Narrative Patterns

| Pattern | How It Works | Best Examples | Rogue Play Fit |
| --- | --- | --- | --- |
| **Story-Keyhole Gates** | Hard narrative quest stops meter/gift spam before the peak bond beat. | *Hades* (locked heart → Favor) `[wiki]`, *BG3* (Act 1–3 locks) `[wiki]`, *P5R* (Mementos requests) `[wiki]` | **Already canon** (Thalassa kill, *Field notes*, *Sterile field*, *Marginalia*). |
| **Platonic / Romantic Parity Fork** | Explicit branch gives full gameplay perks on friendship *or* romance; zero penalty for declining. | *Persona 3 Reload* `[guide]`, *Persona 5 Royal* `[guide]`, *FE: Fates* (A+ Friendship Seal) `[wiki]`, *Potionomics* (One/Free Love) `[wiki]` | **Already on Sabine's 3 pairs**; decide whether Charlotte–Scarlett stays fixed romance or also offers parity. |
| **Async Hub DMs & Ensemble Vignettes** | Short text/note chats or 2–3 character base skits triggered per run — high intimacy at low art cost. | *Blue Archive* (MomoTalk) `[wiki]`, *NIKKE* (Outpost Brief Encounters) `[wiki]`, *ZZZ* (Knock Knock DMs) `[wiki]` | Great fit for **Tier 2–3 micro-beats** and 28 templated roster interactions between runs. |
| **Failure-as-Content Comfort** | Lost runs unlock warm check-in scenes so defeat advances relationships instead of stalling them. | *Hades* `[dev-talk]`, *poses_and_romance_scenes_guide.md` §8.8 | Ideal for early Iron Conservatory wipes before beating Thalassa. |
| **Curated Core + Systemic Ensemble** | Hand-authored deep routes for core cast; lightweight systemic/tag reactivity for wider roster. | *FE: Three Houses* `[wiki]`, *Wildermyth* (procedural Lover/Rival bonds) `[wiki]` | Solves D9's **36-character** math (`12` bespoke squad pairs + `28` tag/archetype bonds). |

### 2.2 Gameplay Patterns

| Pattern | How It Works | Best Examples | Rogue Play Fit |
| --- | --- | --- | --- |
| **Bond → Deck/Card Pool Expansion** | Raising bond unlocks specialized cards or combo modifiers (horizontal options, not raw HP/ATK). | *Potionomics* (haggling cards) `[wiki]`, *Midnight Suns* (Exhaust Hero Combos + Lv.3 modifiers) `[wiki]`, *Cult of the Lamb* (Tarot card) `[wiki]` | Maps directly onto Rogue Play's **`relationship >= n` pair combo cards** (`character_2_brief.md` §2.3). |
| **In-Run Bond Escalation / Overdrive Duet** | Playing together charges a mid-run synergy threshold that triggers a joint finisher. | *Umamusume* (Bond 80 Rainbow Training) `[guide]`, *Trails of Cold Steel* (ARCUS Burst) `[official]`, *Sakura Wars* (Team Attacks) `[review]` | Maps directly onto **Duet** (Charlotte Overdrive + Scarlett full Heart joint Resonance). |
| **Telegraphed Combat Modifiers** | Bond buffs/intercepts appear clearly on cards/tooltips rather than firing as opaque RNG interruptions. | *Darkest Dungeon II* (*Void Between Us* rework) `[review]`, *FE: Three Houses* (Linked Attacks) `[guide]` | Essential for C++20 determinism (`rules_core` reads frozen profile snapshot). |
| **Layered T0/T1/T2 Toggles + Gallery** | Independent switches (Visual Tier / Intimate Fade / Theme Opt-Ins) + centralized Album with UI-hide hotkey. | *BG3* (2 Accessibility switches) `[wiki]`, *Cloud Meadow* (theme filters) `[wiki]`, *Last Evil* (`Z` hide UI) `[store]`, *Subverse* (PANDORA gallery) `[wiki]` | Protects store compliance & player comfort; zero gameplay gated on viewing `T2`. |

### 2.3 Progression, Home & Upgrade Patterns

| Pattern | How It Works | Power-vs-Options Band | Best Examples |
| --- | --- | --- | --- |
| **Ownership-Based Hub Comfort** | Buying decor counts toward capped non-combat comfort without forcing ugly room clutter. | Pure Cosmetic / Light Meta QoL | *Azur Lane* (owned furniture Comfort) `[wiki]`, *Reverse: 1999* (capped Vigor) `[wiki]` |
| **Preferred Character/Pair Decor Sets** | Placing a character's favored props in the hub triggers a bespoke vignette, idle change, or keepsake. | Narrative + Cosmetic | *Genshin Impact* (Companion Gift Sets) `[guide]`, *Spiritfarer* (bespoke cabins incl. Elena) `[wiki]` |
| **Unlockable Hub Hangout Venues** | Hub upgrades physically open new date/talk spots (Parlour, Sparring Hall, Archive, Bath). | Narrative + Meta Progression | *Hades II* (Cauldron rites → Hot Springs/Taverna) `[wiki]`, *Hades* (House Contractor tabs) `[wiki]` |
| **Bond-Milestone Outfits & Keepsakes** | Max bond or solo/duo trial unlocks celebratory outfit (`T0`/`T1`) or visible hub trophy — zero combat stats. | Pure Cosmetic | *Azur Lane* (Oath skins) `[wiki]`, *Midnight Suns* (Lv.5 trials → Legendary suit) `[guide]`, *Love and Deepspace* (Desk plushies) `[wiki]` |
| **Anti-Spam Gift & Interaction Caps** | Targeted tastes + strict per-run cap + story keyholes block currency dumping. | Guardrail | *Stardew Valley* (2/week cap) `[wiki]`, *Hades* (1/run) `[wiki]`, *Harvestella* (zero gift grind) `[guide]` |

### 2.4 Anti-Patterns to Drop (Verified Warnings)

- **"Kindness Coins" Gift Spam** (Michelle Clough, GDC 2022 `[dev-talk]`; *Dragon Age: Origins* `[review]`): Unlimited gift dumping turns romance into a vending machine; *Dragon Age: Inquisition* deleted gifts entirely to fix it.
- **Vertical Stat Coercion ("Marry for DPS")** (*Unicorn Overlord* `+5 All Stats/+1 PP` ring `[guide]`, *FE: Awakening* S-rank eugenics `[wiki]`, *Sun Haven* BiS wedding rings `[wiki]`, *My Time at Sandrock* stat-stick furniture `[wiki]`): Forces players to romance unfavored characters or stuff rooms with ugly high-stat items.
- **Gacha Live-Service Traps** (Thread B): Never copy duplicate-pull bond caps (*NIKKE* LB0 cap at Bond 10 `[guide]`), paid commitment rings (*Azur Lane* 600 Gems `[wiki]`), or real-time daily timers/chores (*PGR* / *Blue Archive* `[wiki]`). Tick everything **per run**.
- **Unavoidable Hub Pacing Bloat & Hidden RNG** (*Midnight Suns* Abbey backlash `[review]`, *Rune Factory 4* RNG Town Events `[wiki]`, *Tokimeki Memorial* global Bomb decay `[guide]`): Keep hub talks opt-in with clear `!` alerts (*BG3*), zero decay, and zero RNG locks.

---

## 3. Four Options for Rogue Play

All four options preserve **run-only Conservatory marks** separate from Claude's persistent meta currency **`M`**, respect **C++20 replay determinism** (`seed + profile snapshot`), and use **layered T1/T2 scene slots** (`Thread E` §4.4).

### Option 1: "Tactical Bonds" (Combat-First, Lean Hub)
- **How it uses meters & side-quests:** Strictly fight-only pair meters (`character_2_brief.md` §2.3) + 4 thresholds + pair side-quests; short free pre-menu talks at rest nodes + `T0` Camp Screen with Gallery.
- **Unlocks:** Horizontal pair combo cards, *Duet* overdrive finishers, tiered `T1`/`T2` scene slots, post-full combat/victory barks. No room decoration or gifting.
- **Meta-economy tie:** Pairs with Claude's **Options-only** or **Camp-only** slice; `M` (if used) buys gallery/cosmetic unlocks only.
- **Scope & Risks:** **Scope S–M** (fastest to ship). *Risk:* misses Afonso's house/room improvement wish; between-run downtime feels purely menu-driven.

### Option 2: "Lived-In Billet" *(Recommended Balanced Default)*
- **How it uses meters & side-quests:** Combat-first pair meters + side-quest gates remain the sole way to advance combat tiers (zero gift-spam bypass). Adds optional **1/run hub micro-beats** (short DMs/notes + `!` alerts) and **preferred decor vignettes**.
- **Unlocks:**
  - *From pair meter (platonic OR romantic parity):* horizontal pair combo cards + *Duet* finishers (`12` bespoke core squad pairs + tag/archetype combos for `28` templated roster).
  - *From romance + `M` currency in Claude's **Billet** (`1` room, `5` hotspots):* **stat-free room decor** with ownership-based comfort (cosmetic/QoL milestones only), **pair preferred decor sets** triggering bespoke `T0`/`T1` vignettes + idle changes, and **bond-milestone outfits/keepsakes**.
- **Meta-economy tie:** Direct plug-in to Claude's **Option 1 "Tendrils+"** (single currency **`M`**; Claude owns run payouts & facility tiers, romance owns decor sets/outfits/scenes).
- **Scope & Risks:** **Scope M**. Fits Month 4–8 slice cleanly (deferring Billet decor to Demo/Launch). *Risk:* requires disciplined art budget (`1` shared room with swappable prop slots rather than per-character rooms).

### Option 3: "The Annex & Courtship" (Deep Hub Venues + Full Polycule Support)
- **How it uses meters & side-quests:** Everything in Option 2, plus **unlockable hub dating venues** inside Claude's **Annex** (`7` rooms: Parlour, Sparring Hall, Infirmary, Archive, Workshop, Apothecary) inspired by *Hades II* (hub upgrades open venue-specific date scenes). Adds **optional capped 1/run gifts** (liked items give small bond bump, still hard-capped behind side-quests) + explicit **One Love / Free Love** toggle (*Potionomics*) supporting `poses_and_romance_scenes_guide.md` §11 triads/Vs + bond-unlocked **duo challenge trials** (*Arknights* Paradox / *Midnight Suns* Lv.5).
- **Unlocks:** Venue dates, bespoke room corners for all 8 core characters, duo challenge trial outfits/cards, comfort-scaled non-combat hub perks (extra talk slot, shop reroll preview).
- **Meta-economy tie:** Direct plug-in to Claude's **Option 2 "Hamlet"** (Annex rooms + NPC stalls; watch multi-currency grind risk).
- **Scope & Risks:** **Scope L** (high writing & portrait/still load, especially if triads + 7 rooms ship together). Best treated as **1.0 stretch or post-demo expansion** on top of Option 2.

### Option 4: "Power-Coupled Romance" *(Counterpoint — Vertical Stats)*
- **How it uses meters & side-quests:** Same meter/hub structure as Option 2, **but** bond ranks also grant small capped **vertical stats** (e.g., `+HP`, `+starting Block`, `+Allure start` like *Persona*/*Azur Lane*/*DAO*) and/or exclusive romantic combat buffs.
- **Unlocks:** Vertical combat stats + horizontal cards + decor/outfits.
- **Meta-economy tie:** Overlaps Claude's vertical power rail in *Tendrils+* / *Hamlet*, requiring **ascension difficulty rescaling** (`meta-economy/final.md` §1) and tight `rp_sim` profile-preset balancing.
- **Scope & Risks:** **Scope M–L**. *High balance & sentiment risk:* every thread warns that vertical romance stats create "optimal-build romance coercion" and trivialize early runs unless heavily capped.

---

## 4. Comparison Table

| Dimension | 1. Tactical Bonds | 2. Lived-In Billet *(Rec.)* | 3. Annex & Courtship | 4. Power-Coupled *(Counterpoint)* |
| --- | --- | --- | --- | --- |
| **Claude `meta-economy` pairing** | Options-only / Camp | **Tendrils+ (1 currency `M`, Billet)** | Hamlet (Annex, 7 rooms) | Tendrils+ / Hamlet (vertical rail) |
| **House / Room decor** | None | **1 shared Billet + preferred decor sets (`M`)** | 7 Annex rooms + unlockable date venues | Shared Billet + optional comfort buffs |
| **Combat unlocks** | Horizontal pair cards + Duet | **Horizontal pair cards + Duet** | Horizontal cards + Duet + duo trials | Horizontal + **capped vertical stats** |
| **Platonic / Romantic parity** | Full (except C–S if fixed) | **Full parity** (romance = scenes/outfits/decor) | Full parity + One/Free Love polycules | Weakened if romance grants extra stats |
| **Gift-spam / grind risk** | Lowest (fight-only) | **Low** (fight-only fill; `M` buys decor/outfits) | Medium (capped 1/run gifts + more sinks) | High (incentivizes grinding stats/bonds) |
| **36-char D9 scaling** | 12 core + 28 tag combos | **12 core + 28 tag storylets/sets** | Heavy (8 bespoke corners + venues) | Medium + high balance burden |
| **Replay / Ascension impact** | Snapshot only, no rescale | **Snapshot only, no rescale** | Snapshot only, low rescale | Snapshot + **mandatory ascension rescale** |
| **Month 4 Slice fit** | Direct | **Direct** (T0 Camp in Slice → Billet in Demo) | Deferred until Demo/Launch | Deferred (needs balance harness first) |
| **Art & writing scope** | **S–M** | **M** | **L** | **M–L** |

---

## 5. Open Questions for the Owner

Suggested defaults are shown in each question's hint. Answering these locks the romance direction alongside Claude's `meta-economy` note.

```ask
[
 {
  "id": "romance-option",
  "type": "single",
  "prompt": "Which overall romance & progression direction fits Rogue Play best?",
  "hint": "Suggested default: Option 2 (Lived-In Billet) — horizontal pair cards + stat-free Billet decor & preferred sets bought with Claude's meta currency M.",
  "options": [
   "Option 1: Tactical Bonds (lean camp + gallery, no room decor)",
   "Option 2: Lived-In Billet (horizontal cards + shared room decor sets & outfits)",
   "Option 3: Annex & Courtship (multi-room date venues, duo trials, polycule tracks)",
   "Option 4: Power-Coupled Romance (include small capped vertical combat stats)"
  ],
  "other": true,
  "other_label": "Mix or custom direction"
 },
 {
  "id": "platonic-parity",
  "type": "single",
  "prompt": "Should every gameplay unlock (pair cards, Duet combos) be earnable platonically without forcing romance?",
  "hint": "Suggested default: Full parity everywhere (like Sabine's 3 briefs & Potionomics), with Charlotte–Scarlett optionally keeping their canon dating arc.",
  "options": [
   "Yes, full parity on ALL pairs (including a comrades branch for Charlotte–Scarlett)",
   "Parity on optional pairs (Sabine/others), keep Charlotte–Scarlett as canon romance",
   "Allow exclusive combat perks/cards for romantic couples only"
  ],
  "other": true
 },
 {
  "id": "meter-fill-vs-gifts",
  "type": "single",
  "prompt": "How should hub gifts, dates, and preferred room decor interact with the fight-filled pair meter?",
  "hint": "Suggested default: Keep meter fill combat-only; use hub gifts/decor to unlock scenes, outfits, callbacks, and vignettes (blocks gift-spam).",
  "options": [
   "Fight-only meter fill; hub gifts/decor unlock vignettes, outfits & callbacks only",
   "Fight-primary + capped 1/run hub gift/hangout bonus (still gated by pair side-quests)",
   "Allow hub gifts/dates to fill the pair meter freely between runs"
  ],
  "other": true
 },
 {
  "id": "decor-stats",
  "type": "single",
  "prompt": "Should hub room upgrades and decorations grant combat stats, non-combat QoL, or stay pure narrative/cosmetic?",
  "hint": "Suggested default: Ownership-based comfort (no ugly clutter) granting narrative vignettes & light non-combat QoL only — zero combat stats.",
  "options": [
   "Pure narrative & cosmetic (preferred sets trigger scenes/idles/outfits)",
   "Ownership-based comfort -> narrative vignettes + light non-combat QoL (no combat stats)",
   "Allow small capped combat buffs from room upgrades/decor"
  ],
  "other": true
 },
 {
  "id": "exclusivity-poly",
  "type": "single",
  "prompt": "How should multi-partner relationships and exclusivity work across the roster?",
  "hint": "Suggested default: Launch with pairwise romances + a Potionomics-style One Love / Free Love toggle; add full 3–4 character polycule scenes post-demo.",
  "options": [
   "Pairwise romances + One Love / Free Love toggle at save start (polycule scenes later)",
   "Full multi-partner polycules (V / triad routes per poses guide §11) planned for launch",
   "Strictly monogamous pairs per save file",
   "Free polyamory always on, no exclusivity toggle needed"
  ],
  "other": true
 },
 {
  "id": "scene-venue-and-tier",
  "type": "single",
  "prompt": "Where should longer romance scenes live, and how should T2 explicit layers be structured?",
  "hint": "Suggested default: Short free pre-menu talks at rest nodes + longer scenes/gallery in the Hub, using layered T1/T2 slots + BG3-style toggles (works for both base & DLC).",
  "options": [
   "Micro-beats at rest nodes + full scenes in Hub; layered T1/T2 slots + in-game toggles",
   "All romance scenes at in-run rest nodes; Hub is gallery-only",
   "All romance scenes in Hub between runs; rest nodes stay strictly Heal/Smith/Train"
  ],
  "other": true
 },
 {
  "id": "romance-notes",
  "type": "text",
  "prompt": "Any specific romance systems, room props, or favorite games you especially want echoed or avoided?",
  "required": false
 }
]
```

---

## 6. Bibliography & Evidence Notes

Every factual claim in this report traces to verified URLs in the thread files and master [`survey-index.md`](survey-index.md). **No invented hours, prices, or drop rates.** Source types are labeled `[official]`, `[wiki]`, `[review]`, `[dev-talk]`, `[guide]`, and `[store]`.

### Cross-Check Notes & Limitations
- **Cross-checked against Claude's `meta-economy/` (`666c97d5`):** Currencies (`M` vs. run-only *Conservatory marks*), hub layouts (*T0 Camp / Billet / Annex / Garrison*), replay snapshot determinism, and Month 4 slice bounds are aligned; no economy math is duplicated here.
- **Unverified / non-cited items excluded:** No hours-to-max-bond figures were fabricated; real-time gacha timers and monetisation tables are cited strictly as premium counterpoints.
- **Content-tier compliance:** All characters are adult (18–60); adult mechanics are described solely at `T0`/`T1`/`T2` tier level with zero explicit prose.

### Primary & Key Sources (Selected Highlights — Full 200+ Links in Threads A–D & `survey-index.md`)
- **Dev Talks & Narrative Design:**
  - Greg Kasavin (*Hades*), [GDC Podcast Ep. 16: Roguelikes and Narrative Design](https://gdconf.com/article/roguelikes-and-narrative-design-with-hades-creative-director-greg-kasavin-gdc-podcast-ep-16/) `[dev-talk]`
  - Michelle Clough (GDC 2022), [Romance Systems & "Kindness Coins" Analysis (Game Developer / GDC coverage)](https://www.gamedeveloper.com/design/sex-and-intimacy-in-dragon-age-inquisition-vs-its-predecessors) `[review]`
  - Jake Solomon (*Marvel's Midnight Suns*), [Why Midnight Suns Skipped Romance for Friendship — IGN](https://www.ign.com/articles/marvel-midnight-suns-romance-firaxis-games) `[dev-talk]`
  - Emily Short, "Beyond Branching" (2016), cited in repo [`poses_and_romance_scenes_guide.md`](../../../design/guides/image_gen/poses_and_romance_scenes_guide.md) §5.8
- **Thread A — Anime, VN & JRPGs (`17` titles):** [Tokimeki Memorial](https://en.wikipedia.org/wiki/Tokimeki_Memorial_(video_game)) `[wiki]`; [Clannad](https://strategywiki.org/wiki/CLANNAD) `[wiki]`; [Coffee Talk](https://www.rpgfan.com/review/coffee-talk/) `[review]`; [Persona 3 Reload](https://www.ign.com/wikis/persona-3-reload/Social_Links_Guide) `[guide]`; [Persona 4 Golden](https://www.ign.com/articles/2008/10/13/inside-the-game-persona-4-social-links) `[review]`; [Persona 5 Royal](https://twinfinite.net/guides/persona-5-all-confidant-abilities-and-ranks/) `[guide]`; [Sakura Wars](https://en.wikipedia.org/wiki/Sakura_Wars) `[wiki]`; [Trails of Cold Steel](http://www.trailsofcoldsteel.com/cs1/war.html) `[official]`; [Eternights](https://store.epicgames.com/news/who-should-you-date-in-eternights-our-guide-to-the-four-romance-options) `[official]`; [FE: Awakening](https://fireemblemwiki.org/wiki/Pair_Up) `[wiki]`; [FE: Fates](https://fireemblemwiki.org/wiki/Friendship_Seal) `[wiki]`; [FE: Three Houses](https://www.fe3h.com/linked_attacks) `[guide]`; [Rune Factory 4](https://strategywiki.org/wiki/Rune_Factory_4/Walkthrough) `[wiki]`; [Rune Factory 5](https://therunefactory.fandom.com/wiki/Relationships_(RF5)) `[wiki]`; [Atelier Ryza 2](https://www.koeitecmoamerica.com/manual/ryza2/en/6200.html) `[official]`; [Stardew Valley](https://stardewvalleywiki.com/Marriage) `[wiki]`; [Harvestella](https://www.ign.com/wikis/harvestella/How_to_Improve_Closeness) `[guide]`.
- **Thread B — Gacha Bond & Dorm Systems (`15` titles):** [Azur Lane Dorm](https://azurlane.koumakan.jp/wiki/Dorm) `[wiki]`; [Blue Archive MomoTalk](https://bluearchive.wiki/wiki/MomoTalk) `[wiki]`; [NIKKE Advise](https://nikke.gg/advise-bond-guide/) `[guide]`; [Genshin Serenitea Pot](https://keqingmains.com/misc/teapot/) `[guide]`; [Arknights Dormitory](https://arknights.fandom.com/wiki/Dormitory) `[wiki]`; [Honkai: Star Rail v2.7](https://hsr.hoyoverse.com/en-us/news/127247) `[official]`; [FGO Bond Points](https://fategrandorder.fandom.com/wiki/Bond_Points) `[wiki]`; [Granblue Fantasy Fate Episodes](https://gbf.wiki/Fate_Episodes) `[wiki]`; [Umamusume Friendship](https://deltiasgaming.com/umamusume-pretty-derby-how-to-increase-friendship-bond/) `[guide]`; [PGR Dorm](https://grayravens.com/wiki/Dorm) `[wiki]`; [Zenless Zone Zero v1.4](https://zenless.hoyoverse.com/en-us/news/127445) `[official]`; [GFL2 Dormitory](https://iopwiki.com/wiki/GFL2_Dormitory) `[wiki]`; [Reverse: 1999 Wilderness](https://reverse1999.fandom.com/wiki/Wilderness) `[wiki]`; [Love and Deepspace](https://loveanddeepspace.miraheze.org/wiki/Destiny_Cafe) `[wiki]`; [Snowbreak Base](https://snowbreak.fandom.com/wiki/Base) `[wiki]`.
- **Thread C — Western RPGs, Roguelites & Adult Steam Titles (`16` titles):** [Hades](https://hades.fandom.com/wiki/Hades_Wiki) `[wiki]`; [Hades II](https://hades2.game-vault.net/wiki/Hades_II_Wiki) `[wiki]`; [Potionomics](https://potionomics.fandom.com/wiki/Potionomics_Wiki) `[wiki]`; [Darkest Dungeon II](https://gamingbolt.com/darkest-dungeon-2-next-update-reworks-relationships-and-affinity) `[review]`; [Wildermyth](https://wildermyth.com/wiki/Relationship) `[wiki]`; [Cult of the Lamb](https://cult-of-the-lamb.fandom.com/wiki/Wedding) `[wiki]`; [Baldur's Gate 3](https://bg3.wiki/wiki/Romance) `[wiki]`; [Mass Effect](https://masseffect.fandom.com/wiki/Mass_Effect_Wiki) `[wiki]`; [Dragon Age](https://dragonage.fandom.com/wiki/Dragon_Age_Wiki) `[wiki]`; [HuniePop 1 & 2](https://huniepop.miraheze.org/wiki/Main_Page) `[wiki]`; [HunieCam Studio](https://huniepop.miraheze.org/wiki/HunieCam_Studio) `[wiki]`; [Monster Girl Dreams](https://monstergirldreamswiki.miraheze.org/wiki/Main_Page) `[wiki]`; [Subverse](https://subverse.wiki/) `[wiki]`; [Mirror](https://store.steampowered.com/app/644560/Mirror/) `[store]`; [Last Evil](https://store.steampowered.com/app/823910/Last_Evil/) `[store]`; [Cloud Meadow](https://cloudmeadow.miraheze.org/wiki/Main_Page) `[wiki]`.
- **Thread D — Progression & Complementary Hub Titles (`6` titles):** [Marvel's Midnight Suns](https://store.epicgames.com/news/marvel-s-midnight-suns-lets-you-unlock-the-full-potential-of-superheroes-using-the-power-of-friendship) `[official]`; [Spiritfarer](https://spiritfarer.fandom.com/wiki/Boat_Buildings) `[wiki]`; [My Time at Sandrock](https://mytimeatsandrock.fandom.com/wiki/Marriage) `[wiki]`; [Unicorn Overlord](https://unilord.miraheze.org/wiki/Rapport) `[wiki]`; [Xenoblade Chronicles 3](https://www.xenoserieswiki.org/wiki/Hero) `[wiki]`; [Sun Haven](https://sun-haven.fandom.com/wiki/Romance) `[wiki]`.
- **Rogue Play Repo Docs:** `docs/design/game_design_document.md` (§2–6), `docs/design/characters/character_{1,2,3,4}_brief.md`, `docs/design/bibles/lore_bible.md` (§5–7), `docs/design/run_structure.md` (§4–9), `docs/design/guides/image_gen/poses_and_romance_scenes_guide.md` (§1, §5, §8, §11, §17–20), `docs/planning/steam-adult-dlc-research.md`, `docs/moon/ROADMAP.md` (D6, D7, D9), `docs/planning/research/meta-economy/{final,thread-f-rogue-play-fit}.md`.
