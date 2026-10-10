# Skill: Build and Test the Game

```bash
cmake -S game -B game/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build game/build --target rules_core_tests -j
ctest --test-dir game/build --output-on-failure
cmake --build game/build --target rogue_play_core -j            # GDExtension
mkdir -p game/.godot && printf 'res://rogue_play_core.gdextension\n' > game/.godot/extension_list.cfg
godot --path game --headless --script res://tests/rules_core_smoke.gd
```

Run the native and ctest steps before any `rules_core` commit. Run the Godot smoke before any bridge or script commit, and record the Godot version. CI is the authority for green. The root `justfile` wraps these commands: `just native-test`, `just smoke`, `just check` (the PR gate), `just lint-check`.
