# Native dashboard — Drafts screen (`#229`)

Native C++/Qt 6 port of `dashboard/src/screens/Drafts.tsx` (frozen web dashboard,
read as the spec). Talks to the existing Python control server on
`127.0.0.1:8877` over the same JSON routes the web screen used.

## Layout

- `drafts_model.{hpp,cpp}` — Qt-free C++17 core (`drafts_core`): parses the
  `GET /drafts` and `GET /bible` response shapes. Unit-tested without Qt in
  `test/drafts_core_test.cpp`.
- `drafts_screen.{hpp,cpp}` — Qt 6 Widgets layer (`drafts_qt`):
  `DraftsWidget` (local-model preset cards with on-disk badges and
  ctx/split context, plus the dashboard rules list) and `DraftsScreen`, an
  `rp::dashboard::Screen` adapter. JSON parsing lives in the core; this layer only
  fetches and renders.
- `register.{hpp,cpp}` — `rp::dashboard::Screen` factory for the dashboard shell.
- `test/drafts_live_test.cpp` — POSIX loopback HTTP against a real isolated
  control server.
- `test/drafts_gui_smoke_test.cpp` — offscreen widget smoke.

## Build and test

Works both standalone and via `add_subdirectory(dashboard/screens/drafts)` from
the dashboard scaffold:

```bash
cmake -S dashboard/screens/drafts -B /tmp/rp-drafts-build
cmake --build /tmp/rp-drafts-build --parallel
ctest --test-dir /tmp/rp-drafts-build --output-on-failure
```

Live test against a real local control server (see the dashboard README for the
full fixture recipe):

```bash
RP_PRESETS_LIVE_PORT=18886 ctest --test-dir /tmp/rp-drafts-build -R drafts_live_test
```
