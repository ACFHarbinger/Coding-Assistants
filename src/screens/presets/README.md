# Native dashboard — Presets screen (`#229`)

Native C++/Qt 6 port of `dashboard/src/screens/Presets.tsx` (frozen web dashboard,
read as the spec). Talks to the existing Python control server on
`127.0.0.1:8877` over the same JSON routes the web screen used.

## Layout

- `presets_model.{hpp,cpp}` — Qt-free C++17 core (`presets_core`): parses the
  `GET /presets` and `GET /bible` response shapes. Unit-tested without Qt in
  `dashboard/test/screens/presets/presets_core_test.cpp`.
- `presets_screen.{hpp,cpp}` — Qt 6 Widgets layer (`presets_qt`):
  `PresetsWidget` (local-model preset cards with on-disk badges and
  ctx/split context, plus the dashboard rules list) and `PresetsScreen`, an
  `rp::dashboard::Screen` adapter. JSON parsing lives in the core; this layer only
  fetches and renders.
- `dashboard/test/screens/presets/presets_live_test.cpp` — POSIX loopback HTTP against a real isolated
  control server.
- `dashboard/test/screens/presets/presets_gui_smoke_test.cpp` — offscreen widget smoke.

## Build and test

Built with the rest of the dashboard:

```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^presets_' --output-on-failure
```

Live test against a real local control server (see the dashboard README for the
full fixture recipe):

```bash
dashboard/build/debug/screens/presets/presets_live_test --host 127.0.0.1 --port 18886
```
