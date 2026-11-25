# Extractor parity audit: Image-Toolkit Extractor vs the Rogue Play desk Extract tab

Read-only audit. Nothing in either repo was edited. Both trees were read as they stand on disk today. The desk tree has uncommitted edits by other agents (`git status`: Extract.tsx, extractApi.ts, extractStore.ts, desk.py, job.py, ... modified; `control/src/desk/fsbrowse.py` and `dashboard/src/components/FileBrowser.tsx` untracked), so every desk line number is the working-tree line number.

## Path legend

| Short | Path |
|---|---|
| ET | `Image-Toolkit/gui/src/tabs/core/extractor_tab/` |
| HV | `Image-Toolkit/gui/src/helpers/video/` |
| GAL | `Image-Toolkit/gui/src/classes/image/abstract_class_single_gallery/` |
| SET | `Image-Toolkit/gui/src/windows/settings/_misc_sections.py` |
| EX | `Project-Rogue-Play/dashboard/src/screens/Extract.tsx` |
| API | `Project-Rogue-Play/dashboard/src/extractApi.ts` |
| ST | `Project-Rogue-Play/dashboard/src/extractStore.ts` |
| CT | `Project-Rogue-Play/control/src/desk/extract.py` |
| PD | `Project-Rogue-Play/pipeline/src/extract/desk.py` |
| PJ | `Project-Rogue-Play/pipeline/src/extract/job.py` |

Effort: S = under half a day, M = about a day, L = several days. Layer: UI = dashboard, CTL = control (stdlib only), PIPE = pipeline.

Scope notes from the owner block (`.agent/cache/AGENT_BUS.md` ~L2917): "Engine: FFmpeg (MoviePy need not be ported)". The Google Cloud "Run on Cloud" button is not in the owner list. Both are marked N/A below.

## Headline findings (read this first)

1. **The kept-frames gallery cannot show pictures.** `API:267-278` `frameImageUrl()` returns `null` unless `frame.url` is set. Nothing on the server ever sets it. `CT:210-216` (`run_frames`) emits only `index/path/t_ms/mode/episode`. `PD:521-524` emits only `path/t_ms/index`. There is no image or thumbnail route (`grep thumb control/src` finds nothing). `EX:1359-1377` therefore always renders the grey "#id" placeholder tile. This is the biggest practical gap.
2. **Seeking is far slower than Image-Toolkit.** IT opens the file directly in `QMediaPlayer` (`ET/_view_controls.py:213-214`) and seeks instantly. The desk plays a 3-minute 480p Ogg Theora proxy window (`CT:234-237`, `API:429`). Any seek outside the window waits 400 ms and then builds a new proxy (`EX:454-460`).
3. **Exports are synchronous, uncancellable and time out at 300 s.** `CT:33` `_CLI_TIMEOUT = 300`; `CT:141-165` `export_range` calls the CLI inline. There is no progress and no cancel. A long GIF returns HTTP 504 "extract call timed out". IT runs exports as workers with progress and a Cancel button (`ET/_extraction_execution.py:181-194`).
4. **Nothing survives an app restart except Recent configs.** `ST:116` uses `sessionStorage` only. IT persists the source dir, output dir, per-video config and open video tabs (`ET/_config_methods.py:36-50`, `ET/_directory_scanning.py:126-138`).
5. **There is only one video at a time.** IT has multi-video tabs with a per-video config (range, cuts, tags, size, fps, smart settings, position). The desk has a single global state.
6. **A working file picker already exists but is not wired.** `dashboard/src/components/FileBrowser.tsx` plus `/fs/roots` and `/fs/list` (`control/src/desk/fsbrowse.py`) are untracked and not imported by Extract.tsx. `EX:752-762` still uses `<input type=file>`, which does not give a path outside Tauri/Electron (`EX:430-440`).

## Feature table

Present column: **yes** / **partial** / **no** / **N/A**, with desk file:line.

### A. Source selection and the video list

| # | Feature | Where in Image-Toolkit | Present in desk? | What is needed to match | Effort / layer |
|---|---|---|---|---|---|
| 1 | Pick source directory with a Browse dialog, Enter in the path box scans it. Placeholder "Select a folder containing videos or GIFs..." | `ET/_directory_scanning.py:62-79` (`returnPressed` L69), `browse_directory` L116-124 | **partial**: typed path (`EX:744-750`) plus a native file input (`EX:752-762`) that only yields a name outside Tauri (`EX:430-440`). `FileBrowser.tsx` exists but is unused | Wire `FileBrowser` (mode file/folder, kinds video) into Extract for "Video file", "Episode folder" and "Output folder" | S, UI |
| 2 | Remember last browsed source dir and last output dir across restarts | `ET/_directory_scanning.py:126-138` (`AppSettings.session(..., "last_extraction_dir")`), `ET/_video_session_config.py:282` | **no**: `ST:116` is `sessionStorage` only. Only Recent configs use `localStorage` (`API:615-652`) | Persist `sourcePath/outDir/lastBrowsed*` in `localStorage` (try/catch like `API:629-652`), or in a control settings row | S, UI |
| 3 | Thumbnail gallery of all videos in the source folder ("Available Media", 120 px, 12 columns, name label elided with tooltip, natural sort) | `ET/_directory_scanning.py:97-114`, `scan_directory` L149-274, placeholder widget L289-326 | **no**: a folder source is just a path; probe is disabled for folders (`EX:767`) | New control route "list videos in folder with thumbnail URL", plus a UI grid. Click opens the video as the active one | M, CTL + UI |
| 4 | Thumbnail disk cache and generation off the UI thread | `ET/_directory_scanning.py:238-272` (`BatchVideoLoaderWorker`) | **no** | Cache per-video JPEG under `$ROGUE_PLAY_DATA/extract/_thumbs`; CLI `thumb` command | S, PIPE + CTL |
| 5 | "Already extracted" indicator on a source thumbnail (coloured border when the output dir has files for that stem) | `ET/_directory_scanning.py:417-445` (regex over `_snap_`, `_smart_`, `{start}ms_{end}ms`), styles L455-488 | **no** | Control lists `<out>/<stem>*` and flags it. The desk's layout is `<out>/<stem>/<run-id>/`, so the check is "any run dir for stem" | S, CTL + UI |
| 6 | Right-click on a source thumbnail: Open Video / Close Video / View Preview | `ET/_directory_scanning.py:376-403` | **no** | Small context menu | S, UI |
| 7 | Refuses to scan the output dir as the source | `ET/_directory_scanning.py:177-188` | **yes** (stricter): `API:231-245`, `CT:48-73`, `PD:84-105` reject out dir inside or containing the source | none | - |
| 8 | Episode folder as source | IT: scan folder then open each video as a tab | **yes**, different: folder is a job source, processed per video with resume (`PJ:248-251,276-371`) | UI cannot pick which video of a folder to preview or extract (row 3) | see row 3 |
| 9 | Probe on pick: duration, fps, size, stream info | `ET/_media_player.py` (`duration_changed`), `ET/_view_controls.py:352-362` | **partial**: manual "Probe source" button (`EX:764-772`, `handleProbe` L470-491). Stream summary shown (`EX:843`, `API:204-212`) | Auto-probe on pick and on mount when `sourcePath` is set | S, UI |
| 10 | Drag-and-drop of video files or folders onto the tab | **not implemented in IT** (no `acceptDrops/dropEvent` in `ET/`, `image_extractor*.py`) | **no** | Optional extra, not parity: HTML5 drop that fills the path (works only under Tauri) | S, UI (optional) |
| 11 | GIF files in the source list | `ET/_video_session_config.py:194-214` (GIF selection hides the player and extract panel) | **no** | Not useful; skip | - |

