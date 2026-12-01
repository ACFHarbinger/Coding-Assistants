---
name: run-dashboard
description: Build, run, test, and drive the native Qt 6 art-review dashboard (dashboard/). Use when asked to start or launch the dashboard, build it, run its ctest suite or a single test, take a screenshot of a dashboard screen, click through Tasks / Job Queue / Blind etc., or confirm a dashboard change works in the real app.
---

The dashboard is a C++17 / Qt 6 Widgets + libmpv desktop app that talks to the
Python control API in `control/`. Agents drive it with
`.claude/skills/run-dashboard/driver.sh`: it starts a private Xvfb display, a
throwaway sandbox data root seeded with T1 gradient placeholders, a control
server on a spare port, and the app (xcb under Xvfb), then exposes
`ss` / `click` / `key` / `type` / `goto` / `api` subcommands.

All paths below are relative to `dashboard/` unless they start with `~` or `/`.
The driver itself works from any cwd.

## Prerequisites

Qt 6, libmpv and ninja are already on the overseer PCs (check with
`dpkg -l | grep -E "qt6-base-dev|qt6-multimedia-dev|libmpv-dev|ninja-build"`).
For a new machine `BUILD.md` has the apt line (needs sudo, not run here).

Xvfb and xdotool are not installed system-wide and there is no sudo. Unpack
them into `~/.local/opt` (the driver looks there):

```bash
mkdir -p ~/.local/opt/xvfb && cd ~/.local/opt/xvfb && apt-get download xvfb && dpkg -x xvfb_*.deb root
mkdir -p ~/.local/opt/xdotool && cd ~/.local/opt/xdotool && apt-get download xdotool libxdo3 && for f in *.deb; do dpkg -x $f root; done
```

ImageMagick `import` (system, `/usr/bin/import`) takes the screenshots.

## Build

```bash
cmake --preset debug && cmake --build --preset debug -j 24   # ~2 min cold (556 ninja steps); output in build/debug/
cmake --build --preset debug --target rogue_play_dashboard   # incremental: just the app
```

`just dashboard-build` does the same with `min(nproc,8)` jobs. Never
`just dashboard-install` (writes into `~/.local`).

## Run (agent path)

```bash
.claude/skills/run-dashboard/driver.sh launch          # ~4 s: xvfb :92 + seed + server :18931 + app on Overview
.claude/skills/run-dashboard/driver.sh ss 01-launch    # -> ~/RoguePlay-Data/screenshots/claude/dashboard/01-launch.png
```

Then Read the PNG. Verified flow (window is moved to 0,0 and sized to the
1680x1050 screen, so these coordinates are stable):

```bash
D=.claude/skills/run-dashboard/driver.sh
$D click 73 409                      # left nav "Tasks (2)"
$D click 342 292                     # "Read note and answer" on the first task (marks it read)
$D goto jobs                         # navigate without coordinates (single-instance --screen handoff)
$D key ctrl+k && $D type blind && $D key Return   # command palette -> Blind
$D click 1165 32                     # "Tasks" header button: collapse the "Waiting on you" tray
$D api /tasks                        # check server-side truth after a UI write
$D down                              # stop app, server, Xvfb (our PIDs only)
```

| command | what it does |
|---|---|
| `launch [screen]` | Xvfb + seed (first time only) + control server + app, optionally opened on a screen id/URI |
| `xvfb` / `seed` / `server` / `app [screen]` | the individual launch steps |
| `ss [name]` | screenshot the whole virtual screen -> `$SCREENSHOT_DIR/<name>.png` |
| `goto <screen\|uri>` | navigate the running window: reruns the binary with `--screen`, which hands off to it |
| `click X Y [button]` | xdotool click at screen coords |
| `key <keysym...>` / `type <text>` | xdotool keyboard (`ctrl+k`, `Return`, `Escape`, ...) |
| `api [path]` | GET the sandbox control server, pretty JSON (default `/health`) |
| `title` | window title (constant "Rogue Play Dashboard (Native)"; proves the window exists) |
| `logs [n]` | tail `app.log` and `server.log` |
| `status` | which of xvfb / server / app are up |
| `quit` | stop only the app (then `app <screen>` to relaunch after a rebuild) |
| `down` | stop app, server, Xvfb |
| `clean` | `down` + delete the state dir and sandbox (next `launch` reseeds) |

Screen ids for `goto` / `launch`: overview, atlas, stats, economy, report,
blind, editor, review, gallery, media, inspect, tasks, jobs, studio, curate,
extract, stitch, library, search, drafts, presets, training, provenance,
dataset (see `core/nav_registry.cpp`).

