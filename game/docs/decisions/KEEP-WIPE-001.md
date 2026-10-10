# KEEP-WIPE-001 — keep/wipe review of `game/`

**Status: APPLIED — wipe approved by the owner on 2026-10-10 and removed in the wipe commit that follows this proposal.**

Owner decisions (2026-10-10): approve the wipe list below, including `game/export_presets.cfg` (open question 2, option A); keep `game/BUILD_CPP.md` (open question 1, option A) and `game/vcpkg.json` (open question 3, option A) until the rebuild; rename every Mobile Fortress / template identifier to Rogue Play, in a commit after the wipe.

Date: 2026-10-10. Based on git commit `0673cbf` (`chore(automation): point backlog sync at Rogue Play project 34`).

This document only lists the decision. Nothing under `game/` has been deleted or moved.

Scope is Roadmap v1.3, section 4, Week 1 (12–18 Oct) and Gate G1, read with section 2 (D2: all work stays in `game/`, reuse the skeleton) and section 3 (adult-by-design, one rules core, content tiers T0/T1/T2). Week 1 says to keep the CMake file, the `.gdextension`, and the test and CI skeleton, and to remove tower-defense scenes, the battle sim, assets, and levels. D2 also names GDScript smoke tests and ctest targets as skeleton worth reusing. Every current smoke script and the native ctest source only exercise Mobile Fortress content, so those files are WIPE below. The ctest *wiring* stays, because it lives in `CMakeLists.txt`. Section 3 does not change any row: this tree has no content-tier tags and no adult-content assets.

A directory row is WIPE only when every tracked file under it is WIPE. Git tracks files, not directories. The exact wipe list is files only.

Inventory covers tracked files and their directories below `game/`, including this proposal and its parent directories added after the baseline commit.

Counts: **KEEP 12** (10 files and 2 directories), **WIPE 71** (57 files and 14 directories), **OWNER DECISION 3** (all files). Open owner questions: 3.

## Inventory

