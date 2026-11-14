# AGENTS.md — coding agents (Project Rogue Play)

Mechanical rules only. Design facts live in the human docs; link to them, do not copy them.
`CLAUDE.md` points here. Path-scoped files: [`game/AGENTS.md`](game/AGENTS.md), [`pipeline/AGENTS.md`](pipeline/AGENTS.md). Topic rules: [`.agent/rules/`](.agent/rules/). Recipes: [`.agent/skills/`](.agent/skills/).

## Where things are decided

| Question | Canonical home |
| --- | --- |
| Scope, gates, decisions (D*, O*) | [`docs/moon/ROADMAP.md`](docs/moon/ROADMAP.md) |
| Game design, content tiers | [`docs/design/game_design_document.md`](docs/design/game_design_document.md) |
| Rules and effect grammar | [`game/docs/rules-v0.md`](game/docs/rules-v0.md) |
| Story / enemies / looks | [`lore_bible.md`](docs/design/bibles/lore_bible.md), [`enemy_bible.md`](docs/design/bibles/enemy_bible.md), [`art_bible.md`](docs/design/bibles/art_bible.md) |
| Module boundaries | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Where a doc fact belongs | [`docs/DOCUMENTATION_STANDARDS.md`](docs/DOCUMENTATION_STANDARDS.md) |

Do not invent mechanics. If it is not in the roadmap or `rules-v0.md`, ask on the bus.

## Stack

| Component | Pin |
| --- | --- |
| Godot | **4.7.2** (pinned in `.github/workflows/godot-game.yml`; say which version you ran locally) |
| Rules core | C++20, `game/src/cpp/rules_core/`, no Godot includes |
| Bridge | godot-cpp `godot-4.5-stable`, target `rogue_play_core`, `game/src/cpp/register_types.*` |
| Build | CMake + Ninja + `FetchContent`; `game/vcpkg*.json` is not read |
| Lint | gdtoolkit 4.5.0 (`gdlint`, `gdformat`), `godot --check-only` |
| Governance | GitHub project 34, owned by the team lead |

## Commands

Prefer the root `justfile` (`just` lists recipes): `just native-test`, `just smoke`, `just check`, `just ci-local`. Raw commands and validators: [`game/AGENTS.md`](game/AGENTS.md).

## Hard constraints

- **Build directories are tool output only.** Never hand-place files in `game/build/`, `game/bin/`, `android/build/` or any build dir. Only a running build or generation command (CMake, ctest, Godot export, a `just` recipe, `run_batch.py` writing its target) writes there. Known failure: hand-copied art examples in `game/build/` got the directory deleted.
- **`android/` is dormant**, as are `ci.yml`, `release.yml` and `docs.yml`. Do not change them unless the owner asks. `infra/` is not implemented.
- **`rules_core` never depends on Godot, and GDScript never holds rules logic.** If a change needs either, stop and raise it on the bus.
- **Deletions** of tracked content must be on the wipe list in `game/docs/decisions/KEEP-WIPE-001.md`.
- **Do not hand-edit generated docs:** `docs/localization/TRANSLATOR_BRIEF.md` (`generate_translator_brief.py`), `game/docs/ci/G2-RP-25F.md` (parsed by `control/src/desk/stats.py`), `game/docs/ci/G2-P-B.md` (`run_p_b_bench.py`), `docs/design/print/print-list.md` (`gen_print_list.py`), `game/i18n/GLOSSARY.md` (checked by `check_glossary.py`), EXP-004 (`run_hook001.sh`).
- **Do not edit** `docs/archive/`, `docs/moon/reports/`, `docs/moon/research/`, or old ADRs (add a new ADR).
- **Owner-only work:** paper prototypes, art practice, playtests, judging renders, and running image generation.
- Never commit secrets, keystores or signing material.

## Review severity

- **Critical:** non-determinism in `rules_core`; rules logic in GDScript; Godot headers or libs in `rules_core`; committed secrets; a deletion not on the wipe list.
- **High:** heap allocation in `step()` or other hot paths; a state change with no replay-log entry; a hard-coded player-facing string; a card effect outside the `rules-v0.md` grammar or not schema-validated; new behaviour with no ctest or smoke coverage.
- **Medium:** undocumented public `rules_core` API; tuning numbers not in data; CHANGELOG not updated in the same commit.
- **Low:** naming and formatting nits `gdformat` misses.

## Session workflow

Agents coordinate through [`.agent/cache/AGENT_BUS.md`](.agent/cache/AGENT_BUS.md); read its newest section first. Others may share the checkout: re-check the bus and `git status` before each edit and stage only your paths.

- Commit your own work with Conventional Commits (`feat(game):`, `docs(...)`, …): `git commit -m "<msg>" -- <paths>`.
- Every commit adds one bullet under `[Unreleased]` in `docs/moon/CHANGELOG.md`. Update the roadmap only when an item's status changed.
- No pushes unless the owner says so.
- Blocked: post `BLOCKED: <question>` on the bus. Never commit a change that does not build.

## Writing docs

Human docs must be short enough to be read. When you edit one:

- State each fact once, in its canonical home; elsewhere link to it or say nothing.
- Specs describe the current state. No "(was X)", dates, commit hashes or version logs; history goes in the CHANGELOG.
- Give a reason only when it is a non-obvious constraint.
- No preambles, hedging, or generic prohibitions ("follow the law", "be careful").
- Keep section numbers stable; other docs cite them.