### B. Multi-video session and per-video config

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 12 | Active-videos tab bar (closable tabs, one per opened video) | `ET/_media_player.py:77-91`; `_on_active_video_tab_changed` L130; `_on_active_video_tab_closed` L146-172; tab context menu `ET/_directory_scanning.py:405-415` | **no** | Tab strip bound to a `videos[]` list in the store | M, UI |
| 13 | "Cannot close the last active video." message | `ET/_video_session_config.py:150-154` | **no** | With row 12 | S, UI |
| 14 | Per-video config saved on switch and restored: `start/end`, `cut_start/cut_end`, `cuts_ms`, `tags_ms`, mute, gif fps, size, vertical, interval, smart on/method, `media_position` | `ET/_video_session_config.py:32-52` (save), L54-127 (load) | **no**: single global state `ST:22-55` | Store `Record<path, PerVideoConfig>` and swap on tab change | M, UI |
| 15 | Whole-tab config collect / restore on app start (source dir, output dir, player mode, size index, speed index, engine, active video configs, current video) | `ET/_config_methods.py:36-50` (`collect`), L52-163 (`set_config`) | **partial**: `ST` mirrors state to `sessionStorage` (survives tab switch and reload, not app restart) | Move to `localStorage` | S, UI |
| 16 | Position restored when reopening a video | `ET/_video_session_config.py:115-127` | **partial**: `currentMs` persisted (`ST:27`), applied on first window load | with row 14 | S, UI |

