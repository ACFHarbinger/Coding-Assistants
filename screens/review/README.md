# Native dashboard — Review screen (`#219`)

Native C++/Qt 6 port of `dashboard/src/screens/Review.tsx` (frozen web dashboard, read as
the spec). Talks to the existing Python control server on `127.0.0.1:8877` over the
same JSON routes the web screen used; nothing new was needed server-side.

## Layout

- `review_model.{hpp,cpp}` — Qt-free C++17 core (`review_core`): libraries, type
  tabs, listing merges across worktrees, verdict/seen indexing, filtering, folder
  tree helpers, "include subfolders" BFS policy, mark-read notice text, URL/request
  builders, `#/review?...` deep-link parsing, keyboard map, JSON→struct parsing.
  Unit-tested without Qt in `test/review_core_test.cpp`.
- `json.hpp` — minimal header-only JSON (the dashboard builds standalone before
  `#216`–`#218` merge, so this screen cannot reuse their `json_util`).
- `review_thumb_provider.{hpp,cpp}` — off-UI-thread thumbnail pipeline (#240):
  local media roots are decoded at the requested size on a `QThreadPool`
  (decode-time scaling via `QImageReader`), cached in memory (LRU-ish clear at
  600) and on disk (`$ROGUE_PLAY_DATA/dashboard/thumbs/<fnv1a(key)>.png`, keyed by
  root + rel + source mtime + pixel size, pruned at 4000 entries); unresolved
  roots fall back to loopback HTTP. Packs thumbnails are memory-only (their
  listings carry no mtime).
- `review_screen.{hpp,cpp}` — Qt 6 Widgets layer (`review_qt`): `ReviewWidget`
  (library tabs with unreviewed badges and a right-click "Mark whole library read",
  lazy folder tree with per-folder mark-read menus, thumbnails grid with live
  thumbs from `/media/file` / `/gallery/image`, viewer with zoom + verdict form,
  `#224` MetaPanel tag editor, embedded clip playback with blind compare,
  keyboard flow ←/→/Esc/`f`/`+`/`-`/`0`), plus `ReviewScreen`, an
  `rp::dashboard::Screen` adapter compiled only when `dashboard/core/screen.h` (`#216`) is
  present — same `__has_include` pattern as `#218`.
- `meta/meta_model.{hpp,cpp}` — Qt-free MetaPanel core (`#224`): field model,
  manual-vs-auto overrides, chip editing, draft round-trip, `/media/meta*`
  builders and response parsing. Unit-tested in `test/meta_core_test.cpp`.
- `meta_panel_widget.{hpp,cpp}` — the tag editor widget (chips, completers,
  tier select, QSettings drafts, sync status).
- `clip_player_widget.{hpp,cpp}` — embedded libmpv clip player (`#224`) built
  when the `#217` player target is present; wraps `MpvWidget` with the web
  ClipPlayer transport row.
- `test/compare_core_test.cpp` — blind-compare core tests (`SyncedClipGroup`,
  `nextSharedTime`, candidates).
- `test/review_live_test.cpp` — POSIX loopback HTTP against a real isolated control
  server (all Review routes; see below).
- `test/review_gui_smoke_test.cpp` — offscreen widget smoke.
- `../../resources/icons/dashboard_icons.qrc` — the UI icon set as Qt resources.

## Build and test

Works both standalone and via `add_subdirectory(dashboard/screens/review)` from the
`#216` scaffold once that lands:

```bash
cmake -S dashboard/screens/review -B /tmp/rp-review-build
cmake --build /tmp/rp-review-build --parallel
ctest --test-dir /tmp/rp-review-build --output-on-failure   # core tests (+ live/gui when enabled)
```

Qt 6 Widgets/Network targets build automatically when `qt6-base-dev` is installed;
without it the Qt-free core and its tests still build and run (verified state on
2026-11-25: both the Qt-free cores and the full Qt 6 + libmpv layers compile
with `-Wall -Wextra -Wpedantic` and pass ctest on a host with qt6-base-dev and
libmpv-dev; embedded clip playback additionally needs the `#217` player
target, which the integrated dashboard build provides and standalone builds pull in
automatically).

### Live test

The live test needs a real control server with fixture media roots:

```bash
FIX=$(mktemp -d)
mkdir -p "$FIX/concepts/batch-01/nested" "$FIX/packs" \
         "$FIX/empty-clips" "$FIX/empty-ui" "$FIX/empty-models" "$FIX/empty-art-models" "$FIX/outfits" "$FIX/data"
for f in "$FIX/concepts/batch-01/hero.png" "$FIX/concepts/batch-01/side.png" \
         "$FIX/concepts/batch-01/nested/deep.png" "$FIX/packs/pack.png"; do
  printf '\x89PNG\r\n\x1a\n' > "$f"; head -c 120 /dev/zero >> "$f"
done
echo '{"fps": 16}' > "$FIX/concepts/batch-01/hero.take.json"

ROGUE_PLAY_DATA="$FIX/data" \
ROGUE_PLAY_MEDIA_CONCEPTS="$FIX/concepts" \
ROGUE_PLAY_MEDIA_CLIPS="$FIX/empty-clips" \
ROGUE_PLAY_MEDIA_UI="$FIX/empty-ui" \
ROGUE_PLAY_MEDIA_MODELS="$FIX/empty-models" \
ROGUE_PLAY_MEDIA_ART_MODELS="$FIX/empty-art-models" \
ROGUE_PLAY_MEDIA_OUTFITS="$FIX/outfits" \
ROGUE_PLAY_PACKS="$FIX/packs" \
PYTHONPATH=control python3 -m src.main serve --host 127.0.0.1 --port 18879 &
SERVER=$!
sleep 1.5
/tmp/rp-review-build/review_live_test --host 127.0.0.1 --port 18879
kill $SERVER
```

Or with ctest: `RP_REVIEW_LIVE_PORT=18879 ctest --test-dir /tmp/rp-review-build`.

## Parity notes (honest gaps vs the web screen)

Closed in `#224`:

- **MetaPanel tag editing** — `meta/meta_model.{hpp,cpp}` (Qt-free core,
  `meta_core_tests`) + `meta_panel_widget.{hpp,cpp}` (chips with autocomplete,
  tier select, yours/auto badges with Reset, QSettings draft autosave, sync
  status text). Shown under the image viewer for non-pack libraries.
- **Embedded clip playback** — `clip_player_widget.{hpp,cpp}` wraps the `#217`
  `MpvWidget`: play/pause, frame step at the take fps, speed presets
  (0.1/0.25/0.5/1/2×), loop switch, frame counter, "played to the end once"
  auto-ticks watched-all. Enabled when the `extract_player_qt` target is
  available (integrated dashboard build or standalone via the player's
  `add_subdirectory` guard).
- **Blind compare "Play both / step both"** — `SyncedClipGroup` +
  `next_shared_time` in `review_model` (`compare_core_tests`), a "Compare
  with" dropdown over the other videos, Play both / Pause both / Step both
  back/forward, and the compare verdict form (note + watched + keep/maybe/
  reject) posting `/media/verdict`.

Still deferred:

- **3D model preview** (`GlbViewer`) — models list and take verdicts, but
  there is no native GLB preview widget.
- **Include-subfolders BFS** runs only for single-worktree listings (the web
  drove expansion off the first tree URL for merged listings; the merged
  no-worktree server list cannot be expanded per-subfolder, so the native
  screen shows the folder as-is there).
