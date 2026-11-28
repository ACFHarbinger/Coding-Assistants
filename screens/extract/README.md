# Native Dashboard — Extract Screen (`#217` + `#218` + `#223` + `#227`)

Native C++17 + Qt 6 Widgets + `libmpv` Extract player, side panels, and shared session model, unified into `dashboard/app/extract_screen.{hpp,cpp}` (`rp::dashboard::ExtractScreen`) and talking directly to the existing Python control server (`http://127.0.0.1:8877`).

## Layout

- `player/` (`#217`) — `ExtractPlayerWidget` (`libmpv` OpenGL player, scrub bar, multi-video tabs, shortcuts, zero proxy).
- `extract_screen_session.{hpp,cpp}` (`#223`) — Qt-free shared session model (selected video/folder, player tabs/range/cuts JSON, options, settings, queue hold state, recents, right tab, splitter proportion, drag-and-drop video/folder path filter).
- `options/`, `export/`, `queue/`, `recents/`, `gallery/` (`#218`) — all non-player Extract parity panels and `LightboxDialog`.
- `dashboard/app/extract_screen.{hpp,cpp}` (`#227`) — unified `ExtractScreenWidget` (`QSplitter`: `ExtractPlayerWidget` left + tabbed `Options`/`Export`/`Queue`/`Recents`/`Gallery` right, drag-and-drop open, Probe, live `ApiClient` & `SettingsStore` glue) + `ExtractScreen : public rp::dashboard::Screen` preserving the active video, tabs, range, cuts, and side-panel state across every screen switch and app restart.

## Build & Test

Run the full native dashboard build & tests from the repository root:

```bash
just dashboard-build
just dashboard-test
```

Standalone side-panel core & Qt build:

```bash
cmake -S dashboard/screens/extract -B /tmp/rp-extract-build -G Ninja
cmake --build /tmp/rp-extract-build -j
ctest --test-dir /tmp/rp-extract-build --output-on-failure
```