### C. Player, timeline and seeking

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 17 | Play / pause button | `ET/_media_player.py:229-234`, `toggle_playback` `ET/_view_controls.py:326-343` | **partial**: native `<video controls>` (`EX:798-806`) | none beyond row 18 | - |
| 18 | Click on the video toggles playback | `ET/manager.py:335-341` | **partial**: native `<video controls>` only; no click-to-toggle | `onClick` on the video | S, UI |
| 19 | Playhead slider with drag-scrub, range 0..duration over the **whole** file | `ET/_media_player.py:262-268`, `_on_slider_pressed` L473-480, `set_position_on_release` L487-492, settle timer 200 ms `ET/manager.py:142-144` | **partial**: `<input type=range>` over the full duration, step 100 ms (`EX:874-883`), but a seek outside the proxy window triggers a new proxy build after 400 ms (`EX:449-468`) | Fast stills for scrubbing (row 19b) or a longer/keyframe proxy | see 19b |
| 19b | YouTube-style storyboard preview popup while dragging (sprite sheet, 100 ms tiles, pages, cached per video) | `ET/_media_player.py:517-676`; `HV/storyboard.py:1-60` (interval 100 ms L15, `tile_location_for` L150-156); `ScrubPreviewPopup` in `gui/src/components/elements/scrub_preview_popup.py` | **no** | Option 1: `GET /extract/still?source&t_ms&w=` returning a small JPEG (new CLI `still`), shown above the slider while dragging (debounced). Option 2: sprite sheet CLI plus a route | M, PIPE + CTL + UI |
| 20 | Current time label, click to type a time, Enter jumps, Esc/focus-out cancels | `ET/_media_player.py:247-260`; `ET/manager.py:296-312`; `_jump_to_edited_time` `ET/_extraction_workers.py:413-421` | **no**: read-only text (`EX:849`) | Editable time field accepting `MM:SS:mmm`, `MM:SS`, `SS`, `SS.mmm`, `HH:MM:SS`, plain ms (port `_parse_time` L326-370) | S, UI |
| 21 | Time display formats `h:m:s`, `m:s:ms`, `microseconds`, `milliseconds` (setting "Extractor Time Display Format") | `ET/_extraction_workers.py:309-324`; `SET:136-142`; `gui/src/windows/main/_startup_prefs.py:276-277` | **partial**: fixed `mm:ss[.mmm]` (`API:194-202`) | Setting + `formatTimeMs(ms, fmt)` | S, UI |
| 22 | Mouse wheel over the video seeks +/- `wheel_seek_ms` (default 100 ms, setting 10-5000) | `ET/manager.py:102,314-333`; `SET:75-83` | **no** | `onWheel` on the player container plus the setting | S, UI |
| 23 | Left / Right arrow keys seek +/- `wheel_seek_ms` | `ET/manager.py:343-355` | **no** (no `onKeyDown` anywhere in EX) | Key handler on the player. Add Shift for 10x, `,` and `.` for 1 frame | S, UI |
| 24 | Esc leaves fullscreen | `ET/manager.py:356-362,364-367` | **partial**: native fullscreen of the `<video>` handles Esc | none | - |
| 25 | **Frame step** | IT has no step buttons in the player. The only frame-accurate control is the dialog's Frame slider and spin box (`gui/src/components/dialogs/frame_selection_dialog.py:207-230`) | **no** | Add -1/+1 frame (and -10/+10) buttons using `probe.fps`; seek the proxy `currentTime` or request a still (row 19b) | S, UI |
| 26 | Skip ahead / jump back by a configurable m / s / us amount | `ET/_media_player.py:272-300`; `ET/_view_controls.py:51-82` | **no** | Three small number boxes and two buttons. In `seekToMs` | S, UI |
| 27 | Player speed 0.25x-4x | `ET/_media_player.py:216-220`; `update_playback_speed` `ET/_view_controls.py:305-324` | **no** (not set in EX; depends on webview native menu) | `<select>` setting `videoRef.current.playbackRate` | S, UI |
| 28 | Volume slider (default 0 = muted), no mute button | `ET/_media_player.py:236-245,382-390` | **partial**: `<video muted>` with native controls (`EX:798-806`) | none, or drop the `muted` default if the owner wants sound | S, UI |
| 29 | Fullscreen button (container goes fullscreen, Esc exits) | `ET/_media_player.py:302-308`; `toggle_fullscreen` `ET/_view_controls.py:136-149` | **partial**: native fullscreen of the video element | none | - |
| 30 | Player Size combo 720p/1080p/1440p/4K plus Vertical | `ET/_media_player.py:196-212`; `change_resolution` `ET/_view_controls.py:151-167`; `_video_view.py:26-58` | **no**: fixed `maxHeight: 280px` (`EX:806`) | Optional size select (S/M/L) and vertical flag, mainly useful because "Player" output size depends on it | S, UI |
| 31 | External player toggle (opens file in `xdg-open` / mpv / vlc, keeps slider for timestamps) | `ET/_media_player.py:189-194`; `ET/_view_controls.py:183-303` | **no** (only an "open the proxy file" link on error, `EX:793-795`) | Control route `POST /extract/open-external` that spawns `xdg-open` | S, CTL + UI (low) |
| 32 | Player error dialog: "Media Player Error: <msg>" (title "Video Error") | `ET/_view_controls.py:368-373` | **yes**, different: `playError` banner (`EX:790-796`) and preview failure text (`EX:782-789`) | none | - |
| 33 | Click-free "Go" jump buttons next to Set Start / Set End | `ET/_extraction_panel_ui.py:195-210`; `jump_to_range_start/end` `ET/_tags_logic.py:271-287` (pauses after jump) | **yes**: `EX:897-922` | Pause after jump (desk keeps playing state) | S, UI |
| 34 | Keyboard shortcuts for the player | None besides arrows and click | **no** | Same as rows 22-23 | S, UI |
| 35 | Proxy playback for non-browser codecs | not needed in IT (Qt Multimedia opens mkv/AV1) | **yes** (desk-specific): `CT:227-428`, `EX:342-440` | Window length and quality are the pain point (headline 2) | see 19b |
| 36 | Storyboard build progress ("Generating scrub preview... %p%") | `ET/_media_player.py:335-345` | **partial**: proxy "Loading preview window... N%" (`EX:777-781`) | With row 19b | S, UI |

### D. Range, cuts, tags

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 37 | Set Start / Set End buttons that show the time (`Set Start [00:00]` becomes `Start [mm:ss:mmm]`) | `ET/_extraction_panel_ui.py:190,201`; `ET/_cuts_logic.py:87-108` | **yes**: `EX:888-934` (labels match) | none | - |
| 38 | Extract buttons show the resulting duration: "Extract Range (mm:ss)" with cuts subtracted; disabled until end > start | `ET/_tags_logic.py:242-269` | **no**: `EX:967-990` always enabled. Extract with no range processes the whole source; export with no range uses `0..duration` (`EX:546-551`) | Disable export unless a range is set (or warn on long GIF) and show the duration in the label | S, UI |
| 39 | Clear range | not in IT | **yes** (extra): `EX:923-933` | none | - |
| 40 | Cuts: Set Cut Start / Set Cut End / Add Cut / Clear Cuts; chips `[a-b]`; right-click Edit Start / Edit End / Jump / Delete; edit validation "Start time must be before end time."; format hint "Please use MM:SS:mmm, MM:SS, or SS formats." | `ET/_cuts_logic.py:38-262` (`edit_cut_timestamp` L210-252) | **no** | UI: cut chips with context menu. Pipeline: pass `cuts_ms` into every extractor and into exports (IT: `get_keep_regions` `HV/extraction_pipeline.py:62-87`, `select='between(t,..)'` in `HV/gif_extractor_worker.py:82-85`, `HV/video_extractor_worker.py:118-121`) | L: UI M, CTL S, PIPE M |
| 41 | Cuts apply to frame extraction too (`select` expr in `frame_extractor_worker.py:94-101`) | same | **no** | v0 cannot take cuts directly; for modes interval/scene/mpdecimate add a `between(t,..)` select. For v0 run per keep region and merge | M, PIPE |
| 42 | Tags: named timeline markers, "Add Tag" prompt (default "Tag N"), chips `Label (time)` that jump on click, right-click Edit (label then time) / Delete / Jump, Clear Tags, sorted by time | `ET/_tags_logic.py:84-132,180-240`; `labels/tag_label.py:1-30` | **no** | UI-only list stored per video; chips under the timeline | M, UI |
| 43 | Video/slider right-click menu: Jump to Tag submenu, Add Tag Here, Set Range Start / End, Extract Video Range | `ET/_tags_logic.py:134-178` | **no** | Context menu on the player | S, UI |

