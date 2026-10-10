# Building `rules_core` (godot-cpp GDExtension)

The week-1 skeleton is a C++20 rules stub plus a GDExtension class `RulesCore`.
There is no card data and no FlatBuffers schema. The Godot scene is a title
label; it does not require the native library to show `ui.title`.

## Prerequisites

- CMake ≥ 3.22, a C++20 compiler, Git, Ninja (optional)
- Godot 4.7.x. CI uses 4.7.2. This machine's check used the `godot` on `PATH`.

`CMakeLists.txt` fetches `godot-cpp` at tag `godot-4.5-stable`. There is no
`godot-4.7` tag. An extension built against 4.5 loads in later 4.x minors.
`compatibility_minimum` in `rogue_play_core.gdextension` is `4.5`.

## Build

```bash
cmake -S game -B game/build -DCMAKE_BUILD_TYPE=Release
cmake --build game/build --target rogue_play_core rules_core_tests
cmake --build game/build --target rules_core_tests
ctest --test-dir game/build --output-on-failure
mkdir -p game/bin
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.so
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.linux.x86_64.so
```

`game/bin/` is gitignored. `rogue_play_core.gdextension` loads
`res://bin/librogue_play_core.linux.x86_64.so`. Use `;` comments only in
`.gdextension` files (`#` breaks library resolution).

Headless `--script` on Godot 4.7.1 loads the extension only when
`game/.godot/extension_list.cfg` lists `res://rogue_play_core.gdextension`.
Opening the editor writes that file. `godot --headless --editor --quit` also
writes it, then aborts while loading docks (exit 134 on this machine). CI
writes the one-line file itself.

## API (stub)

| Symbol | Purpose |
| --- | --- |
| `rp::make_state(seed)` | Seeded combat and reward PRNG counters |
| `rp::step(state, action)` | Pure placeholder. `EndTurn` increments `turn` and advances the combat stream |
| `RulesCore.version()` | Non-empty version string |
| `RulesCore.step(state, action)` | Same transition over dictionaries (`kind`: `end_turn`) |

```bash
godot --path game --headless --script res://tests/rules_core_smoke.gd
```

Player-facing copy is `game/i18n/strings.csv` (`ui.title`). The main scene
reads it with `tr()`.

Next (roadmap week 2, not this skeleton): JSON cards, a replay log, and `rp_sim`.
