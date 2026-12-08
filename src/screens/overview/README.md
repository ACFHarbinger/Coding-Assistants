# Native Dashboard Overview Screen (`dashboard/src/screens/overview`) — Issue `#222`

Port of `dashboard/src/screens/Overview.tsx` against `control/src/dashboard/overview.py` (`GET /overview`).
Home screen for the native dashboard: quick jumps, keyboard cheat sheet, eight
stat cards, pipeline health, and review-queue bars. Card and muted-label colours
come from `dashboard/src/core/theme.hpp`, not per-widget hex.

## Targets
- `overview_core` (Qt-free C++17): `overview_model.{hpp,cpp}`
- `overview_qt` (Qt 6 `Widgets` + `Network`): `OverviewWidget`, `OverviewScreen` (`rp::dashboard::Screen`, id `"overview"`), `register.{hpp,cpp}` (`create_overview_screen`)

## Build & Test
```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^overview_' --output-on-failure
```