### E. Extraction settings

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 44 | Frame Interval 1-1000 frames | `ET/_extraction_panel_ui.py:133-138` | **yes**: `EX:1065-1079`, `PJ:123-125`, `PD:381-382` | none | - |
| 45 | Interval and Smart Extract **stack** (interval select is applied before mpdecimate/scene) | `HV/frame_extractor_worker.py:194-202` | **partial**: modes are mutually exclusive (`PD:329-348`, `EX:1051-1063`). Typing an interval switches mode to `interval` (`EX:1076`) | Allow `interval` to be a modifier of scene/mpdecimate (`_smart_vf` composes `select=not(mod(n,N))` first) | M, PIPE + UI |
| 46 | Smart Extract checkbox plus method combo `mpdecimate (De-duplicate)`, `scene (0.1/0.2/0.4/0.6)`; picking a method turns the checkbox on | `ET/_extraction_panel_ui.py:141-166` | **yes**: `EX:1081-1109`, `API:163-174`, `PD:46,329-348` (adds an LGPL `decimate` fallback) | none | - |
| 47 | Output Size Native/Player/480p/720p/1080p/1440p/4K | `ET/manager.py:189-197`; `ET/_extraction_panel_ui.py:96-100` | **yes**: `EX:1111-1124`, `PD:50-58` | none | - |
| 48 | Native + Player = no rescale | `ET/manager.py:191` (`"Player": None`) | **yes**: `PD:50-52` | none | - |
| 49 | Scaling behaviour: IT **stretches** to w x h (`scale={w}:{h}:flags=lanczos`; snapshot uses `IgnoreAspectRatio`) | `HV/frame_extractor_worker.py:106-108`; `ET/_extraction_execution.py:107-113` | **different**: desk fits and pads with black (`PD:126-129`: `force_original_aspect_ratio=decrease ... pad=`) | Owner decision. The desk behaviour is the safer one for training frames. Document it | - |
| 50 | Vertical Output swaps w/h; with Native it swaps the **native** w/h (a stretch to portrait) | `ET/_extraction_execution.py:46-49` | **partial**: `PD:122-123` swaps for the p-presets only. Native/Player + Vertical is a silent no-op (and `EX:993-997` notes v0 ignores size/vertical) | Decide: either disable the checkbox for Native/Player/v0, or implement a portrait crop/pad | S, UI (+ S PIPE) |
| 51 | Bit depth 8 / 16 | not in IT UI (rgb48be in smart path only, `HV/frame_extractor_worker.py:220`) | **yes**: `EX:1159-1169`, `API:12` | none | - |
| 52 | GIF FPS 1-60 (default 24) | `ET/_extraction_panel_ui.py:110-114` | **yes**: `EX:1147-1157`, `PD:257-258` | none | - |
| 53 | Mute Audio in MP4/GIF checkbox | `ET/_extraction_panel_ui.py:116-118` | **partial**: exports are always muted (`PD:280` `-an`). No way to keep audio | Owner list says "muted", so OK. Optional "keep audio" for MP4 | S, UI + PIPE (optional) |
| 54 | Engine FFmpeg / MoviePy | `ET/_extraction_panel_ui.py:120-123` | **N/A** (owner: MoviePy not ported) | none | - |
| 55 | Extraction Speed 0.25x-4x applied to GIF and MP4 (video `setpts`, audio `atempo` chain) | `ET/_extraction_panel_ui.py:125-130`; `HV/gif_extractor_worker.py:90-91`; `HV/video_extractor_worker.py:128-132,155-166` | **no** | `speed` param on `export_range` (`setpts=PTS/speed`) plus a select | S, UI + PIPE |
| 56 | Encoder threads limit, GIF max palette colours (16-256), max export fps clamp, recent limit, queue enable, parallel processors (settings window) | `SET:98-170`, applied in `_startup_prefs.py:260-277` | **no** (palette fixed at 256, `PD:292`; fps via spinbox only) | A small "Extract settings" panel: `gif_max_colors`, `fps_clamp`, `threads`. `max_colors` is already a one-liner in `PD:292` | S, UI + PIPE |
| 57 | Max Frames, content tier, "ingest to catalog" | not in IT | **yes** (desk extras): `EX:1136-1194` | none | - |
| 58 | Extractor v0 (SBD + hold dedup) | not in IT | **yes** (desk default): `EX:1058` | v0 ignores size, vertical, interval (`EX:993-997`) | - |

