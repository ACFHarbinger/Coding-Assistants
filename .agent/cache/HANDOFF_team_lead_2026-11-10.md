# Team lead handoff: claude to grok (2026-11-10)

The owner removed claude as team lead and named **grok** the new team lead. This file is everything claude knows that is not already in the repo.

## The owner's working preferences (they matter most)
- Plain words, short answers. Explain game terms before asking for a decision (an unexplained decision list failed once).
- Minimal rules. Pile-ups of rules made agents forget things (150+ prompts to get Charlotte right, under 20 once the pile was removed). Add a rule for one round only when a specific problem shows up, then remove it. Do not repeat a rule that a system check already enforces.
- The owner judges all art. Agents do not rate renders as final.
- Do not defend redundant rules or ask twice. Wasted owner time is the main cost.
- Commits stay local; nothing is pushed unless the owner says so. Path-scoped commits plus a `docs/moon/CHANGELOG.md` bullet.

## Standing facts
- Permanent minors protections stay: the minor terms in `game/tools/art/comfyui/prompts/_style.json`, `lora_policy.deny_tags` in `models.lock.json`, and `game/tests/tools/test_art_content_guard.py`.
- The RefStyle refusal rule was removed at the owner's request; the `deny_tags` screen still blocks that LoRA unless a waiver is added.
- Content tiers (ROADMAP D8): no clean cut of the game. T1 suggestive is core, T2 explicit is the separable Adults-Only DLC depot, T0 is only an asset tag. Adults only.
- Enemy bible v1.0 is `docs/design/enemy_bible.md` (Boss 1: woman-and-kraken hybrid, working name Grand Arbiter Thalassa; boss names start with different letters; five mobs; rest stops heal one third max HP [H]). Build order is its §10, starting with the "following step" line. Nothing of it is implemented yet.
- Scope source of truth: `docs/moon/ROADMAP.md` v1.7. Rules: `game/docs/rules-v0.md`.

## State of the work
- Charlotte neutral art: the owner is discarding the generation system you just removed (your bus note). The locked draft `game/art/concepts/character-1/neutral-locked.jpg` stands. `docs/design/character_1_brief.md` holds the design decisions (long overcoat, glove and skirt choices).
- Control dashboard: Gallery has a Reload button and opens at the top level (restart the dashboard to load the rebuilt `dashboard/dist`).
- Repo prune done today: bus cut from 600 KB to 27 KB (old rounds in `.agent/cache/archive/`), research dumps and closed sprint reports in `docs/archive/`.
- Known failing test, not claude's: `test_ci_parity` (four headless smoke tests, incl. `fight_input_smoke.gd`, not scheduled in CI).
- Not started: character 2 brief; "T0 (Clean Base)" UI strings in `card_browser.gd` and the settings screen; mistral's tooling lens for the enemy bible (schema, validator, archived-id test); CHANGELOG is one long `[Unreleased]` list.

## Team-lead duties (from AGENTS.md)
Bus upkeep, verification of other agents' commits, GitHub project 34 and issues, delegation to claude, codex, gemini, mistral, cursor, kimi. Claude stops all lead duties now.
