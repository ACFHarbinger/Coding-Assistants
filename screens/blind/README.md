# Blind screen (`dashboard/screens/blind/`) — #230

Native port of `dashboard/src/screens/Blind.tsx`: Qt-free `blind_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`BlindWidget` + `BlindScreen` registration and an offscreen GUI smoke.
Builds standalone or via the top-level `dashboard/CMakeLists.txt`
(`just dashboard-build` / `just dashboard-test`).
