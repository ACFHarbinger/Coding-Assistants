# Native Dashboard Overview Screen (`dashboard/screens/overview`) — Issue `#222`

Port of `dashboard/src/screens/Overview.tsx` against `control/src/dashboard/overview.py` (`GET /overview`).

## Targets
- `overview_core` (Qt-free C++17): `overview_model.{hpp,cpp}`
- `overview_qt` (Qt 6 `Widgets` + `Network`): `OverviewWidget`, `OverviewScreen` (`rp::dashboard::Screen`, id `"overview"`), `register.{hpp,cpp}` (`create_overview_screen`, `overview_screen_factory`)

## Build & Test
```bash
cmake -S dashboard/screens/overview -B /tmp/rp-overview-build -G Ninja
cmake --build /tmp/rp-overview-build
ctest --test-dir /tmp/rp-overview-build --output-on-failure
```