### F. Actions: snapshot, range extract, GIF/MP4 export

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 59 | Snapshot Frame at the current position, saved as `{stem}_snap_{timestamp_ms}ms.png` | `ET/_extraction_execution.py:53-141` (name L115) | **yes**: `EX:959-966`, `handleSnapshot` L493-534, name `PD:215` | none | - |
| 60 | Snapshot opens a frame picker (slider + spin box by frame index, 180 ms debounce, preview 380 px, buttons Cancel / "Select Frame / Page") so the user can nudge to the exact frame | `ET/_extraction_execution.py:71-72`; `frame_selection_dialog.py:102-161,207-230,254-285` | **no**: snapshots exactly `currentMs` | Frame-step buttons (row 25) plus still preview (19b) cover this | see 19b, 25 |
| 61 | Snapshot timestamp derived from the frame index (`idx / fps * 1000`, integer) | `ET/_extraction_execution.py:73` | **partial**: raw `currentMs` (`API:388-394`) | Snap to the frame grid using `probe.fps` | S, UI |
| 62 | Snapshot goes to the queue when the queue is enabled | `ET/_extraction_execution.py:74-97` | **no**: snapshot is a synchronous call | Not important (fast) | - |
| 63 | Snapshot shows in the gallery at once, status "Snapshot saved: <name>" | `ET/_extraction_execution.py:119-138` | **partial**: status (`EX:514`) and a gallery entry (`EX:516-528`), but no thumbnail (headline 1) | Row 79 | see 79 |
| 64 | Snapshot / export failure text: "Failed to save snapshot." / "Export Error" | `ET/_extraction_execution.py:141`; `ET/_extraction_workers.py:229-240` | **yes**: `reportError` `EX:177-189`, `API:306-317` | none | - |
| 65 | Extract Range (frames) | `ET/_extraction_execution.py:196-299` | **yes**: `EX:967-974`, runs as job via `API:538-544` | none | - |
| 66 | Frame file naming for extracted frames: `{stem}_{ms}ms.png`, on collision `{stem}_{ms}ms_{i}.png`; smart: `{stem}_smart_{ms}ms.png` | `HV/frame_extractor_worker.py:159-166,269-274` | **different**: `<out>/frames/frame_%06d.png` plus `frames.jsonl` (`PD:430,497`) | Optional: hard-link or rename to `{stem}_{t_ms}ms.png` after extraction so files are self-describing in the file manager | S-M, PIPE |
| 67 | Extract as GIF, `{stem}_{start}ms_{end}ms.gif`, two-pass palette | `ET/_extraction_panel_ui.py:231-234`; `HV/gif_extractor_worker.py:94-134` | **yes**: `EX:975-982`, `PD:287-303` | Desk caps GIF width at 720 px unless a size is picked (`PD:69-71,266-270`); IT has no cap | - |
| 68 | Extract as MP4, `{stem}_{start}ms_{end}ms.mp4` (libx264, faststart, aac) | `ET/_extraction_panel_ui.py:236-239`; `HV/video_extractor_worker.py:141-171` | **yes**: `EX:983-990`, `PD:276-286` (crf 18, yuv420p, `-an`) | none | - |
| 69 | Export progress bar (ffmpeg `-progress`, 0-100) | `HV/extraction_pipeline.py:43-59,98-157` | **no**: exports are synchronous with no progress (`CT:141-165`) | Make export a job (new kind or `extract` with `type: gif|mp4`) with `emit()` from `-progress` | M, PIPE + CTL + UI |
| 70 | Cancel a running export / extraction | `ET/_extraction_execution.py:181-194`; `HV/extraction_pipeline.py:98-157` | **partial**: Cancel exists only for queued extract jobs (`EX:1266-1270`, `API:552-555`). Export cannot be cancelled | With row 69 | with 69 |
| 71 | Long export is allowed | no timeout in IT | **partial**: `CT:33` 300 s kill, `EX:546-551` exports the whole file when no range is set | With row 69 | with 69 |
| 72 | Large output warning | not in IT | **yes** (extra): `PD:320-325`, `EX:1002-1006` | none | - |
| 73 | Success message "Media created successfully: <name>" / "Extracted N images. Total: M" / "No frames extracted." | `ET/_extraction_workers.py:223-225,276,283-287` | **partial**: status line text (`EX:567-569,607`, `EX:218-227`). Empty result text exists (`EX:219-223`) | none | - |
| 74 | Buttons hide while running, Cancel appears; browse and source buttons disabled | `ET/_extraction_execution.py:143-179` | **partial**: `busy` disables buttons (`EX:108`) | Job-based exports (row 69) | with 69 |
| 75 | Status label "Ready." / progress bar area | `ET/_extraction_panel_ui.py:268-282` | **yes**: `EX:999-1001` (`data-testid="extract-status-line"`) | none | - |

### G. Recent runs and queue

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 76 | "Recent Extractions" combo (limit setting, default 10, 1-100), label `#N [date] <video> (start - end) [MODE · engine]`, Load Config button | `ET/_extraction_panel_ui.py:44-62`; `ET/_extraction_history.py:149-197`; `SET:85-89` | **partial**: `EX:1020-1047`; limit 20 (`API:177`); label `stem · mode · size` with no date or range (`EX:598`) | Richer label (date, range, mode) | S, UI |
| 77 | Every run type is recorded (snapshot, gif, video, range) | `ET/_extraction_execution.py:226-231`, `_extraction_workers.py:44,126` | **no**: only extract jobs call `saveRecentConfig` (`EX:595-604`). Snapshots and exports are never saved | Add `mode` to `RecentExtractConfig` and record snapshots/exports | S, UI |
| 78 | Recent entries pruned together with the file map; persisted in `.extraction_history.json` | `ET/_extraction_history.py:32-127` | **partial**: `localStorage` (`API:615-652`) | fine | - |
| 79 | Right-click an entry: Add this to Queue / Load this Config / Delete from Recents | `ET/_extraction_history.py:264-299` | **no**: no delete, no context menu | Add a delete button next to the select | S, UI |
| 80 | "Add Recent to Queue" with N spin (most recent N, skips missing sources and says so) | `ET/_extraction_panel_ui.py:65-81`; `ET/_extraction_history.py:328-363` | **partial**: single selected entry only (`EX:642-646`) | N spinner plus "Skipped N (source video missing)" | S, UI |
| 81 | Load Config restores range, cuts, tags, all controls, video, seeks to start | `ET/_gallery_selection.py:184-219` | **partial**: `EX:620-640` restores the params. No video seek, no cuts/tags (none exist) | Seek to range start after load | S, UI |
| 82 | Extraction queue shown only when enabled; two lists: **On Hold** (editable) and **In Process** (per item pending / running / done / failed with icons) | `ET/_queue_panel.py:97-147,380-402` | **partial**: one list of jobs with state badge and progress bar (`EX:1212-1277`). Jobs start immediately | Add an "On Hold" list before submit | M, UI |
| 83 | Reorder queue by drag and drop | `ET/_queue_panel.py:133-134,429-437` | **no** | With row 82 | S, UI |
| 84 | Remove an item / Clear Queue / Load Configurations back into the controls | `ET/_queue_panel.py:202-227,236-343` | **no**: no remove or clear for finished jobs, no "load config of job" (the payload is available in `ExtractQueueJob.payload`, `API:119`) | Buttons per card | S, UI |
| 85 | Execution Mode Sequentially / Parallel (spawn pool, `maxtasksperchild=1`) and parallel processors setting | `ET/_queue_panel.py:150-153`; `queue_execution_worker.py` (Pool) | **partial**: queue worker is server side (`pipeline/src/job_worker.py`); no UI choice | Optional; the worker decides. Show the concurrency in the UI | S, UI (low) |
| 86 | Cancel Queue returns unfinished items to On Hold | `ET/_queue_processing.py:34-71` | **partial**: per-job Cancel (`EX:1266-1270`) | Rest comes with row 82 | - |
| 87 | Queue progress bar and status "Processing queue (mode)..." | `ET/_queue_processing.py:74-163` | **yes**, better: per-job progress and `status_text` (`EX:1243-1257`), polling 1.5 s (`EX:44,256-262`) | none | - |
| 88 | Completion dialog "Queue execution complete..." / with errors | `ET/_queue_processing.py:347-361` | **partial**: auto-opens the frames of a watched job (`EX:265-280`) | none | - |
| 89 | Keep working when the app closes mid-run (headless keep-alive) | `ET/_queue_processing.py:422-444` | **yes** (server-side jobs survive the UI) | none | - |
| 90 | Re-target On Hold items when the output dir changes | `ET/_queue_panel.py:73-87` | **N/A** (jobs submit immediately) | with row 82 | - |

