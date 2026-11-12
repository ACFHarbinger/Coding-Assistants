# Documentation Standards

Required documentation comment styles, Markdown conventions, and guidelines for organizing information across **Project Rogue Play**.

---

## Table of Contents

- [General Principles](#general-principles)
- [C++ Documentation](#c-documentation)
- [GDScript Documentation](#gdscript-documentation)
- [TypeScript & Vue (`docs/website`)](#typescript-vue-docswebsite)
- [Markdown Files](#markdown-files)
- [Content Tier Tagging](#content-tier-tagging)
- [Where a Fact Belongs](#where-a-fact-belongs)
- [Enforcement](#enforcement)

---

## General Principles

1. **Document the why, not the what:** Code should express its intent through clear naming and structure. Comments earn their place when explaining non-obvious constraints, algorithmic invariants, or simulation rules (e.g. why `rules_core` avoids dynamic memory allocation in `step()`).
2. **One source of truth:** Avoid duplicating facts across multiple documents or code comments. Define a concept in its authoritative location and reference it elsewhere.
3. **Docs mirror reality:** Document what is implemented and functioning today. Planned features should be explicitly marked as planned or referenced via [`docs/moon/ROADMAP.md`](moon/ROADMAP.md).
4. **No hard-coded player-facing strings:** In-game text must always use localization keys (e.g. `tr("ui.title")`) resolved through translation CSVs.

---

## C++ Documentation

Every public function, structure, and interface in `rules_core` requires clear documentation comments.

### Format

```cpp
/**
 * @brief Advances the simulation state by one action.
 *
 * Evaluates the action against the active state deterministically.
 * Updates character HP, modifies the Allure meter, and applies stance
 * modifiers without allocating heap memory.
 *
 * @param state  The current immutable simulation state.
 * @param action The player or bot action to apply.
 * @return The updated simulation state following transition.
 */
RulesState step(const RulesState& state, const Action& action);
```

- Brief summary on the first line.
- Prose detailing invariants, determinism considerations, and side-effects.
- Document `@param` and `@return` when not self-evident from types and names.

---

## GDScript Documentation

Use Godot 4 standard doc-comments (`##`) for classes, exported variables, and public functions in `game/scripts/`.

### Format

```gdscript
## Manages combat presentation and routes player input to the native rules core.
class_name BattleController
extends Node2D

## Emitted when the turn ends and enemy action resolution begins.
signal turn_ended(turn_number: int)

## Advances the active combat turn by dispatching the end-turn action.
func end_player_turn() -> void:
    ...
```

---

## TypeScript & Vue (`docs/website`)

- Exported utility functions in `src/composables/` should have JSDoc comments explaining parameters and behavior.
- Vue Single-File Components use `<script setup lang="ts">`. Keep template logic concise and extract complex computed properties into TypeScript helper functions.

---

## Markdown Files

- **Title & context:** Every document under `docs/` begins with an `# H1` title.
- **Table of contents:** Required for documents longer than 100 lines.
- **Relative links:** Use repo-relative Markdown links (e.g. `[Roadmap](moon/ROADMAP.md)`). Verify that linked target files exist on disk.
- **Mermaid diagrams:** Use ````mermaid` code blocks for architectural and state-flow diagrams.

---

## Content Tier Tagging

Assets must be classified and tagged in manifests (`game/art/ai-register.csv` or scene metadata) according to the project content tiers:

- **T0 (Neutral asset tag):** assets with no adult content, suitable for store surfaces and marketing. A manifest tag only; there is no T0 cut of the game (ROADMAP D8).
- **T1 (Suggestive):** Suggestive poses, flirtation dialogue, and romance framing in the Steam/PC base game.
- **T2 (Explicit):** Explicit illustrations and text in the Steam/PC base game (owner, 2026-11-12). The earlier rule that T2 is reserved for a Steam Adults-Only DLC is superseded.

A validator check that rejects a T2 asset unless `depot` is `dlc` is still in the tree. This documentation pass does not change that check. Adult-by-design guardrails are unchanged: consenting adults, no minor-coded traits.

---

## Where a Fact Belongs

| Kind of Fact | Location |
| --- | --- |
| System architecture and module boundaries | [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) |
| Hard-to-reverse technical decisions | [`docs/adr/`](adr/0001-record-architecture-decisions.md) |
| Authoritative milestone schedule and gates | [`docs/moon/ROADMAP.md`](moon/ROADMAP.md) |
| Shipped user-visible changes | [`docs/moon/CHANGELOG.md`](moon/CHANGELOG.md) |
| Domain terminology, mechanics, and hook definitions | [`docs/GLOSSARY.md`](GLOSSARY.md) |
| Common build failures and debugging steps | [`docs/TROUBLESHOOTING.md`](TROUBLESHOOTING.md) |
| Toolchain and dependency policies | [`docs/DEPENDENCY_POLICY.md`](DEPENDENCY_POLICY.md) |
| Game mechanics, card balance, and art direction | [`docs/design/`](design/game_design_document.md) |
| C++ and native build instructions | [`game/BUILD_CPP.md`](../game/BUILD_CPP.md) |

---

## Enforcement

- GDScript formatting and style are enforced via `gdlint` and `gdformat` (`gdtoolkit==4.5.0`) in CI.
- Markdown links and navigation consistency are validated during `docs.yml` website generation.
- C++ code formatting is verified through compiler flags and native CTest suites.