Env overrides: `RD_DISPLAY` (`:92`), `RD_PORT` (`18931`), `RD_GEOM`
(`1680x1050x24`), `RD_STATE` (`/tmp/rp-run-dashboard-$USER`, holds pid files,
logs, sandbox, XDG config), `SCREENSHOT_DIR`
(`~/RoguePlay-Data/screenshots/claude/dashboard`), `RD_BIN`.

Isolation the driver guarantees: `ROGUE_PLAY_DATA` is `$RD_STATE/sandbox`,
never `~/RoguePlay-Data`; the app gets `--no-autostart` and
`ROGUE_PLAY_CONTROL_URL` for the sandbox server, so it never touches `:8877`;
`XDG_CONFIG_HOME`/`XDG_CACHE_HOME` sit in the state dir; `WAYLAND_DISPLAY` is
unset and `DBUS_SESSION_BUS_ADDRESS` points nowhere; `COMFYUI_URL` points at a
dead port.

## Run (human path)

`just dashboard-sandbox` seeds `~/RoguePlay-Data/sandbox` and opens a real
window on the desktop; close the window to stop. Not run for this skill:
on the overseer's machine it pops a window on the live Wayland session and
shares `~/RoguePlay-Data/sandbox` with whoever else uses it. `just dashboard`
opens the real app against the real data and `:8877`; agents never use it.

## Test

```bash
ctest --test-dir build/debug -j 16 --output-on-failure        # 92 tests, ~10 s, all passed
ctest --test-dir build/debug -R '^tasks' --output-on-failure  # one screen: tasks_core_tests + tasks_gui_smoke_test
ctest --test-dir build/debug -R '^dashboard_sandbox_e2e$' --output-on-failure   # e2e over a /tmp sandbox, ~3 s
```

GUI smokes run with `QT_QPA_PLATFORM=offscreen` (set in `CMakeLists.txt`),
so ctest needs no display. `dashboard_sandbox_e2e` drives the real
`MainWindow` offscreen against its own `/tmp/sandbox_e2e_*` control server
on a spare port and then asserts on the control API. Each screen has
`<screen>_core_tests` (Qt-free) and `<screen>_gui_smoke_test`; list them with
`ctest --test-dir build/debug -N`.

The control-side piece the dashboard depends on most is the sandbox seeder;
`pytest` is not installed, so use unittest (run from the repo root):

```bash
PYTHONPATH=control python3 -m unittest discover -s control/test -p 'test_sandbox.py'
```

## Gotchas

- **The overseer's own dashboard and control server are usually running**
  (`rogue_play_dashboard` + `src.main serve --port 8877`). Leave them alone.
  The driver only kills PIDs from its own `$RD_STATE/*.pid` files.
- **Single-instance handoff**: the app focuses an existing window for the same
  `ROGUE_PLAY_DATA` instead of starting a second one. The driver uses this for
  `goto`. Because the sandbox data root differs, it never hands off to the
  overseer's window.
- **`goto` does not move the left-nav highlight.** After `goto jobs` the
  Job Queue screen shows, but the tree still highlights the previous entry.
  Read the screen header, not the nav.
- **Blind is wider than 1600 px** (the window grew to 1609 px on a 1600x1000
  Xvfb and the right edge was clipped). The driver default is 1680x1050.
- **The "Waiting on you" tray covers the top-right** of every screen while
  tasks are pending. `Escape` does not close it. Click the `Tasks` header
  button (1165,32 at the default geometry) to collapse it.
- **Blind shows only pair numbers, no images**: that is the screen's design
  (pick / reveal CSV), not a rendering failure.
- **Opening a task's note marks it read** on the server, and submitting an ask
  answer moves the task to Done. `clean` then `launch` gives you fresh data.
- **Use xcb under Xvfb, not `QT_QPA_PLATFORM=offscreen`, for screenshots**:
  with offscreen the app runs but creates no X window (`xdotool search`
  finds nothing), so there is nothing to click or capture. Offscreen is only
  for ctest.
- **Review / Gallery / Media were not opened for this skill.** Per AGENTS.md
  §4 the dashboard reads art from this repo's worktrees (adult content), so
  those screens may show real art even against the sandbox. Tasks, Job Queue
  and Blind render only the T1 sandbox placeholders.

## Troubleshooting

- **`qt.qpa.services: Failed to register with host portal ... App info not
  found for 'rogue-play-dashboard'`** in `app.log`: the app reached the real
  desktop session bus. The driver now points `DBUS_SESSION_BUS_ADDRESS` at a
  dead socket, and the message is gone.
