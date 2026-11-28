# Report screen (`dashboard/screens/report/`) — #230

Native port of `dashboard/src/screens/Report.tsx`: Qt-free `report_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`ReportWidget` + `ReportScreen` registration and an offscreen GUI smoke.
Builds standalone or via the top-level `dashboard/CMakeLists.txt`
(`just dashboard-build` / `just dashboard-test`).
