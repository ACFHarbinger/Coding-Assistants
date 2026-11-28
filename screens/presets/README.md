# Native dashboard — Presets screen (`#229`)

Native C++/Qt 6 port of `dashboard/src/screens/Presets.tsx` (frozen web dashboard,
read as the spec). Talks to the existing Python control server on
`127.0.0.1:8877` over the same JSON routes the web screen used.

## Layout

- `presets_model.{hpp,cpp}` — Qt-free C++17 core (`presets_core`): parses the
  `GET /presets` and `GET /bible` response shapes. Unit-tested without Qt in
  `test/presets_core_test.cpp`.
- `presets_screen.{hpp,cpp}` — Qt 6 Widgets layer (`presets_qt`):
  `PresetsWidget` (local-model preset cards with on-disk badges and
  ctx/split context, plus the dashboard rules list) and `PresetsScreen`, an
  `rp::dashboard::Screen` adapter. JSON parsing lives in the core; this layer only
  fetches and renders.
- `register.{hpp,cpp}` — `rp::dashboard::Screen` factory for the dashboard shell.
- `test/presets_live_test.cpp` — POSIX loopback HTTP against a real isolated
  control server.
- `test/presets_gui_smoke_test.cpp` — offscreen widget smoke.

## Build and test

Works both standalone and via `add_subdirectory(dashboard/screens/presets)` from
the dashboard scaffold:

```bash
cmake -S dashboard/screens/presets -B /tmp/rp-presets-build
cmake --build /tmp/rp-presets-build --parallel
ctest --test-dir /tmp/rp-presets-build --output-on-failure
```

Live test against a real local control server (see the dashboard README for the
full fixture recipe):

```bash
RP_PRESETS_LIVE_PORT=18886 ctest --test-dir /tmp/rp-presets-build -R presets_live_test
```
