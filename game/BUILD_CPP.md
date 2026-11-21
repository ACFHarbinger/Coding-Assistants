# Building the GDExtension

C++20 `rules_core` plus the `RulesCore` GDExtension. `rules_core` has no Godot
headers. Card, encounter, and run JSON live under `game/data/`.

## Prerequisites

- CMake ≥ 3.22, a C++20 compiler, Git, Ninja, Python 3 (godot-cpp generates bindings at configure time)
- Godot 4.7.x. CI uses 4.7.2 (the version the project targets, not a filename). On the owner's Linux PCs the editor is not on `PATH`; it lives at `~/Downloads/Apps/Godot_v<version>-stable_linux.x86_64`. Glob for it (`ls ~/Downloads/Apps/Godot_v*-stable_linux.x86_64`) and set `GODOT`. See AGENTS.md §6.

`cmake/rp_godot_cpp.cmake` fetches godot-cpp commit `507ed9d840c01a3c5b2a39af8bb4000bfac30bf5`
(tag `10.0.0-stable`) and sets `GODOTCPP_API_VERSION=4.7`.
`rogue_play_core.gdextension` sets `compatibility_minimum` to `4.7`.

Offline configure, when that commit is already on disk:

```bash
cmake --preset linux-debug -DFETCHCONTENT_SOURCE_DIR_GODOT_CPP=/path/to/godot-cpp
```

The FetchContent name `godot-cpp` becomes `GODOT_CPP` in that variable.

## Build

From `game/`:

```bash
cmake --preset linux-debug
cmake --build --preset linux-debug --target rogue_play_core
ctest --preset linux-debug --output-on-failure

cmake --preset linux-release
cmake --build --preset linux-release --target rogue_play_core
```

`linux-debug` is the editor library: `RP_GODOT_TARGET=template_debug` and
`RelWithDebInfo` (`-O2 -g`), with godot-cpp hot-reload accounting on.
`linux-release` is the export library: `template_release` and `-O2`, hot reload off.
CMake writes the names from godot-cpp's `GODOTCPP_SUFFIX`:

- `game/bin/librogue_play_core.linux.template_debug.x86_64.so`
- `game/bin/librogue_play_core.linux.template_release.x86_64.so`

`game/bin/` is gitignored. No manual copy. Use `;` comments only in
`.gdextension` files (`#` breaks library resolution).

Passing `-DCMAKE_BUILD_TYPE=Release` without a preset also selects
`template_release`. `Debug` and `RelWithDebInfo` select `template_debug`.
`RP_GODOT_TARGET` overrides that.

Headless `--script` on Godot 4.7 loads the extension only when
`game/.godot/extension_list.cfg` lists `res://rogue_play_core.gdextension`.
The editor writes that file. CI writes the one-line file itself. The editor
binary loads the `linux.debug` entry, so smoke runs need the debug library.

```bash
godot --path game --headless --script res://tests/rules_core_smoke.gd
```

Player-facing copy is `game/i18n/strings.csv`. A Linux playtest export is
`just export-linux`, which configures the `linux-release` preset and stamps
`"configuration":"release"`. A headless pack-only export works without
templates: `$GODOT --headless --path game --import`, then
`$GODOT --headless --path game --export-pack "Linux" <out>.pck`. `--import`
dirties concept `.import` sidecars under `game/art/concepts/`; restore them
afterwards. A full playtest export still needs templates installed;
`export_linux.sh` will not download them.
