# Native Dashboard Overview Screen (`dashboard/screens/overview`) — Issue `#222`

Port of `dashboard/src/screens/Overview.tsx` against `control/src/dashboard/overview.py` (`GET /overview`).
Home screen for the native dashboard: quick jumps, keyboard cheat sheet, eight
stat cards, pipeline health, and review-queue bars. Card and muted-label colours
come from `dashboard/core/theme.hpp`, not per-widget hex.

## Targets
- `overview_core` (Qt-free C++17): `overview_model.{hpp,cpp}`
- `overview_qt` (Qt 6 `Widgets` + `Network`): `OverviewWidget`, `OverviewScreen` (`rp::dashboard::Screen`, id `"overview"`), `register.{hpp,cpp}` (`create_overview_screen`, `overview_screen_factory`)

## Build & Test
```bash
cmake -S dashboard/screens/overview -B /tmp/rp-overview-build -G Ninja
cmake --build /tmp/rp-overview-build
ctest --test-dir /tmp/rp-overview-build --output-on-failure
```
