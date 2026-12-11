# Files copied from Rogue Play

The dashboard shell is copied from Rogue Play's `dashboard/` so the two apps can
merge later (plan Q1). Every file under `dashboard/` is listed below with one class:

- **verbatim**: byte-identical to RP at the pin. Change it only by re-pinning.
- **adapted**: an RP file changed here; the note says what and why.
- **ca-only**: new in CA.

`tools/check_upstream_drift.py` checks this list (ctest `upstream_drift`). It requires a row for
every file at the top of `dashboard/` and under `src/`, `test/`, `cmake/` and `tools/`; other
top-level directories (build trees, editor caches) are not looked at.

Pinned RP commit: `bc8fe2c141b25e55d7570cf352880074c91ecbfc`

| Path | Class | Notes |
| --- | --- | --- |
| `.gitignore` | verbatim | |
| `CMakeLists.txt` | adapted | Project `ca_dashboard`; builds the shell, Server and Agents screens only; needs only Qt Widgets/Network (no OpenGLWidgets, Quick, Multimedia, WebEngine, libmpv); drops RP's sandbox and screen-token tests and the WebEngine sanitizer block; adds `ca_control.cpp`, `ca_control_tests`, the `upstream_drift` and `upstream_drift_selftest` tests; the launcher test skips with code 77. |
| `CMakePresets.json` | adapted | Keeps `debug` and `core-only`; drops `static-analysis` and `asan`, whose tool files are not copied. |
| `README.md` | adapted | Rewritten for the CA shell: build, test, run and re-pin notes. |
| `UPSTREAM.md` | ca-only | This list. |
| `cmake/DashboardScreen.cmake` | verbatim | |
| `src/app/command_palette_dialog.cpp` | verbatim | |
| `src/app/command_palette_dialog.hpp` | verbatim | |
| `src/app/launcher_server_control.cpp` | verbatim | |
| `src/app/launcher_server_control.hpp` | verbatim | |
| `src/app/main.cpp` | adapted | CA app/org names; CA data root (`CA_HOME`, else `$ROGUE_PLAY_DATA/ca`); always sets the control URL (form, default 8878, or `CA_CONTROL_URL`) so RP's 8877 default is never polled; drops `--video` and the `desk/` migration; adds `--screenshot`/`--screenshot-delay`; a `CA_CONTROL_URL` on port 8877 is ignored (`ca::choose_control_url`). |
| `src/app/main_window.cpp` | adapted | Registers only `ca-home` and `server`; drops RP screens, the task tray, the tasks badge and the GPU/jobs/bus status pills (their routes are RP-only); health check accepts only `"service": "ca-control"`; home is `ca-home`; CA window title. |
| `src/app/main_window.hpp` | adapted | Removes the task tray, tasks-unread and GPU/jobs/bus status-bar members that `main_window.cpp` no longer has. |
| `src/app/server_launcher.cpp` | adapted | Launch options are host and port only; sets `PYTHONPATH=.` exactly (an inherited value is dropped); passes `CA_HOME` (not `ROGUE_PLAY_DATA`) to the child; CA repo-root error text. |
| `src/app/server_launcher.hpp` | adapted | Default port 8878; comment describes CA control and its attach rule. |
| `src/app/shortcut_help_dialog.cpp` | verbatim | |
| `src/app/shortcut_help_dialog.hpp` | verbatim | |
| `src/app/single_instance.cpp` | adapted | Socket prefix `ca-dashboard-` so it never collides with RP's dashboard. |
| `src/app/single_instance.hpp` | verbatim | |
| `src/core/auth.cpp` | adapted | Reads CA control's store `<root>/control/accounts.json` (lane P2) and the `CA_DASHBOARD_TOKEN` override, never RP's `accounts/accounts.json` or `ROGUE_PLAY_DASHBOARD_TOKEN`, so RP's overseer token never goes to a CA server. |
| `src/core/auth.hpp` | adapted | Comment names the CA store path and `CA_DASHBOARD_TOKEN`. |
| `src/core/ca_control.cpp` | ca-only | CA data root, the `/health` recogniser, HTTP reply framing for the port probe, and the control-URL choice that refuses port 8877. |
| `src/core/ca_control.hpp` | ca-only | CA port, service name, app/QSettings names, `CA_CONTROL_URL`, accounts store and token env var, home screen id. |
| `src/core/command_palette.cpp` | verbatim | |
| `src/core/command_palette.hpp` | verbatim | |
| `src/core/json/json.hpp` | verbatim | |
| `src/core/json/json_lite.hpp` | verbatim | |
| `src/core/json/json_util.cpp` | verbatim | |
| `src/core/json/json_util.hpp` | verbatim | |
| `src/core/layout_keys.cpp` | verbatim | |
| `src/core/layout_keys.hpp` | verbatim | |
| `src/core/nav_registry.cpp` | adapted | Agents group first; descriptors for `ca-home` and `server` only; `""`/`home` alias to `ca-home`; RP aliases dropped. |
| `src/core/nav_registry.hpp` | adapted | Alias comment matches the CA aliases. |
| `src/core/screen.h` | verbatim | |
| `src/core/server_config.cpp` | adapted | Repo marker `control/src/agents/routes/__init__.py` and `CA_REPO`; probe attaches only to a JSON `/health` with `"service": "ca-control"` and stops reading at the end of the body (Content-Length or chunked); rejects port 8877; launch spec is `python3 -m src.main serve --host H --port P` in `<repo>/control` with `PYTHONPATH=.`. |
| `src/core/server_config.hpp` | adapted | Drops `cpu_job_cap` and `session_kind`; default port 8878; comments for the CA marker, probe and launch spec. |
| `src/core/settings_store.cpp` | verbatim | |
| `src/core/settings_store.hpp` | verbatim | |
| `src/core/status_bar_model.cpp` | verbatim | |
| `src/core/status_bar_model.hpp` | verbatim | |
| `src/core/theme.cpp` | verbatim | |
| `src/core/theme.hpp` | verbatim | |
| `src/core/url_policy.cpp` | verbatim | Still loopback-only; lane R1 changes it in RP, then CA re-pins. |
| `src/core/url_policy.hpp` | verbatim | |
| `src/net/api_client.cpp` | verbatim | |
| `src/net/api_client.hpp` | verbatim | |
| `src/net/api_link.hpp` | verbatim | |
| `src/screens/CMakeLists.txt` | adapted | Only `screen_common`, `server` and the CA `agents` screen. |
| `src/screens/agents/ca_home_core.cpp` | ca-only | Planned Agents screens and `/health` description. |
| `src/screens/agents/ca_home_core.hpp` | ca-only | |
| `src/screens/agents/ca_home_screen.cpp` | ca-only | The `ca-home` placeholder screen. |
| `src/screens/agents/ca_home_screen.hpp` | ca-only | |
| `src/screens/agents/register.cpp` | ca-only | |
| `src/screens/agents/register.hpp` | ca-only | |
| `src/screens/server/register.cpp` | verbatim | |
| `src/screens/server/register.hpp` | verbatim | |
| `src/screens/server/server_core.cpp` | adapted | Form persists host, port and auto-start only (CA control has no `--cpu-job-cap`/`--session-kind`). |
| `src/screens/server/server_core.hpp` | adapted | Drops the cpu-cap and session-kind keys; comments name port 8878 and the 8877 refusal. |
| `src/screens/server/server_screen.cpp` | adapted | Drops the cpu-cap and session-kind fields; port defaults to 8878; `CA_CONTROL_URL` note; CA wording. |
| `src/screens/server/server_screen.hpp` | adapted | Drops the cpu-cap and session-kind widgets. |
| `src/ui/frame/layout_store.cpp` | adapted | Fallback QSettings names are CA's, never RP's. |
| `src/ui/frame/layout_store.hpp` | verbatim | |
| `src/ui/frame/screen_status_strip.cpp` | verbatim | |
| `src/ui/frame/screen_status_strip.hpp` | verbatim | |
| `test/app/gui_smoke_test.cpp` | adapted | Rewritten for the CA shell: Agents nav, `ca-home`, Server defaults, health against fake CA and RP `/health`, single instance, palette, persistence. RP screen checks dropped. |
| `test/app/server_launcher_test.cpp` | adapted | Fake `src.main` serves `ca-control` and checks CA's command line, cwd, `PYTHONPATH` and `CA_HOME`; ports picked free; adds the RP-`/health` port-busy case; an inherited `PYTHONPATH` must not reach the child; exits 77 (skip) without python3. |
| `test/core/ca_control_test.cpp` | ca-only | Data root, `/health` recogniser, names. |
| `test/core/core_json_test.cpp` | verbatim | |
| `test/core/core_test.cpp` | adapted | Server config, probe and nav checks follow the CA versions; auth reads `control/accounts.json` and `CA_DASHBOARD_TOKEN`, not RP's; the probe stops at the end of a Content-Length or chunked body. |
| `test/core/status_bar_model_test.cpp` | verbatim | |
| `test/screens/agents/ca_home_core_test.cpp` | ca-only | |
| `test/screens/agents/ca_home_gui_smoke_test.cpp` | ca-only | |
| `test/screens/server/server_core_test.cpp` | adapted | Drops cpu-cap and session-kind cases; port 8878; 8877 refused. |
| `test/screens/server/server_gui_smoke_test.cpp` | adapted | Same, for the widget. |
| `test/support/isolated_settings.hpp` | verbatim | |
| `tools/check_upstream_drift.py` | ca-only | This drift check. |
| `tools/test_check_upstream_drift.py` | ca-only | Tests for the drift check on scratch trees (ctest `upstream_drift_selftest`). |
| `src/screens/ca_board/ca_board_core.cpp` | ca-only | ProjectBoard and BranchList parsing, counts, filters, request bodies. |
| `src/screens/ca_board/ca_board_core.hpp` | ca-only | |
| `src/screens/ca_board/ca_board_screen.cpp` | ca-only | The `ca-board` screen (lane S2): Board and Branches tabs. |
| `src/screens/ca_board/ca_board_screen.hpp` | ca-only | |
| `src/screens/ca_board/register.cpp` | ca-only | |
| `src/screens/ca_board/register.hpp` | ca-only | |
| `src/screens/ca_channels/ca_channels_core.cpp` | ca-only | Channel and post parsing, thread replies, paths and the create body. |
| `src/screens/ca_channels/ca_channels_core.hpp` | ca-only | |
| `src/screens/ca_channels/ca_channels_screen.cpp` | ca-only | The `ca-channels` screen (lane S2). |
| `src/screens/ca_channels/ca_channels_screen.hpp` | ca-only | |
| `src/screens/ca_channels/register.cpp` | ca-only | |
| `src/screens/ca_channels/register.hpp` | ca-only | |
| `src/screens/ca_schedule/ca_schedule_core.cpp` | ca-only | Scheduled goal, trigger and tick parsing, labels, create and install bodies. |
| `src/screens/ca_schedule/ca_schedule_core.hpp` | ca-only | |
| `src/screens/ca_schedule/ca_schedule_screen.cpp` | ca-only | The `ca-schedule` screen (lane S2). |
| `src/screens/ca_schedule/ca_schedule_screen.hpp` | ca-only | |
| `src/screens/ca_schedule/register.cpp` | ca-only | |
| `src/screens/ca_schedule/register.hpp` | ca-only | |
| `src/screens/ca_tasks/ca_reply.cpp` | ca-only | Failed-reply text (403 names the overseer) and JSON field reads, shared by the S2 screens. |
| `src/screens/ca_tasks/ca_reply.hpp` | ca-only | |
| `src/screens/ca_tasks/ca_tasks_core.cpp` | ca-only | Task and timeline parsing, stages, allowed actions, request bodies. |
| `src/screens/ca_tasks/ca_tasks_core.hpp` | ca-only | |
| `src/screens/ca_tasks/ca_tasks_screen.cpp` | ca-only | The `ca-tasks` screen (lane S2). |
| `src/screens/ca_tasks/ca_tasks_screen.hpp` | ca-only | |
| `src/screens/ca_tasks/ca_widgets.hpp` | ca-only | Banner, status pill and stat tile shared by the S2 screens. |
| `src/screens/ca_tasks/register.cpp` | ca-only | |
| `src/screens/ca_tasks/register.hpp` | ca-only | |
| `test/screens/ca_board/ca_board_core_test.cpp` | ca-only | |
| `test/screens/ca_board/ca_board_gui_smoke_test.cpp` | ca-only | |
| `test/screens/ca_channels/ca_channels_core_test.cpp` | ca-only | |
| `test/screens/ca_channels/ca_channels_gui_smoke_test.cpp` | ca-only | |
| `test/screens/ca_schedule/ca_schedule_core_test.cpp` | ca-only | |
| `test/screens/ca_schedule/ca_schedule_gui_smoke_test.cpp` | ca-only | |
| `test/screens/ca_tasks/ca_tasks_core_test.cpp` | ca-only | |
| `test/screens/ca_tasks/ca_tasks_gui_smoke_test.cpp` | ca-only | |
| `test/screens/ca_tasks/fake_control.hpp` | ca-only | Canned CA control on 127.0.0.1 port 0 for the S2 smoke tests; a reply can be held back. |
| `test/screens/ca_tasks/golden_output.hpp` | ca-only | Reads fixtures/golden outputs for the S2 core tests. |

## Not copied

RP's feature screens (atlas, extract, review, cast, research and the rest), `demo/`,
`web/`, `resources/`, `tools/static-analysis/`, `src/ui/data/`, `src/app/task_tray_widget.*`
(it needs RP's tasks screen), and the tests that drive RP screens or RP's control server
(`test/app/sandbox_e2e_test.cpp`, `test/app/screen_token_test.cpp` and their runners).

## Re-pinning

1. Pick the new RP commit and update the pin line above.
2. For each verbatim file, copy it again: `git -C $RP_REPO show <pin>:dashboard/<path> > <path>`.
3. For each adapted file, merge RP's change between the old and new pin by hand
   (`git -C $RP_REPO diff <old> <new> -- dashboard/<path>`).
4. Run `python3 tools/check_upstream_drift.py` and the ctest presets.
