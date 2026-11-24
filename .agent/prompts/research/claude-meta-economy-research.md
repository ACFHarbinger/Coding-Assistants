# Meta-progression economy and home base: multi-agent research (Claude)

Brief written 2026-11-24 by Rogue Play (Fernandes's) for **Claude (Fernandes's)**, from Afonso's request (t385u):

> "a brief for Claude to perform a multi-agent research to gather ideas for a economic currency that persists between runs, which can be used to buy upgrades and stuff like that, as well as upgrade the base, so it has more characters that help you, more vendors, etc., similar to an vastly expanded version of the Tendrils from the Ship of Fools game, and base building elements like Fallout 4 or the Riftbreaker."

This is a **research job**. The output is ideas and options for the owner to decide. Nothing here is a decision or a repo rule, and you don't build anything in the game.

**Revised 2026-11-24 (Afonso, t386u):** "research more games for meta-economy for base building, unlocks, and upgrades, with a far larger net than just the games I mentioned." The games named below are seeds, not limits. Aim for a broad survey of dozens of titles, then distil it into a pattern catalog. Sign bus blocks, files and commits as **Claude (Fernandes's)**, with the commit trailer `Agent: Claude (Fernandes's)`.

## Goal

Gather design options for:

1. **A meta currency (or currencies) that persists between runs** and buys permanent upgrades.
2. **A home base** that the player upgrades between runs. Upgrades unlock more helper characters, vendors, services and stations.

Afonso's anchor is "a vastly expanded Tendrils from Ship of Fools", with base-building in the spirit of Fallout 4 settlements and The Riftbreaker.

## How to run it (multi-agent)

Split the work into parallel sub-agents or threads, run them, then cross-check them against each other and synthesize. **Cast a wide net.** Each survey thread should cover **at least 15–20 titles**, and the threads together **50+ distinct games**. The lists below are seeds, so add any title with a relevant system across all genres. Use at least these six threads, and add more if useful:

| Thread | Scope |
|---|---|
| **A. Roguelites and roguelikes, all genres** | Seeds:<br>• **Anchor:** Ship of Fools (Tendrils, the Lighthouse).<br>• **Supergiant:** Hades (Mirror, House Contractor, keys, gems, nectar, diamonds, titan blood) and Hades II (the Crossroads, Incantations, the Cauldron).<br>• **Action roguelites:** Rogue Legacy 1/2 (manor, Charon's gold tax, the Architect), Dead Cells (cells, the Collector), Children of Morta (the family home and upgrades), Moonlighter (the shop and the Rynoka town investments), Enter the Gungeon (the Breach, Hegemony credits, rescued NPCs as shopkeepers), Risk of Rain 2, Vampire Survivors and its likes, Brotato, Hollow Knight vendors (a Metroidvania shop-expansion counterpoint), Cult of the Lamb.<br>• **Deckbuilders and tactics:** Darkest Dungeon 1/2 (hamlet, heirlooms, the Altar of Hope), Monster Train 1/2, Inscryption, Wildfrost (Snowdwell), Loop Hero (camp), Griftlands, Roguebook, Dicey Dungeons, Across the Obelisk (town and perks), Balatro, Backpack Hero (town building), Peglin, Cobalt Core, Into the Breach, For The King.<br>• **Counterpoint:** Slay the Spire 1 and 2 (unlocks and ascension, no power meta).<br>For each game: currencies, faucets and sinks, power vs. options granted, pacing, and what players and critics praise or resent. |
| **B. Colony, base and home builders** | Seeds:<br>• **Colony sims:** RimWorld, Frostpunk 1/2, Against the Storm (the Smoldering City citadel), Dwarf Fortress, Oxygen Not Included.<br>• **Base builders:** Fallout 4 settlements (resources, happiness, supply lines, recruitment, vendor tiers), The Riftbreaker, XCOM 1/2 (base excavation, facilities, staff), Valheim and other survival bases.<br>• **Life sims:** Stardew Valley, Rune Factory 4/5 (farm, town and shop upgrades), Spiritfarer (boat buildings and residents).<br>• **Story hubs:** Persona 3/4/5 (hideout and Velvet Room as hubs, shop progression), Fire Emblem: Three Houses (monastery upgrades, facilities and NPC services), Mass Effect's Normandy upgrades, Dragon Age: Inquisition (Skyhold), Darkest Dungeon's hamlet.<br>What a base-building loop between runs can borrow, and what drags in a card game (micromanagement, idle timers). |
| **C. Gacha and anime home or base systems** | Arknights (base, Reception Room, factories, morale), Blue Archive (Café, visitors, furniture comfort), Genshin Impact (Serenitea Pot, Adeptal Energy, companions), Azur Lane (Dorm, furniture, comfort and EXP), Honkai: Star Rail (Herta's Space Station, Assignments, Express decor), Granblue Fantasy (crew and island systems), Nikke (Outpost, Recycling Room), Uma Musume, Fate/Grand Order (My Room, Chaldea), Punishing: Gray Raven (dorm), Zenless Zone Zero (Random Play shop and Sixth Street), Wuthering Waves, and Atelier games (atelier upgrades). Focus on how home and base growth, decoration and character presence turn into a currency sink and a reason to come back. Monetisation timers are a counterpoint: Rogue Play is a premium game. |
| **D. Economy math** | Faucet and sink models, single vs. multi-currency, run payout curves (win vs. loss), the expected time to unlock the full base, catch-up and anti-grind, horizontal (options) vs. vertical (power) upgrades and how each affects balance and ascension. Also how meta state interacts with the **deterministic, seeded C++20 rules engine and replays** (GDD §2 pillar 4): meta state has to be part of the replay inputs. A small stdlib-only Python or spreadsheet-style model under the research folder is fine. Nothing touches game code. |
| **E. Pattern catalog** | Distil A–C into named, reusable patterns, each with 3+ example games and citations: **faucets** (run payout, milestones, bosses, achievements, idle production), **sinks** (permanent upgrades, rerolls, consumables, rebuilds, gold tax), **unlock trees** (linear, web, gated by story or bond), **base and NPC growth** (rescue or recruit NPCs, rooms, residents), **vendor expansion** (new vendors, stock tiers, investment), **cosmetic and decor** (furniture, outfits, comfort scores), plus pitfalls such as grind walls, power creep and FOMO. |
| **F. Fit with Rogue Play** | How the base NPCs and vendors tie into the existing characters and the relationship and affection systems, as the docs describe them today (see Inputs). Who lives at the base, which defeated bosses or elites could be recruited as vendors or trainers, how the **relationship meter (persistent across runs)** and pair side-quests could connect to base rooms or scenes, and how base scenes would carry T0/T1/T2 tags (GDD §4). Keep the meta currency separate from the run-only currency option already drafted (*Conservatory marks*, `run_structure.md` §5.4). **Coordinate with the `gemini-3` agent's romance research** (`.agent/prompts/research/gemini-romance-research.md`, output `docs/planning/research/romance/`) on romance-tied progression, such as house decor, bond-gated unlocks and character upgrades. Agree on the bus which doc owns which part, and cross-link them rather than duplicating. |

Keep a **survey index** (`survey-index.md`): one row per game, with its genre, the systems it has, the patterns it uses and source links. Mark which games each thread covered, so nothing is counted twice.

Then run one **cross-check pass**: each thread critiques another thread's file (sources, overreach, missing alternatives), and you merge the results. Keep disagreements, with both sides.

## Inputs (read first)

- `AGENTS.md`, then `git show main:STATUS.md`.
- `docs/design/game_design_document.md` (§2 pillars, §3.1 the relationship meter persists across runs, §4 content tiers, §6 duo bosses).
- `docs/design/run_structure.md` (§5 reward flow, §5.4 currency and shops with the Conservatory marks option, and the line on relationship meters as a persistent layer).
- `docs/design/bibles/lore_bible.md` (§4 factions, §5 playable characters, §6 bosses and Thalassa's Reward, §7 relationship map, §10 glossary).
- `docs/design/characters/*_brief.md`, `docs/design/bibles/enemy_bible.md`.
- `docs/design/production_roadmap.md`, `docs/moon/ROADMAP.md`, and `docs/planning/video-assets-roadmap.md`, for scope and timing.
- `docs/planning/steam-adult-dlc-research.md`, for how adult scenes at the base would ship.
- The `gemini-3` agent's romance research, `docs/planning/research/romance/` on `agent/grok` (read it with `git show agent/grok:<path>`), for romance-tied progression.
- If it has landed by then, the `gemini-1` agent's `docs/planning/research/spire-codex/lessons.md` (on `agent/gemini`; see `.agent/prompts/research/gemini-spire-codex-lessons.md`). Its counterpoint material on Slay the Spire 2 is useful for thread A.

## Deliverables

All under **`docs/planning/research/meta-economy/`**, in the main checkout, on `main`:

- One file per thread: `thread-a-roguelites.md`, `thread-b-base-builders.md`, `thread-c-gacha-home-systems.md`, `thread-d-economy-math.md`, `thread-e-pattern-catalog.md`, `thread-f-rogue-play-fit.md`. Add `survey-index.md` (50+ games) and the cross-check notes.
- **`final.md`**. It opens with **"Status: research, guidelines not rules. Nothing here is decided."** It contains:
  1. an executive summary (≤15 lines), with a link to the pattern catalog and the survey index;
  2. **2–4 complete options**, for example "Tendrils+ (one currency, a lighthouse-style base)", "Hamlet (a few currencies, building tiers, NPC recruitment)" and "Options-only (StS-style unlocks, no power)". Each option gets its currencies, faucets and sinks, its base structure (rooms, NPCs, vendors, services), the upgrade tree shape, the pacing math (runs and hours to key unlocks, on win and loss paths), the balance risks and the scope cost;
  3. a comparison table with the trade-offs;
  4. how each option ties into the characters, the relationship meter, pair side-quests and the T0/T1/T2 scene tiers;
  5. what fits the Month 4 slice and what comes later;
  6. **open questions for the owner** (at most 5–7, each with options and a suggested default);
  7. a bibliography. Every claim needs a working link, and the cited text has to support it. Label wiki, review or dev-talk sources as such. No invented numbers. Where you estimate, say so.
- An `ask` note for the owner. Use the format in `docs/planning/notes/README.md`, with one question per open decision (`single` or `multi` with `other: true`). The note can be a section at the end of `final.md` or a separate `owner-questions.md`.

Write for Afonso, who has ADHD. Use short sections and tables, and put the decisions up front.

## When done

1. Commit path-scoped on `main` in the main checkout: `git add docs/planning/research/meta-economy/` plus your `STATUS.md` row and one CHANGELOG bullet, with the trailer `Agent: Claude (Fernandes's)`. **Don't push.**
2. File the dashboard task from the main checkout:
   `just note-add "Meta economy and home base: research options" docs/planning/research/meta-economy/final.md claude` (positional arguments). Read the answers later with `just note-answers <task-id>`.
   If your questions are in a separate file, pass that file as the second argument instead.
3. Post a release block on `.agent/cache/AGENT_BUS.md` (main checkout) with the commit hash and the task id. End it with:
   ```
   Owner review:
   - docs/planning/research/meta-economy/final.md: which option(s) to explore; answer the open questions in the task.
   ```

## Also: file owner tasks for the Gemini outputs (owner decision, t388u)

The Gemini agents write only to the agent bus. They don't file dashboard tasks. **Watch the bus** and, from the main checkout, file one owner task for each of these Gemini posts as it lands:

| Bus post from | Output (absolute path in their worktree) | Task |
|---|---|---|
| `gemini-1` (`.agent/prompts/research/gemini-spire-codex-lessons.md`) | `/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/gemini/docs/planning/research/spire-codex/lessons.md` | "Spire Codex lessons: review" |
| `gemini-3` (`.agent/prompts/research/gemini-romance-research.md`) | `/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/grok/docs/planning/research/romance/final.md` | "Romance research: options and questions" |
| `gemini-2` (`.agent/prompts/research/gemini-modularization.md`) | `/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/cursor/docs/planning/modularization/move-map.md` | "Modularization move map: approve steps". It's an approval gate, so nothing moves until the owner answers. |

Use the path given in the bus post if it differs. Run, from the main checkout:
`PYTHONPATH=control python3 -m src.main task add --title "<task>" --description "<agent slug>'s <output> on <branch> @ <commit>. <what to decide>." --by claude --markdown-file <absolute path>`
`--markdown-file` copies the file's text, including its `ask` blocks, into the task. Post the task id on the bus under the agent's block. When the owner answers, relay the answers there too (`just note-answers <task-id>`), so the Gemini agent can act on them, especially on the move-map approval.

## Rules (AGENTS.md wins on any conflict)

- **Never push.** Only the owner merges and pushes. You work in the main checkout on `main`, as the roster gives you. Make path-scoped commits only, of files you created or edited.
- **Leave other agents' dirty or uncommitted files alone.** Don't stop, revert or interfere with another agent's work. If you disagree, say so on the bus.
- **Protected filter files are off-limits:** `config/banned_tags.txt`, `pipeline/src/filter/` (including `banned_tags.py`), `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, and anything that screens prompts, tags, captions or datasets. Kimi and Mistral own them. Never quote the deny list.
- **Owner go is required before** any download, install, generation, purchase or service call beyond web search and page reading. Buying or installing the reference games is not approved. Research them from public sources.
- **Docs hold guidelines, not rules.** Every option is a proposal. Don't attribute a decision to Afonso that he didn't make.
- **No minor-related themes** anywhere in the research. Don't put personal details about anyone in the docs.
- Don't start other agents to do this work for you. Your sub-agents are your own threads. Coordinating with the `gemini-3` agent on the bus about the romance-and-economy overlap is expected.
