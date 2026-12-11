# Native Dashboard (`dashboard/`)

Native C++17 / Qt 6 Widgets + libmpv desktop shell talking to the existing local
Python control server (`http://127.0.0.1:8877`). See
`docs/archive/planning/native-dashboard-plan.md`.

## Build prerequisites (Ubuntu/Debian)

```bash
sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config
```

## Build & test

Full Qt 6 build (once prerequisites are installed):

```bash
cd dashboard
cmake --preset debug
cmake --build --preset debug
ctest --preset debug
```

Qt-free `dashboard_core` library & unit tests (works without Qt6 or Ninja):

```bash
cd dashboard
cmake --preset core-only
cmake --build --preset core-only
ctest --preset core-only
```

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

## Server screen (lane 29)

The **Server** screen (nav: Command & Telemetry) owns the control-server lifecycle:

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
