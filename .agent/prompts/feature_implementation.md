# Prompt: Feature Implementation

Use when asked to implement a gameplay feature, card, hook, or screen.

---

1. Restate the feature in one paragraph and name its layer: `rules_core` (rules), the bridge (`register_types.*`), or GDScript (presentation). If it touches two layers, the rules come first.
2. Check `docs/moon/ROADMAP.md`, `game/docs/rules-v0.md` (if it exists), and `game/docs/decisions/` for constraints. If the mechanic is not in them, raise it on the bus before implementing.
3. Follow the matching workflow: [`rules_core_change.md`](../workflows/rules_core_change.md) for rules, [`gdscript_ui_change.md`](../workflows/gdscript_ui_change.md) for scenes.
4. Implement with a test alongside: a ctest case for rules, a smoke assertion for presentation.
5. Add the changelog bullet. Update `docs/ARCHITECTURE.md` only if a module boundary changed.
6. Run the native build and ctest, the Godot smoke, and `gdlint`/`gdformat --check` on the touched files before calling it done.
