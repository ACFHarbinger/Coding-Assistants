# Files copied from Rogue Play

The dashboard is Rogue Play's `dashboard/` (the shell and all its screens) joined with the
Agent-Assistants Agents screens. Every file under `dashboard/` is listed below with one class:

- **verbatim**: byte-identical to RP at the pin. Change it only by re-pinning.
- **adapted**: an RP file that only this tree changed; the note says what and why.
- **merged**: an RP file both trees changed; the note says what each side contributed.
- **ca-only**: absent from RP at the pin.

`tools/check_upstream_drift.py` checks this list (ctest `upstream_drift`). It requires a row for
every file at the top of `dashboard/` and under `src/`, `test/`, `cmake/` and `tools/`; other
top-level directories (build trees, editor caches) are not looked at.

Pinned RP commit: `3f5c24db3c3fdcdf866b19837a9f73037ed10fc3`

The pin moved from `bc8fe2c141b25e55d7570cf352880074c91ecbfc` when the two trees were joined; files RP changed since then and this tree
did not are verbatim at the new pin.

| Path | Class | Notes |
| --- | --- | --- |
| `.clang-tidy` | verbatim | |
| `.gitignore` | verbatim | |
| `BUILD.md` | adapted | Executable is `ca_dashboard`; the just recipes belong to the host repository. |
| `CMakeLists.txt` | merged | Project `ca_dashboard` and executable `ca_dashboard` (RP: `rogue_play_dashboard`); RP's targets and tests, plus `ca_control.cpp`, `ca_control_tests`, `agents_qt`, `dashboard_ca_gui_smoke`, the `upstream_drift` tests, `cmake/DashboardIcons.cmake`; the launcher test skips with code 77. |
| `CMakePresets.json` | verbatim | |
| `README.md` | merged | Rewritten for the union: two screen groups, one control server and port, data roots, build and re-pin notes. |
| `UPSTREAM.md` | ca-only | This list. |
| `cmake/DashboardIcons.cmake` | ca-only | Generates the icon qrc from the host repository's `game/art/ui` and leaves out what is not there. |
| `cmake/DashboardScreen.cmake` | verbatim | |
| `src/app/command_palette_dialog.cpp` | verbatim | |
| `src/app/command_palette_dialog.hpp` | verbatim | |
| `src/app/launcher_server_control.cpp` | verbatim | |
| `src/app/launcher_server_control.hpp` | verbatim | |
| `src/app/main.cpp` | merged | RP's `--video` and Extract hand-off plus CA app/org names, `--screenshot`, the dashboard root (`CA_HOME`, else `$ROGUE_PLAY_DATA/ca`), and the control URL from the form (default 8878) or `CA_CONTROL_URL` / `ROGUE_PLAY_CONTROL_URL`; art screens get `$ROGUE_PLAY_DATA`; drops RP's one-time `desk/` move. |
| `src/app/main_window.cpp` | merged | RP's screens, status pills, task tray and Extract hand-off, plus the Agents screens (`ca-*`) in the `Agents` group; health recognised through `ca::is_control_health`; screen context gets `$ROGUE_PLAY_DATA` as `data_root` and the dashboard root as `ca_data_root`; neutral title and brand. |
| `src/app/main_window.hpp` | adapted | RP's header plus `set_screen_data_root()`. |
| `src/app/server_launcher.cpp` | adapted | Sets `PYTHONPATH=.` exactly (an inherited value is dropped); passes `CA_HOME` (not `ROGUE_PLAY_DATA`) to the child; repo-root error text. The R1 options (`--cpu-job-cap`, `--session-kind`) are kept. |
| `src/app/server_launcher.hpp` | merged | Default port 8878; comment describes the control server and its attach rule. |
| `src/app/shortcut_help_dialog.cpp` | verbatim | |
| `src/app/shortcut_help_dialog.hpp` | verbatim | |
| `src/app/single_instance.cpp` | adapted | Socket prefix `ca-dashboard-` so it never collides with an RP dashboard. |
| `src/app/single_instance.hpp` | verbatim | |
| `src/app/task_tray_widget.cpp` | verbatim | |
| `src/app/task_tray_widget.hpp` | verbatim | |
| `src/core/agent_colors.cpp` | verbatim | |
| `src/core/agent_colors.hpp` | verbatim | |
| `src/core/auth.cpp` | adapted | Reads the control server's store `<root>/control/accounts.json` (lane P2) and the `CA_DASHBOARD_TOKEN` override, not RP's `accounts/accounts.json` or `ROGUE_PLAY_DASHBOARD_TOKEN`: the merged control server has one store. |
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
| `src/core/nav_registry.cpp` | merged | RP's four groups and descriptors plus the `Agents` group (`ca-home`) and the Server descriptor; `agents` alias opens `ca-home`; `home` stays `overview`. |
| `src/core/nav_registry.hpp` | adapted | Alias comment. |
| `src/core/screen.h` | adapted | `ScreenContext::ca_data_root` (the dashboard's own root); `data_root` stays `$ROGUE_PLAY_DATA` for the art screens. |
| `src/core/server_config.cpp` | merged | RP's R1 host rules and launch options; repo marker `control/src/agents/routes/__init__.py` and `CA_REPO`; the probe attaches only to a JSON `/health` with `"service": "ca-control"` and stops reading at the end of the body (Content-Length or chunked). |
| `src/core/server_config.hpp` | merged | RP's R1 options (`cpu_job_cap`, `session_kind`, any valid host) with default port 8878 and the CA repo marker; comments. |
| `src/core/settings_store.cpp` | verbatim | |
| `src/core/settings_store.hpp` | verbatim | |
| `src/core/status_bar_model.cpp` | verbatim | |
| `src/core/status_bar_model.hpp` | verbatim | |
| `src/core/theme.cpp` | merged | RP's theme plus `QCheckBox` and `QCheckBox::indicator` rules (without them an unchecked box is invisible on Velvet and Obsidian). |
| `src/core/theme.hpp` | verbatim | |
| `src/core/url_policy.cpp` | merged | RP's R1 URL policy (any valid host); default control URL is port 8878; `CA_CONTROL_URL` is read before `ROGUE_PLAY_CONTROL_URL`. |
| `src/core/url_policy.hpp` | merged | Default control URL and port 8878 (RP: 8877); comments. |
| `src/net/api_client.cpp` | verbatim | |
| `src/net/api_client.hpp` | adapted | Comment names the default control URL, port 8878. |
| `src/net/api_link.hpp` | verbatim | |
| `src/screens/CMakeLists.txt` | merged | RP's screens, then the Agents screens (`agents`, `ca_*`) and their shell links; the icon qrc is generated by `cmake/DashboardIcons.cmake`. |
| `src/screens/agents/ca_home_core.cpp` | ca-only | Planned Agents screens and `/health` description. |
| `src/screens/agents/ca_home_core.hpp` | ca-only |  |
| `src/screens/agents/ca_home_screen.cpp` | ca-only | The `ca-home` placeholder screen. |
| `src/screens/agents/ca_home_screen.hpp` | ca-only |  |
| `src/screens/agents/register.cpp` | ca-only |  |
| `src/screens/agents/register.hpp` | ca-only |  |
| `src/screens/atlas/CMakeLists.txt` | adapted | Finds the host repository holding `game/data` (`-DRP_ATLAS_REPO_ROOT`, `$ROGUE_PLAY_HOST_ROOT`, or a parent directory) instead of assuming it is the parent of `dashboard/`; the tests that read it skip (77) when it is missing. |
| `src/screens/atlas/buildings/README.md` | verbatim | |
| `src/screens/atlas/buildings/atlas_building_mesh.cpp` | verbatim | |
| `src/screens/atlas/buildings/atlas_building_mesh.hpp` | verbatim | |
| `src/screens/atlas/buildings/atlas_building_model.cpp` | verbatim | |
| `src/screens/atlas/buildings/atlas_building_model.hpp` | verbatim | |
| `src/screens/atlas/buildings/atlas_building_viewer.cpp` | verbatim | |
| `src/screens/atlas/buildings/atlas_building_viewer.hpp` | verbatim | |
| `src/screens/atlas/buildings/atlas_buildings.qrc` | verbatim | |
| `src/screens/atlas/buildings/qml/AtlasBuildingViewer3D.qml` | verbatim | |
| `src/screens/atlas/common/atlas_json.hpp` | verbatim | |
| `src/screens/atlas/graph/atlas_graph_model.cpp` | verbatim | |
| `src/screens/atlas/graph/atlas_graph_model.hpp` | verbatim | |
| `src/screens/atlas/graph/atlas_graph_path.cpp` | verbatim | |
| `src/screens/atlas/graph/atlas_graph_path.hpp` | verbatim | |
| `src/screens/atlas/graph/atlas_graph_widget.cpp` | verbatim | |
| `src/screens/atlas/graph/atlas_graph_widget.hpp` | verbatim | |
| `src/screens/atlas/graph3d/atlas_graph_3d.qrc` | verbatim | |
| `src/screens/atlas/graph3d/atlas_graph_3d_geometry.cpp` | verbatim | |
| `src/screens/atlas/graph3d/atlas_graph_3d_geometry.hpp` | verbatim | |
| `src/screens/atlas/graph3d/atlas_graph_3d_model.cpp` | verbatim | |
| `src/screens/atlas/graph3d/atlas_graph_3d_model.hpp` | verbatim | |
| `src/screens/atlas/graph3d/atlas_graph_3d_window.cpp` | verbatim | |
| `src/screens/atlas/graph3d/atlas_graph_3d_window.hpp` | verbatim | |
| `src/screens/atlas/graph3d/qml/AtlasGraph3D.qml` | verbatim | |
| `src/screens/atlas/map/atlas_change_highlight.cpp` | verbatim | |
| `src/screens/atlas/map/atlas_change_highlight.hpp` | verbatim | |
| `src/screens/atlas/map/atlas_map_widget.cpp` | verbatim | |
| `src/screens/atlas/map/atlas_map_widget.hpp` | verbatim | |
| `src/screens/atlas/map/atlas_model.cpp` | verbatim | |
| `src/screens/atlas/map/atlas_model.hpp` | verbatim | |
| `src/screens/atlas/scene/scene_models.cpp` | verbatim | |
| `src/screens/atlas/scene/scene_models.hpp` | verbatim | |
| `src/screens/atlas/scene/scene_nav_model.cpp` | verbatim | |
| `src/screens/atlas/scene/scene_nav_model.hpp` | verbatim | |
| `src/screens/atlas/scene/scene_placement.cpp` | verbatim | |
| `src/screens/atlas/scene/scene_placement.hpp` | verbatim | |
| `src/screens/atlas/scene/scene_viewport.cpp` | verbatim | |
| `src/screens/atlas/scene/scene_viewport.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_cast_export.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_cast_export.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_cast_export_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_cast_export_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_changes_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_changes_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_changes_panel.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_changes_panel.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_char_sheet_export.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_char_sheet_export.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_char_sheet_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_char_sheet_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_commit_diff_dialog.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_commit_diff_dialog.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_commit_diff_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_commit_diff_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_completeness_card.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_completeness_card.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_completeness_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_completeness_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_concordance_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_concordance_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_connection_panel.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_connection_panel.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_decisions_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_decisions_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_decisions_panel.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_decisions_panel.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_docs_health_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_docs_health_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_docs_health_panel.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_docs_health_panel.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_index_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_index_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_mentions_section.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_mentions_section.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_open_questions_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_open_questions_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_open_questions_panel.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_open_questions_panel.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_retired_names_model.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_retired_names_model.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_retired_names_panel.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_retired_names_panel.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_saved_views.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_saved_views.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_saved_views_panel.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_saved_views_panel.hpp` | verbatim | |
| `src/screens/atlas/shell/atlas_screen.cpp` | verbatim | |
| `src/screens/atlas/shell/atlas_screen.hpp` | verbatim | |
| `src/screens/atlas/shell/register.cpp` | verbatim | |
| `src/screens/atlas/shell/register.hpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_poster_export.cpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_poster_export.hpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_poster_model.cpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_poster_model.hpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_tiles_model.cpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_tiles_model.hpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_tiles_widget.cpp` | verbatim | |
| `src/screens/atlas/tiles/atlas_tiles_widget.hpp` | verbatim | |
| `src/screens/bench_review/bench_review_model.cpp` | verbatim | |
| `src/screens/bench_review/bench_review_model.hpp` | verbatim | |
| `src/screens/bench_review/bench_review_screen.cpp` | verbatim | |
| `src/screens/bench_review/bench_review_screen.hpp` | verbatim | |
| `src/screens/bench_review/register.cpp` | verbatim | |
| `src/screens/bench_review/register.hpp` | verbatim | |
| `src/screens/blind/README.md` | verbatim | |
| `src/screens/blind/best_of_four_model.cpp` | verbatim | |
| `src/screens/blind/best_of_four_model.hpp` | verbatim | |
| `src/screens/blind/best_of_four_widget.cpp` | verbatim | |
| `src/screens/blind/best_of_four_widget.hpp` | verbatim | |
| `src/screens/blind/blind_model.cpp` | verbatim | |
| `src/screens/blind/blind_model.hpp` | verbatim | |
| `src/screens/blind/blind_screen.cpp` | verbatim | |
| `src/screens/blind/blind_screen.hpp` | verbatim | |
| `src/screens/blind/register.cpp` | verbatim | |
| `src/screens/blind/register.hpp` | verbatim | |
| `src/screens/bus/bus_model.cpp` | verbatim | |
| `src/screens/bus/bus_model.hpp` | verbatim | |
| `src/screens/bus/bus_row_style.cpp` | verbatim | |
| `src/screens/bus/bus_row_style.hpp` | verbatim | |
| `src/screens/bus/bus_screen.cpp` | verbatim | |
| `src/screens/bus/bus_screen.hpp` | verbatim | |
| `src/screens/bus/kanban_board.cpp` | verbatim | |
| `src/screens/bus/kanban_board.hpp` | verbatim | |
| `src/screens/bus/kanban_model.cpp` | verbatim | |
| `src/screens/bus/kanban_model.hpp` | verbatim | |
| `src/screens/bus/register.cpp` | verbatim | |
| `src/screens/bus/register.hpp` | verbatim | |
| `src/screens/ca_board/ca_board_core.cpp` | ca-only | ProjectBoard and BranchList parsing, counts, filters, request bodies. |
| `src/screens/ca_board/ca_board_core.hpp` | ca-only |  |
| `src/screens/ca_board/ca_board_screen.cpp` | ca-only | The `ca-board` screen (lane S2): Board and Branches tabs. |
| `src/screens/ca_board/ca_board_screen.hpp` | ca-only |  |
| `src/screens/ca_board/register.cpp` | ca-only |  |
| `src/screens/ca_board/register.hpp` | ca-only |  |
| `src/screens/ca_channels/ca_channels_core.cpp` | ca-only | Channel and post parsing, thread replies, paths and the create body. |
| `src/screens/ca_channels/ca_channels_core.hpp` | ca-only |  |
| `src/screens/ca_channels/ca_channels_screen.cpp` | ca-only | The `ca-channels` screen (lane S2). |
| `src/screens/ca_channels/ca_channels_screen.hpp` | ca-only |  |
| `src/screens/ca_channels/register.cpp` | ca-only |  |
| `src/screens/ca_channels/register.hpp` | ca-only |  |
| `src/screens/ca_chat/ca_chat_core.cpp` | ca-only | Lane S1: channel filtering, dedupe, unread counts, chat request bodies. |
| `src/screens/ca_chat/ca_chat_core.hpp` | ca-only |  |
| `src/screens/ca_chat/ca_chat_screen.cpp` | ca-only | Lane S1: the `ca-chat` screen. |
| `src/screens/ca_chat/ca_chat_screen.hpp` | ca-only |  |
| `src/screens/ca_chat/register.cpp` | ca-only |  |
| `src/screens/ca_chat/register.hpp` | ca-only |  |
| `src/screens/ca_journal/ca_journal_core.cpp` | ca-only | Lane S1: audit event parsing and review rules, journal append body. |
| `src/screens/ca_journal/ca_journal_core.hpp` | ca-only |  |
| `src/screens/ca_journal/ca_journal_screen.cpp` | ca-only | Lane S1: the `ca-journal` screen. |
| `src/screens/ca_journal/ca_journal_screen.hpp` | ca-only |  |
| `src/screens/ca_journal/register.cpp` | ca-only |  |
| `src/screens/ca_journal/register.hpp` | ca-only |  |
| `src/screens/ca_memory/ca_memory_core.cpp` | ca-only | Lane S1: memory parsing, search paths, graph layout. |
| `src/screens/ca_memory/ca_memory_core.hpp` | ca-only |  |
| `src/screens/ca_memory/ca_memory_screen.cpp` | ca-only | Lane S1: the `ca-memory` screen. |
| `src/screens/ca_memory/ca_memory_screen.hpp` | ca-only |  |
| `src/screens/ca_memory/memory_graph_view.cpp` | ca-only | Lane S1: the QGraphicsView memory graph. |
| `src/screens/ca_memory/memory_graph_view.hpp` | ca-only |  |
| `src/screens/ca_memory/register.cpp` | ca-only |  |
| `src/screens/ca_memory/register.hpp` | ca-only |  |
| `src/screens/ca_ops/ca_ops_core.cpp` | ca-only | Lane S2: `ca-ops` parsers, tones, bodies and paths (System, Usage, Tools, Wakes, Scorecard). |
| `src/screens/ca_ops/ca_ops_core.hpp` | ca-only |  |
| `src/screens/ca_ops/ca_ops_scorecard.cpp` | ca-only | Scorecard tab. |
| `src/screens/ca_ops/ca_ops_screen.cpp` | ca-only | The `ca-ops` screen and its tab switching. |
| `src/screens/ca_ops/ca_ops_screen.hpp` | ca-only |  |
| `src/screens/ca_ops/ca_ops_system.cpp` | ca-only | Tab base and System tab. |
| `src/screens/ca_ops/ca_ops_tabs.hpp` | ca-only |  |
| `src/screens/ca_ops/ca_ops_tools.cpp` | ca-only | Tools tab (creative tools, external MCP, MCP client). |
| `src/screens/ca_ops/ca_ops_usage.cpp` | ca-only | Usage tab (budgets, quotas, health). |
| `src/screens/ca_ops/ca_ops_wakes.cpp` | ca-only | Wakes tab. |
| `src/screens/ca_ops/register.cpp` | ca-only |  |
| `src/screens/ca_ops/register.hpp` | ca-only |  |
| `src/screens/ca_orchestrate/ca_orchestrate_approvals.cpp` | ca-only | OS tool proposals (port of `osToolProposal.ts`), gated tasks and wakes, oversight roles. |
| `src/screens/ca_orchestrate/ca_orchestrate_approvals.hpp` | ca-only |  |
| `src/screens/ca_orchestrate/ca_orchestrate_core.cpp` | ca-only | Run form and body, `/ca/events` cursor, run session, harness and llama.cpp parsing. |
| `src/screens/ca_orchestrate/ca_orchestrate_core.hpp` | ca-only |  |
| `src/screens/ca_orchestrate/ca_orchestrate_dialogs.cpp` | ca-only | TaskTab, ApprovalPanel and OsToolApprovalModal as non-modal dialogs. |
| `src/screens/ca_orchestrate/ca_orchestrate_dialogs.hpp` | ca-only |  |
| `src/screens/ca_orchestrate/ca_orchestrate_remote.cpp` | ca-only | Listener, endpoint link/health and Telegram/Discord remote routes and parsing. |
| `src/screens/ca_orchestrate/ca_orchestrate_remote.hpp` | ca-only |  |
| `src/screens/ca_orchestrate/ca_orchestrate_screen.cpp` | ca-only | The `ca-orchestrate` screen (lane S3): React Orchestrate -> Setup & Config and Remote. |
| `src/screens/ca_orchestrate/ca_orchestrate_screen.hpp` | ca-only |  |
| `src/screens/ca_orchestrate/register.cpp` | ca-only |  |
| `src/screens/ca_orchestrate/register.hpp` | ca-only |  |
| `src/screens/ca_overview/ca_api_transport.hpp` | ca-only | Lane S2: the CA screens' transport over `ApiClient`. |
| `src/screens/ca_overview/ca_common.cpp` | ca-only | Lane S2: shared reply, JSON and number helpers. |
| `src/screens/ca_overview/ca_common.hpp` | ca-only |  |
| `src/screens/ca_overview/ca_overview_core.cpp` | ca-only | Lane S2: `ca-overview` parsers and view model. |
| `src/screens/ca_overview/ca_overview_core.hpp` | ca-only |  |
| `src/screens/ca_overview/ca_overview_screen.cpp` | ca-only | The `ca-overview` screen (overview, timeline, activity). |
| `src/screens/ca_overview/ca_overview_screen.hpp` | ca-only |  |
| `src/screens/ca_overview/ca_tone.hpp` | ca-only | Tone to theme colour. |
| `src/screens/ca_overview/ca_widgets.hpp` | ca-only | Shared card and table builders. |
| `src/screens/ca_overview/register.cpp` | ca-only |  |
| `src/screens/ca_overview/register.hpp` | ca-only |  |
| `src/screens/ca_schedule/ca_schedule_core.cpp` | ca-only | Scheduled goal, trigger and tick parsing, labels, create and install bodies. |
| `src/screens/ca_schedule/ca_schedule_core.hpp` | ca-only |  |
| `src/screens/ca_schedule/ca_schedule_screen.cpp` | ca-only | The `ca-schedule` screen (lane S2). |
| `src/screens/ca_schedule/ca_schedule_screen.hpp` | ca-only |  |
| `src/screens/ca_schedule/register.cpp` | ca-only |  |
| `src/screens/ca_schedule/register.hpp` | ca-only |  |
| `src/screens/ca_settings/ca_settings_agents.cpp` | ca-only | Agents & harnesses tab. |
| `src/screens/ca_settings/ca_settings_base.cpp` | ca-only | Tab base; General, Workspace, Memory and Diagnostics tabs. |
| `src/screens/ca_settings/ca_settings_core.cpp` | ca-only | Lane S3: `ca-settings` parsers, request bodies, React checks and texts (11 tabs). |
| `src/screens/ca_settings/ca_settings_core.hpp` | ca-only |  |
| `src/screens/ca_settings/ca_settings_credentials.cpp` | ca-only | Credentials tab (write-only values). |
| `src/screens/ca_settings/ca_settings_danger.cpp` | ca-only | Danger zone (typed confirmation). |
| `src/screens/ca_settings/ca_settings_mcp.cpp` | ca-only | Creative Tools and External MCP tabs. |
| `src/screens/ca_settings/ca_settings_orchestration.cpp` | ca-only | Orchestration tab. |
| `src/screens/ca_settings/ca_settings_screen.cpp` | ca-only | The `ca-settings` screen: header, scope, tab list, audit drawer. |
| `src/screens/ca_settings/ca_settings_screen.hpp` | ca-only |  |
| `src/screens/ca_settings/ca_settings_sync.cpp` | ca-only | Sync tab. |
| `src/screens/ca_settings/ca_settings_tabs.hpp` | ca-only |  |
| `src/screens/ca_settings/ca_settings_widgets.hpp` | ca-only | Theme pills, segments and field rows for the settings tabs. |
| `src/screens/ca_settings/register.cpp` | ca-only |  |
| `src/screens/ca_settings/register.hpp` | ca-only |  |
| `src/screens/ca_tasks/ca_reply.cpp` | ca-only | Failed-reply text (403 names the overseer) and JSON field reads, shared by the S2 screens. |
| `src/screens/ca_tasks/ca_reply.hpp` | ca-only |  |
| `src/screens/ca_tasks/ca_tasks_core.cpp` | ca-only | Task and timeline parsing, stages, allowed actions, request bodies. |
| `src/screens/ca_tasks/ca_tasks_core.hpp` | ca-only |  |
| `src/screens/ca_tasks/ca_tasks_screen.cpp` | ca-only | The `ca-tasks` screen (lane S2). |
| `src/screens/ca_tasks/ca_tasks_screen.hpp` | ca-only |  |
| `src/screens/ca_tasks/ca_widgets.hpp` | ca-only | Banner, status pill and stat tile shared by the S2 screens. |
| `src/screens/ca_tasks/register.cpp` | ca-only |  |
| `src/screens/ca_tasks/register.hpp` | ca-only |  |
| `src/screens/ca_terminals/browser_pane.cpp` | ca-only | The grid's browser pane as a QWebEngineView (port of `src-tauri/src/browser_pane.rs`). |
| `src/screens/ca_terminals/browser_pane.hpp` | ca-only |  |
| `src/screens/ca_terminals/browser_policy.cpp` | ca-only | Browser pane URL rules (port of `browser_pane.rs`: public https only), injectable. |
| `src/screens/ca_terminals/browser_policy.hpp` | ca-only |  |
| `src/screens/ca_terminals/ca_terminals_screen.cpp` | ca-only | The `ca-terminals` screen (lane S4): React Orchestrate -> Terminal Grid. |
| `src/screens/ca_terminals/ca_terminals_screen.hpp` | ca-only |  |
| `src/screens/ca_terminals/grid_layout.cpp` | ca-only | Port of React `layoutTree.ts`, `gridConstants.ts` and `browserUrl.ts`. |
| `src/screens/ca_terminals/grid_layout.hpp` | ca-only |  |
| `src/screens/ca_terminals/grid_panes.cpp` | ca-only | Grid canvas: panes placed from the layout tree, splitters, drag to move or swap. |
| `src/screens/ca_terminals/grid_panes.hpp` | ca-only |  |
| `src/screens/ca_terminals/pty_hub.cpp` | ca-only | QSocketNotifier and exit polling over `pty_session`. |
| `src/screens/ca_terminals/pty_hub.hpp` | ca-only |  |
| `src/screens/ca_terminals/pty_session.cpp` | ca-only | Qt-free PTY sessions (port of `src-tauri/src/pty.rs`): openpty/fork, resize, kill, exit status. |
| `src/screens/ca_terminals/pty_session.hpp` | ca-only |  |
| `src/screens/ca_terminals/register.cpp` | ca-only |  |
| `src/screens/ca_terminals/register.hpp` | ca-only |  |
| `src/screens/ca_terminals/terminal_grid_model.cpp` | ca-only | Grid state and the CA control calls (relaunch, presence, layouts, llama.cpp). |
| `src/screens/ca_terminals/terminal_grid_model.hpp` | ca-only |  |
| `src/screens/ca_terminals/terminal_screen.cpp` | ca-only | libvterm (MIT) screen wrapper: cells, scrollback, keys. |
| `src/screens/ca_terminals/terminal_screen.hpp` | ca-only |  |
| `src/screens/ca_terminals/terminal_view.cpp` | ca-only | Paints a terminal pane with QPainter; keys to the PTY. |
| `src/screens/ca_terminals/terminal_view.hpp` | ca-only |  |
| `src/screens/ca_terminals/web_harness.cpp` | ca-only | Official `dsh` web-app start/stop bodies and session parse (`/ca/harness/web/*`). |
| `src/screens/ca_terminals/web_harness.hpp` | ca-only |  |
| `src/screens/ca_topology/ca_topology_screen.cpp` | ca-only | The `ca-topology` screen (lane S5): the React Orion 3D collaboration view. |
| `src/screens/ca_topology/ca_topology_screen.hpp` | ca-only |  |
| `src/screens/ca_topology/register.cpp` | ca-only |  |
| `src/screens/ca_topology/register.hpp` | ca-only |  |
| `src/screens/ca_topology/topology_canvas.cpp` | ca-only | One QPainter routine; a QOpenGLWidget host when the platform renders it, else a QWidget host. |
| `src/screens/ca_topology/topology_canvas.hpp` | ca-only |  |
| `src/screens/ca_topology/topology_core.cpp` | ca-only | Qt-free graph, ring layout, camera and picking. |
| `src/screens/ca_topology/topology_core.hpp` | ca-only |  |
| `src/screens/cast/cast_bar_chart.cpp` | verbatim | |
| `src/screens/cast/cast_characters_view.cpp` | verbatim | |
| `src/screens/cast/cast_characters_view.hpp` | verbatim | |
| `src/screens/cast/cast_chart.cpp` | verbatim | |
| `src/screens/cast/cast_chart.hpp` | verbatim | |
| `src/screens/cast/cast_charts.hpp` | verbatim | |
| `src/screens/cast/cast_designer_view.cpp` | verbatim | |
| `src/screens/cast/cast_designer_view.hpp` | verbatim | |
| `src/screens/cast/cast_detail_parse.cpp` | verbatim | |
| `src/screens/cast/cast_fetch.cpp` | verbatim | |
| `src/screens/cast/cast_health_view.cpp` | verbatim | |
| `src/screens/cast/cast_health_view.hpp` | verbatim | |
| `src/screens/cast/cast_lookalikes_view.cpp` | verbatim | |
| `src/screens/cast/cast_lookalikes_view.hpp` | verbatim | |
| `src/screens/cast/cast_matrix_chart.cpp` | verbatim | |
| `src/screens/cast/cast_model.cpp` | verbatim | |
| `src/screens/cast/cast_model.hpp` | verbatim | |
| `src/screens/cast/cast_overview_view.cpp` | verbatim | |
| `src/screens/cast/cast_overview_view.hpp` | verbatim | |
| `src/screens/cast/cast_parse_common.hpp` | verbatim | |
| `src/screens/cast/cast_profile_panel.cpp` | verbatim | |
| `src/screens/cast/cast_profile_panel.hpp` | verbatim | |
| `src/screens/cast/cast_relations_view.cpp` | verbatim | |
| `src/screens/cast/cast_relations_view.hpp` | verbatim | |
| `src/screens/cast/cast_reply.cpp` | verbatim | |
| `src/screens/cast/cast_reply.hpp` | verbatim | |
| `src/screens/cast/cast_scatter_chart.cpp` | verbatim | |
| `src/screens/cast/cast_screen.cpp` | verbatim | |
| `src/screens/cast/cast_screen.hpp` | verbatim | |
| `src/screens/cast/cast_squads_view.cpp` | verbatim | |
| `src/screens/cast/cast_squads_view.hpp` | verbatim | |
| `src/screens/cast/cast_theme.cpp` | verbatim | |
| `src/screens/cast/cast_theme.hpp` | verbatim | |
| `src/screens/cast/cast_types.hpp` | verbatim | |
| `src/screens/cast/cast_view_base.hpp` | verbatim | |
| `src/screens/cast/cast_widgets.cpp` | verbatim | |
| `src/screens/cast/cast_widgets.hpp` | verbatim | |
| `src/screens/cast/register.cpp` | verbatim | |
| `src/screens/cast/register.hpp` | verbatim | |
| `src/screens/crawl/README.md` | verbatim | |
| `src/screens/crawl/crawl_model.cpp` | verbatim | |
| `src/screens/crawl/crawl_model.hpp` | verbatim | |
| `src/screens/crawl/crawl_screen.cpp` | verbatim | |
| `src/screens/crawl/crawl_screen.hpp` | verbatim | |
| `src/screens/crawl/register.cpp` | verbatim | |
| `src/screens/crawl/register.hpp` | verbatim | |
| `src/screens/credit/credit_panel.cpp` | ca-only | Absent at the pin. Imported verbatim from RP `393ef3e9c` for API-1; CA supplies the RP connection. |
| `src/screens/credit/credit_panel.hpp` | ca-only | Absent at the pin. Imported verbatim from RP `393ef3e9c` alongside its implementation. |
| `src/screens/curate/README.md` | verbatim | |
| `src/screens/curate/curate_model.cpp` | verbatim | |
| `src/screens/curate/curate_model.hpp` | verbatim | |
| `src/screens/curate/curate_screen.cpp` | verbatim | |
| `src/screens/curate/curate_screen.hpp` | verbatim | |
| `src/screens/curate/register.cpp` | verbatim | |
| `src/screens/curate/register.hpp` | verbatim | |
| `src/screens/dataset/README.md` | verbatim | |
| `src/screens/dataset/dataset_model.cpp` | verbatim | |
| `src/screens/dataset/dataset_model.hpp` | verbatim | |
| `src/screens/dataset/dataset_screen.cpp` | verbatim | |
| `src/screens/dataset/dataset_screen.hpp` | verbatim | |
| `src/screens/dataset/register.cpp` | verbatim | |
| `src/screens/dataset/register.hpp` | verbatim | |
| `src/screens/drafts/README.md` | adapted | Control port is 8878 (RP: 8877). |
| `src/screens/drafts/drafts_model.cpp` | verbatim | |
| `src/screens/drafts/drafts_model.hpp` | verbatim | |
| `src/screens/drafts/drafts_screen.cpp` | verbatim | |
| `src/screens/drafts/drafts_screen.hpp` | verbatim | |
| `src/screens/economy/README.md` | verbatim | |
| `src/screens/economy/economy_model.cpp` | verbatim | |
| `src/screens/economy/economy_model.hpp` | verbatim | |
| `src/screens/economy/economy_screen.cpp` | verbatim | |
| `src/screens/economy/economy_screen.hpp` | verbatim | |
| `src/screens/economy/register.cpp` | verbatim | |
| `src/screens/economy/register.hpp` | verbatim | |
| `src/screens/editor/README.md` | verbatim | |
| `src/screens/editor/editor_model.cpp` | verbatim | |
| `src/screens/editor/editor_model.hpp` | verbatim | |
| `src/screens/editor/editor_screen.cpp` | verbatim | |
| `src/screens/editor/editor_screen.hpp` | verbatim | |
| `src/screens/editor/register.cpp` | verbatim | |
| `src/screens/editor/register.hpp` | verbatim | |
| `src/screens/extract/CMakeLists.txt` | verbatim | |
| `src/screens/extract/README.md` | adapted | Control port is 8878 (RP: 8877). |
| `src/screens/extract/export/export_model.cpp` | verbatim | |
| `src/screens/extract/export/export_model.hpp` | verbatim | |
| `src/screens/extract/export/export_panel.cpp` | verbatim | |
| `src/screens/extract/export/export_panel.hpp` | verbatim | |
| `src/screens/extract/export/frame_picker_dialog.cpp` | verbatim | |
| `src/screens/extract/export/frame_picker_dialog.hpp` | verbatim | |
| `src/screens/extract/extract_screen.cpp` | verbatim | |
| `src/screens/extract/extract_screen.hpp` | verbatim | |
| `src/screens/extract/extract_screen_session.cpp` | verbatim | |
| `src/screens/extract/extract_screen_session.hpp` | verbatim | |
| `src/screens/extract/folder/folder_media_grid.cpp` | verbatim | |
| `src/screens/extract/folder/folder_media_grid.hpp` | verbatim | |
| `src/screens/extract/folder/folder_thumb_cache.cpp` | verbatim | |
| `src/screens/extract/folder/folder_thumb_cache.hpp` | verbatim | |
| `src/screens/extract/gallery/gallery_model.cpp` | verbatim | |
| `src/screens/extract/gallery/gallery_model.hpp` | verbatim | |
| `src/screens/extract/gallery/gallery_panel.cpp` | verbatim | |
| `src/screens/extract/gallery/gallery_panel.hpp` | verbatim | |
| `src/screens/extract/gallery/lightbox_dialog.cpp` | verbatim | |
| `src/screens/extract/gallery/lightbox_dialog.hpp` | verbatim | |
| `src/screens/extract/image_cutter/image_cutter_model.cpp` | verbatim | |
| `src/screens/extract/image_cutter/image_cutter_model.hpp` | verbatim | |
| `src/screens/extract/image_cutter/image_cutter_panel.cpp` | verbatim | |
| `src/screens/extract/image_cutter/image_cutter_panel.hpp` | verbatim | |
| `src/screens/extract/options/options_model.cpp` | verbatim | |
| `src/screens/extract/options/options_model.hpp` | verbatim | |
| `src/screens/extract/options/options_panel.cpp` | verbatim | |
| `src/screens/extract/options/options_panel.hpp` | verbatim | |
| `src/screens/extract/player/README.md` | verbatim | |
| `src/screens/extract/player/extract_player_widget.cpp` | verbatim | |
| `src/screens/extract/player/extract_player_widget.hpp` | verbatim | |
| `src/screens/extract/player/mpv_capi.hpp` | verbatim | |
| `src/screens/extract/player/mpv_engine.cpp` | verbatim | |
| `src/screens/extract/player/mpv_engine.hpp` | verbatim | |
| `src/screens/extract/player/mpv_loader.cpp` | verbatim | |
| `src/screens/extract/player/mpv_loader.hpp` | verbatim | |
| `src/screens/extract/player/mpv_widget.cpp` | verbatim | |
| `src/screens/extract/player/mpv_widget.hpp` | verbatim | |
| `src/screens/extract/player/player_session.cpp` | verbatim | |
| `src/screens/extract/player/player_session.hpp` | verbatim | |
| `src/screens/extract/player/scrub_bar_widget.cpp` | verbatim | |
| `src/screens/extract/player/scrub_bar_widget.hpp` | verbatim | |
| `src/screens/extract/player/shortcuts.cpp` | verbatim | |
| `src/screens/extract/player/shortcuts.hpp` | verbatim | |
| `src/screens/extract/player/time_format.cpp` | verbatim | |
| `src/screens/extract/player/time_format.hpp` | verbatim | |
| `src/screens/extract/player/time_input_widget.cpp` | verbatim | |
| `src/screens/extract/player/time_input_widget.hpp` | verbatim | |
| `src/screens/extract/player/video_tabs_widget.cpp` | verbatim | |
| `src/screens/extract/player/video_tabs_widget.hpp` | verbatim | |
| `src/screens/extract/queue/queue_model.cpp` | verbatim | |
| `src/screens/extract/queue/queue_model.hpp` | verbatim | |
| `src/screens/extract/queue/queue_panel.cpp` | verbatim | |
| `src/screens/extract/queue/queue_panel.hpp` | verbatim | |
| `src/screens/extract/recents/recents_model.cpp` | verbatim | |
| `src/screens/extract/recents/recents_model.hpp` | verbatim | |
| `src/screens/extract/recents/recents_panel.cpp` | verbatim | |
| `src/screens/extract/recents/recents_panel.hpp` | verbatim | |
| `src/screens/gallery/README.md` | verbatim | |
| `src/screens/gallery/gallery_core_model.cpp` | verbatim | |
| `src/screens/gallery/gallery_core_model.hpp` | verbatim | |
| `src/screens/gallery/gallery_screen.cpp` | verbatim | |
| `src/screens/gallery/gallery_screen.hpp` | verbatim | |
| `src/screens/gallery/register.cpp` | verbatim | |
| `src/screens/gallery/register.hpp` | verbatim | |
| `src/screens/hpo/hpo_model.cpp` | verbatim | |
| `src/screens/hpo/hpo_model.hpp` | verbatim | |
| `src/screens/hpo/hpo_screen.cpp` | verbatim | |
| `src/screens/hpo/hpo_screen.hpp` | verbatim | |
| `src/screens/hpo/register.cpp` | verbatim | |
| `src/screens/hpo/register.hpp` | verbatim | |
| `src/screens/inspect/README.md` | verbatim | |
| `src/screens/inspect/inspect_model.cpp` | verbatim | |
| `src/screens/inspect/inspect_model.hpp` | verbatim | |
| `src/screens/inspect/inspect_screen.cpp` | verbatim | |
| `src/screens/inspect/inspect_screen.hpp` | verbatim | |
| `src/screens/inspect/register.cpp` | verbatim | |
| `src/screens/inspect/register.hpp` | verbatim | |
| `src/screens/jobs/README.md` | verbatim | |
| `src/screens/jobs/jobs_model.cpp` | verbatim | |
| `src/screens/jobs/jobs_model.hpp` | verbatim | |
| `src/screens/jobs/jobs_screen.cpp` | verbatim | |
| `src/screens/jobs/jobs_screen.hpp` | verbatim | |
| `src/screens/jobs/register.cpp` | verbatim | |
| `src/screens/jobs/register.hpp` | verbatim | |
| `src/screens/library/README.md` | verbatim | |
| `src/screens/library/library_model.cpp` | verbatim | |
| `src/screens/library/library_model.hpp` | verbatim | |
| `src/screens/library/library_screen.cpp` | verbatim | |
| `src/screens/library/library_screen.hpp` | verbatim | |
| `src/screens/library/register.cpp` | verbatim | |
| `src/screens/library/register.hpp` | verbatim | |
| `src/screens/media/README.md` | verbatim | |
| `src/screens/media/media_core_model.cpp` | verbatim | |
| `src/screens/media/media_core_model.hpp` | verbatim | |
| `src/screens/media/media_screen.cpp` | verbatim | |
| `src/screens/media/media_screen.hpp` | verbatim | |
| `src/screens/media/register.cpp` | verbatim | |
| `src/screens/media/register.hpp` | verbatim | |
| `src/screens/overview/README.md` | verbatim | |
| `src/screens/overview/overview_model.cpp` | verbatim | |
| `src/screens/overview/overview_model.hpp` | verbatim | |
| `src/screens/overview/overview_screen.cpp` | verbatim | |
| `src/screens/overview/overview_screen.hpp` | verbatim | |
| `src/screens/overview/register.cpp` | verbatim | |
| `src/screens/overview/register.hpp` | verbatim | |
| `src/screens/playtests/compare_view.cpp` | verbatim | |
| `src/screens/playtests/compare_view.hpp` | verbatim | |
| `src/screens/playtests/media_panel.cpp` | verbatim | |
| `src/screens/playtests/media_panel.hpp` | verbatim | |
| `src/screens/playtests/playtests_model.cpp` | verbatim | |
| `src/screens/playtests/playtests_model.hpp` | verbatim | |
| `src/screens/playtests/playtests_screen.cpp` | verbatim | |
| `src/screens/playtests/playtests_screen.hpp` | verbatim | |
| `src/screens/playtests/qt_json.hpp` | verbatim | |
| `src/screens/playtests/register.cpp` | verbatim | |
| `src/screens/playtests/register.hpp` | verbatim | |
| `src/screens/playtests/telemetry_panel.cpp` | verbatim | |
| `src/screens/playtests/telemetry_panel.hpp` | verbatim | |
| `src/screens/presets/README.md` | adapted | Control port is 8878 (RP: 8877). |
| `src/screens/presets/presets_model.cpp` | verbatim | |
| `src/screens/presets/presets_model.hpp` | verbatim | |
| `src/screens/presets/presets_screen.cpp` | verbatim | |
| `src/screens/presets/presets_screen.hpp` | verbatim | |
| `src/screens/provenance/README.md` | adapted | Control port is 8878 (RP: 8877). |
| `src/screens/provenance/provenance_model.cpp` | verbatim | |
| `src/screens/provenance/provenance_model.hpp` | verbatim | |
| `src/screens/provenance/provenance_screen.cpp` | verbatim | |
| `src/screens/provenance/provenance_screen.hpp` | verbatim | |
| `src/screens/report/README.md` | verbatim | |
| `src/screens/report/register.cpp` | verbatim | |
| `src/screens/report/register.hpp` | verbatim | |
| `src/screens/report/report_model.cpp` | verbatim | |
| `src/screens/report/report_model.hpp` | verbatim | |
| `src/screens/report/report_screen.cpp` | verbatim | |
| `src/screens/report/report_screen.hpp` | verbatim | |
| `src/screens/research/CMakeLists.txt` | verbatim | |
| `src/screens/research/README.md` | verbatim | |
| `src/screens/research/benchlab/README.md` | verbatim | |
| `src/screens/research/benchlab/bench_annotate.cpp` | verbatim | |
| `src/screens/research/benchlab/bench_annotate.hpp` | verbatim | |
| `src/screens/research/benchlab/bench_annotate_model.cpp` | verbatim | |
| `src/screens/research/benchlab/bench_annotate_model.hpp` | verbatim | |
| `src/screens/research/benchlab/bench_inspect.cpp` | verbatim | |
| `src/screens/research/benchlab/bench_inspect.hpp` | verbatim | |
| `src/screens/research/benchlab/bench_model.cpp` | verbatim | |
| `src/screens/research/benchlab/bench_model.hpp` | verbatim | |
| `src/screens/research/benchlab/bench_pixels.cpp` | verbatim | |
| `src/screens/research/benchlab/bench_pixels.hpp` | verbatim | |
| `src/screens/research/benchlab/bench_web.cpp` | verbatim | |
| `src/screens/research/benchlab/bench_web.hpp` | adapted | Default base URL is port 8878 (RP: 8877). |
| `src/screens/research/benchlab/bench_widgets.cpp` | verbatim | |
| `src/screens/research/benchlab/bench_widgets.hpp` | verbatim | |
| `src/screens/research/graphs/research_graph_editor.cpp` | verbatim | |
| `src/screens/research/graphs/research_graph_editor.hpp` | verbatim | |
| `src/screens/research/graphs/research_graphs_core.cpp` | verbatim | |
| `src/screens/research/graphs/research_graphs_core.hpp` | verbatim | |
| `src/screens/research/graphs/research_graphs_json.cpp` | verbatim | |
| `src/screens/research/graphs/research_graphs_json.hpp` | verbatim | |
| `src/screens/research/paper_briefing.cpp` | verbatim | |
| `src/screens/research/paper_briefing.hpp` | verbatim | |
| `src/screens/research/register.cpp` | verbatim | |
| `src/screens/research/register.hpp` | verbatim | |
| `src/screens/research/research_evidence.cpp` | verbatim | |
| `src/screens/research/research_evidence.hpp` | verbatim | |
| `src/screens/research/research_insights.cpp` | verbatim | |
| `src/screens/research/research_insights.hpp` | verbatim | |
| `src/screens/research/research_insights_panels.cpp` | verbatim | |
| `src/screens/research/research_insights_panels.hpp` | verbatim | |
| `src/screens/research/research_journals_panel.cpp` | verbatim | |
| `src/screens/research/research_journals_panel.hpp` | verbatim | |
| `src/screens/research/research_model.cpp` | verbatim | |
| `src/screens/research/research_model.hpp` | verbatim | |
| `src/screens/research/research_net.cpp` | verbatim | |
| `src/screens/research/research_net.hpp` | verbatim | |
| `src/screens/research/research_runs_panel.cpp` | verbatim | |
| `src/screens/research/research_runs_panel.hpp` | verbatim | |
| `src/screens/research/research_screen.cpp` | verbatim | |
| `src/screens/research/research_screen.hpp` | verbatim | |
| `src/screens/review/README.md` | adapted | Control port is 8878 (RP: 8877). |
| `src/screens/review/clip_player_widget.cpp` | verbatim | |
| `src/screens/review/clip_player_widget.hpp` | verbatim | |
| `src/screens/review/meta/meta_model.cpp` | verbatim | |
| `src/screens/review/meta/meta_model.hpp` | verbatim | |
| `src/screens/review/meta_panel_widget.cpp` | verbatim | |
| `src/screens/review/meta_panel_widget.hpp` | verbatim | |
| `src/screens/review/review_model.cpp` | verbatim | |
| `src/screens/review/review_model.hpp` | verbatim | |
| `src/screens/review/review_screen.cpp` | verbatim | |
| `src/screens/review/review_screen.hpp` | verbatim | |
| `src/screens/review/review_thumb_provider.cpp` | verbatim | |
| `src/screens/review/review_thumb_provider.hpp` | verbatim | |
| `src/screens/search/README.md` | adapted | Control port is 8878 (RP: 8877). |
| `src/screens/search/search_model.cpp` | verbatim | |
| `src/screens/search/search_model.hpp` | verbatim | |
| `src/screens/search/search_screen.cpp` | verbatim | |
| `src/screens/search/search_screen.hpp` | verbatim | |
| `src/screens/server/register.cpp` | verbatim | |
| `src/screens/server/register.hpp` | verbatim | |
| `src/screens/server/server_core.cpp` | merged | The pinned-URL warning names both variables. |
| `src/screens/server/server_core.hpp` | merged | Comments name port 8878 and both pin variables. |
| `src/screens/server/server_screen.cpp` | merged | RP's launch form (cpu cap, session kind) and host warning; default port 8878; `CA_CONTROL_URL` or `ROGUE_PLAY_CONTROL_URL` pins the URL. |
| `src/screens/server/server_screen.hpp` | verbatim | |
| `src/screens/stats/README.md` | verbatim | |
| `src/screens/stats/register.cpp` | verbatim | |
| `src/screens/stats/register.hpp` | verbatim | |
| `src/screens/stats/stats_model.cpp` | verbatim | |
| `src/screens/stats/stats_model.hpp` | verbatim | |
| `src/screens/stats/stats_screen.cpp` | verbatim | |
| `src/screens/stats/stats_screen.hpp` | verbatim | |
| `src/screens/stitch/README.md` | verbatim | |
| `src/screens/stitch/stitch_model.cpp` | verbatim | |
| `src/screens/stitch/stitch_model.hpp` | verbatim | |
| `src/screens/stitch/stitch_screen.cpp` | verbatim | |
| `src/screens/stitch/stitch_screen.hpp` | verbatim | |
| `src/screens/stitch/workspace_model.cpp` | verbatim | |
| `src/screens/stitch/workspace_model.hpp` | verbatim | |
| `src/screens/stitch/workspace_screen.cpp` | verbatim | |
| `src/screens/stitch/workspace_screen.hpp` | verbatim | |
| `src/screens/studio/README.md` | verbatim | |
| `src/screens/studio/register.cpp` | verbatim | |
| `src/screens/studio/register.hpp` | verbatim | |
| `src/screens/studio/studio_model.cpp` | verbatim | |
| `src/screens/studio/studio_model.hpp` | verbatim | |
| `src/screens/studio/studio_screen.cpp` | verbatim | |
| `src/screens/studio/studio_screen.hpp` | verbatim | |
| `src/screens/tasks/README.md` | verbatim | |
| `src/screens/tasks/register.cpp` | verbatim | |
| `src/screens/tasks/register.hpp` | verbatim | |
| `src/screens/tasks/tasks_model.cpp` | verbatim | |
| `src/screens/tasks/tasks_model.hpp` | verbatim | |
| `src/screens/tasks/tasks_screen.cpp` | verbatim | |
| `src/screens/tasks/tasks_screen.hpp` | verbatim | |
| `src/screens/telemetry/register.cpp` | verbatim | |
| `src/screens/telemetry/register.hpp` | verbatim | |
| `src/screens/telemetry/telemetry_model.cpp` | verbatim | |
| `src/screens/telemetry/telemetry_model.hpp` | verbatim | |
| `src/screens/telemetry/telemetry_screen.cpp` | verbatim | |
| `src/screens/telemetry/telemetry_screen.hpp` | verbatim | |
| `src/screens/telemetry/telemetry_theme.hpp` | verbatim | |
| `src/screens/telemetry/telemetry_widgets.cpp` | verbatim | |
| `src/screens/telemetry/telemetry_widgets.hpp` | verbatim | |
| `src/screens/training/README.md` | adapted | Control port is 8878 (RP: 8877). |
| `src/screens/training/training_model.cpp` | verbatim | |
| `src/screens/training/training_model.hpp` | verbatim | |
| `src/screens/training/training_screen.cpp` | verbatim | |
| `src/screens/training/training_screen.hpp` | verbatim | |
| `src/screens/workbench/register.cpp` | verbatim | |
| `src/screens/workbench/register.hpp` | verbatim | |
| `src/screens/workbench/workbench_canvas.cpp` | verbatim | |
| `src/screens/workbench/workbench_canvas.hpp` | verbatim | |
| `src/screens/workbench/workbench_graph.cpp` | verbatim | |
| `src/screens/workbench/workbench_graph.hpp` | verbatim | |
| `src/screens/workbench/workbench_json.cpp` | verbatim | |
| `src/screens/workbench/workbench_json.hpp` | verbatim | |
| `src/screens/workbench/workbench_spec.cpp` | verbatim | |
| `src/screens/workbench/workbench_spec.hpp` | verbatim | |
| `src/screens/workbench/workbench_widget.cpp` | adapted | Offline message names the default port 8878 instead of :8877. |
| `src/screens/workbench/workbench_widget.hpp` | verbatim | |
| `src/ui/data/query_chips.hpp` | verbatim | |
| `src/ui/data/query_desk.hpp` | verbatim | |
| `src/ui/frame/layout_store.cpp` | adapted | QSettings organisation and application names come from `ca_control.hpp` so the dashboard never shares an RP dashboard's settings. |
| `src/ui/frame/layout_store.hpp` | verbatim | |
| `src/ui/frame/screen_status_strip.cpp` | verbatim | |
| `src/ui/frame/screen_status_strip.hpp` | verbatim | |
| `test/app/ca_gui_smoke_test.cpp` | ca-only | The Agents group in the union shell: nav, `ca-home`, Server defaults, control health against fake servers, palette, single instance, persistence. |
| `test/app/gui_smoke_test.cpp` | verbatim | |
| `test/app/run_sandbox_e2e.py` | adapted | Drops `CA_HOME`, `CA_DASHBOARD_TOKEN` and `CA_CONTROL_URL` from the children's environment; imports control through `test/support/control_gate.py` (skips with 77 while control/ does not import); the repo root joins `PYTHONPATH` for `common`. |
| `test/app/run_screen_token_test.py` | adapted | Drops `CA_HOME`, `CA_DASHBOARD_TOKEN` and `CA_CONTROL_URL` so the CA data root is `$ROGUE_PLAY_DATA/ca` on both sides; imports control through `test/support/control_gate.py`; both modes skipped gives 77. |
| `test/app/sandbox_e2e_test.cpp` | adapted | The client reads the token from the CA data root, as above. |
| `test/app/screen_token_test.cpp` | adapted | The client reads the token from the CA data root (`CA_HOME`, else `$ROGUE_PLAY_DATA/ca`), where the control server keeps its accounts. |
| `test/app/server_launcher_test.cpp` | adapted | Fake `src.main` is a `ca-control` server with free ports; checks the argv (`--cpu-job-cap`, `--session-kind` included), cwd, `PYTHONPATH=.`, `CA_HOME`; skips (77) without python3; a foreign `/health` service is port busy. |
| `test/core/ca_control_test.cpp` | ca-only | Data root, `/health` recogniser, names. |
| `test/core/core_json_test.cpp` | verbatim | |
| `test/core/core_test.cpp` | merged | RP's tests with the CA changes: CA accounts store and token variable, CA repo marker, `ca-control` probe cases, 8878 defaults, nav registry with the Agents group; port 8877 is valid when set. |
| `test/core/status_bar_model_test.cpp` | verbatim | |
| `test/screens/agents/ca_home_core_test.cpp` | ca-only |  |
| `test/screens/agents/ca_home_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/atlas/buildings/atlas_building_core_test.cpp` | adapted | The draft-model and world_map checks use `RP_ATLAS_REPO_ROOT` and are skipped, with a message, when the host data is missing. |
| `test/screens/atlas/buildings/atlas_building_gui_smoke_test.cpp` | verbatim | |
| `test/screens/atlas/graph/atlas_graph_core_test.cpp` | verbatim | |
| `test/screens/atlas/graph/atlas_graph_gui_smoke_test.cpp` | verbatim | |
| `test/screens/atlas/graph/atlas_graph_path_core_test.cpp` | verbatim | |
| `test/screens/atlas/graph3d/atlas_graph_3d_core_test.cpp` | verbatim | |
| `test/screens/atlas/graph3d/atlas_graph_3d_gui_smoke_test.cpp` | verbatim | |
| `test/screens/atlas/map/atlas_change_highlight_core_test.cpp` | verbatim | |
| `test/screens/atlas/map/atlas_core_test.cpp` | adapted | Skips (77) when the host `game/data/world_map` is missing. |
| `test/screens/atlas/map/atlas_map_gui_smoke_test.cpp` | adapted | Skips (77) when the host `game/data/world_map` is missing. |
| `test/screens/atlas/map/atlas_perf_bench.cpp` | verbatim | |
| `test/screens/atlas/map/world_map_test_support.hpp` | verbatim | |
| `test/screens/atlas/scene/atlas_scene_core_test.cpp` | adapted | The shipped world_map block uses `RP_ATLAS_REPO_ROOT` and is skipped, with a message, when the host data is missing. |
| `test/screens/atlas/scene/atlas_scene_gui_smoke_test.cpp` | verbatim | |
| `test/screens/atlas/scene/atlas_scene_live_models_test.cpp` | adapted | Reads the host root from `RP_ATLAS_REPO_ROOT`; skips (77) when `game/data/world_map` is missing. |
| `test/screens/atlas/shell/atlas_cast_export_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_cast_export_gui_smoke_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_changes_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_char_sheet_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_char_sheet_gui_smoke_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_commit_diff_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_completeness_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_concordance_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_decisions_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_docs_health_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_open_questions_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_retired_names_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_saved_views_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_shell_core_test.cpp` | verbatim | |
| `test/screens/atlas/shell/atlas_shell_gui_smoke_test.cpp` | verbatim | |
| `test/screens/atlas/shell/fixtures/lore_commit_diff_sample.json` | verbatim | |
| `test/screens/atlas/shell/fixtures/lore_concordance_retired_sample.json` | verbatim | |
| `test/screens/atlas/shell/fixtures/lore_concordance_sample.json` | verbatim | |
| `test/screens/atlas/shell/fixtures/lore_decisions_sample.json` | verbatim | |
| `test/screens/atlas/shell/fixtures/lore_docs_links_sample.json` | verbatim | |
| `test/screens/atlas/shell/fixtures/lore_open_questions_sample.json` | verbatim | |
| `test/screens/atlas/tiles/atlas_poster_core_test.cpp` | verbatim | |
| `test/screens/atlas/tiles/atlas_poster_gui_smoke_test.cpp` | adapted | Skips (77) when the host `game/data/world_map` is missing. |
| `test/screens/atlas/tiles/atlas_tiles_core_test.cpp` | adapted | Skips (77) when the host `game/data/world_map` is missing. |
| `test/screens/atlas/tiles/atlas_tiles_gui_smoke_test.cpp` | adapted | Skips (77) when the host `game/data/world_map` is missing. |
| `test/screens/bench_review/bench_review_core_test.cpp` | verbatim | |
| `test/screens/bench_review/bench_review_gui_smoke_test.cpp` | verbatim | |
| `test/screens/blind/blind_core_test.cpp` | verbatim | |
| `test/screens/blind/blind_gui_smoke_test.cpp` | verbatim | |
| `test/screens/bus/agent_colors_test.cpp` | verbatim | |
| `test/screens/bus/bus_core_test.cpp` | verbatim | |
| `test/screens/bus/bus_gui_smoke_test.cpp` | verbatim | |
| `test/screens/bus/fixtures/project_board_cache.json` | verbatim | |
| `test/screens/bus/fixtures/project_board_live.json` | verbatim | |
| `test/screens/bus/fixtures/project_board_none.json` | verbatim | |
| `test/screens/bus/kanban_core_test.cpp` | verbatim | |
| `test/screens/bus/kanban_gui_smoke_test.cpp` | verbatim | |
| `test/screens/ca_board/ca_board_core_test.cpp` | ca-only |  |
| `test/screens/ca_board/ca_board_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_channels/ca_channels_core_test.cpp` | ca-only |  |
| `test/screens/ca_channels/ca_channels_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_chat/ca_chat_core_test.cpp` | ca-only |  |
| `test/screens/ca_chat/ca_chat_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_journal/ca_journal_core_test.cpp` | ca-only |  |
| `test/screens/ca_journal/ca_journal_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_memory/ca_memory_core_test.cpp` | ca-only |  |
| `test/screens/ca_memory/ca_memory_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_ops/ca_ops_core_test.cpp` | ca-only |  |
| `test/screens/ca_ops/ca_ops_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_ops/ca_rp_credit_gui_test.cpp` | ca-only | RP connection setup and authorization isolation using a loopback fixture. |
| `test/screens/ca_ops/ca_s2_screenshots.cpp` | ca-only | Screenshot program for both S2 screens (not a ctest). |
| `test/screens/ca_ops/seed_s2_screens.py` | ca-only | Seeds a scratch CA control through its routes for the screenshots. |
| `test/screens/ca_ops/test_seed_s2_screens.py` | ca-only | The seed script's URL guard (ctest `ca_s2_seed_guard_test`). |
| `test/screens/ca_orchestrate/ca_orchestrate_core_test.cpp` | ca-only |  |
| `test/screens/ca_orchestrate/ca_orchestrate_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_orchestrate/ca_orchestrate_screenshots.cpp` | ca-only | Screenshot program against a scratch CA control (not a test). |
| `test/screens/ca_orchestrate/temp_home.hpp` | ca-only | RAII temp HOME and XDG dirs for the ca_orchestrate test and screenshot mains, removed on exit and on fatal signals. |
| `test/screens/ca_overview/ca_overview_core_test.cpp` | ca-only |  |
| `test/screens/ca_overview/ca_overview_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_overview/ca_test_support.hpp` | ca-only | Fake transport and golden-fixture reader for the S2 tests. |
| `test/screens/ca_schedule/ca_schedule_core_test.cpp` | ca-only |  |
| `test/screens/ca_schedule/ca_schedule_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_settings/ca_settings_core_test.cpp` | ca-only |  |
| `test/screens/ca_settings/ca_settings_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_settings/ca_settings_screenshots.cpp` | ca-only | Screenshot program against a scratch CA control (not a test). |
| `test/screens/ca_settings/seed_ca_settings.py` | ca-only | Seeds a scratch CA control (fake keyring) for the screenshots. |
| `test/screens/ca_settings/test_seed_ca_settings.py` | ca-only | The seed script's URL guard (ctest `ca_settings_seed_guard_test`). |
| `test/screens/ca_tasks/ca_tasks_core_test.cpp` | ca-only |  |
| `test/screens/ca_tasks/ca_tasks_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_tasks/fake_control.hpp` | ca-only | Canned CA control on 127.0.0.1 port 0 for the S2 smoke tests; a reply can be held back. |
| `test/screens/ca_tasks/golden_output.hpp` | ca-only | Reads fixtures/golden outputs for the S2 core tests. |
| `test/screens/ca_terminals/ca_terminals_browser_test.cpp` | ca-only |  |
| `test/screens/ca_terminals/ca_terminals_core_test.cpp` | ca-only |  |
| `test/screens/ca_terminals/ca_terminals_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_terminals/ca_terminals_screenshots.cpp` | ca-only | Screenshot program against a scratch CA control (not a test). |
| `test/screens/ca_terminals/pty_session_test.cpp` | ca-only |  |
| `test/screens/ca_terminals/scratch_dir.hpp` | ca-only | RAII temp dir for the ca_terminals test programs. |
| `test/screens/ca_topology/ca_topology_gui_smoke_test.cpp` | ca-only |  |
| `test/screens/ca_topology/topology_core_test.cpp` | ca-only |  |
| `test/screens/cast/cast_core_test.cpp` | verbatim | |
| `test/screens/cast/cast_fake_server.hpp` | verbatim | |
| `test/screens/cast/cast_fixtures.hpp` | verbatim | |
| `test/screens/cast/cast_gui_smoke_test.cpp` | verbatim | |
| `test/screens/cast/cast_gui_states_test.cpp` | verbatim | |
| `test/screens/cast/cast_gui_wheel_test.cpp` | verbatim | |
| `test/screens/cast/fixtures/composition.json` | verbatim | |
| `test/screens/cast/fixtures/error_invalid_cards.json` | verbatim | |
| `test/screens/cast/fixtures/error_missing_dependency.json` | verbatim | |
| `test/screens/cast/fixtures/error_unknown.json` | verbatim | |
| `test/screens/cast/fixtures/health.json` | verbatim | |
| `test/screens/cast/fixtures/html.json` | verbatim | |
| `test/screens/cast/fixtures/meta.json` | verbatim | |
| `test/screens/cast/fixtures/profile_alder.json` | verbatim | |
| `test/screens/cast/fixtures/profile_alder_storm.json` | verbatim | |
| `test/screens/cast/fixtures/stub.json` | verbatim | |
| `test/screens/cast/fixtures/stub_picked.json` | verbatim | |
| `test/screens/cast/fixtures/suggest.json` | verbatim | |
| `test/screens/cast/fixtures/view_all.json` | verbatim | |
| `test/screens/cast/fixtures/view_forms.json` | verbatim | |
| `test/screens/cast/fixtures/view_staff.json` | verbatim | |
| `test/screens/cast/fixtures/whatif.json` | verbatim | |
| `test/screens/crawl/crawl_core_test.cpp` | verbatim | |
| `test/screens/crawl/crawl_gui_smoke_test.cpp` | verbatim | |
| `test/screens/curate/curate_core_test.cpp` | verbatim | |
| `test/screens/curate/curate_gui_smoke_test.cpp` | verbatim | |
| `test/screens/curate/curate_live_test.cpp` | verbatim | |
| `test/screens/dataset/dataset_core_test.cpp` | verbatim | |
| `test/screens/dataset/dataset_gui_smoke_test.cpp` | verbatim | |
| `test/screens/drafts/drafts_core_test.cpp` | verbatim | |
| `test/screens/drafts/drafts_gui_smoke_test.cpp` | verbatim | |
| `test/screens/drafts/drafts_live_test.cpp` | verbatim | |
| `test/screens/economy/economy_core_test.cpp` | verbatim | |
| `test/screens/economy/economy_gui_smoke_test.cpp` | verbatim | |
| `test/screens/editor/editor_core_test.cpp` | verbatim | |
| `test/screens/editor/editor_gui_smoke_test.cpp` | verbatim | |
| `test/screens/extract/extract_side_core_test.cpp` | verbatim | |
| `test/screens/extract/extract_side_gui_smoke_test.cpp` | verbatim | |
| `test/screens/extract/extract_side_live_test.cpp` | verbatim | |
| `test/screens/extract/player/mpv_live_test.cpp` | verbatim | |
| `test/screens/extract/player/player_core_test.cpp` | verbatim | |
| `test/screens/extract/player/player_gui_smoke_test.cpp` | verbatim | |
| `test/screens/gallery/gallery_core_test.cpp` | verbatim | |
| `test/screens/gallery/gallery_gui_smoke_test.cpp` | verbatim | |
| `test/screens/gallery/gallery_live_test.cpp` | verbatim | |
| `test/screens/hpo/hpo_core_test.cpp` | verbatim | |
| `test/screens/hpo/hpo_gui_smoke_test.cpp` | verbatim | |
| `test/screens/inspect/inspect_core_test.cpp` | verbatim | |
| `test/screens/inspect/inspect_gui_smoke_test.cpp` | verbatim | |
| `test/screens/jobs/jobs_core_test.cpp` | verbatim | |
| `test/screens/jobs/jobs_gui_smoke_test.cpp` | verbatim | |
| `test/screens/jobs/jobs_live_test.cpp` | verbatim | |
| `test/screens/library/library_core_test.cpp` | verbatim | |
| `test/screens/library/library_gui_smoke_test.cpp` | verbatim | |
| `test/screens/library/library_live_test.cpp` | verbatim | |
| `test/screens/media/media_core_test.cpp` | verbatim | |
| `test/screens/media/media_gui_smoke_test.cpp` | verbatim | |
| `test/screens/media/media_live_test.cpp` | verbatim | |
| `test/screens/overview/overview_core_test.cpp` | verbatim | |
| `test/screens/overview/overview_gui_smoke_test.cpp` | verbatim | |
| `test/screens/overview/overview_live_test.cpp` | verbatim | |
| `test/screens/playtests/playtests_core_test.cpp` | verbatim | |
| `test/screens/playtests/playtests_gui_smoke_test.cpp` | verbatim | |
| `test/screens/playtests/playtests_live_driver.cpp` | adapted | The client reads the token from the CA data root, as above. |
| `test/screens/playtests/run_playtests_live.py` | adapted | Drops `CA_HOME`, `CA_DASHBOARD_TOKEN` and `CA_CONTROL_URL` (CA data root is `$ROGUE_PLAY_DATA/ca`); imports control through `test/support/control_gate.py` (skips with 77 while control/ does not import). |
| `test/screens/presets/presets_core_test.cpp` | verbatim | |
| `test/screens/presets/presets_gui_smoke_test.cpp` | verbatim | |
| `test/screens/presets/presets_live_test.cpp` | verbatim | |
| `test/screens/provenance/provenance_core_test.cpp` | verbatim | |
| `test/screens/provenance/provenance_gui_smoke_test.cpp` | verbatim | |
| `test/screens/provenance/provenance_live_test.cpp` | verbatim | |
| `test/screens/report/report_core_test.cpp` | verbatim | |
| `test/screens/report/report_gui_smoke_test.cpp` | verbatim | |
| `test/screens/research/benchlab/bench_core_test.cpp` | verbatim | |
| `test/screens/research/benchlab/bench_gui_smoke_test.cpp` | verbatim | |
| `test/screens/research/benchlab/bench_web_smoke_test.cpp` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_analytics.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_annotations.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_annotations_empty.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_compare_base.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_compare_child.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_configs.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_embedding.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_jobs.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_lineage.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_runs.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_training_demo.json` | verbatim | |
| `test/screens/research/benchlab/fixtures/bench_training_list.json` | verbatim | |
| `test/screens/research/fixtures/comfy_queue.json` | verbatim | |
| `test/screens/research/fixtures/error_409.json` | verbatim | |
| `test/screens/research/fixtures/error_503.json` | verbatim | |
| `test/screens/research/fixtures/gpu_lock_slots.json` | verbatim | |
| `test/screens/research/fixtures/job_done.json` | verbatim | |
| `test/screens/research/fixtures/job_queued.json` | verbatim | |
| `test/screens/research/fixtures/jobs_slots.json` | verbatim | |
| `test/screens/research/fixtures/journal_comfyui_style_recreation.json` | verbatim | |
| `test/screens/research/fixtures/journals.json` | verbatim | |
| `test/screens/research/fixtures/lineage.json` | verbatim | |
| `test/screens/research/fixtures/lineage_v2.json` | verbatim | |
| `test/screens/research/fixtures/run_c3_deleted_image.json` | verbatim | |
| `test/screens/research/fixtures/run_detail.json` | verbatim | |
| `test/screens/research/fixtures/run_g_cfg30_mixed.json` | verbatim | |
| `test/screens/research/fixtures/run_g_steps36_real.json` | verbatim | |
| `test/screens/research/fixtures/run_other_seeds.json` | verbatim | |
| `test/screens/research/fixtures/run_slot_rebased.json` | verbatim | |
| `test/screens/research/fixtures/run_slot_same.json` | verbatim | |
| `test/screens/research/fixtures/run_slot_warn.json` | verbatim | |
| `test/screens/research/fixtures/runs.json` | verbatim | |
| `test/screens/research/fixtures/runs_v2.json` | verbatim | |
| `test/screens/research/graphs/fixtures/object_info_min.json` | verbatim | |
| `test/screens/research/graphs/fixtures/runner_shape_api.json` | verbatim | |
| `test/screens/research/graphs/fixtures/small_api.json` | verbatim | |
| `test/screens/research/graphs/fixtures/ui_format.json` | verbatim | |
| `test/screens/research/graphs/research_graph_editor_gui_smoke_test.cpp` | verbatim | |
| `test/screens/research/graphs/research_graphs_core_test.cpp` | verbatim | |
| `test/screens/research/research_core_test.cpp` | verbatim | |
| `test/screens/research/research_evidence_gui_smoke_test.cpp` | verbatim | |
| `test/screens/research/research_evidence_test.cpp` | verbatim | |
| `test/screens/research/research_gui_smoke_test.cpp` | verbatim | |
| `test/screens/research/research_insights_test.cpp` | verbatim | |
| `test/screens/research/research_offscreen_shots.cpp` | verbatim | |
| `test/screens/review/compare_core_test.cpp` | verbatim | |
| `test/screens/review/meta_core_test.cpp` | verbatim | |
| `test/screens/review/review_core_test.cpp` | verbatim | |
| `test/screens/review/review_gui_smoke_test.cpp` | verbatim | |
| `test/screens/review/review_live_test.cpp` | verbatim | |
| `test/screens/search/search_core_test.cpp` | verbatim | |
| `test/screens/search/search_gui_smoke_test.cpp` | verbatim | |
| `test/screens/search/search_live_test.cpp` | verbatim | |
| `test/screens/server/server_core_test.cpp` | merged | RP's tests with default port 8878; a saved port 8877 is kept (it is a setting). |
| `test/screens/server/server_gui_smoke_test.cpp` | merged | RP's tests with default port 8878. |
| `test/screens/stats/stats_core_test.cpp` | verbatim | |
| `test/screens/stats/stats_gui_smoke_test.cpp` | verbatim | |
| `test/screens/stitch/stitch_core_test.cpp` | verbatim | |
| `test/screens/stitch/stitch_gui_smoke_test.cpp` | verbatim | |
| `test/screens/stitch/stitch_live_test.cpp` | verbatim | |
| `test/screens/studio/studio_core_test.cpp` | verbatim | |
| `test/screens/studio/studio_gui_smoke_test.cpp` | verbatim | |
| `test/screens/studio/studio_live_test.cpp` | verbatim | |
| `test/screens/tasks/tasks_core_test.cpp` | verbatim | |
| `test/screens/tasks/tasks_gui_smoke_test.cpp` | verbatim | |
| `test/screens/tasks/tasks_live_test.cpp` | verbatim | |
| `test/screens/telemetry/telemetry_core_test.cpp` | verbatim | |
| `test/screens/telemetry/telemetry_gui_smoke_test.cpp` | verbatim | |
| `test/screens/training/training_core_test.cpp` | verbatim | |
| `test/screens/training/training_gui_smoke_test.cpp` | verbatim | |
| `test/screens/training/training_live_test.cpp` | verbatim | |
| `test/screens/workbench/workbench_core_test.cpp` | verbatim | |
| `test/screens/workbench/workbench_gui_smoke_test.cpp` | verbatim | |
| `test/support/control_gate.py` | ca-only | Lets the Python-driven tests skip (77) while control/ does not import. |
| `test/support/host_repo.hpp` | ca-only | Skip helper for the Atlas tests that read the host repository's `game/data`. |
| `test/support/isolated_settings.hpp` | verbatim | |
| `tools/check_upstream_drift.py` | ca-only | This drift check. |
| `tools/static-analysis/README.md` | verbatim | |
| `tools/static-analysis/baseline.txt` | verbatim | |
| `tools/static-analysis/excluded_units.txt` | verbatim | |
| `tools/static-analysis/lsan.supp` | verbatim | |
| `tools/static-analysis/run_static_analysis.py` | verbatim | |
| `tools/test_check_upstream_drift.py` | ca-only | Tests for the drift check on scratch trees (ctest `upstream_drift_selftest`). |
