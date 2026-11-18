# Documentation Standards

Comment styles, Markdown conventions, and where each kind of fact lives.

---

## Table of Contents

- [General Principles](#general-principles)
- [C++ Documentation](#c-documentation)
- [GDScript Documentation](#gdscript-documentation)
- [TypeScript & Vue (`docs/website`)](#typescript-vue-docswebsite)
- [Markdown Files](#markdown-files)
- [Where a Fact Belongs](#where-a-fact-belongs)
- [Enforcement](#enforcement)

---

## General Principles

1. **Short beats complete.** A reader skips a long doc. Write the fewest words that keep the meaning; cut preambles, hedging and generic warnings.
2. **One source of truth.** State each fact once, in the home listed under [Where a Fact Belongs](#where-a-fact-belongs); elsewhere link to it.
3. **Current state only.** Specs describe what is true now. History ("was X", dates, commit hashes) goes in the [CHANGELOG](moon/CHANGELOG.md). Mark planned work as planned or link the [roadmap](moon/ROADMAP.md).
4. **Comments explain why**, and only when the reason is a non-obvious constraint (e.g. why `step()` does not allocate).
5. **No hard-coded player-facing strings:** use localization keys (`tr("ui.title")`).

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
| Game mechanics, card balance, content tiers | [`docs/design/game_design_document.md`](design/game_design_document.md) |
| Story, enemies, art direction | [`docs/design/bibles/`](design/bibles/lore_bible.md) |
| AI production and short-clip guidelines | [`docs/design/guides/ai_game_development_guide.md`](design/guides/ai_game_development_guide.md), [`docs/design/guides/image_gen/short_ai_animations_guide.md`](design/guides/image_gen/short_ai_animations_guide.md) |
| C++ and native build instructions | [`game/BUILD_CPP.md`](../game/BUILD_CPP.md) |

---

## Enforcement

- GDScript formatting and style are enforced via `gdlint` and `gdformat` (`gdtoolkit==4.5.0`) in CI.
- Markdown links and navigation consistency are validated during `docs.yml` website generation.
- C++ code formatting is verified through compiler flags and native CTest suites.