### H. Output folder

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 91 | Output dir group with read-only path and Browse; default `<LOCAL_SOURCE_PATH>/Frames` | `ET/_directory_scanning.py:81-94`; `ET/manager.py:199-203` | **partial**: free-text `EX:1196-1207`; empty means `$ROGUE_PLAY_DATA/extract/<stem>/<run-id>` (`PJ:102-107`) | Browse button via `FileBrowser` (row 1) | S, UI |
| 92 | Changing output dir reloads the gallery from that folder | `ET/_video_session_config.py:274-293` | **no** | Row 93 | S, UI |
| 93 | Load existing outputs of the folder into the gallery on start (500 MB safety budget, extensions png/jpg/bmp/gif/mp4) | `ET/_media_player.py:428-471` | **no**: gallery only holds the current run or snapshots (`EX:117,212`) | Control route "list images in dir", UI "Open folder as gallery" | M, CTL + UI |
| 94 | Output dir safety rules | n/a | **yes** (desk extra): `API:231-245`, `CT:48-73`, `PD:84-105` | none | - |
| 95 | Open output folder in the file manager | **not in IT** (only `xdg-open` for videos: `ET/_gallery_selection.py:76-88`, external player `ET/_view_controls.py:275-282`) | **no** | Optional: `POST /extract/reveal` (control spawns `xdg-open <dir>`). The desk runs in a webview and cannot do it itself | S, CTL + UI (optional) |

