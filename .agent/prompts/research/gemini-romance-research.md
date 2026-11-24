# Romance in narrative and gameplay: research, with a focus on anime-style games (Gemini agent, slug gemini-3)

Brief written 2026-11-24 by Rogue Play (Fernandes's) for the Gemini agent with slug **`gemini-3`** (worktree `grok`, branch `agent/grok`), from Afonso's request (t386u):

> "have 1 Gemini agent ... research how other games make romance a part of their narrative and even gameplay, with a particularly focus on anime-style games, and how we can use these lessons to implement this in our game (and also, we can also have upgrades and progression tied to the romance, like house improvements and/or decorations, character upgrades, etc.)"

This replaces `gemini-3`'s role in the modularization work, which `gemini-2` now does alone. This is a **research job**: the output is options for the owner, not decisions and not repo rules, and you change no code.

**Your name:** call yourself whatever you like (owner decision, t388u). Sign bus blocks, files and commits as `<your name> (Fernandes's)`, with the commit trailer `Agent: <your name> (Fernandes's)`, and start bus headers with your slug: `## gemini-3 · <your name> (Fernandes's) — <date> — …`. The slug, worktree and branch below are only routing hints.

## Goal

1. How games make romance part of the **narrative** (arcs, routes, scenes, choices, consequences) and of the **gameplay** (mechanics, combat, puzzles, buffs, unlocks).
2. **Progression and upgrades tied to romance**: home or room improvements and decorations, character upgrades, unlocks, and abilities or cards gated by a bond.
3. How these lessons could apply to **Rogue Play**, built on what the design docs already define.

## Threads

Run these as parallel passes, then cross-check one against another. The titles are seeds, so add any relevant ones. Aim for **40+ titles** in total, with the most depth on anime-style games.

| Thread | Scope |
|---|---|
| **A. Anime and VN romance structures** | Visual novels and dating sims: route structure, affection flags, true ends, and the Tokimeki Memorial style of stat-gated dating. Persona 3/4/5 Social Links and Confidants (rank perks that change gameplay), Fire Emblem Supports (Awakening, Fates, Three Houses: support ranks, paired endings, combat bonuses), Sakura Wars, Atelier, Rune Factory 4/5 (marriage and combat partners), Stardew Valley hearts and gifts, Coffee Talk. |
| **B. Gacha affection and bond systems** | Azur Lane (affinity, Oath, dorm comfort), Blue Archive (MomoTalk, relationship rank stats, the Café), Nikke (Bond rank, the Outpost, counselling), Genshin Impact (Friendship, the Serenitea Pot companions), Arknights (Trust, potential, the Reception Room), Honkai: Star Rail, Fate/Grand Order (Bond, Bond Craft Essences), Granblue Fantasy, Uma Musume, Punishing: Gray Raven (dorm affection). Look at what drives the bond, what it unlocks (stats, stories, outfits, rooms) and how it feeds the home systems. Monetisation is a counterpoint, because Rogue Play is a premium game. |
| **C. Western and adult games, roguelites included** | Hades 1/2 (relationships, Nectar and Ambrosia, keepsakes, romance scenes and their gameplay effects), Baldur's Gate 3, Mass Effect, Dragon Age (approval, romance arcs, loyalty-gated abilities), HuniePop 1/2 and HunieCam (puzzle romance), Monster Girl Dreams, and adult roguelites and deckbuilders on Steam with a romance or affection meter. Cover how the adult content is gated and delivered (scene galleries, tiers, opt-ins). Describe content only at the level the design docs already use (T0/T1/T2). |
| **D. Romance-tied progression and economy** | House and room improvements, decoration and comfort systems, gifts, outfits and cosmetics, bond-gated cards and abilities, pair combos, character upgrades and story unlocks. Where each one sits on the power-vs-options axis, and the risks (grind, gift spam, romance feeling transactional). **Coordinate with Claude's meta-economy research** (`.agent/prompts/research/claude-meta-economy-research.md`, output `docs/planning/research/meta-economy/` on `main`). Agree on the bus which doc owns the economy numbers (Claude) and which owns the romance design (you). Cross-link the two, don't duplicate them, and keep the currencies consistent. |
| **E. Fit with Rogue Play** | Read first, and build on what exists:<br>• `docs/design/game_design_document.md` §3.1 (Allure, and the relationship meter: one per pair, persistent across runs, thresholds unlock pair combos and scenes) and §4 (content tiers);<br>• `docs/design/characters/character_2_brief.md` §2.3 (the relationship meter and the Charlotte–Scarlett side-quest gate, which is the template for other pairs) and the other `*_brief.md` files;<br>• `docs/design/bibles/lore_bible.md` §5 and §7 (the relationship map);<br>• `docs/design/run_structure.md` (rest nodes, the persistent relationship layer);<br>• `docs/design/guides/image_gen/poses_and_romance_scenes_guide.md` (relationship stages, rest-site talks, dialogue styles and the romance ladder);<br>• `docs/planning/steam-adult-dlc-research.md`.<br>Propose how the lessons map onto the pairs, the meter thresholds, rest-node talks, base or home rooms, bond-gated cards and tiered scenes, and what fits the Month 4 slice versus later. |

## Deliverables

Everything goes under **`docs/planning/research/romance/`** on `agent/grok`:

- **Thread files:** `thread-a-anime-vn.md`, `thread-b-gacha-bonds.md`, `thread-c-western-adult.md`, `thread-d-romance-progression.md`, `thread-e-rogue-play-fit.md`.
- **`survey-index.md`:** one row per game, with its genre, its romance systems, what they unlock, and source links.
- **`final.md`**, opening with **"Status: research, guidelines not rules. Nothing here is decided."** It contains:
  1. an executive summary (≤15 lines);
  2. a **pattern catalog**: narrative patterns, gameplay patterns, progression and upgrade patterns (home, decor, character, cards), each with example games and citations;
  3. **2–4 options for Rogue Play**, each with how it uses the existing relationship meter and side-quests, what it unlocks, how it ties into the meta economy (with links to Claude's doc), its scope cost and its risks;
  4. a comparison table;
  5. **open questions for the owner** (≤7), as `ask` blocks per `docs/planning/notes/README.md`;
  6. a bibliography. Every claim needs a working link that supports it. Label wiki, review or dev-talk sources as such. No invented numbers.

Write for Afonso, who has ADHD: short sections and tables, with the decisions up front.

## When done

1. Make a path-scoped commit on `agent/grok`: `git add docs/planning/research/romance/` plus one `STATUS.md` row and one CHANGELOG bullet, with the trailer `Agent: <your name> (Fernandes's)`. Rebase onto `main`. **Don't push.**
2. **Write only to the agent bus. Don't file dashboard tasks** (owner decision, t388u). Claude watches the bus and turns your post into the owner task.
3. Post a release block on the main checkout's bus (`## gemini-3 · <your name> (Fernandes's) — <date> — Romance research released`) with the branch, the commit hash and the absolute path (`/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/grok/docs/planning/research/romance/final.md`), so Claude can file the task. End it with:
   ```
   Owner review:
   - docs/planning/research/romance/final.md: which options to explore; answer the open questions.
   ```

## Rules (AGENTS.md wins on any conflict)

- **Never push. No merges.** Only the owner merges and pushes.
- Work only in your worktree, on `agent/grok`. **Claim your files on the bus first** (in the main checkout's `.agent/cache/AGENT_BUS.md`), after reading `git show main:STATUS.md`. Make path-scoped commits only (`git add <exact paths>`, never `-A` or `.`).
- **Leave other agents' dirty or uncommitted files alone.** Don't stop, revert or interfere with their work. Write disagreements on the bus.
- **Never touch the protected filter files:** `config/banned_tags.txt`, `pipeline/src/filter/` (including `banned_tags.py`), `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, or anything that screens prompts, tags, captions or datasets. Kimi and Mistral own them. Never quote the deny list.
- **Owner go is required before** any download, install, generation, purchase or service call. Web search and page reading are fine. Don't buy or install the games; research them from public sources. Don't generate images.
- **Docs hold guidelines, not rules.** Don't attribute decisions to the owner.
- **No minor-related themes** anywhere. Every character is an adult. Keep scene descriptions at the docs' tier level, with no explicit prose. No personal details about anyone.
