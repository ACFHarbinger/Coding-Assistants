# Editor screen (`dashboard/src/screens/editor/`) — #230

Native port of `dashboard/src/screens/Editor.tsx`: Qt-free `editor_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`EditorWidget` + `EditorScreen` registration and an offscreen GUI smoke.
Built with the rest of the dashboard
(`just dashboard-build` / `just dashboard-test`).
