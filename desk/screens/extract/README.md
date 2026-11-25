# Native Desk — Extract Side Panels (`#218`)

Qt 6 Widgets + Qt-free C++17 core implementing every non-player panel of the Extract screen (`docs/planning/extractor-parity-gap-table.md`), talking directly to the existing Python control server (`http://127.0.0.1:8877`).

## Layout

- `options/` — `ExtractOptionsState`, `ExtractSettings` (all 7 settings applied live), forbidden-root validator, `ExtractOptionsPanel` (`Options` + `Settings` tabs).
- `export/` — `build_snapshot_payload`, `build_extract_job_body` (with stackable `interval` + smart extract and `cuts_ms`), `build_export_job_payload` (cancellable `POST /extract/export-job` applying `gif_colors`, `fps_clamp`, `speed`, `audio`, `cuts_ms`), long-run confirmations, `ExtractExportPanel`.
- `queue/` — `ExtractQueueModel` (`On Hold` editable queue with reorder & output-folder retargeting + `In Process` / `Finished` server job tracking, rate/s, dismiss, config reload) & `ExtractQueuePanel`.
- `recents/` — `RecentsModel` (records `extract`, `snapshot`, `gif`, `mp4`; `#N [YYYY-MM-DD HH:MM] <video> (<span|Snapshot @ t>) [<MODE>]`; missing-source disk check `"Skipped N (source video missing)"`) & `ExtractRecentsPanel` (with right-click context menu).
- `gallery/` — `GalleryItem`, natural sort, operator search (`-exclude`, `"phrase"`, `a|b`), `GallerySelectionState` (`QRubberBand` marquee, `Ctrl`/`Shift`-click, `Ctrl+A`/`Ctrl+D`, invert, arrows), local native `rename_frame_file` (`F2`), `copy_frames_to_folder` (`Ctrl+Shift+C`, conflict-safe `_1`/`_2` + forbidden-root guard), `export_paths_list` (`.txt`/`.csv`, `Ctrl+E`), `POST /extract/delete` partial-failure reporting, Stitch handoff (`<run-id>:<indices>` or direct paths), `ExtractGalleryPanel`, and `LightboxDialog` (zoom/fit/1:1/rotate/prev-next/copy/jump/fullscreen/delete).

## Build & Test

```bash
cmake -S desk/screens/extract -B /tmp/rp-extract-side-build
cmake --build /tmp/rp-extract-side-build -j
ctest --test-dir /tmp/rp-extract-side-build --output-on-failure
```

When `qt6-base-dev` is installed, `extract_side_qt` and `extract_side_gui_smoke_test` build and run automatically alongside `extract_side_core`.
