# Native Dashboard — Asset Studio Core (`#223`)

Qt-free C++17 core porting `dashboard/src/screens/Studio.tsx` against `control/src/dashboard/review/studio.py`:
- Workflow list (`GET /workflows`), board list (`GET /studio/boards`), board creation (`POST /studio/boards`) with client-side validation mirroring `studio.py` (`asset_id`, `brief <= 1000`, `prompt <= 4000`, `0 <= seed <= 2147483647`).
- Human variant creation (`POST /studio/boards/{id}/variant`), local model assist (`POST /studio/boards/{id}/assist`), and human acceptance (`POST /studio/boards/{id}/accept`, `queue: false|true`).
- Case-insensitive board filtering (`asset_id`, `workflow`, `status`, `brief`) and workflow dropdown preservation.
- Verified by `studio_core_tests` (`ctest`) and `studio_live_test` against a real isolated local control server.
