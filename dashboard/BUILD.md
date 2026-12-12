# Building and testing the native dashboard (`dashboard/`) — #220

Build/CI glue for the native dashboard planned in
[docs/archive/planning/native-dashboard-plan.md](../docs/archive/planning/native-dashboard-plan.md).
The app code lives in `dashboard/` (scaffold `#216`, screens `#217`–`#219`); this
file documents only how it is built, tested, linted and gated in CI.

## Prerequisites (overseer action, needs sudo)

```bash
sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config
```

Already present on the overseer PCs: cmake, libmpv2 (runtime), qt6-base-dev-tools, ffmpeg.

## just recipes

These recipes belong to the host Rogue Play repository's `justfile`; a standalone Coding-Assistants
checkout builds with the cmake presets below.

```bash
just dashboard-build    # configure + build dashboard/ (delegates to build::dashboard-build)
just dashboard-test     # build + ctest, incl. offscreen GUI smoke (test::dashboard-test)
just dashboard-clean    # remove dashboard/build trees
just dashboard-pack     # release build + tarball into dashboard/build/dist/ (#225)
just dashboard-install  # install release binary, launcher, icon, and .desktop entry into ~/.local (#238)
just dashboard-uninstall # remove ~/.local install (#238)
just dashboard-sandbox  # seed throwaway ~/RoguePlay-Data/sandbox/ and launch dashboard on a spare port (#244)
just dashboard-sandbox-clean # remove ~/RoguePlay-Data/sandbox/ (#244)
```

### Sandbox mode (`#244`)

`just dashboard-sandbox` creates a throwaway data root under
`~/RoguePlay-Data/sandbox/` (never touching your real `~/RoguePlay-Data/` root
or live port `8877`), starts a dedicated control server on a spare loopback port
(`18877+`), seeds it through the control server's own HTTP APIs with locally
generated SFW placeholder gradients (no models, no downloaded art), and launches
the native dashboard against it:

- **Blind pack (`sandbox-demo`)** with 4 side-by-side pairs + private mapping for reveal
- **Review jobs (3)** with attached PNGs (2 pending, 1 rated & kept)
- **Curation set (`sandbox-set`)** with 3 captioned/tagged/rated PNGs (ready for Curate and Editor crop/rotate/undo)
- **Drafts (2)** ready to edit or accept into the job queue
- **Economy ledger entries (2)** (cost + sale placeholders)
- **Finished ASP stitch run** (`sandbox_pan_stitch1.png` + poses, match graph, and adjustments sidecars)
- **Tasks (2)** (including an inline ```` ```ask ```` note) and **1 Studio board**

Pass `--reseed` to wipe and re-seed before launching, `--seed-only` to populate
without opening the window, or `-- --screen blind` to open directly on a
specific screen. Run `just dashboard-sandbox-clean` to delete
`~/RoguePlay-Data/sandbox/`.

`DESK_JOBS=n` overrides the parallel build jobs (default `min(nproc, 8)`;
the game core's `JOBS=2` OOM guard does not apply to this small project).

#225 robustness: every configure step retries once after wiping its build
tree, so a stale cache (generator or `RP_DASHBOARD_REQUIRE_QT` changed when the
overseer installed ninja/Qt6 after a core-only build) self-heals instead of
failing. `dashboard-pack` produces `dashboard/build/dist/rogue-play-dashboard-<sha>.tar.gz`
with the release binary, a `bin/rogue-play-dashboard` launcher, a
`rogue-play-dashboard.desktop` entry, and `README.md`/`BUILD.md` — pure build
output, never committed.

Both detect the toolchain:

- **ninja + Qt6 Widgets/Network present** → CMake `debug` preset (Ninja,
  `RP_DASHBOARD_REQUIRE_QT=ON`, tree `dashboard/build/debug`): full app `ca_dashboard`,
  `dashboard_api`, `dashboard_shell`, plus `dashboard_gui_smoke` run by ctest with
  `QT_QPA_PLATFORM=offscreen`.
- **Qt6 present, ninja missing** → same full build with the default generator
  into `dashboard/build/debug`.
- **Qt6 missing** → Qt-free fallback into `dashboard/build/core-only`
  (`RP_DASHBOARD_REQUIRE_QT=OFF`): builds `dashboard_core` + `dashboard_core_tests` only, so
  `just dashboard-test` still runs the Qt-free ctest on a bare machine. A warning
  prints the apt line for the full app.

`JOBS=n` overrides the parallel build jobs (default 2, same as the game core).
`dashboard/build/` is gitignored (`dashboard/.gitignore`); never commit build trees.

Raw CMake (no just) works too — see `dashboard/README.md` for the preset commands.

## CI

`.github/workflows/dashboard.yml` runs on `dashboard/**`, the root `justfile`,
`tools/just/build.just`, `tools/just/test.just` and itself:

- job `full` — installs `just` + the prerequisites via apt, then
  `just dashboard-build`, `just dashboard-test` (offscreen smoke included) and
  `just dashboard-pack`, uploading the release tarball as a workflow artifact.
- job `core-only` — bare runner, no prerequisites; proves the Qt-free fallback
  still configures, builds and passes ctest.

## Lint

`dashboard/` tracked files are covered by the repo path-reference linter
(`just path-lint`, triggered on `dashboard/**` in `.github/workflows/path-lint.yml`);
`dashboard/build/` is untracked and therefore never scanned.

## Rule

Never claim a UI fix without running the app in the real window
(`docs/archive/planning/native-dashboard-plan.md` §Rules). Report what was and was not
verified — on a machine without `qt6-base-dev` only the Qt-free `dashboard_core`
tests and the configure fallback are verified locally; the full Qt build and
the offscreen smoke are verified in the `dashboard.yml` `full` job.
