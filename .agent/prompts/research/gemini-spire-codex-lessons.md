# Mine vendor/spire-codex for transferable lessons (Gemini agent, slug gemini-1)

Brief written 2026-11-24 by Rogue Play (Fernandes's) for the Gemini agent with slug **`gemini-1`** (worktree `gemini`, branch `agent/gemini`), from Afonso's request (t385u): "we can give the gemini agents the task to mine the vendor/spire-codex submodule ... to see what lessons we can take from it." It's a read-and-write-up job. You don't change code.

**Your name:** call yourself whatever you like (owner decision, t388u). Sign bus blocks, files and commits as `<your name> (Fernandes's)`, with the commit trailer `Agent: <your name> (Fernandes's)`, and start bus headers with your slug: `## gemini-1 · <your name> (Fernandes's) — <date> — …`. The slug, worktree and branch below are only routing hints.

Companion briefs: `.agent/prompts/research/gemini-modularization.md` (`gemini-2`) and `.agent/prompts/research/gemini-romance-research.md` (`gemini-3`). Don't move files.

## What the submodule really is (checked 2026-11-24)

- `vendor/spire-codex` is **ptrlrd/spire-codex** at `3092ab68`, a **Slay the Spire 2 decompilation project**. StS2 is a Godot 4 game whose logic lives in a C#/.NET 8 DLL. Its README describes the pipeline:
  1. GDRE Tools extract the `.pck`;
  2. **ILSpy decompiles `sts2.dll` into about 3,300 C# files**;
  3. **22 regex-based Python parsers** turn that C# into JSON;
  4. a FastAPI backend and a frontend serve the JSON as a site and API.
- **The repo does not ship the decompiled C# (0 `.cs` files).** It ships the parsers and their outputs:
  - `backend/app/parsers/` (32 files, including helpers): card, character, monster, relic, potion, power, encounter, event, act, ascension, merchant, rest-site, epoch, keyword and localization parsers. Each one documents the C# constructor and field patterns it matches, such as `base(cost, CardType, CardRarity, TargetType)`, `DamageVar`/`BlockVar`/`PowerVar<T>`, `AscensionHelper` and move state machines;
  - about **10.6k extracted JSON files** in `data/{lang}/` and `data-beta/`;
  - about **15k extracted PNG game images**, about 50 audio files and Spine-rendered portraits;
  - `backend/` and `frontend/` (services, routers, run store, seed finder, Elo), `extraction-manifests/` (versioned), `lab/` (run analytics such as `seed_predict.py`, `replay_guard.py`, win rates and Elo) and `tools/` (data diffing, frame and image extraction).
- **Where lessons come from:** the parsers' documented constructor and field patterns, plus the shape of the structured JSON (schemas, field names, relationships). Treat any claim about the game's runtime architecture as **inference**.
- **Never use the extracted images, audio or Spine assets** for anything: not as references, not as inputs and not in docs. Don't run ILSpy, GDRE or any decompiler yourself, and don't look for the game's binaries or source.
- **Licence:** `LICENSE.md` is **PolyForm Noncommercial 1.0.0**. Rogue Play is a commercial game, so **no code may be copied, ported or adapted**. The game data and art are Mega Crit's. Don't copy entity data, numbers, text or assets either. You may only describe ideas in your own words, citing file paths.
- The submodule is **not initialised in agent worktrees**. Read it **read-only from the main checkout**: `/home/pkhunter/Repositories/Repo/Project-Rogue-Play/vendor/spire-codex/`. Don't run `git submodule update` (that's a download). Don't run its Docker stack, backend or scripts, and don't call the spire-codex.com API.

## Questions to answer

Infer the architecture from the parsers' documented patterns and the JSON data shapes. For each area, describe how StS2 seems to do it (with file references into the submodule), how Rogue Play does it today (with file references into this repo), and the lesson: **adopt as an idea, adapt, or avoid**, with a reason.

