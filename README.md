# Native Dashboard (`dashboard/`)

Native C++17 / Qt 6 Widgets + libmpv desktop shell talking to the existing local
Python control server (`http://127.0.0.1:8877`). See
`docs/planning/native-dashboard-plan.md`.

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

- `dashboard/core/screen.h` — shared `rp::dashboard::Screen` interface for all feature lanes (`#217`–`#219`).
- `dashboard/core/` — Qt-free C++17 static library (`url_policy`, `auth`, `settings_store`, `server_config`, `nav_registry`).
- `dashboard/core/api/` — Qt 6 `QNetworkAccessManager` loopback JSON/binary client matching `control/src/artlab/accounts.py`.
- `dashboard/app/` — `MainWindow` (left nav, filter, themes, control health pill, persistent stacked screens), `ServerLauncher` (`python3 -m src.main serve` if port 8877 is free, stopped on exit only if started by us), `PlaceholderScreen`, `main.cpp`.
- `dashboard/test/` — `dashboard_core_tests` (Qt-free ctest) and `dashboard_gui_smoke` (`QT_QPA_PLATFORM=offscreen`).