| Path | Decision | Reason |
| --- | --- | --- |
| `game/.editorconfig` | KEEP | Generic editor charset default; no product content. |
| `game/.gitattributes` | KEEP | Generic `text=auto eol=lf`; no product content. |
| `game/.gitignore` | KEEP | Generic Godot, CMake, vcpkg, and export ignore rules; no product content. |
| `game/assets/` | WIPE | Directory; every tracked child is a Mobile Fortress tile or level. |
| `game/BUILD_CPP.md` | OWNER DECISION | CMake and ctest commands match the kept skeleton, but the rest is the SimulationCore API and `libmobile_fortress_core` names. |
| `game/CMakeLists.txt` | KEEP | Week 1 keep: CMake skeleton (godot-cpp, ctest, doctest). Names and source lists are rename/rebuild work, not a wipe. |
| `game/EXPORT_MOBILE.md` | WIPE | Android Mobile Fortress export guide; roadmap ignores mobile until after 1.0 and does not list it as skeleton. |
| `game/export_presets.cfg` | OWNER DECISION | The only preset is an Android debug APK for package `com.acfharbinger.mobilefortress`; week 4 wants Linux and Windows playtest builds, and mobile is deferred. |
| `game/icon.svg` | KEEP | Stock Godot application icon, not Mobile Fortress art. |
| `game/icon.svg.import` | KEEP | Godot import sidecar for the stock icon that `project.godot` references. |
| `game/main.gd` | WIPE | Classic dual-front tower-defense scene (raiders, land/sea fronts, garrison placement). |
| `game/main.tscn` | WIPE | Scene root `MobileFortress` wired only to `main.gd`. |
| `game/mobile_fortress_core.gdextension` | KEEP | Week 1 keep: the GDExtension file. Filename and `mobile_fortress_library_init` are rename candidates, not a wipe. |
| `game/project.godot` | KEEP | Godot project shell; week 1 says feature `4.7` needs no change. Name, main scene, autoload, and input map are stale after the wipe and are called out under Consequences. |
| `game/README.md` | WIPE | Mobile Fortress play guide (controls, slice-0 loop, smoke commands); not a generic build or export doc. |
| `game/scenes/` | WIPE | Directory; both scenes are tower-defense UI. |
| `game/scripts/` | WIPE | Directory; every script implements the tower-defense session, battle, data, or HUD. |
| `game/src/` | WIPE | Directory; every file is the battle sim, its schema, or the old Mobile Fortress/Android spec. |
| `game/tests/` | WIPE | Directory; every test only exercises Mobile Fortress content. Ctest wiring stays in `CMakeLists.txt`. |
| `game/vcpkg-configuration.json` | KEEP | Generic pinned Microsoft vcpkg registry baseline; no package name or product dependency. |
| `game/vcpkg.json` | OWNER DECISION | Not generic: package name `mobile-fortress-core` and the only dependency is `entt`, which the tower-defense sim uses. CMake currently FetchContent's dependencies and does not read this manifest. The roadmap does not say whether `rules_core` keeps EnTT. |
| `game/docs/` | KEEP | Directory; contains the Rogue Play decision record. |
| `game/docs/decisions/` | KEEP | Directory; contains this keep/wipe proposal. |
| `game/docs/decisions/KEEP-WIPE-001.md` | KEEP | This proposal records the review required by Week 1 and Gate G1. |
| `game/assets/iso_tiles.png` | WIPE | Isometric atlas for Ming coast, ocean, raid path, and fortress bastion tiles. |
| `game/assets/iso_tiles.png.import` | WIPE | Godot import sidecar for that atlas. |
| `game/assets/levels/` | WIPE | Directory; every JSON file is a tower-defense level. |
| `game/assets/levels/level_01.json` | WIPE | Wave level (`enemyCount`, `spawnPattern`) for the old defense sim. |
| `game/assets/levels/night_tide_dual_front.json` | WIPE | Dual-front raid level (Ming/Portuguese, land and sea counts, HQ). |
| `game/assets/levels/slice0_dual_front.json` | WIPE | Slice-0 dual-front raid level used by `main.gd`. |
| `game/scenes/battle/` | WIPE | Directory; its only scene is the modular battle view. |
| `game/scenes/battle/battle.tscn` | WIPE | Modular tower-defense battle scene (grids, HUD, iso tiles). |
| `game/scenes/main_menu.tscn` | WIPE | Mobile Fortress main menu; `project.godot` boots this scene. |
| `game/scripts/autoload/` | WIPE | Directory; its only script is the tower-defense session autoload. |
| `game/scripts/autoload/game_session.gd` | WIPE | Slice-0 session: dual-front currency, HQ, dev overlay, level select, run results. |
| `game/scripts/battle/` | WIPE | Directory; every script draws or drives the dual-front battle. |
| `game/scripts/battle/battle_root.gd` | WIPE | Presentation and input for the modular tower-defense battle. |
| `game/scripts/battle/grid_front.gd` | WIPE | Land or sea placement grid for that battle. |
| `game/scripts/battle/structure_marker.gd` | WIPE | Structure marker for that battle grid. |
| `game/scripts/data/` | WIPE | Directory; every script is tower-defense level, unit, save, or progression data. |
| `game/scripts/data/level_catalog.gd` | WIPE | Catalog of dual-front defense levels (`landCount` / `seaCount`). |
| `game/scripts/data/offline_persistence.gd` | WIPE | Save paths for the slice-0 run, history, and FlatBuffers snapshot. |
| `game/scripts/data/playtest_log.gd` | WIPE | Playtest event log for the defense session. |
| `game/scripts/data/progression.gd` | WIPE | Per-level stars and HQ prestige for the defense campaign. |
| `game/scripts/data/unit_defs.gd` | WIPE | Defender unit definitions for the defense battle. |
| `game/scripts/generate_iso_tiles.py` | WIPE | Generator for the fortress iso tile atlas (coast, ocean, bastion). |
| `game/scripts/ui/` | WIPE | Directory; every script is tower-defense HUD, menu, or dev overlay. |
| `game/scripts/ui/battle_hud.gd` | WIPE | HUD for the modular defense battle. |
| `game/scripts/ui/cooldown_ring.gd` | WIPE | Ability cooldown widget for defense units. |
| `game/scripts/ui/dev_menu.gd` | WIPE | Dev overlay for spawn, jump-wave, level pick, and the defense diag. |
| `game/scripts/ui/main_menu.gd` | WIPE | Menu that starts modular or classic defense play. |
| `game/scripts/ui/settings_dialog.gd` | WIPE | Settings dialog styled and wired for the Mobile Fortress session. |
| `game/scripts/ui/theme_tokens.gd` | WIPE | Wōkòu-era palette and style boxes for the Mobile Fortress HUD. |
| `game/scripts/ui/unit_token.gd` | WIPE | Procedural token art for defense units. |
| `game/src/cpp/` | WIPE | Directory; every file is the defense sim or the extension init that only registers it. |
| `game/src/cpp/register_types.cpp` | WIPE | GDExtension init that only registers `SimulationCore` as `mobile_fortress_library_init`. |
| `game/src/cpp/register_types.h` | WIPE | Header for that Mobile Fortress module init. |
| `game/src/cpp/simulation_core.cpp` | WIPE | Godot façade over the raider/defender sim. |
| `game/src/cpp/simulation_core.h` | WIPE | API for HQ, dual currency, raiders, defenders, and waves. |
| `game/src/cpp/sim_world.cpp` | WIPE | Godot-free battle sim (the ctest target compiles this file). |
| `game/src/cpp/sim_world.h` | WIPE | `mf::SimWorld` types for that battle sim. |
| `game/src/game-state-machine.md` | WIPE | Old Android/Mobile Fortress state spec (bouncing ball, archived `shared_core`); not the card-game rules. |
| `game/src/level-schema.json` | WIPE | JSON Schema for defense waves (`enemySpawnIntervalSeconds`, `spawnPattern`). |
| `game/src/schema/` | WIPE | Directory; its only file is the defense snapshot schema. |
| `game/src/schema/simulation_state.fbs` | WIPE | FlatBuffers snapshot of defenders, raiders, outposts, and waves. CMake runs `flatc` on this file. |
| `game/tests/debug_cheats_smoke.gd` | WIPE | Smoke test for `SimulationCore` debug APIs and force-lose. |
| `game/tests/dev_access_smoke.gd` | WIPE | Smoke test for the defense dev-mode unlock. |
| `game/tests/dev_diag_smoke.gd` | WIPE | Smoke test for the defense pause/step/speed overlay. |
| `game/tests/flatbuffers_smoke.gd` | WIPE | Round-trip test of the defense FlatBuffers snapshot. |
| `game/tests/game_session_smoke.gd` | WIPE | Smoke test for slice-0 run-result persistence. |
| `game/tests/gameplay_smoke.gd` | WIPE | End-to-end smoke of the slice-0 defense scene. |
| `game/tests/hero_e_smoke.gd` | WIPE | Smoke test for the defense hero ability (E). |
| `game/tests/level_catalog_smoke.gd` | WIPE | Smoke test that the catalog loads the night-tide defense level. |
| `game/tests/level_picker_smoke.gd` | WIPE | Smoke test for swapping dual-front defense JSON in the overlay. |
| `game/tests/main_menu_smoke.gd` | WIPE | Smoke test for the Mobile Fortress main menu. |
| `game/tests/modular_battle_smoke.gd` | WIPE | Smoke test for `battle_root` and `SimulationCore` defenders. |
| `game/tests/native/` | WIPE | Directory; its only file is the defense sim doctest. |
| `game/tests/native/sim_world_test.cpp` | WIPE | Doctest for `SimWorld` HQ, spend, raiders, and outposts. This is the `sim_world_tests` ctest source. |
| `game/tests/offline_persistence_smoke.gd` | WIPE | Smoke test for the defense FlatBuffers snapshot helpers. |
| `game/tests/playtest_log_smoke.gd` | WIPE | Smoke test for the defense playtest log. |
| `game/tests/progression_smoke.gd` | WIPE | Smoke test for defense stars and HQ prestige. |
| `game/tests/scenario_control_smoke.gd` | WIPE | Smoke test for jump-wave and spawn-at-cell on a defense level. |
| `game/tests/settings_smoke.gd` | WIPE | Smoke test for the Mobile Fortress settings dialog. |
| `game/tests/simulation_smoke.gd` | WIPE | Headless contract test for the defense C++ bridge. The `godot-game` CI job runs this script. |
| `game/tests/theme_tokens_smoke.gd` | WIPE | Smoke test for the Mobile Fortress theme tokens. |
| `game/tests/unit_token_smoke.gd` | WIPE | Smoke test for defense unit-token drawing. |

