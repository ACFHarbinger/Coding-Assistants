# Native dashboard — Provenance screen (`#229`)

Native C++/Qt 6 port of `dashboard/src/screens/Provenance.tsx` (frozen web
dashboard, read as the spec). Talks to the existing Python control server on
`127.0.0.1:8877` over the same JSON routes the web screen used.

## Layout

- `provenance_model.{hpp,cpp}` — Qt-free C++17 core (`provenance_core`):
  parses `GET /provenance?limit=N` (rows are kept as generic JSON values; the
  log schema belongs to the art runner) plus the filter and row-formatting
  helpers. Unit-tested without Qt in `test/provenance_core_test.cpp`.
- `provenance_screen.{hpp,cpp}` — Qt 6 Widgets layer (`provenance_qt`):
  `ProvenanceWidget` (filter box, 40/100/200-row limit, refresh, four-column
  table, missing-log notice) and `ProvenanceScreen`, an `rp::dashboard::Screen`
  adapter.
- `register.{hpp,cpp}` — `rp::dashboard::Screen` factory for the dashboard shell.
- `test/provenance_live_test.cpp` — POSIX loopback HTTP against a real
  isolated control server.
- `test/provenance_gui_smoke_test.cpp` — offscreen widget smoke.

## Build and test

Works both standalone and via `add_subdirectory(dashboard/screens/provenance)`
from the dashboard scaffold:

```bash
cmake -S dashboard/screens/provenance -B /tmp/rp-provenance-build
cmake --build /tmp/rp-provenance-build --parallel
ctest --test-dir /tmp/rp-provenance-build --output-on-failure
```

Live test against a real local control server (see the dashboard README for the
full fixture recipe):

```bash
RP_PROVENANCE_LIVE_PORT=18886 ctest --test-dir /tmp/rp-provenance-build -R provenance_live_test
```
