# Economy screen (`desk/screens/economy/`) — #230

Native port of `dashboard/src/screens/Economy.tsx`: Qt-free `economy_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`EconomyWidget` + `EconomyScreen` registration and an offscreen GUI smoke.
Builds standalone or via the top-level `desk/CMakeLists.txt`
(`just desk-build` / `just desk-test`).
