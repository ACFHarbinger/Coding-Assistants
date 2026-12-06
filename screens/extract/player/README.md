# Native Extract Player (`dashboard/screens/extract/player`) — Issue `#217`

C++17 / Qt 6 Widgets + `libmpv` render-API video player for the native Rogue Play Dashboard (see [native-dashboard-plan.md](../../../../docs/archive/planning/native-dashboard-plan.md) and [extract-tab.md](../../../../docs/planning/extract-tab.md#extractor-parity-audit-image-toolkit-extractor-vs-the-rogue-play-dashboard-extract-tab)).

## Architecture

- **Opens local files directly in `libmpv`** (`hr-seek=yes`, `keep-open=yes`, `vo=libmpv`). Zero transcode proxies and zero `/extract/preview` calls.
- **Seeking never reloads the file:** `MpvEngine::open_file()` is the only place `loadfile` is called; `seek_absolute_ms()`, `seek_relative_ms()`, `frame_step()`, and `frame_back_step()` issue libmpv `seek` / `frame-step` / `frame-back-step` directly.
- **Two libraries in one CMake target tree:**
  1. `extract_player_core` (Qt-free C++17): `time_format`, `shortcuts`, `player_session`, `mpv_loader` (uses `<mpv/client.h>` + `<mpv/render_gl.h>` when `libmpv-dev` is installed, or ABI-verified `dlopen("libmpv.so.2")` fallback), and `mpv_engine`.
  2. `extract_player_qt` (Qt 6 `Widgets` + `OpenGLWidgets`): `MpvWidget` (`QOpenGLWidget` + `mpv_render_context` OpenGL), `ScrubBarWidget` (full-duration scrub + range/cuts/A-B/tags + hover thumbnail popup), `TimeInputWidget`, `VideoTabsWidget`, and `ExtractPlayerWidget`.

## Integration Contract for `#216` & `#218`

- In `dashboard/CMakeLists.txt`, include via `add_subdirectory(screens/extract/player)` and link `extract_player_qt` (or `extract_player_core` in core-only builds).
- `#218` Extract side panels drop `rp::dashboard::extract::ExtractPlayerWidget` into the Extract screen and connect:
  - Signals: `active_video_changed`, `position_changed`, `duration_changed`, `playback_state_changed`, `range_changed`, `cuts_changed`, `tags_changed`, `snapshot_requested`, `extract_range_requested`, `hover_thumbnail_requested`, `open_external_requested`, `status_message`, `error_message`.
  - Slots: `open_video`, `close_tab`, `seek_to_ms`, `set_hover_thumbnail`, `save_session_json`, `restore_session_json`.

## Build & Test

### Standalone core + live `libmpv.so.2` tests (works without `qt6-base-dev` / `libmpv-dev`)

```bash
cmake -S dashboard/screens/extract/player -B /tmp/rp-extract-player-build
cmake --build /tmp/rp-extract-player-build --parallel
ctest --test-dir /tmp/rp-extract-player-build --output-on-failure
```

To point the live `libmpv` test at a specific local episode:

```bash
RP_LIVE_TEST_VIDEO="/path/to/episode.mkv" \
  /tmp/rp-extract-player-build/extract_player_mpv_live_test
```

### Full Qt 6 player widget + offscreen smoke + standalone demo (after `sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config`)

```bash
cmake -S dashboard/screens/extract/player -B /tmp/rp-extract-player-qt -DRP_EXTRACT_PLAYER_REQUIRE_QT=ON
cmake --build /tmp/rp-extract-player-qt --parallel
ctest --test-dir /tmp/rp-extract-player-qt --output-on-failure
/tmp/rp-extract-player-qt/extract_player_demo /path/to/episode.mkv
```