## Exact wipe list (not executed)

These 57 tracked files would be removed. Owner confirmation can delete or add lines before any wipe commit. OWNER DECISION paths are not in this list.

```
game/EXPORT_MOBILE.md
game/README.md
game/assets/iso_tiles.png
game/assets/iso_tiles.png.import
game/assets/levels/level_01.json
game/assets/levels/night_tide_dual_front.json
game/assets/levels/slice0_dual_front.json
game/main.gd
game/main.tscn
game/scenes/battle/battle.tscn
game/scenes/main_menu.tscn
game/scripts/autoload/game_session.gd
game/scripts/battle/battle_root.gd
game/scripts/battle/grid_front.gd
game/scripts/battle/structure_marker.gd
game/scripts/data/level_catalog.gd
game/scripts/data/offline_persistence.gd
game/scripts/data/playtest_log.gd
game/scripts/data/progression.gd
game/scripts/data/unit_defs.gd
game/scripts/generate_iso_tiles.py
game/scripts/ui/battle_hud.gd
game/scripts/ui/cooldown_ring.gd
game/scripts/ui/dev_menu.gd
game/scripts/ui/main_menu.gd
game/scripts/ui/settings_dialog.gd
game/scripts/ui/theme_tokens.gd
game/scripts/ui/unit_token.gd
game/src/cpp/register_types.cpp
game/src/cpp/register_types.h
game/src/cpp/sim_world.cpp
game/src/cpp/sim_world.h
game/src/cpp/simulation_core.cpp
game/src/cpp/simulation_core.h
game/src/game-state-machine.md
game/src/level-schema.json
game/src/schema/simulation_state.fbs
game/tests/debug_cheats_smoke.gd
game/tests/dev_access_smoke.gd
game/tests/dev_diag_smoke.gd
game/tests/flatbuffers_smoke.gd
game/tests/game_session_smoke.gd
game/tests/gameplay_smoke.gd
game/tests/hero_e_smoke.gd
game/tests/level_catalog_smoke.gd
game/tests/level_picker_smoke.gd
game/tests/main_menu_smoke.gd
game/tests/modular_battle_smoke.gd
game/tests/native/sim_world_test.cpp
game/tests/offline_persistence_smoke.gd
game/tests/playtest_log_smoke.gd
game/tests/progression_smoke.gd
game/tests/scenario_control_smoke.gd
game/tests/settings_smoke.gd
game/tests/simulation_smoke.gd
game/tests/theme_tokens_smoke.gd
game/tests/unit_token_smoke.gd
```

