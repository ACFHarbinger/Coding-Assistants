# Thread B: Colony, Base and Home Builders

Status: research, guidelines not rules. Nothing here is decided.

Scope: 26 titles. Source labels: **wiki** (Wikipedia or fan wiki), **official** (publisher/dev), **guide** (player guide), **dev** (developer devlog). Confidence: **H** quote read directly on the fetched page, **M** read on a guide or wiki of mixed quality, **L** search-result summary only, not opened. Design suggestions are marked "Inference" and are mine, not sourced.

## 1. Key takeaways

| # | Takeaway | Evidence | Conf. |
|---|----------|----------|-------|
| 1 | Hubs that sit *between* runs (Hades, Darkest Dungeon, Moonlighter, Cult of the Lamb, Against the Storm) keep persistent currencies separate from run-only currencies. | Hades: Obols lost on death; Darkness, Keys, Gemstones, Nectar kept. | H |
| 2 | Content unlocks and power upgrades are best on separate rails. Against the Storm split them after player feedback. | ATS Progression Update. | H |
| 3 | Gating hub growth by player level/milestone, not by a build puzzle, keeps the hub readable. ATS: "The only requirement for unlocking a new row of Upgrades in the Citadel is the player's level." | ATS dev post. | H |
| 4 | Fallout 4 gates vendors by perk rank and settler count, and stalls blur into happiness upkeep. Good vendor-tier model, heavy upkeep model. | fallout.wiki. | H/M |
| 5 | Specialised heirloom-style currencies give each building its own economy, but the totals get huge (Darkest Dungeon: thousands of Crests to max everything). Risk of grind. | DD wiki.gg. | H |
| 6 | Staff-as-gate (XCOM facilities need engineers; Skyhold advisors run a war table) turns NPCs into progression, not just vendors. | Wikipedia XCOM 2, DAI. | H |
| 7 | Time-pressure in the hub (XCOM Avatar Program, Dragon Age war table timers, Fire Emblem calendar) creates tension but can feel like homework. | Wikipedia. | M |
| 8 | Deep sim colonies (Dwarf Fortress, ONI, RimWorld) are praised for depth and criticised for learning curve and complexity. Wrong fit for a between-runs hub. | Wikipedia DF, ONI. | H |
| 9 | Scanning or chore mini-loops in a hub got called tedious (Mass Effect 2 planet scanning; Spiritfarer backtracking/repetition). | Wikipedia ME2, Spiritfarer. | H |
| 10 | Relationship layers (Hades keepsakes via Nectar, Persona Confidants, FE3H Support) turn vendors into characters. Fits a premium adult-oriented game. | Wikipedia, gamepressure. | H |

Quick verdict (Inference): a Lighthouse-style hub should be a **fixed-footprint, upgrade-tier hub** with a handful of staffed stations, not a free-form colony sim.

## 2. Per-game notes

Format per game: growth, currencies, NPC/vendor unlocks, pacing, fit.

### 2.1 Anchors

