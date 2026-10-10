# GDScript Rules (`game/scenes/`, `game/scripts/`, `game/tests/*.gd`)

- GDScript is **presentation only**. It draws, reacts to input, and asks `RulesCore` for state and decisions. It never computes game rules.
- Every player-facing string is a key from `game/i18n/strings.csv`, looked up through `tr()`. No literal player text in scenes or scripts.
- Format with `gdformat` and lint with `gdlint` (CI runs both over all `game/**/*.gd`). Keep `gdlint` clean on touched files.
- Run `godot --check-only` on any new script; CI does this too.
- Smoke tests (`game/tests/*.gd`) are headless scripts that exit non-zero on failure. Assert concrete values from `RulesCore`, not only that the scene loads.
- Keep signals and node paths explicit; avoid `get_node` strings that depend on scene layout you have not checked.
- Do not hold rules state in autoloads or nodes; the state lives in `RulesCore`.
