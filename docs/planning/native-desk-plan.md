# Native desk (C++ and Python) plan — current state

Owner decision, 2026-11-25: the Tauri/React desk was scrapped. The new desk is a
native app. Cause: the web player needed a transcoded proxy served over HTTP,
loaded slowly and reloaded on every seek.

**Status, 2026-11-27: EXECUTED.** The native desk is the only desk. The web
`dashboard/` (React/Vite + Tauri shell) was retired and deleted in #236 after
all 24 screens reached parity and real-window verification
(`docs/planning/dashboard-retirement.md` has the closed checklist).

## Stack (as built)

- **Shell and screens: C++17 with Qt 6 Widgets** in `desk/` (CMake + Ninja).
- **Playback: libmpv** embedded in a Qt widget (render API): opens the real
  file directly, instant seek, frame step, any container. Software decode by
  default (hwdec noise on mixed NVIDIA+AMD hosts), subtitles off with a Subs
  picker.
- **Backend: the existing Python control server (`control/`, loopback
  `127.0.0.1:8877`) and `pipeline/` unchanged.** The app talks to the JSON
  routes in `control/src/desk/` and `control/src/pipeline/` and starts the
  server itself when the port is free (`ServerLauncher`; override with
  `ROGUE_PLAY_CONTROL_URL`, data dir with `ROGUE_PLAY_DATA`).
- **Python logic** stays in `control/` and `pipeline/` as today. The desk never
  imports pipeline code; the server stays stdlib-only.

## Build / run / test

- Prerequisites (owner host): `sudo apt install qt6-base-dev qt6-multimedia-dev
  libmpv-dev ninja-build pkg-config` (CI installs the same set).
- `just desk-build` — configure (Ninja, wipe-and-retry on stale cache) + build
  `desk/build/debug/rogue_play_desk`.
- `just desk-test` — ctest: Qt-free `desk/core` tests, live loopback tests, and
  the offscreen GUI smoke (`QT_QPA_PLATFORM=offscreen`, set in
  `desk/CMakeLists.txt`), so it runs headless with no display. Currently 55/55.
  Qt-free fallback: `cmake --preset core-only` builds/tests without Qt6.
- `just dashboard` — build + launch the desk (starts the control API on :8877
  if free). App flags: `--no-autostart`, `--screen <id>`, `--video <path>`,
  `--smoke-exit`.
- `just desk-release` / `just desk-pack` — release build + tarball in
  `desk/build/dist/` (#225).
- CI: `.github/workflows/desk.yml` — `full` job installs Qt6 + libmpv + ninja
  on ubuntu-latest and runs `just desk-build` + `just desk-test` (offscreen)
  + `just desk-pack`, uploading the tarball; `core-only` job proves the Qt-free
  path on a bare runner. Triggers on `desk/**`, justfiles and the workflow
  itself; `path-lint.yml` also triggers on `desk/**`.

## Screens (all native, all verified in the real window per lane releases on the bus)

| screen | folder | issues |
| --- | --- | --- |
| Overview, Tasks, Job Queue, Library | `desk/screens/{overview,tasks,jobs,library}/` | #222/#226, real-window #233 |
| Review | `desk/screens/review/` | #219/#224/#228/#229, real-window #235 |
| Inspect, Dataset, Curate, Gallery, Media, Studio, Stitch + workspace | `desk/screens/{inspect,dataset,curate,gallery,media,studio,stitch}/` | #228, real-window #234 |
| Extract (player + panels + glue) | `desk/screens/extract/` | #217/#218/#223/#227, parity #232 |
| Search, Training, Drafts, Presets, Provenance | `desk/screens/{search,training,drafts,presets,provenance}/` | #229, real-window #235 |
| Blind, Crawl, Editor, Economy, Report, Stats | `desk/screens/{blind,crawl,editor,economy,report,stats}/` | #230, real-window #242 |

Each screen is a separate widget behind the `Screen` interface in
`desk/core/screen.h`, registered in `desk/core/nav_registry.cpp` and
`desk/app/main_window.cpp`; logic lives in a Qt-free `*_model` core under
`desk/core`-style ctest, GUI in `*_screen` + offscreen smoke in
`desk/test/gui_smoke_test.cpp`.

## Rules (still in force)

- Nothing is "done" until it was driven in the real window with real local
  data; record verification on the agent bus. Screenshots of the desktop/app
  NEVER go in the repo or a worktree — save to
  `~/RoguePlay-Data/screenshots/<your-name>/` and cite that path on the bus
  (AGENTS.md §4, owner rule 2026-11-27).
- Seeking must never reload or re-open the file; first frame within 1 s of
  opening a local file.
- Headless tests: Qt-free cores with ctest; GUI smoke with
  `QT_QPA_PLATFORM=offscreen`.
- Never claim a UI fix without running the app; report what was and was not
  verified.

## History

Original lane plan (2026-11-25): gemini-1 scaffold, gemini-2 Extract player,
gemini-3 Extract side + Stitch workspace, kimi Review, mistral build/CI/docs,
claude merges/owner tasks. Rounds 3–4 executed it screen by screen; #236 retired
the web dashboard. The parity audit lives in
`docs/planning/extractor-parity-gap-table.md` (Extract, 119 rows).
