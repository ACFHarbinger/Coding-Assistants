# Native Dashboard Library Screen (`dashboard/src/screens/library`) — Issue `#222`

Port of `dashboard/src/screens/Library.tsx` against `control/src/dashboard/{catalog,ledger}.py` (`GET /catalog`, `GET /ledger`, `POST /ledger/hash`).

## Targets
- `library_core` (Qt-free C++17): `library_model.{hpp,cpp}`
- `library_qt` (Qt 6 `Widgets` + `Network`): `LibraryWidget`, `LibraryScreen` (`rp::dashboard::Screen`, id `"library"`), `register.{hpp,cpp}` (`create_library_screen`)

## Build & Test
```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^library_' --output-on-failure
```