### I. Output gallery and post-extraction handling

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 96 | **Image thumbnails** of extracted frames (virtual gallery, `ImageLoaderWorker` / `VideoLoaderWorker`) | `ET/_queue_panel.py:102-112` | **no** (headline 1): `API:267-278`, `EX:1353-1377` | `GET /extract/frame?path=<run frame>&w=` (owner-gated, path must resolve inside a known run dir or output root), emit `url` in `run_frames` and job results | M, CTL (+ S PIPE) + S UI |
| 97 | Select all (Ctrl+A), deselect all (Ctrl+D), marquee select, Ctrl/Shift click | `GAL/_selection.py:21-57`; `GAL/_keyboard_nav.py:72-77`; registry `gui/src/utils/manager/shortcut_registry.json` | **partial**: Select All / Clear Selection buttons (`EX:1293-1308`), click toggles checkbox | Keyboard shortcuts and shift-range selection | S, UI |
| 98 | Arrow-key focus navigation, Enter/Space opens preview | `GAL/_keyboard_nav.py:20-63,84-98` | **no** | Roving tabindex | S, UI |
| 99 | Double-click opens the full-size viewer (zoom, next/prev, fit width/height, 100%, rotate, copy, fullscreen) | `ET/_gallery_selection.py:74-116`; `gui/src/windows/image_preview_window.py:139-148`; registry `preview.*` | **no** | Lightbox on double-click (reuse Inspect if it can take a path) | M, UI |
| 100 | Double-click on a produced MP4/GIF opens it in the default player | `ET/_gallery_selection.py:75-88` | **no** | `<video>` / `<img>` lightbox or control `open-external` | S, UI |
| 101 | Context menu on a frame: Jump to Start, Jump to End, "Reload Extraction Params", View Full Size, Delete | `ET/_gallery_selection.py:118-166` | **no** | Menu. "Jump" can use `frame.t_ms` to seek the player (data exists in `frames.jsonl`) | S, UI |
| 102 | Delete selected (confirm; send2trash by default, permanent if the setting is off; partial failure list "Partial Deletion Failure") | `ET/_gallery_selection.py:221-263`; setting `SET:58-60` | **no** | `POST /extract/delete` with owner gate; confinement to run dir; move to a `.trash/` folder (stdlib) and drop the catalog row if ingested | M, CTL + UI |
| 103 | Delete / discard frames before sending to the stitcher | same | **no** | with row 102 | with 102 |
| 104 | Per-file metadata map (file to run) and "Reload Extraction Params" | `ET/_extraction_history.py:83-127` | **partial**: provenance is better (`frames.jsonl` rows with `t_ms`, `mode`, `size`; `PD:451-468`) but not used in the UI | Show `t_ms`, `mode`, size on hover; click seeks | S, UI |
| 105 | Search box with operators (`-exclude`, `"phrase"`, `a|b`), 300 ms debounce | `ET/_queue_panel.py:192`; `gui/src/classes/base/gallery_base.py:726-760` | **no** | Filter input over `path/t_ms/mode`. Low value for frame sets | S, UI |
| 106 | Sort by name / date / size / extension, direction toggle | `GAL`+`gallery_base.py:192-197,404-412`. NB: the pagination bar is created (`ET/manager.py:214`) but **not added to the extractor layout** (`_build_results_section` L194-200 adds only search and gallery) | **no** (nor effectively in IT's extractor) | Optional sort by time / name | S, UI |
| 107 | Thumbnail size slider 64-512 px, Ctrl+wheel zoom | `gallery_base.py:427-436`; `GAL/_sort_zoom.py:41-64`. In the extractor tab nothing connects `gallery.ctrl_wheel` (grep) so it is not live | **partial**: fixed `minmax(150px,1fr)` (`EX:1326`) | Optional slider | S, UI |
| 108 | Copy to folder (Ctrl+Shift+C), export selected paths as txt/csv (Ctrl+E), rename (F2), compare selected (C) | `GAL/_inline_actions.py:25-126`; registry | **no** | Copy paths button (clipboard). Export list. Rename/Copy to folder need control routes | S-M, UI (+ CTL) |
| 109 | Copy path / copy image to clipboard | `preview.copy` in `image_preview_window.py` registry (Ctrl+C, in the viewer only) | **no** (path shown in `title`, `EX:1378`) | "Copy path" in the card menu | S, UI |
| 110 | Drag frames out of the gallery to other apps | `virtual_gallery_view.py:365-` exists but `set_custom_drag_enabled` is never called by the extractor (grep) | **no** | Not needed (IT does not use it here) | - |
| 111 | **Send to other tabs** | no "send to" in the extractor tab (grep found none) | **yes** (desk extra): Send to stitcher `EX:1309-1317`, `handleSendToStitcher` L680-687, `buildStitchHash` `API:253-265` | none | - |
| 112 | EXIF / metadata display or embed | **not in IT** | **n/a** (provenance via `frames.jsonl`; catalog rows `PD:483-495`) | none | - |
| 113 | Frame count / total shown, e.g. "Extracted N images. Total: M" | `ET/_extraction_workers.py:283-287` | **yes**: `EX:1283,1290` | none | - |
| 114 | Output of every successful run lands in the gallery without a refresh | `ET/_extraction_workers.py:214-217` | **yes**: `watchedJobId` `EX:265-280`. Other jobs require "View Frames" (`EX:1259-1265`) | none | - |

### J. Image sub-tab (cut a multi-frame image)

Not in the owner's list but part of IT's Extractor tab (`ET/wrapper.py:49-52`: "Video" and "Image" sub-tabs).

| # | Feature | Where in IT | Present in desk? | Needed | Effort / layer |
|---|---|---|---|---|---|
| 115 | Load a strip / grid image, arrangement Vertical / Horizontal / Grid, frame W/H, offset X/Y, spacing, include partial, overlay canvas with Fit / 1:1 / zoom, outputs `{stem}_f{NNN}.png` with progress and cancel, config persisted | `gui/src/tabs/core/image_extractor_subtab.py:45-98,160-290,353-440,499-540` | **no**. (IT middleware already has `extractor.cut_sheet`, `middleware/src/services/extractor/actions.py:73`) | New "Image" mode: canvas overlay UI, CLI `cut-sheet`, job | L, UI + PIPE + CTL |

### K. Not requested / not applicable

| # | Feature | Where in IT | Desk | Note |
|---|---|---|---|---|
| 116 | Run on Cloud (Google Cloud Run offload) | `ET/_cloud_dispatch.py:53-94`; button `ET/_extraction_panel_ui.py:244-250` | N/A | Out of scope (CPU-first, no cloud). Skip |
| 117 | MoviePy engine, Qt/QML slots (`extract_single_frame_qml`, ...) | `ET/_extraction_panel_ui.py:120-123`; `ET/_qml_handlers.py` | N/A | Owner: MoviePy not needed |
| 118 | Close-with-running-tasks dialog, tab-closing deferral | `gui/src/components/dialogs/extraction_close_progress_dialog.py`; `ET/_queue_processing.py:422-444` | N/A | Server jobs already survive the UI |
| 119 | Crash-guard scaffolding (media backend load lock, startup deferral, byte budget) | `ET/_media_player.py:395-426`, `ET/_player_lifecycle.py` | N/A | Qt-specific |

## Gaps ranked by how often the owner would hit them

P1 = every session; P2 = most sessions; P3 = occasionally; P4 = rarely.

| Rank | Gap | Rows | Why |
|---|---|---|---|
| P1 | No frame thumbnails in the kept-frames gallery | 96, 63 | The daily loop is extract, look, pick, send. Today the gallery shows "#id" boxes |
| P1 | Slow, windowed seeking and no scrub preview; no arrow/wheel/step seek | 19, 19b, 22, 23, 25, 20 | Setting Start/End precisely is the core action |
| P1 | File picker not wired, source path typed by hand, probe is manual | 1, 9 | Every run begins here |
| P1 | Nothing persists across restarts (paths, output dir, range, video) | 2, 15, 16 | Re-entering long paths every launch |
| P2 | Exports block, cannot be cancelled, have no progress, and die at 300 s | 69-71, 74 | GIF/MP4 are a stated v1 feature |
| P2 | Export with no range exports the entire file; no duration on the button | 38 | Easy to trigger a huge GIF |
| P2 | Gallery actions: lightbox, delete, jump to source time, copy path, keyboard select | 99-103, 97, 109 | Needed to discard bad frames before stitching |
| P2 | Recents: no date/range, snapshots and exports not recorded, no delete, no N-recents | 76-81 | Owner asked for "recent-run config" |
| P3 | Queue management: On Hold list, remove, clear, reorder, load config | 82-86 | Owner asked for "extract queue" |
| P3 | Source folder gallery with thumbnails and extracted indicator | 3-6 | Picking an episode from a folder |
| P3 | Load output folder into the gallery | 92, 93 | Re-opening yesterday's frames |
| P3 | Interval combined with Smart Extract; Vertical no-op on Native | 45, 50 | Different from IT behaviour |
| P3 | Extraction speed on exports | 55 | IT parity |
| P3 | Time input, time formats, skip m/s/us, player speed | 20, 21, 26, 27 | Convenience |
| P4 | Multi-video tabs and per-video config | 12-14 | Matters for batches of clips |
| P4 | Cuts and tags | 40-43 | Specialist |
| P4 | Settings panel (seek ms, GIF colours, fps clamp, threads, recents limit) | 56, 21, 22 | Defaults are fine |
| P4 | Image sub-tab (cut sprite sheets) | 115 | Not in the owner list |
| P4 | Open output folder, external player, search/sort/thumb-size, compare | 95, 31, 105-108 | Mostly absent in IT's extractor too |

## Proposed split into 4 independent work packages (disjoint files)

Constraint: `dashboard/src/screens/Extract.tsx` is one 1389-line file and several agents already have uncommitted edits in it, so the first act of WP-C is a pure code-motion split of that file. Nobody else touches Extract.tsx. The other packages only add new files and expose components or routes through a written interface. `docs/planning/extract-stitch-desk-contract.md` is edited only by WP-B (it is the contract owner for routes). Start WP-C's split only after the in-flight edits to Extract.tsx are committed or merged.

### WP-A: pipeline (PIPE)
Files: `pipeline/src/extract/desk.py`, `pipeline/src/extract/job.py`, `pipeline/src/extract/cli.py`, new `pipeline/src/extract/still.py` (and a `thumbs` helper), `pipeline/test/test_extract*.py` (new test file for these, e.g. `test_extract_desk_parity.py`).
Scope:
- `still` CLI (JPEG at `t_ms`, width param) for scrub preview and thumbnails (rows 19b, 4, 96).
- `thumb` CLI for frame and video thumbnails.
- Export as a job: `export` payload with progress from ffmpeg `-progress`, cancel via the existing SIGTERM path (`PJ:192-211`), `speed`, `gif_max_colors`, `fps_clamp`, optional keep-audio (rows 55, 56, 69-71, 53).
- `cuts_ms` support in interval/scene/mpdecimate modes and exports (rows 40-41).
- Interval composed with scene/mpdecimate (row 45).
- Resolve Vertical for Native/Player (row 50).
- Optional `{stem}_{t_ms}ms.png` frame names (row 66). Add `url`-ready `rel` field to frames (row 96).

### WP-B: control routes (CTL)
Files: `control/src/desk/extract.py`, `control/src/desk/api.py` (route claims only, extract/fs lines), `control/src/artlab/server.py` (owner gating lines for the new routes), `control/src/desk/fsbrowse.py` (video thumbnail listing, source: rows 3-5), `control/test/test_extract*.py`, `control/test/test_fsbrowse.py`, `docs/planning/extract-stitch-desk-contract.md`.
Scope:
- `GET /extract/frame` image and thumbnail route, path-confined to run dirs or the output root, owner-gated (row 96). Add `url` to `run_frames` rows and job results.
- `GET /extract/still` (calls WP-A CLI) (row 19b).
- Exports go through `/jobs/pipeline` with cancel; remove the 300 s inline limit for exports (rows 69-71).
- `POST /extract/delete` (move to `.trash/`, confinement, catalog row cleanup) (rows 102-103).
- `GET /extract/dir` list outputs of a folder with thumbnails (rows 5, 93) and `POST /extract/reveal` / `open-external` (rows 31, 95, optional).
- Persisted settings row (last source and output dir) if `localStorage` is rejected (row 2).

### WP-C: Player, timeline and session UI (UI)
Files: split of `dashboard/src/screens/Extract.tsx` into `dashboard/src/screens/Extract.tsx` (thin composition), new `dashboard/src/extract/ExtractPlayer.tsx`, `dashboard/src/extract/TimeInput.tsx`, `dashboard/src/extract/useExtractShortcuts.ts`, `dashboard/src/extract/VideoTabs.tsx`, `dashboard/src/extract/CutsTags.tsx`, `dashboard/src/extract/SourcePicker.tsx` (wires `FileBrowser.tsx`), `dashboard/src/extractSession.ts` (per-video config store, localStorage), `dashboard/src/components/FileBrowser.tsx`, `dashboard/test/extract-player.test.tsx`.
Scope: rows 1, 2, 9, 12-16, 18, 19/19b (client side), 20-23, 25-28, 30, 33, 34, 38, 40 (UI half), 42, 43, 61, 91. Owns the composition in Extract.tsx and must keep `data-testid`s used by `dashboard/test/extract.test.tsx`.

### WP-D: Gallery, queue and recents UI (UI)
Files: new `dashboard/src/extract/Gallery.tsx`, `dashboard/src/extract/Lightbox.tsx`, `dashboard/src/extract/Queue.tsx`, `dashboard/src/extract/Recents.tsx`, `dashboard/src/extract/ExtractSettingsPanel.tsx`, `dashboard/src/extractApi.ts`, `dashboard/src/extractStore.ts` (shared types and persistence for these components only), `dashboard/test/extract-gallery.test.tsx`, `dashboard/test/extract-queue.test.tsx`.
Scope: rows 56 (UI half), 63, 76-86, 96-109, 114, plus the "On Hold" list and the Select-All/Send-to-stitcher flow. Consumes WP-B routes through `extractApi.ts`. Mounts into Extract.tsx via two lines that WP-C adds (`<Gallery/>`, `<Queue/>`, `<Recents/>`), so there is no shared edit.

Interface between WP-C and WP-D: props only, e.g. `ExtractPlayer` exposes `onSeek(ms)` and receives `seekRequest` (used by "jump to source time"), and WP-D reads `ExtractJobParams` from `extractApi.ts` (which WP-D owns; WP-C's `extractSession.ts` imports types but does not edit them). Image sub-tab (row 115) is deliberately left out of all four; it needs the owner's go.

Suggested order: WP-A and WP-B contract first (one day, agree the JSON shapes in the contract doc), WP-C split of Extract.tsx next, then WP-D in parallel with the rest of WP-C.
