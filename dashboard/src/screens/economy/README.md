# Economy screen (`dashboard/src/screens/economy/`) — #230

Native port of `dashboard/src/screens/Economy.tsx`: Qt-free `economy_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`EconomyWidget` + `EconomyScreen` registration and an offscreen GUI smoke.
Built with the rest of the dashboard
(`just dashboard-build` / `just dashboard-test`).
