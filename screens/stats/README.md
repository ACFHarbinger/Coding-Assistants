# Stats screen (`dashboard/screens/stats/`) — #230

Native port of `dashboard/src/screens/Stats.tsx`: Qt-free `stats_core`
(GET `/stats` parsing, win-rate formatting, POST `/stats/ingest` payloads) with
ctest coverage, plus a Qt 6 `StatsWidget` + `StatsScreen` registration and an
offscreen GUI smoke. Builds standalone or via the top-level `dashboard/CMakeLists.txt`
(`just dashboard-build` / `just dashboard-test`).
