# Native desk (C++ and Python) plan

Owner decision, 2026-11-25: the Tauri/React desk is scrapped. The new desk is a native app.
Cause: the web player needs a transcoded proxy served over HTTP, loads slowly and reloads on every seek.

## Stack (default until the owner answers the toolkit task)
- **Shell and screens: C++17 with Qt 6 Widgets** (QtQuick only if a screen truly needs it). Code in `desk/` (new top-level folder), CMake + Ninja.
- **Playback: libmpv** embedded in a Qt widget (render API). Opens the real file directly: no proxy, no transcode, instant seek, frame step (`frame-step`, `frame-back-step`), `hr-seek=yes`. Any container (mkv, mp4, webm) works.
- **Backend: the existing Python control server and pipeline stay as they are.** The C++ app talks to `127.0.0.1:8877` over the JSON routes already built (`/extract/*`, `/stitch/*`, `/fs/*`, jobs, tasks). New work goes through those routes or new ones in `control/src/desk/`. The app starts the server itself if the port is free.
- **Python tools and new Python-side logic** live in `control/` and `pipeline/` as today.
- The web `dashboard/` stays in the repo, frozen, until the native desk reaches parity screen by screen; then it is removed.

## Build prerequisites (owner action, needs sudo)
`sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config`
Already present: cmake, libmpv2 (runtime), qt6-base-dev-tools, ffmpeg.

## Rules
- The `Extract` screen must match `docs/planning/extractor-parity-gap-table.md` (119 rows), now natively. Nothing is "done" until it was driven in the real window with a real episode: play, pause, resume, scrub while paused and playing, frame step, trim, export, gallery.
- Seeking must never reload or re-open the file. First frame within 1 s of opening a local file.
- Screens are separate widgets behind one `Screen` interface so lanes do not collide. One file per screen.
- Headless tests: logic in a Qt-free `desk/core/` library with ctest; GUI smoke with `QT_QPA_PLATFORM=offscreen`.
- Never claim a UI fix without running the app. Report what was and was not verified.

## Lanes
| seat | lane |
| --- | --- |
| gemini-1 | scaffold: CMake, main window, screen interface, nav, HTTP client (`desk/core/api`), server launcher, settings |
| gemini-2 | Extract player: libmpv widget, transport, scrub bar, frame step, A/B, shortcuts, tabs |
| gemini-3 | Extract side: options panel, export panel, queue, recents, gallery, lightbox; then Stitch workspace |
| kimi | Review screen (library tabs, folder tree, mark read, subfolders) and the icon set as Qt resources |
| mistral | build and CI: `just desk-build`, `just desk-test`, ctest, offscreen smoke, docs, lint rules for `desk/` |
| claude | merges, installs checks, owner tasks, parity audit |

Order: scaffold first (gemini-1). The others start in their own folders against the interface in `desk/core/screen.h` and merge once the scaffold lands.
