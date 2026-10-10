# Workflow: Godot Scene or UI Change

Applies to `game/scenes/` and `game/scripts/`.

1. Read [`rules/gdscript.md`](../rules/gdscript.md).
2. Identify what state the UI reads and from which `RulesCore` call. If the UI needs a rule decision that does not exist yet, add it to `rules_core` first (see [`rules_core_change.md`](rules_core_change.md)).
3. Add new player-facing strings as keys in `game/i18n/strings.csv` and use `tr()`.
4. Build the scene, then run `godot --check-only` on each changed script.
5. Add or extend a headless smoke assertion that exercises the new path.
6. Run `gdformat --check` and `gdlint` on the changed files.
7. Changelog bullet and commit with the paths you touched.
