# Native Dashboard — Pack Gallery Core (`#223`)

Qt-free C++17 core porting `control/src/dashboard/review/gallery.py` & `dashboard/src/screens/Gallery.tsx`:
- Read-only `game/build/art_samples` pack browser (`GET /gallery`, `GET /gallery/image`), strictly excluding `PRIVATE` and `reviews` folders and rejecting path traversal.
- Worktree-aware image URLs, breadcrumb navigation, natural-order sorting, case-insensitive filtering, and viewer next/prev state.
- Verified by `gallery_core_tests` (`ctest`) and `gallery_live_test` against a real isolated local control server.
