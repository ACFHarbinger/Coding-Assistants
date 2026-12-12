# Native dashboard — Curate screen core (`#224`)

Qt-free C++17 port of `dashboard/src/screens/Curate.tsx` (art sets mode) and
`dashboard/src/components/CatalogCurate.tsx` (catalog curation mode). Talks to
the existing Python control server over the same JSON routes the web dashboard
used; nothing new was needed server-side.

## Layout

- `curate_model.{hpp,cpp}` (`curate_core`): sets listing/detail/warnings/
  diversity parsing, bucket filters and badges, upload-name safety, rating
  validation, catalog image parsing, tier/adult-review rules, role handling,
  all URL and request-body builders.
- JSON comes from `dashboard/src/core/json/json.hpp`.
- `dashboard/test/screens/curate/curate_core_test.cpp` — hermetic unit tests.
- `dashboard/test/screens/curate/curate_live_test.cpp` — POSIX loopback HTTP against a real isolated
  control server: create set, PNG upload (raw bytes + `X-Image-Name` header),
  caption/tags/rating, move, warnings, diversity, promote with manifest.

## Build and test

```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^curate_' --output-on-failure
```

### Live test

```bash
FIX=$(mktemp -d); mkdir -p "$FIX/data" "$FIX"/{concepts,clips,ui,models,art_models,outfits,packs}
ROGUE_PLAY_DATA="$FIX/data" \
ROGUE_PLAY_MEDIA_CONCEPTS="$FIX/concepts" ROGUE_PLAY_MEDIA_CLIPS="$FIX/clips" \
ROGUE_PLAY_MEDIA_UI="$FIX/ui" ROGUE_PLAY_MEDIA_MODELS="$FIX/models" \
ROGUE_PLAY_MEDIA_ART_MODELS="$FIX/art_models" ROGUE_PLAY_MEDIA_OUTFITS="$FIX/outfits" \
ROGUE_PLAY_PACKS="$FIX/packs" \
PYTHONPATH=control python3 -m src.main serve --host 127.0.0.1 --port 18879 &
dashboard/build/debug/screens/curate/curate_live_test --host 127.0.0.1 --port 18879
kill %1
```

ctest also runs it when `RP_CURATE_LIVE_PORT=18879` is exported at configure time.

## Parity notes (honest gaps vs the web screen)

- **Qt widgets layer is not part of this lane** — the issue asks for the cores;
  the widgets are a follow-up (same pattern as `#222`'s cores).
- `/catalog/*` routes are broker-backed: the core parses/validates, but the
  catalog live path only runs where the broker answers (the sets live test
  covers the native routes end to end).
