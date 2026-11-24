# Owner playtest launch recipe (issue #149, first in-game build)

Two paths. **Path A works today with no export templates** (pack-only export run
with the editor binary). **Path B is the distributable binary** and needs the
Godot 4.7.2 export templates installed once (owner action; nothing here
downloads them).

Prereqs on the owner's Linux PC: Godot 4.7.2 editor binary (glob
`~/Downloads/Apps/Godot_v*-stable_linux.x86_64`, set `GODOT` to it), cmake,
g++, make. No ninja needed for these recipes (they use the default generator).

Offline godot-cpp: point `GODOT_CPP_SRC` at a local godot-cpp checkout at the
pinned commit `507ed9d8` (e.g. the main checkout's
`game/build/_deps/godot-cpp-src`, or any local clone of it). If `GODOT_CPP_SRC`
is unset, CMake clones godot-cpp from GitHub — that download needs the owner's
go. Note: the CMake variable is `-DFETCHCONTENT_SOURCE_DIR_GODOT-CPP=` (dashed);
the underscore spelling in `game/BUILD_CPP.md` is not read by CMake 4.x.

## Path A — pack-only export, playable now (no templates)

```bash
cd <repo>
export GODOT=~/Downloads/Apps/Godot_v4.7.2-stable_linux.x86_64
export GODOT_CPP_SRC=/path/to/godot-cpp   # local clone at 507ed9d8
just playtest-pack                         # builds template_release .so, imports, exports the .pck
# play it (--main-pack resolves against the project dir, so use the game-relative
# path or an absolute one — both verified locally):
$GODOT --path game --main-pack build/export/rogue-play-linux.pck
# headless sanity check of the packed game (opens menu, starts one P-A fight; PASS locally):
$GODOT --headless --path game --main-pack build/export/rogue-play-linux.pck \
    --script res://scripts/playtest_smoke.gd
```

`just playtest-pack` also restores the `game/art/concepts/**/*.import`
sidecars that `--import` dirties. Logs/binaries stay under `game/build/`
(gitignored).

## Path B — distributable `rogue-play.x86_64` binary

Once export templates are installed once (owner action, not scripted here):

```bash
mkdir -p ~/.local/share/godot/export_templates/4.7.2.stable
curl -fL -o /tmp/tpz https://github.com/godotengine/godot-builds/releases/download/4.7.2-stable/Godot_v4.7.2-stable_export_templates.tpz
unzip -j /tmp/tpz 'templates/*' -d ~/.local/share/godot/export_templates/4.7.2.stable

cd <repo>
GODOT=~/Downloads/Apps/Godot_v4.7.2-stable_linux.x86_64 just export-linux
# binary: game/build/export/rogue-play.x86_64
# headless check: game/build/export/rogue-play.x86_64 --headless --script res://scripts/playtest_smoke.gd
```

`export_linux.sh` builds the same `template_release` extension (set
`GODOT_CPP_SRC` to stay offline) and refuses to run without templates. The
menu line `Version: …` shows `0.1.0-playtest` + the baked git commit.

## Playing

Run the binary (Path B) or the `--main-pack` command (Path A). Main menu →
**P-A Allure** or **P-B Stance** (grey-box fight is the same as P-A).
Settings → Gameplay shows the telemetry folder; telemetry is schema-1 JSONL,
opt-in smoke covered separately. Sessions and punch list go through
`game/docs/playtest/PROTOCOL.md` and the Tasks note board (#149).

## Smoke coverage behind the recipe

`just smoke-all` runs every `game/tests/*_smoke.gd` headless against the
`template_debug` library (builds it first via `just build::extension-debug` if
missing; per-test logs in `game/build/smoke-logs/`). Latest local run on
`agent/mistral`: **30/31 PASS** — `audio_smoke` prints OK but exits 1 because
the 10 cached `AudioStreamWAV`s are still in use at exit (Godot maps that
exit-time error to exit code 1); fix proposed to Kimi's lane: load with
`ResourceLoader.CACHE_MODE_IGNORE`. CI runs the same smokes as individual
steps in `.github/workflows/godot-game.yml` (`godot-simulation-smoke` job);
`playtest-export.yml` (manual dispatch) does the Path B export on CI.
