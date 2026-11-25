# Native desk — Review screen (`#219`)

Native C++/Qt 6 port of `dashboard/src/screens/Review.tsx` (frozen web desk, read as
the spec). Talks to the existing Python control server on `127.0.0.1:8877` over the
same JSON routes the web screen used; nothing new was needed server-side.

## Layout

- `review_model.{hpp,cpp}` — Qt-free C++17 core (`review_core`): libraries, type
  tabs, listing merges across worktrees, verdict/seen indexing, filtering, folder
  tree helpers, "include subfolders" BFS policy, mark-read notice text, URL/request
  builders, `#/review?...` deep-link parsing, keyboard map, JSON→struct parsing.
  Unit-tested without Qt in `test/review_core_test.cpp`.
- `json.hpp` — minimal header-only JSON (the desk builds standalone before
  `#216`–`#218` merge, so this screen cannot reuse their `json_util`).
- `review_screen.{hpp,cpp}` — Qt 6 Widgets layer (`review_qt`): `ReviewWidget`
  (library tabs with unreviewed badges and a right-click "Mark whole library read",
  lazy folder tree with per-folder mark-read menus, thumbnails grid with live
  thumbs from `/media/file` / `/gallery/image`, viewer with zoom + verdict form,
  keyboard flow ←/→/Esc/`f`/`+`/`-`/`0`), plus `ReviewScreen`, an
  `rp::desk::Screen` adapter compiled only when `desk/core/screen.h` (`#216`) is
  present — same `__has_include` pattern as `#218`.
- `test/review_live_test.cpp` — POSIX loopback HTTP against a real isolated control
  server (all Review routes; see below).
- `test/review_gui_smoke_test.cpp` — offscreen widget smoke.
- `../../resources/icons/desk_icons.qrc` — the UI icon set as Qt resources.

## Build and test

Works both standalone and via `add_subdirectory(desk/screens/review)` from the
`#216` scaffold once that lands:

```bash
cmake -S desk/screens/review -B /tmp/rp-review-build
cmake --build /tmp/rp-review-build --parallel
ctest --test-dir /tmp/rp-review-build --output-on-failure   # core tests (+ live/gui when enabled)
```

Qt 6 Widgets/Network targets build automatically when `qt6-base-dev` is installed;
without it the Qt-free core and its tests still build and run (verified state on
2026-11-25: core compiled and tested, Qt layer pending the apt packages, same
blocker as `#216`/`#217`/`#218`).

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

Deferred deliberately, listed for the parity audit (`#220`/Claude):

- **MetaPanel tag editing** (tier/school/manual overrides via `/media/meta*`) — the
  web edits tags from the viewer; the native screen shows tier badges in captions
  but has no editor yet.
- **3D model preview** (`GlbViewer`) — models list and take verdicts, but there is
  no native GLB preview widget.
- **Embedded clip playback** — clips show a placeholder pointing at the Extract
  player (`#217`, libmpv). The web played clips inline; the native desk routes
  watching to Extract by design.
- **Blind-compare "Play both / step both"** — compare mode is not ported.
- **Include-subfolders BFS** runs only for single-worktree listings (the web drove
  expansion off the first tree URL for merged listings; the merged no-worktree
  server list cannot be expanded per-subfolder, so the native screen shows the
  folder as-is there).
