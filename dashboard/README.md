# dashboard/

The native dashboard: one Qt 6 Widgets shell (C++17) with two screen groups over one Python
control server (`control/`, default `http://127.0.0.1:8878`).

- **Agents** (Coding-Assistants): `ca-home`, `ca-chat`, `ca-memory`, `ca-journal`, `ca-topology`,
  `ca-overview`, `ca-ops`, `ca-tasks`, `ca-board`, `ca-schedule`, `ca-channels`, `ca-terminals`,
  `ca-settings`, `ca-orchestrate`. They call the `/ca/` routes (ADR 0004,
  `docs/planning/dashboard-migration.md`).
- **Rogue Play** art, atlas, research, review, bench, cast, playtests and pipeline screens (groups
  Command & Telemetry, Art Review, Creation & Pipeline, Dataset & Models). They call Rogue Play's
  control routes.
- The **Server** screen belongs to both: it starts, attaches to and watches the control server.

`UPSTREAM.md` lists every file against Rogue Play's `dashboard/`. C++ keeps the `rp::dashboard`
namespace.

## Build and test

Needs CMake 3.22+, Ninja and Qt 6 (Widgets, Network). The Rogue Play screens use more where it is
installed: Multimedia and libmpv (Extract player), WebEngine (Bench Lab web panel), OpenGLWidgets
and Quick3D (Atlas 3D). A missing optional module leaves that part out.

```bash
cd dashboard
cmake --preset debug && cmake --build --preset debug
QT_QPA_PLATFORM=offscreen ctest --preset debug

# Qt-free core only
cmake --preset core-only && cmake --build --preset core-only
ctest --preset core-only
```

Tests start fake servers on free loopback ports only, never 8877 or 8878. Tests that need Rogue
Play's live data or a running Rogue Play server run against fixtures or skip with a message.
`BUILD.md` has the just recipes and the CI notes.

The icon set (`resources/icons/dashboard_icons.qrc`) is Rogue Play's `game/art/ui`, which lives in
the host repository. `cmake/DashboardIcons.cmake` finds it (`-DDASHBOARD_UI_ART_DIR`,
`$ROGUE_PLAY_HOST_ROOT/game/art/ui`, or `game/art/ui` above the dashboard) and leaves the icons
out when it is not there.

## Layout

Sources are under `src/` (includes are written from there: `core/...`, `net/...`, `ui/...`,
`screens/...`), tests under `test/`, demo programs under `demo/`.

- `src/core/screen.h`: the `rp::dashboard::Screen` interface for all screens.
- `src/core/`: Qt-free static library (`url_policy`, `auth`, `settings_store`, `server_config`,
  `nav_registry`, `ca_control`).
- `src/net/`: Qt `QNetworkAccessManager` loopback JSON/binary client matching
  `control/src/server/accounts.py`.
- `src/app/`: `MainWindow` (left nav, filter, themes, control health pill, persistent stacked
  screens, task tray, status bar), `ServerLauncher` (`python3 -m src.main serve` child process:
  start/stop/restart with the Server screen's launch options; attaches to a healthy control server
  already on the port instead of launching a second one; stopped on exit only if started by us),
  `LauncherServerControl`, `main.cpp`.
- `src/ui/`: widgets shared by screens: `frame/` (status strip, `LayoutStore`) and `data/`.
- `cmake/DashboardScreen.cmake`: the screen build helpers (`add_screen`, `add_screen_test`,
  `add_screen_demo`). `src/screens/CMakeLists.txt` lists the screens; the `atlas`, `extract` and
  `research` families have their own `CMakeLists.txt`. The Agents screens are at its end.
- `src/screens/server/`: the Server screen: launch form (host, default loopback; port;
  `--cpu-job-cap`; `--session-kind`), attach detection, `/health` state, PID, uptime, live log tail
  and the opt-in auto-start setting (`server.auto_start`, default off).
- `test/` mirrors `src/`. `dashboard_gui_smoke` covers the Rogue Play screens and the shell;
  `dashboard_ca_gui_smoke` covers the Agents group and control health;
  `dashboard_server_launcher_test` starts, attaches to, stops and restarts a fake control server
  (skips without python3).

## Run

```bash
build/debug/ca_dashboard --no-autostart
build/debug/ca_dashboard --screen server
QT_QPA_PLATFORM=offscreen build/debug/ca_dashboard --new-instance --no-autostart \
  --screenshot /path/to/shot.png
```

## One control server, one port

The Server form sets the CA base URL for both screen groups. Its `server.port` setting
defaults to 8878. To use Rogue Play's old port 8877, set it in the form or environment.
The optional Rogue Play credit tab uses the separate connection described below.

- Data: `CA_HOME`, else `$ROGUE_PLAY_DATA/ca`, as `control/src/agents/paths.py`. The dashboard's
  settings, layout, accounts lookup and server PID file live in `<root>/dashboard/` and
  `<root>/control/`. The Rogue Play screens get `$ROGUE_PLAY_DATA` (default `~/RoguePlay-Data`) as
  their screen context root.
- Control: the Server screen runs `python3 -m src.main serve --host H --port P --cpu-job-cap C
  --session-kind K` in `<repo>/control` with `PYTHONPATH=.` and `CA_HOME=<root>`. The dashboard
  attaches only to a server whose `/health` returns `"service": "ca-control"`; any other reply on
  the port is "port busy".
- Host: loopback by default. Any valid host is allowed; a non-loopback host shows a warning on the
  Server screen (bearer tokens travel over plain HTTP). The server still checks the Host header.
- Auth: once the control server has accounts (`<root>/control/accounts.json`, mode 0600), the
  dashboard sends the first enabled overseer's token, or `CA_DASHBOARD_TOKEN` when set.
- Environment: `CA_CONTROL_URL` (or Rogue Play's older `ROGUE_PLAY_CONTROL_URL`) pins the polled
  URL; the Server form then only controls what gets launched. `CA_REPO` names the repo; without it
  the dashboard looks for `control/src/agents/` above the working directory, then above the
  executable.
- QSettings and the single-instance socket use the `ca-dashboard` names.

## Rogue Play credit

Open **Agents → Operations → Rogue Play credit** to check the balance or plan an image
critique. Set `CA_RP_CREDIT_URL` to an RP control origin (for example
`http://127.0.0.1:8877`) and `ROGUE_PLAY_DASHBOARD_TOKEN` to an RP overseer token
before launching the app. The other Operations tabs use the regular Coding-Assistants
connection. For a remote RP host, use its trusted HTTPS endpoint or a local tunnel.

Enter an image path **on the RP control machine** and a brief. Planning is free. Sending
the critique requires a separate confirmation and charges the shared RP budget.
Provider keys and usage records stay with the RP service.

## Re-pin

See `UPSTREAM.md`. `python3 tools/check_upstream_drift.py` (ctest `upstream_drift`) checks that the
files still kept verbatim match Rogue Play at the pin; it prints `skipped` and passes when the
Rogue Play repo (`RP_REPO`) or the pinned commit is not available.
