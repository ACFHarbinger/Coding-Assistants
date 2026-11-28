# Native dashboard — Search screen (`#229`)

Native C++/Qt 6 port of `dashboard/src/screens/Search.tsx` and its
`components/QueryBuilder.tsx` (search mode; frozen web dashboard, read as the
spec). Talks to the existing Python control server on `127.0.0.1:8877` over
the same JSON routes the web screen used (`POST /catalog/search`,
`POST /pipeline/query/preview`, optional `GET /session`).

## Layout

- `search_model.{hpp,cpp}` — Qt-free C++17 core (`search_core`): the tag query
  draft, payload builders, search/preview response parsing, the `/session`
  role fallback, and draft (de)serialization for the presets store.
  Unit-tested without Qt in `test/search_core_test.cpp`.
- `search_screen.{hpp,cpp}` — Qt 6 Widgets layer (`search_qt`):
  `SearchWidget` (source selector, include/exclude chip rows with locked
  permanent-filter badges, QSettings presets, debounced compile preview with
  the effective-query panel, NL/graph stubs, results table with the server
  estimate) and `SearchScreen`, an `rp::dashboard::Screen` adapter.
- `register.{hpp,cpp}` — `rp::dashboard::Screen` factory for the dashboard shell.
- `test/search_live_test.cpp` — POSIX loopback HTTP against a real isolated
  control server (asserts the locked permanent filters are never removable).
- `test/search_gui_smoke_test.cpp` — offscreen widget smoke.

## Build and test

Works both standalone and via `add_subdirectory(dashboard/screens/search)` from
the dashboard scaffold:

```bash
cmake -S dashboard/screens/search -B /tmp/rp-search-build
cmake --build /tmp/rp-search-build --parallel
ctest --test-dir /tmp/rp-search-build --output-on-failure
```

Live test against a real local control server (see the dashboard README for the
full fixture recipe):

```bash
RP_SEARCH_LIVE_PORT=18886 ctest --test-dir /tmp/rp-search-build -R search_live_test
```
