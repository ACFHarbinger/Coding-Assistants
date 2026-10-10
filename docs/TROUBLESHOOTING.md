# Troubleshooting Guide

Covers Godot 4.7, C++ GDExtension builds, the simulation harness, the documentation site, and the dormant Android module. See [`docs/DEVELOPMENT.md`](DEVELOPMENT.md) for initial setup and [`docs/TESTING.md`](TESTING.md) for test workflows.

---

## Table of Contents

- [Godot Engine & C++ GDExtension (`game/`)](#godot-engine--c-gdextension-game)
- [Simulation & Determinism (`rules_core`)](#simulation--determinism-rules_core)
- [Documentation Site (`docs/website`)](#documentation-site-docswebsite)
- [Android / Gradle (Dormant Module)](#android--gradle-dormant-module)
- [Getting Further Help](#getting-further-help)

---

## Godot Engine & C++ GDExtension (`game/`)

### GDExtension library not found or fails to load

1. **Verify library path:** Ensure the compiled shared library exists in `game/bin/`:
   ```bash
   ls -la game/bin/librogue_play_core.linux.x86_64.so
   ```
2. **Check extension list cache:** Headless execution in Godot 4.7 requires that `game/.godot/extension_list.cfg` contains:
   ```
   res://rogue_play_core.gdextension
   ```
   If missing, opening the Godot editor or writing the file directly restores extension registration.
3. **Check ABI compatibility:** `CMakeLists.txt` pins `godot-cpp` to `godot-4.5-stable` with `compatibility_minimum = "4.5"`. Extensions compiled with this configuration are forward-compatible with Godot 4.7.x.

### Native CTest fails

Run CTest with verbose error output to identify the failing assertion:
```bash
ctest --test-dir game/build --output-on-failure
```
Ensure the build was compiled cleanly with C++20 support.

### GDScript lint or format checks fail in CI

CI enforces strict formatting via `gdtoolkit` (pinned to 4.5.0):
```bash
pip install gdtoolkit==4.5.0
gdlint game/
gdformat --check game/
```
Run `gdformat game/` to automatically reformat scripts.

### Missing translation key warnings

All user-visible text must resolve through translation CSV keys in `game/i18n/strings.csv`. If text renders as raw keys (e.g. `ui.title`), verify the CSV is formatted properly with commas and UTF-8 encoding.

---

## Simulation & Determinism (`rules_core`)

### Replay log divergence across machines

1. **Seeded PRNG:** The simulation must strictly use independent SplitMix64 streams for combat and rewards. Never use `std::rand()`, unseeded engines, or system clocks.
2. **Order-dependent iteration:** Avoid iterating over unordered containers (`std::unordered_map`, pointers) where memory layout or hash seed variations can affect decision sequences.
3. **Floating-point drift:** Combat calculations must use integer math or strictly controlled fixed-point representations to guarantee byte-identical logs across architectures.

---

## Documentation Site (`docs/website`)

### `npm run build` fails with "Cannot find module '.../nav.generated.ts'"

`src/nav.generated.ts` is generated from `docs/mkdocs.yml`:
```bash
node docs/website/scripts/generate-nav.mjs
```

### Generator throws "duplicate route"

Two navigation entries in `docs/mkdocs.yml` resolved to the same path slug. Adjust titles or filenames to ensure distinct paths.

### Mermaid diagrams or KaTeX math fail to render

Check the browser console for syntax errors within the specific Mermaid diagram or KaTeX formula.

---

## Android / Gradle (Dormant Module)

*Note: Android development is dormant until after the desktop 1.0 release.*

### `./gradlew` fails with "SDK location not found"

Create `local.properties` in the repository root or configure `ANDROID_HOME`:
```properties
sdk.dir=/path/to/Android/sdk
```

### Gradle daemon holds stale version catalog

Stop the daemon and retry:
```bash
./gradlew --stop
./gradlew tasks
```

---

## Getting Further Help

1. Review [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) and [`docs/moon/ROADMAP.md`](moon/ROADMAP.md) for architectural scope and milestone gates.
2. Check [`docs/moon/CHANGELOG.md`](moon/CHANGELOG.md) to confirm whether a feature has shipped or remains planned.
3. Open a GitHub issue with the exact command, environment details, and terminal output.
