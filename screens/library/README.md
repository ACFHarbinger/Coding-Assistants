# Native Dashboard Library Screen (`dashboard/screens/library`) — Issue `#222`

Port of `dashboard/src/screens/Library.tsx` against `control/src/dashboard/{catalog,ledger}.py` (`GET /catalog`, `GET /ledger`, `POST /ledger/hash`).

## Targets
- `library_core` (Qt-free C++17): `library_model.{hpp,cpp}`
- `library_qt` (Qt 6 `Widgets` + `Network`): `LibraryWidget`, `LibraryScreen` (`rp::dashboard::Screen`, id `"library"`), `register.{hpp,cpp}` (`create_library_screen`, `library_screen_factory`)

## Build & Test
```bash
cmake -S dashboard/screens/library -B /tmp/rp-library-build -G Ninja
cmake --build /tmp/rp-library-build
ctest --test-dir /tmp/rp-library-build --output-on-failure
```