After those files are gone, these directories have no tracked children and should be removed in the same wipe commit:

```
game/assets/
game/scenes/
game/scripts/
game/src/
game/tests/
```

## Open questions for the owner

1. **`game/BUILD_CPP.md`.** Choice: **(A)** keep the file and rewrite the SimulationCore API section when the skeleton is rebuilt, or **(B)** wipe the whole file with the sim docs.
2. **`game/export_presets.cfg`.** Choice: **(A)** wipe it now (its only preset is the Android Mobile Fortress debug APK, and mobile waits until after 1.0), or **(B)** keep it until Linux and Windows playtest presets replace it.
3. **`game/vcpkg.json`.** Choice: **(A)** keep the manifest until `rules_core` dependencies are chosen (rename the package later; EnTT may or may not stay), or **(B)** wipe it now. `game/vcpkg-configuration.json` is KEEP either way. `CMakeLists.txt` does not consume the manifest today.

## Rename candidates (not part of the wipe)

These names would confuse a card roguelike. This proposal does not rename them.

- `game/mobile_fortress_core.gdextension`: filename, `entry_symbol = mobile_fortress_library_init`, and `res://bin/libmobile_fortress_core.*`.
- `game/CMakeLists.txt`: `project(MobileFortressCore)` and library target `mobile_fortress_core`. The file stays.
- `game/project.godot`: `config/name="Mobile Fortress"` and the Wōkòu-era description. The file stays.
- If kept: `game/vcpkg.json` name `mobile-fortress-core`; `game/export_presets.cfg` package `com.acfharbinger.mobilefortress` and app name `Mobile Fortress`.
- Outside this tree, `.github/workflows/godot-game.yml` still builds target `mobile_fortress_core` and caches under `mf-game-deps-`. That workflow is not edited here.

