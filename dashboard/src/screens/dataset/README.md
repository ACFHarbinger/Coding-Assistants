# Native dashboard — Dataset screen core (`#224`)

Qt-free C++17 port of `dashboard/src/screens/Dataset.tsx`: the broker-backed
`/catalog/stats` payload parsing, the 90% pass-rate alarm, the
allowlist-as-blocker defect check, sorted count tables and display formatting.

## Layout

- `dataset_model.{hpp,cpp}` (`dataset_core`): `CatalogStats` parsing
  (`catalogTypes.ts` shape), alarm derivations, sorted counts, scope/percent
  formatting, URL building.
- JSON comes from `dashboard/src/core/json/json.hpp`.
- `dashboard/test/screens/dataset/dataset_core_test.cpp` — hermetic unit tests with a full fixture
  payload.

## Build and test

```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^dataset_' --output-on-failure
```

## Parity notes (honest gaps vs the web screen)

- **Qt widgets layer is not part of this lane** — the issue asks for the cores.
- `/catalog/stats` is broker-backed; without a broker the server answers an
  error and the web screen shows the error line. The core covers parsing and
  derivation; a live test adds nothing hermetic hosts cannot run.
