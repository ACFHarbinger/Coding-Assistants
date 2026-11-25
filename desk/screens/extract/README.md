# Native Desk — Extract Screen (`#217` + `#218` + `#223`)

Unified native C++17 + Qt 6 Widgets + libmpv Extract screen implementing `rp::desk::Screen` (`create_extract_screen()` in `register.cpp`), talking directly to the existing Python control server (`http://127.0.0.1:8877`).

## Layout

- `player/` (`#217`) — `ExtractPlayerWidget` (`libmpv` OpenGL player, scrub bar, multi-video tabs, shortcuts, zero proxy).
- `extract_screen_session.{hpp,cpp}` (`#223`) — Qt-free shared session model (selected video/folder, player tabs/range/cuts JSON, options, settings, queue hold state, recents, right tab, splitter proportion, drag-and-drop video/folder path filter).
- `extract_screen.{hpp,cpp}`, `register.cpp` (`#223`) — unified `ExtractScreenWidget` (`QSplitter`: `ExtractPlayerWidget` left + tabbed `Options`/`Export`/`Queue`/`Recents`/`Gallery` right, drag-and-drop open, live `ApiClient` & `SettingsStore` glue) + `ExtractScreen : public rp::desk::Screen` preserving the active video, tabs, range, cuts, and side-panel state across every screen switch and app restart.
- `options/`, `export/`, `queue/`, `recents/`, `gallery/` (`#218`) — all non-player Extract parity panels and `LightboxDialog`.

## Build & Test

```bash
cmake -S desk/screens/extract -B /tmp/rp-extract-build -G Ninja
cmake --build /tmp/rp-extract-build -j
ctest --test-dir /tmp/rp-extract-build --output-on-failure
```

Targets built automatically when `qt6-base-dev` + `libmpv-dev` are installed: `extract_side_core`, `extract_side_qt`, `extract_player_core`, `extract_player_qt`, `extract_screen_qt`, plus unit, live `libmpv`, and offscreen Qt 6 GUI smoke tests (`extract_side_gui_smoke_test`, `extract_screen_gui_smoke_test`, `extract_player_gui_smoke`).
