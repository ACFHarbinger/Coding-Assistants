# Native Dashboard — Media Browser Core (`#223`)

Qt-free C++17 core porting `control/src/dashboard/review/media.py` & `dashboard/src/screens/Media.tsx`:
- All 6 read-only media roots (`clips`, `concepts`, `ui`, `models`, `art_models`, and external `outfits` with `curated`/`batches` top-level allowlist), path sanitization, extension-to-kind classification (`video`/`image`/`model`), and worktree-scoped keys (`tree::path`).
- Route & payload builders and parsers for `/media`, `/media/list`, `/media/file`, `/media/info`, `/media/seen`, `/media/seen/dir`, `/media/unreviewed`, `/media/verdicts`, and `/media/verdict`.
- Verified by `media_core_tests` (`ctest`) and `media_live_test` against a real isolated local control server.
