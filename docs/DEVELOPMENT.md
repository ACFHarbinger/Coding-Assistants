# Development Guide

This monorepo houses the **Project Rogue Play** game client under [`game/`](../game/) (Godot 4.7.2 + C++20 `rules_core` via GDExtension), with a dormant Android/Kotlin client under [`android/`](../android/) (deferred until after desktop 1.0).

## Prerequisites

- **Godot Engine 4.7.2:** Current pinned engine version.
- **CMake ≥ 3.22 & C++20 Compiler:** GCC 13+, Clang 16+, or MSVC 2022.
- **Git & Ninja (optional):** For fast incremental builds.
- **Python 3.11+:** For pre-commit hooks, `gdtoolkit` (`gdlint`, `gdformat`), and local MkDocs documentation.
- [`just`](https://github.com/casey/just): Cross-platform command runner.
- **Node.js 20 LTS:** For the documentation website in `docs/website/`.

```bash
git clone https://github.com/ACFHarbinger/Project-Rogue-Play.git
cd Project-Rogue-Play
pip install pre-commit && pre-commit install
```

## Primary Game Client (`game/`)

### 1. Build C++ `rules_core` and Native Tests

```bash
# Configure and build the rules core library and CTest targets
cmake -S game -B game/build -DCMAKE_BUILD_TYPE=Release
cmake --build game/build --target rogue_play_core rules_core_tests

# Run native CTest suite
ctest --test-dir game/build --output-on-failure

# Copy compiled GDExtension binary into game/bin/
mkdir -p game/bin
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.so
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.linux.x86_64.so
```

### 2. Run Headless GDScript Smoke Tests

```bash
godot --path game --headless --script res://tests/rules_core_smoke.gd
```

### 3. Open in Godot Editor

```bash
godot --path game
```

## GDScript Linting and Formatting

The project uses `gdtoolkit` (pinned to 4.5.0):

```bash
pip install gdtoolkit==4.5.0
gdlint game/
gdformat --check game/
```

To format GDScript files in place:

```bash
gdformat game/
```

## Documentation Website (`docs/website/`)

The interactive documentation reader is a Vite + Vue 3 / TS SPA:

```bash
npm install                     # Installs dependencies for root workspaces
npm run site:dev                # Local dev server at http://localhost:5173
npm run site:build              # Production build to docs/website/dist/
npm run site:preview            # Preview production build locally
```

Alternatively, browse documentation locally with MkDocs:

```bash
pip install .
mkdocs serve --config-file docs/mkdocs.yml  # http://localhost:8000
```

## Dormant Android Client (`android/`)

Mobile development is dormant until after the desktop 1.0 release. If building or testing the dormant Android module:

```bash
./gradlew assembleDebug         # Build debug APK
./gradlew testDebugUnitTest     # Run Android unit tests
```

## Containerized Dev Environment

Open the repo in VS Code and choose "Reopen in Container" — see [`.devcontainer/devcontainer.json`](../.devcontainer/devcontainer.json). The container provisions Android SDK cmdline-tools, JDK 17, and emulator dependencies for mobile testing.

## Common Tasks

| Task | Command | Target |
| --- | --- | --- |
| Build C++ core & native tests | `cmake --build game/build --target rogue_play_core rules_core_tests` | `game/` |
| Run native tests | `ctest --test-dir game/build --output-on-failure` | `game/` |
| Run Godot headless smoke | `godot --path game --headless --script res://tests/rules_core_smoke.gd` | `game/` |
| Lint GDScript | `gdlint game/` | `game/` |
| Run docs site locally | `npm run site:dev` | `docs/website` |
| Build docs site | `npm run site:build` | `docs/website` |