## Consequences

Applying the wipe list (not done in this commit) breaks the current Godot CI job until the week-1 rebuild lands. Path filters on `game/**` stay as the roadmap requires.

- **`.github/workflows/godot-game.yml` job `cmake-native-tests`.** It configures `game/` with CMake, builds target `sim_world_tests`, and runs `ctest`. CMake declares a build-time custom command to run `flatc` on `game/src/schema/simulation_state.fbs`. The test executable compiles `game/src/cpp/sim_world.cpp` and `game/tests/native/sim_world_test.cpp`. All three paths are on the wipe list, so configure or the build fails.
- **Job `godot-simulation-smoke` (needs the native job).** It builds target `mobile_fortress_core`, copies `libmobile_fortress_core.so` into `game/bin/`, and runs Godot 4.7.1 with `--path game --headless --script res://tests/simulation_smoke.gd`. The GLOB of `src/cpp/*.cpp` is wiped, and `simulation_smoke.gd` is wiped, so the build and the smoke step fail. The 4.7.1 pin bump to 4.7.2 is a separate week-1 task.
- **`game/CMakeLists.txt` (KEEP) does not configure cleanly against the wiped tree.** It still generates a header from the wiped FlatBuffers schema, globs `src/cpp`, and names `sim_world.cpp` plus `tests/native/sim_world_test.cpp` in `sim_world_tests`. The kept file needs the rebuild (`rules_core`, a new ctest source) before `cmake -S game` and `ctest` pass again. D2's "GDScript smoke tests" are not a remaining file: every current `game/tests/*.gd` is on the wipe list. A later commit has to add the one GDScript smoke Gate G1's rebuild asks for.
- **`game/mobile_fortress_core.gdextension` (KEEP) still points at `mobile_fortress_library_init` and `libmobile_fortress_core.*`.** Those symbols are defined only in wiped `register_types.cpp`. Godot will not load a native library until the rebuild provides one.
- **`game/project.godot` (KEEP) still boots `res://scenes/main_menu.tscn` and autoloads `res://scripts/autoload/game_session.gd`.** Both are wiped, and the input map is still unit select, hero ability, and combat. Opening the project after the wipe fails on the missing main scene and autoload. Feature `4.7` is unchanged.
- **`scripts/export_mobile_smoke.sh` (outside `game/`, not edited here)** still sets `CORE_DIR="core"`, so its file and preset checks target the obsolete `core/` path, not `game/`. That stale reference predates this proposal. If later repointed to `game/`, its checks for `EXPORT_MOBILE.md`, `main.tscn`, and `scenes/main_menu.tscn` would fail after the wipe; it would also require the Android Debug preset and package id in `export_presets.cfg`, which remains an owner choice.
- **`.github/workflows/ci.yml` does not run Godot or these tests.** It is Android Gradle (`ktlint`, lint, unit tests, `assembleDebug`). A push that touches `game/**` still triggers it. Wiping `game/` does not by itself change those Gradle targets.
- **Stale docs this proposal does not edit:** root `README.md`, `docs/ARCHITECTURE.md`, and `docs/GLOSSARY.md` still describe `game/` as the Mobile Fortress asset and spec module. `.github/PULL_REQUEST_TEMPLATE.md` still asks editors to update `game/src/game-state-machine.md` or `game/src/level-schema.json` when shared behavior changes. Those files would be gone after the wipe.

Post-wipe status (2026-10-10, RP-2A): the skeleton is rebuilt (`rules_core`, `rules_core_tests`, `RulesCore`, `scenes/main.tscn`, `i18n/strings.csv`). The history above is unchanged.
