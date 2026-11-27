# Building and testing the native desk (`dashboard/`) — #220

Build/CI glue for the native desk planned in
[docs/planning/native-desk-plan.md](../docs/planning/native-desk-plan.md).
The app code lives in `dashboard/` (scaffold `#216`, screens `#217`–`#219`); this
file documents only how it is built, tested, linted and gated in CI.

## Prerequisites (owner action, needs sudo)

```bash
sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config
```

Already present on the owner PCs: cmake, libmpv2 (runtime), qt6-base-dev-tools, ffmpeg.

## just recipes

```bash
just desk-build    # configure + build dashboard/ (delegates to build::desk-build)
just desk-test     # build + ctest, incl. offscreen GUI smoke (test::desk-test)
just desk-clean    # remove dashboard/build trees
just desk-pack     # release build + tarball into dashboard/build/dist/ (#225)
just desk-install  # install release binary, launcher, icon, and .desktop entry into ~/.local (#238)
just desk-uninstall # remove ~/.local install (#238)
```

`DESK_JOBS=n` overrides the parallel build jobs (default `min(nproc, 8)`;
the game core's `JOBS=2` OOM guard does not apply to this small project).

#225 robustness: every configure step retries once after wiping its build
tree, so a stale cache (generator or `RP_DESK_REQUIRE_QT` changed when the
owner installed ninja/Qt6 after a core-only build) self-heals instead of
failing. `desk-pack` produces `dashboard/build/dist/rogue-play-desk-<sha>.tar.gz`
with the release binary, a `bin/rogue-play-desk` launcher, a
`rogue-play-desk.desktop` entry, and `README.md`/`BUILD.md` — pure build
output, never committed.

Both detect the toolchain:

- **ninja + Qt6 Widgets/Network present** → CMake `debug` preset (Ninja,
  `RP_DESK_REQUIRE_QT=ON`, tree `dashboard/build/debug`): full app `rogue_play_desk`,
  `desk_api`, `desk_shell`, plus `desk_gui_smoke` run by ctest with
  `QT_QPA_PLATFORM=offscreen`.
- **Qt6 present, ninja missing** → same full build with the default generator
  into `dashboard/build/debug`.
- **Qt6 missing** → Qt-free fallback into `dashboard/build/core-only`
  (`RP_DESK_REQUIRE_QT=OFF`): builds `desk_core` + `desk_core_tests` only, so
  `just desk-test` still runs the Qt-free ctest on a bare machine. A warning
  prints the apt line for the full app.

`JOBS=n` overrides the parallel build jobs (default 2, same as the game core).
`dashboard/build/` is gitignored (`dashboard/.gitignore`); never commit build trees.

Raw CMake (no just) works too — see `dashboard/README.md` for the preset commands.

## CI

`.github/workflows/desk.yml` runs on `dashboard/**`, the root `justfile`,
`tools/build/justfile`, `tools/test/justfile` and itself:

- job `full` — installs `just` + the prerequisites via apt, then
  `just desk-build`, `just desk-test` (offscreen smoke included) and
  `just desk-pack`, uploading the release tarball as a workflow artifact.
- job `core-only` — bare runner, no prerequisites; proves the Qt-free fallback
  still configures, builds and passes ctest.

## Lint

`dashboard/` tracked files are covered by the repo path-reference linter
(`just path-lint`, triggered on `dashboard/**` in `.github/workflows/path-lint.yml`);
`dashboard/build/` is untracked and therefore never scanned.

## Rule

Never claim a UI fix without running the app in the real window
(`docs/planning/native-desk-plan.md` §Rules). Report what was and was not
verified — on a machine without `qt6-base-dev` only the Qt-free `desk_core`
tests and the configure fallback are verified locally; the full Qt build and
the offscreen smoke are verified in the `desk.yml` `full` job.
