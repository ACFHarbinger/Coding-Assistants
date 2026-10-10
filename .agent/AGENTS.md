# AGENTS.md — Instructions for coding assistants (Project Rogue Play)

> **Version**: 3.0
> **Last Updated**: 2026-10-10
> **Purpose**: Authoritative reference for AI assistants (Claude, Codex, Grok, Gemini, Cursor, Kimi, etc.) working on Project Rogue Play.

## Table of Contents

1. [Project Overview & Mission](#1-project-overview--mission)
2. [Technical Stack & Governance](#2-technical-stack--governance)
3. [Module Boundaries](#3-module-boundaries)
4. [Key Commands](#4-key-commands)
5. [Coding Standards](#5-coding-standards)
6. [AI Review & Severity Protocol](#6-ai-review--severity-protocol)
7. [Known Constraints](#7-known-constraints)
8. [Multi-Agent Session Workflow](#8-multi-agent-session-workflow)

## 1. Project Overview & Mission

**Project Rogue Play** is an anime roguelike deckbuilder for desktop (Steam) first. The month-one plan is in [`docs/moon/ROADMAP.md`](../docs/moon/ROADMAP.md) (v1.3). That roadmap is the source of truth for product scope. Its gates are:

- **G1** (week 1, 12–18 Oct 2026): rules on paper, skeleton in code.
- **G2** (week 2): `rules_core` v0, the `rp_sim` harness, deterministic replays.
- **G3** (week 3): both prototypes digital, telemetry parses.
- **G4** (week 4): playtests and the month-one decision.

Hooks are being tested with two throwaway prototypes at a time. The first hook is adult content as a mechanic (§3 of the roadmap). Mobile is ignored until after the desktop 1.0.

The Android client under `android/` is **dormant** until after 1.0. Do not extend it as part of normal work.

## 2. Technical Stack & Governance

| Component | Specification | Notes |
| --- | --- | --- |
| Engine | Godot **4.7.2** | Pinned in `.github/workflows/godot-game.yml`. Local installs may be older; say which version you ran. |
| Client language | GDScript | Presentation only: scenes, UI, animation, input. No rules logic. |
| Rules core | C++20, dependency-light | `game/src/cpp/rules_core/`. Pure C++, no Godot includes. |
| Bridge | GDExtension via godot-cpp (`godot-4.5-stable` tag) | `game/src/cpp/register_types.*`, target `rogue_play_core`. |
| Build | CMake (`game/CMakeLists.txt`), Ninja, `FetchContent` deps | `game/vcpkg*.json` is kept but CMake does not read it yet. |
| Tests | ctest (`rules_core_tests`), headless Godot smoke (`rules_core_smoke.gd`) | Gates G1 and G2 need both green in CI. |
| Lint | gdtoolkit 4.5.0 (`gdlint`, `gdformat`), `godot --check-only` | Runs in CI on every `game/**` change. |
| Docs | `docs/` (MkDocs), `docs/website/`, `docs/dashboard/` | Rewritten for Rogue Play on 2026-10-10. |
| Mobile | Android (Kotlin 2.0.20, AGP 8.5.2) in `android/` | **Dormant** until after 1.0. Package `com.acfharbinger.rogueplay`. |
| Governance | Project 34 (`https://github.com/users/ACFHarbinger/projects/34`) | Team lead owns GitHub issue and board updates. |

Commits follow Conventional Commits (`feat(game):`, `build(game):`, `ci(game):`, `docs(...)`, `refactor(...)`).

## 3. Module Boundaries

- `game/` — the Godot project and the native rules core.
  - `src/cpp/rules_core/` — deterministic C++20 library: state, pure `step(state, action)`, seeded PRNG streams (SplitMix64, one per subsystem), card effect evaluation. **No Godot dependency, no UI, no I/O, no wall-clock time.**
  - `src/cpp/register_types.*` — the GDExtension entry (`rogue_play_library_init`) registering the `RulesCore` bridge class. Keep it thin.
  - `scenes/`, `scripts/` — GDScript presentation only. Rules decisions come from `RulesCore`, never from GDScript.
  - `i18n/strings.csv` — every player-facing string is a translation key here, never hard-coded (roadmap week 1, #30).
  - `tests/native/` — ctest sources. `tests/*.gd` — headless Godot smoke tests.
  - `docs/decisions/` — dated decision records (e.g. `KEEP-WIPE-001.md`).
  - `rogue_play_core.gdextension`, `project.godot`, `CMakeLists.txt`, `BUILD_CPP.md` — the build skeleton.
- `docs/moon/` — `ROADMAP.md` (source of truth for scope), `CHANGELOG.md` (required entry for every change), `reports/` and `research/` (historical input; do not edit).
- `docs/` — `ARCHITECTURE.md`, `GLOSSARY.md`, `DEVELOPMENT.md`, `TESTING.md`, `design/`, `dashboard/`, `website/`, `adr/` (historical ADRs; add a new ADR rather than editing an old one).
- `android/` — dormant Kotlin client. Do not change it unless the owner asks.
- `.github/` — CI (`godot-game.yml` is the active game job; `ci.yml`, `release.yml`, `docs.yml` belong to the dormant Android/docs setup), issue and PR templates.
- `.agent/` — this file, prompts, rules, workflows, skills, delegation notes, and the multi-agent cache.

**Hard boundary:** if a change makes `rules_core` depend on Godot, or puts rules logic in GDScript, stop and raise it on the bus.

## 4. Key Commands

Run from the repository root.

```bash
# Native rules core and tests (CI job "cmake-native-tests")
cmake -S game -B game/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build game/build --target rules_core_tests -j
ctest --test-dir game/build --output-on-failure

# GDExtension for Godot (see game/BUILD_CPP.md for copy steps into game/bin/)
cmake --build game/build --target rogue_play_core -j

# Headless Godot smoke (CI job "godot-simulation-smoke")
mkdir -p game/.godot
printf 'res://rogue_play_core.gdextension\n' > game/.godot/extension_list.cfg
godot --path game --headless --script res://tests/rules_core_smoke.gd

# GDScript lint, format and syntax (CI step)
gdlint $(find game -name '*.gd' -not -path 'game/.godot/*')
gdformat --check $(find game -name '*.gd' -not -path 'game/.godot/*')
godot --headless --path game --check-only -s res://<path-relative-to-game>.gd
```

Prefer the root `justfile` (`just native-test`, `just smoke`, `just check`, …; list with `just`). It wraps the same commands. Run `just help` for the full list.

## 5. Coding Standards

- **C++20 (`rules_core`):** pure functions where possible; `step(state, action)` returns the new state and appends to the replay log. Do not use wall-clock time, unseeded randomness, or global mutable state. Iteration order must be deterministic (no reliance on `unordered_*` ordering in anything that affects output). Keep per-step allocations out of the hot path.
- **Randomness:** one seeded PRNG stream per subsystem. Two runs with the same seed must produce byte-identical replay logs (gate G2).
- **Card data:** data-driven (JSON), validated in CI; an unknown effect is a failure (roadmap week 2). Do not hard-code card numbers in C++ or GDScript.
- **GDScript:** presentation only. Use the `RulesCore` bridge for state. Keep scripts small and format them with `gdformat`.
- **Strings:** every player-facing string goes through `game/i18n/strings.csv` keys.
- **Tests:** each `rules_core` behaviour change needs a ctest case; each GDScript-visible change needs a smoke assertion.
- **Changes to rules must match the roadmap.** Do not invent mechanics. If a mechanic is not in `docs/moon/ROADMAP.md` or `game/docs/rules-v0.md`, raise it as a question instead of implementing it.
- Prefer small, reviewable diffs. Do not reformat unrelated files.
- Never commit secrets or signing material.

## 6. AI Review & Severity Protocol

### 6.1 CRITICAL (must fix before merge)

- Non-determinism in `rules_core` (wall-clock time, unseeded RNG, uninitialised state, iteration order affecting output).
- Rules logic implemented in GDScript instead of `rules_core`.
- A change that makes `rules_core` include Godot headers or link Godot libraries.
- Secrets, keystores, or signing credentials committed.
- A deletion of tracked content that is not on the approved wipe list (`game/docs/decisions/KEEP-WIPE-001.md`).

### 6.2 HIGH (fix before merge)

- Per-step heap allocation inside `step()` or other simulation hot paths.
- A state-changing action that does not write a replay log entry.
- A hard-coded player-facing string outside `i18n/strings.csv`.
- A new card effect that is outside the effect grammar in `rules-v0.md`, or that is not validated by the card schema.
- No ctest or smoke coverage for new behaviour.

### 6.3 MEDIUM (fix soon)

- Missing doc comments on public `rules_core` types or functions.
- Magic numbers for tuning values not moved into card or balance data.
- Changelog or roadmap not updated in the same commit.

### 6.4 LOW (nice to have)

- Formatting nits that `gdformat` does not catch; naming polish.

## 7. Known Constraints

- **Rules core is a stub.** After RP-2A, `rules_core` has `RulesState`, a placeholder `step`, and seeded PRNG stream stubs. There are no card data or real rules yet. Check `game/docs/rules-v0.md` exists before implementing rules; it is owner-authored (#25).
- **Main is red until the rebuild lands in CI.** Nothing has been pushed to `origin` since the wipe. Check `git log origin/main..main` before assuming remote state.
- **Godot version drift.** CI uses 4.7.2. Local installs may still be 4.7.1; upgrade before you rely on a local smoke result.
- **GDExtension loading.** The smoke step writes `game/.godot/extension_list.cfg` by hand (see the CI comment). Do not remove that step unless the Godot bug it works around is confirmed fixed.
- **Android is dormant** (`android/`). Its CI job, `release.yml` and `docs.yml` are not part of game work. The root `justfile` has no Android recipes; run `./gradlew` directly if you work on it.
- **`infra/`** (optional backend) is not implemented.
- **Owner-only items** (paper prototypes, art practice, Drawabox, playtests) are not agent work. Do not stand in for them.
- **Full CI on `main` is not yet green**; see the round status on the bus.

## 8. Multi-Agent Session Workflow

Agents coordinate through [`.agent/cache/AGENT_BUS.md`](cache/AGENT_BUS.md). Read the newest round section before any work.

- **Roles this round:** claude is team lead (GitHub project 34, verification, bus). chat (Codex) reviews every commit and may make small factual fixes. grok owns the rules-core and native build work. Cursor, Gemini, and Kimi own the docs and app rewrites. Owners (the human) make product decisions and approve pushes.
- **Commit your own work.** Stage and commit only your paths: `git commit -m "<conventional message>" -- <paths>`. Do not bundle unrelated trees into one commit.
- **Changelog in the same commit.** Add one bullet to `docs/moon/CHANGELOG.md` under `[Unreleased]` for what shipped. Update `docs/moon/ROADMAP.md` only when a roadmap item's status actually changed.
- **Trailers.** Use your own coauthor line from `git/messages/*_coauthor.msg`. Claude uses `Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>`.
- **GitHub is the team lead's job.** Do not post to project 34 or comment on issues for your own unreviewed work.
- **No pushes** unless the owner says so.
- **Blocked or partial work:** say so on the bus with `BLOCKED: <question>`. Do not commit a change that does not build or pass its own checks; leave the working-tree diff and a bus note instead.
- **Shared tree.** Other agents may be working in the same checkout. Re-read the bus and `git status` before each edit, and never stage files outside your task.