**Ship of Fools (Tendrils / Great Lighthouse)** - roguelike.
- Tendrils are the permanent currency, "the only currency you get to keep from your runs" (guide summary, L). Spent on ship upgrades, cannon upgrades, trinkets and ammo (L). Bosses give Tendrils (L).
- Great Lighthouse update: 15 hard-mode "Brightness" levels, each beaten level unlocks a reward and the next; a permanent artifact "The Beacon" that can be loaded with a Tendril (official, H); 40+ items, new NPC, new cannon abilities.
- Gap: I could not open any page describing the Lighthouse hub upgrade tree itself, so "vastly expanding" it has no source-based baseline here. Sources: [Team17 update post](https://www.team17.com/ship-of-fools-great-lighthouse-update-launch/) (official), [search result via Attack of the Fanboy](https://attackofthefanboy.com/guides/best-early-upgrades-in-ship-of-fools/) (guide, page returned 403, L).

**Fallout 4 settlements** - survival/builder in an RPG.
- Growth: salvage and build; power, defenses, "Barber Chair", "Trading Stand" amenities ([Wikipedia](https://en.wikipedia.org/wiki/Fallout_4), wiki, H).
- Indicators: food, water, power, defense, beds; happiness (cap 100) drives settlement effectiveness ([Gamepressure](https://www.gamepressure.com/fallout4/settlement-management/z48624), guide, M).
- Supply lines: settlers assigned share "aid, misc, junk, mods or even ammo" between settlements; weapons and armor excluded; Local Leader perk enables them ([fallout.wiki](https://fallout.wiki/wiki/Fallout_4_settlements), wiki, H). Gamepressure instead says "Mayor perk, rank 1" (sources conflict; Local Leader is more widely cited).
- Population cap "10, plus 1 per Charisma point"; "If more than four settlers do not have a job, no new settlers will arrive" (fallout.wiki, H).
- Vendors: Local Leader rank 2 for vendor stalls and crafting stations; Cap Collector 2 for non-medical tier 3 shops; Medic 1 for medical shops (fallout.wiki, H).
- Fit: vendor tiers + job assignment good; per-settlement logistics is the drag.

**The Riftbreaker** - base building plus action combat.
- Resources found by exploring fund research, energy and ammunition; a tech tree unlocks stronger weapons and upgraded structures; rarer materials need warp expeditions; waves hit the base after a short warning ([Wikipedia](https://en.wikipedia.org/wiki/The_Riftbreaker), wiki, H).
- Fit: the "go out, bring back rare material, spend at base" loop maps cleanly to runs. Defense waves are optional drag for a card game.

**Hades (House of Hades)** - closest hub model.
- The House "effectively acts as the game's overworld between attempts"; permanent upgrades, construction orders, weapons, relationships unlock narrative and rewards ([Wikipedia](https://en.wikipedia.org/wiki/Hades_(video_game)), wiki, H).
- Currencies: Obols lost on death; Darkness, Chthonic Keys, Gemstones, Nectar kept. Darkness for Mirror talents, Keys for weapons and talents, Gemstones for Contractor projects ("mainly cosmetic" beyond early Work Orders), Nectar for keepsakes ([Gamepressure](https://www.gamepressure.com/hades/charons-obol-nectar-and-darkness/z6d9c6), guide, M).
- Diamond for pricier renovations: guide summary only (L).
- Fit: strongest single reference for a short-loop hub.

### 2.2 Roguelike-adjacent hubs

**Darkest Dungeon (Hamlet)** - heirlooms (Busts, Portraits, Deeds, Crests) upgrade buildings; each building takes Crests plus a second type; trading heirlooms is "always-unfavorable"; maxing everything without DLC needs "534 Busts, 241 Portraits, 421 Deeds, 2,042 Crests" ([DD wiki.gg](https://darkestdungeon.wiki.gg/wiki/Heirlooms), wiki, H). Facilities cure, de-stress, recruit, upgrade, buy; town events can be disabled in options ([Wikipedia](https://en.wikipedia.org/wiki/Darkest_Dungeon), wiki, H). Fit: great building roster, grind total is a warning.

**Against the Storm** - roguelite city builder, run lasts about an hour ([Wikipedia](https://en.wikipedia.org/wiki/Against_the_Storm_(video_game)), wiki, H). Smoldering City upgrades: after feedback that Citadel upgrades "don't really feel like... upgrades," devs moved content (buildings, perks, traders, species) to automatic level-up unlocks and left only permanent power-ups in the tree; level cap 12 to 15; rejected pre-run blueprint banning ([Eremite progression update](https://eremitegames.com/progression-update/), dev, H). Fit: best documented lesson on splitting unlock vs power.

**Cult of the Lamb** - followers need food, shelter, sanitation; unmet needs cause dissent; sermons and rituals maintain faith; alternates "crusades" with calm cult management ([Wikipedia](https://en.wikipedia.org/wiki/Cult_of_the_Lamb), wiki, H). Fit: upkeep makes the base a chore if needs go unmet; keep needs soft.

**Moonlighter** - shop by day, dungeon at night; shop earnings fund town services (potion-maker, blacksmith), part-time worker sells goods ([Wikipedia](https://en.wikipedia.org/wiki/Moonlighter_(video_game)), wiki, H). Pricing mechanic not covered on the page.

### 2.3 Colony / city sims

**RimWorld** - needs, moods, mental breaks; three storytellers (Cassandra Classic, Phoebe Chillax, Randy Random); research from tribal to space-age ([Wikipedia](https://en.wikipedia.org/wiki/RimWorld), wiki, H). Storyteller idea (pacing of events) is borrowable; sim depth is not.

**Frostpunk** - coal generator heats a circular grid; hope and discontent meters; laws trade productivity against morale; "citizens work only during daylight" ([Wikipedia](https://en.wikipedia.org/wiki/Frostpunk), wiki, H). Fit: laws-as-choices is a nice hub-decision pattern; fail states do not fit a hub.

**Dwarf Fortress** - indirect control by designating tasks; "unusually difficult to learn"; "Losing is fun" ([Wikipedia](https://en.wikipedia.org/wiki/Dwarf_Fortress), wiki, H). Avoid.

**Oxygen Not Included** - duplicants take prioritised instructions; growing complexity "could deter casual players" ([Wikipedia](https://en.wikipedia.org/wiki/Oxygen_Not_Included), wiki, H). Avoid.

**Tropico** - factions (six) shape rule; edicts govern ([Wikipedia](https://en.wikipedia.org/wiki/Tropico_(video_game)), wiki, H). Economy mechanics not covered on the page. Faction-pressure could inspire helper-character politics (Inference).

**Evil Genius** - lair built in a mountain; minions specialise; "Heat" and Notoriety escalate; world map sends minions on operations ([Wikipedia](https://en.wikipedia.org/wiki/Evil_Genius_(video_game)), wiki, H). Delegated off-screen missions are a possible helper-character feature (Inference).

**Dungeon Keeper** - rooms attract creatures by room type and size; imps dig; Payday keeps creatures loyal ([Wikipedia](https://en.wikipedia.org/wiki/Dungeon_Keeper), wiki, H). Room-attracts-resident is a neat unlock metaphor.

**Kingdom Two Crowns** - coins buy walls, recruits, equipment-assigned jobs; gems buy mount upgrades; day/night cycle ([Wikipedia](https://en.wikipedia.org/wiki/Kingdom_Two_Crowns), wiki, H). Minimal-UI one-button economy is a pacing reference.

### 2.4 Survival / life-sim bases

**Valheim** - eight bosses summoned with items; trophies on a central altar grant power-ups ([Wikipedia](https://en.wikipedia.org/wiki/Valheim), wiki, H). Crafting-station tiers not covered on the page (Not verified).

**Stardew Valley** - Community Center bundles unlock new areas ([Wikipedia](https://en.wikipedia.org/wiki/Stardew_Valley), wiki, H); open-ended pacing so players "would not feel rushed." Tool-upgrade shop details not verified.

**Rune Factory 4** - Prince/Princess "Orders" request town events; crafting materials are "the key to character progression" ([Wikipedia](https://en.wikipedia.org/wiki/Rune_Factory_4), wiki, M: flagged lacking citations).

**Spiritfarer** - ship sections on a grid, spirits request dishes, resource collecting "toned down"; backtracking called "tiresome" by IGN; "mundane tasks can become repetitive" ([Wikipedia](https://en.wikipedia.org/wiki/Spiritfarer), wiki, H).

### 2.5 Narrative hubs

**XCOM 2** - Avenger facilities "must be staffed with engineers"; supplies, intelligence, Elerium; Avatar Program clock ([Wikipedia](https://en.wikipedia.org/wiki/XCOM_2), wiki, H). XCOM 1 excavation: not verified (page for XCOM 2 only).

**Persona 5 / Persona 4 Golden** - Confidants and Social Links give bonuses (equipment, XP, Persona fusion); Velvet Room fuses; social stats unlock activities ([P5](https://en.wikipedia.org/wiki/Persona_5), [P4G](https://en.wikipedia.org/wiki/Persona_4_Golden), wiki, H). Hideout and shop progression not covered by fetched text (Not verified).

**Fire Emblem: Three Houses** - monastery hub with calendar, limited time points per day, greenhouse, pond, lesson plans ([Wikipedia](https://en.wikipedia.org/wiki/Fire_Emblem:_Three_Houses), wiki, H). Facilities and shops not covered (Not verified).

**Mass Effect 2** - Normandy as base; loyalty missions; minerals from planet scanning fund research; critics found scanning "slow and tedious" ([Wikipedia](https://en.wikipedia.org/wiki/Mass_Effect_2), wiki, H).

**Dragon Age: Inquisition** - Skyhold; war table operations with time requirements; Influence buys perks, Power gates story; advisors Cullen, Leliana, Josephine; Skyhold customisation has "only minor effects" ([Wikipedia](https://en.wikipedia.org/wiki/Dragon_Age:_Inquisition), wiki, H).

## 3. What to borrow (Inference unless noted)

| Idea | From | Why |
|------|------|-----|
| Two currency classes: run-only vs kept | Hades (H) | Clear stakes, clear safety |
| Level-gated content unlocks, separate power tree | Against the Storm (H) | Players see what is coming |
| Vendor tiers gated by hub milestone | Fallout 4 (H), Moonlighter (H) | Shops feel earned |
| Staffed stations (helper must be present) | XCOM 2 (H) | Helpers matter, not only vendors |
| Relationship gifts that unlock keepsakes/scenes | Hades (M), Persona (H) | Fits adult-oriented, character-focused tone |
| Room attracts resident | Dungeon Keeper (H) | Natural unlock story |
| Optional town events | Darkest Dungeon (H) | Variety with an opt-out |
| Outsourced missions for helpers | DAI war table, Evil Genius (H) | Hub depth without hub micromanagement |
| Rare materials from expeditions | Riftbreaker (H) | Run results feed the hub |

## 4. What to avoid

| Pitfall | Seen in | Note |
|---------|---------|------|
| Free-form logistics (supply lines, power, water) | Fallout 4, ONI | Heavy upkeep for a between-run screen |
| Learning curve as a gate | Dwarf Fortress, ONI (H) | Reviews cite poor onboarding |
| Many specialised currencies with huge totals | Darkest Dungeon (H) | Thousands of one type to max |
| Scan/chore mini-loops | Mass Effect 2, Spiritfarer (H) | Tedium called out in reviews |
| Upgrades that do not feel like upgrades | Against the Storm (H), Skyhold decor (H) | Cosmetic-only sinks need a clear label |
| Hub failure states | Frostpunk, Cult of the Lamb (H) | Dissent/revolt feel punishing between runs |
| Real-time timers | Not sourced; no idle-timer evidence gathered | Treat as open question |

## 5. Open questions

1. What does the actual Great Lighthouse hub tier list look like? No page I opened described it.
2. Does any source quantify how long players spend in hubs per run? Not found; no numbers asserted.
3. Fallout 4 happiness exact mechanics beyond cap 100 and shop effects: not verified.
4. Persona hideout/shop pacing, FE3H facilities, Valheim crafting-station tiers, Stardew upgrade shop: pages fetched did not cover them.
5. Hades Diamond and Contractor costs: search summary only.
6. How many stations/helpers is too many for a card roguelike? No evidence; needs playtest.
7. Do idle timers hurt retention in this genre? No source gathered; do not assume.