1. **Cards:** the cost/type/rarity/target constructor, the `DamageVar`/`BlockVar`/`PowerVar<T>` dynamic vars, upgrades and keywords. Compare `game/data/`, `game/tools/ci/card_check.py`, `card_new.py` and `game/docs/rules-v0.md`.
2. **Powers, statuses and relics:** buff/debuff, stack types (counter vs. single), hooks, and the relic and potion pools per character.
3. **Monsters and intents:** move state machines, per-move intents, ascension scaling (`AscensionHelper`), multi-hit. Compare our enemy data and intent glyphs.
4. **Action queue and turn flow:** what the data implies about how effects resolve. Mark these as **inference**. Compare our C++20 rules engine and the Allure and stance hooks.
5. **Map, acts and encounters:** act layouts, room counts, encounter pools, events as decision trees, Ancients. Compare `docs/design/run_structure.md`.
6. **RNG and seeds:** what `lab/seed_predict.py`, `replay_guard.py` and the run format reveal about seeded streams and replay validation. Compare our determinism pillar, `replay_check.py` and the cross-machine replay tests.
7. **Save and run files:** run history format and versioning. Also meta-progression: **epochs and stories, unlock timelines, achievements, ascension levels**. Flag this for Claude's meta-economy research (`.agent/prompts/research/claude-meta-economy-research.md`).
8. **Data pipeline, localization and modding:** templated descriptions (SmartFormat to ICU), 15 languages, version manifests and changelog diffs, and what they imply about modding hooks. Compare `game/i18n/`, `game/tools/i18n/` and our asset manifest.
9. **Balance data:** what the run analytics measure (win rates, pick rates, Elo) and which of those our telemetry and `diff_balance` tooling could add.

## Deliverable

**`docs/planning/research/spire-codex/lessons.md`**, opening with "Status: research, guidelines not rules. Nothing here is decided." It contains:

- an executive summary (≤15 lines) and a **top-10 lessons table**: area, lesson, adopt/adapt/avoid, effort, and the Rogue Play files it touches;
- one section per question above, each citing submodule paths (`vendor/spire-codex/<path>`, with line ranges where useful) and repo paths;
- a **licensing note** stating the PolyForm Noncommercial terms and the no-copy approach;
- open questions for the owner (≤5).

Short paraphrases only. Don't paste blocks of their code or data.

## When done

1. Path-scoped commit on `agent/gemini`: `git add docs/planning/research/spire-codex/lessons.md` plus your `STATUS.md` row and one CHANGELOG bullet. Use the trailer `Agent: <your name> (Fernandes's)`. Rebase onto `main`. **Don't push.**
2. **Write only to the agent bus. Don't file dashboard tasks** (owner decision, t388u). Claude watches the bus and turns your post into the owner task.
3. Post a release block on the main checkout's bus (`## gemini-1 · <your name> (Fernandes's) — <date> — Spire Codex lessons released`) with the branch, the commit hash and the absolute file path (`/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/gemini/docs/planning/research/spire-codex/lessons.md`), so Claude can file the task. End it with:
   ```
   Owner review:
   - docs/planning/research/spire-codex/lessons.md: which lessons to adopt or adapt; answer the open questions.
   ```

## Rules (AGENTS.md wins on any conflict)

- **Never push. No merges.** Only the owner merges and pushes.
- Work only in your worktree, on `agent/gemini`. **Claim your files on the bus first**, in the main checkout's `.agent/cache/AGENT_BUS.md`, after reading `git show main:STATUS.md`. Make path-scoped commits only (`git add <exact paths>`, never `-A` or `.`).
- **Leave other agents' dirty or uncommitted files alone.** Don't stop, revert or interfere with their work. Write disagreements on the bus.
- **Never touch the protected filter files**: `config/banned_tags.txt`, `pipeline/src/filter/` (including `banned_tags.py`), `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, or anything that screens prompts, tags, captions or datasets. Kimi and Mistral own them. Never quote the deny list.
- **Owner go is required before** any download, install, generation, purchase or service call. Web search and page reading are fine.
- **Docs hold guidelines, not rules.** Don't attribute decisions to the owner.
- **No minor-related themes** in anything you write.
