# dashboard/

The Coding-Assistants dashboard: a Qt 6 Widgets shell over CA control
(`control/`, ADR 0004, `docs/planning/dashboard-migration.md` lane P3). It is
copied from Rogue Play's dashboard at a pinned commit; `UPSTREAM.md` lists every
file and how it differs from RP. C++ keeps RP's `rp::dashboard` namespace so the
two trees merge back cleanly.

Today it has the shell, the Server screen and one Agents screen, `ca-home`, which
shows CA control's `/health` and the Agents screens still to come (lanes S1-S5).

## Build and test

Needs CMake 3.22+, Ninja and `qt6-base-dev` (Widgets, Network). No libmpv, Qt
Multimedia, WebEngine or Quick.

```bash
cd dashboard
cmake --preset debug && cmake --build --preset debug
QT_QPA_PLATFORM=offscreen ctest --preset debug

# Qt-free core only
cmake --preset core-only && cmake --build --preset core-only
ctest --preset core-only
```

<<<<<<< CA
The tests start fake servers on free loopback ports only, never 8877 or 8878.
=======
## Layout

Sources are under `dashboard/src/` (includes are written from there: `core/…`, `net/…`, `ui/…`,
`screens/…`), tests under `dashboard/test/`, demo programs under `dashboard/demo/`.

- `dashboard/src/core/screen.h` — shared `rp::dashboard::Screen` interface for all feature lanes (`#217`–`#219`).
- `dashboard/src/core/` — Qt-free C++17 static library (`url_policy`, `auth`, `settings_store`, `server_config`, `nav_registry`).
- `dashboard/src/net/` — Qt 6 `QNetworkAccessManager` loopback JSON/binary client matching `control/src/server/accounts.py`.
- `dashboard/src/app/` — `MainWindow` (left nav, filter, themes, control health pill, persistent stacked screens), `ServerLauncher` (`python3 -m src.main serve` child process: start/stop/restart with the Server screen's launch options, attaches to a healthy server already on the port instead of launching a second, stopped on exit only if started by us), `LauncherServerControl` (adapter exposing the launcher to the Server screen), `main.cpp`.
- `dashboard/src/ui/` — widgets shared by screens: `frame/` (status strip, `LayoutStore`) and `data/` (query chips, query desk).
- `dashboard/cmake/DashboardScreen.cmake` — the screen build helpers (`add_screen`, `add_screen_test`, `add_screen_demo`). `dashboard/src/screens/CMakeLists.txt` lists the screens; `dashboard/src/screens/{atlas,extract,research}/CMakeLists.txt` hold those three families.
- `dashboard/src/screens/server/` — Server screen (lane 29): launch form (host, default loopback; port, `--cpu-job-cap`, `--session-kind`), attach detection, `/health` state, PID, uptime, live log tail, and the opt-in auto-start setting (`server.auto_start`, default off).
- `dashboard/demo/` — demo programs for the Atlas views and the Extract player (`-DDASHBOARD_BUILD_DEMOS=OFF` leaves them out).
- `dashboard/test/` — mirrors `src/` (`core/`, `app/`, `screens/<name>/`, plus `support/` for shared helpers): `dashboard_core_tests` (Qt-free ctest), `dashboard_gui_smoke` (`QT_QPA_PLATFORM=offscreen`), `dashboard_server_launcher_test` (start/attach/stop/crash-restart against a fake `src.main`; skips without python3).
>>>>>>> RP

## Run

```bash
build/debug/ca_dashboard --no-autostart
build/debug/ca_dashboard --screen server
QT_QPA_PLATFORM=offscreen build/debug/ca_dashboard --new-instance --no-autostart \
  --screenshot /path/to/shot.png
```

<<<<<<< CA
- Data: `CA_HOME`, else `$ROGUE_PLAY_DATA/ca` (as `control/src/agents/paths.py`).
  Settings, layout and the server PID file live in `<root>/dashboard/`, apart from RP's.
- Control: the Server screen runs `python3 -m src.main serve --host H --port P` in
  `<repo>/control` with `PYTHONPATH=.` and `CA_HOME=<root>`. The port defaults to
  8878; 8877 (RP's control server) is refused. The dashboard attaches only to a server
  whose `/health` returns `"service": "ca-control"`.
- Auth: once CA control has accounts (`<root>/control/accounts.json`, mode 0600), the
  dashboard sends the first enabled overseer's token, or `CA_DASHBOARD_TOKEN` when set.
  It never reads RP's store or `ROGUE_PLAY_DASHBOARD_TOKEN`.
- Environment: `CA_CONTROL_URL` pins the polled URL (loopback only, not port 8877); `CA_REPO` names
  the repo; without it the dashboard looks for `control/src/agents/` above the working
  directory, then above the executable.
- QSettings and the single-instance socket use CA names, so CA and RP dashboards can
  run side by side.

## Re-pin

See `UPSTREAM.md`. `python3 tools/check_upstream_drift.py` (ctest `upstream_drift`)
checks that verbatim files still match RP at the pin; it prints `skipped` and passes
when the RP repo (`RP_REPO`) or the pinned commit is not available.
=======
- **Start / Stop / Restart** spawn or terminate `python3 -m src.main serve` as a
  dashboard child process. If a healthy Rogue Play control server already answers
  on the configured port, Start **attaches** to it instead of launching a second
  one, and Stop/Restart are disabled — the dashboard never stops a server it did
  not start (the PID file under `<data_root>/dashboard/control_server.pid` is
  cleaned only for dead or recycled PIDs).
- The **form** sets `--host` (default `127.0.0.1`; any IPv4/IPv6 address or hostname,
  and a non-loopback host shows a warning in the theme warning colour, since
  bearer tokens then travel over plain HTTP and the server still serves only
  loopback names, the bound address and its `allowed_hosts` entries),
  `--port`, `--cpu-job-cap` (1–64) and `--session-kind`
  (`loopback` / `ssh-forwarded`; `loopback` on a non-loopback host is launched as
  `network`, the kind the server reports there); values persist under `server.*` in
  `native_settings.json` and are applied to the API client unless
  `ROGUE_PLAY_CONTROL_URL` pins the endpoint.
- The status card shows the `/health`-derived state, PID, uptime (owned servers
  only) and a live tail of the child's merged stdout/stderr.
- **Auto-start on dashboard open** is off by default; enable it with the
  checkbox (persisted as `server.auto_start`). `--no-autostart` still forces a
  single run without auto-start.
>>>>>>> RP
