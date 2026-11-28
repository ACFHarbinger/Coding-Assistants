# Editor screen (`dashboard/screens/editor/`) — #230

Native port of `dashboard/src/screens/Editor.tsx`: Qt-free `editor_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`EditorWidget` + `EditorScreen` registration and an offscreen GUI smoke.
Builds standalone or via the top-level `dashboard/CMakeLists.txt`
(`just dashboard-build` / `just dashboard-test`).
