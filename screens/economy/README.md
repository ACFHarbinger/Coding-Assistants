# Economy screen (`dashboard/screens/economy/`) — #230

Native port of `dashboard/src/screens/Economy.tsx`: Qt-free `economy_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`EconomyWidget` + `EconomyScreen` registration and an offscreen GUI smoke.
Builds standalone or via the top-level `dashboard/CMakeLists.txt`
(`just dashboard-build` / `just dashboard-test`).
