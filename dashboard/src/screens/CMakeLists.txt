# Every dashboard screen. Each has a Qt-free <name>_core library with its tests and, with
# Qt, a <name>_qt widget library with an offscreen GUI smoke test. The helpers are in
# cmake/DashboardScreen.cmake. CA: Rogue Play's feature screens are not copied; this shell
# has the Server screen and the Agents group (screens/agents).

# ANY_QT screens build their widgets whenever Qt is installed, even with
# RP_DASHBOARD_ENABLE_QT=OFF. The result is kept apart from Qt6_FOUND, which a later
# optional find_package can overwrite.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
set(DASHBOARD_ANY_QT_FOUND ${Qt6_FOUND})
if(TARGET dashboard_api AND BUILD_TESTING)
  find_package(Qt6 REQUIRED COMPONENTS Test)
endif()

# Shared screen widgets and the QSettings layout helper.
add_screen(screen_common DIR ../ui/frame ANY_QT
  QT layout_store.cpp layout_store.hpp screen_status_strip.cpp screen_status_strip.hpp
  QT_LINK Qt6::Widgets dashboard_core)

# ---- server ------------------------------------------------------------------
# Core: form and settings model, validation, uptime formatting, ServerControl interface.
add_screen(server ANY_QT API_CLIENT
  CORE server_core.cpp server_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp server_screen.cpp server_screen.hpp
  QT_LINK screen_common_qt server_core Qt6::Widgets
  API)
add_screen_test(NAME server_core_tests DIR server SOURCES server_core_test.cpp LINK server_core)
add_screen_test(NAME server_gui_smoke_test DIR server SOURCES server_gui_smoke_test.cpp
  LINK server_qt GUI ANY_QT)

# ---- agents (CA) -------------------------------------------------------------
# Agents Home ("ca-home"): CA control health and the Agents screens still to come.
add_screen(agents
  CORE ca_home_core.cpp ca_home_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp ca_home_screen.cpp ca_home_screen.hpp)
add_screen_test(NAME ca_home_core_tests DIR agents SOURCES ca_home_core_test.cpp LINK agents_core)
add_screen_test(NAME ca_home_gui_smoke_test DIR agents SOURCES ca_home_gui_smoke_test.cpp
  LINK agents_qt GUI)

# ---- ca_chat (CA, lane S1) ---------------------------------------------------
# Chat ("ca-chat"): channels, posts, replies and sends (/ca/channels, /ca/messages).
add_screen(ca_chat
  CORE ca_chat_core.cpp ca_chat_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp ca_chat_screen.cpp ca_chat_screen.hpp)
add_screen_test(NAME ca_chat_core_tests DIR ca_chat SOURCES ca_chat_core_test.cpp LINK ca_chat_core)
add_screen_test(NAME ca_chat_gui_smoke_test DIR ca_chat SOURCES ca_chat_gui_smoke_test.cpp
  LINK ca_chat_qt GUI)

# ---- ca_memory (CA, lane S1) -------------------------------------------------
# Memory ("ca-memory"): search, detail, links and the graph of /ca/memory/graph.
add_screen(ca_memory
  CORE ca_memory_core.cpp ca_memory_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp ca_memory_screen.cpp ca_memory_screen.hpp
     memory_graph_view.cpp memory_graph_view.hpp)
add_screen_test(NAME ca_memory_core_tests DIR ca_memory SOURCES ca_memory_core_test.cpp LINK ca_memory_core)
add_screen_test(NAME ca_memory_gui_smoke_test DIR ca_memory SOURCES ca_memory_gui_smoke_test.cpp
  LINK ca_memory_qt Qt6::Test GUI)

# ---- ca_journal (CA, lane S1) ------------------------------------------------
# Journal ("ca-journal"): audit events for review (/ca/audit) and private journals (/ca/journal).
add_screen(ca_journal
  CORE ca_journal_core.cpp ca_journal_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp ca_journal_screen.cpp ca_journal_screen.hpp)
add_screen_test(NAME ca_journal_core_tests DIR ca_journal SOURCES ca_journal_core_test.cpp LINK ca_journal_core)
add_screen_test(NAME ca_journal_gui_smoke_test DIR ca_journal SOURCES ca_journal_gui_smoke_test.cpp
  LINK ca_journal_qt GUI)

# The app shell (dashboard_shell, defined in the top-level CMakeLists.txt after this file runs)
# registers the three S1 screens in main_window.cpp, so it links their widget libraries.
# Deferred to the end of the top-level directory, where dashboard_shell exists when Qt does.
function(ca_s1_link_shell)
  if(TARGET dashboard_shell)
    target_link_libraries(dashboard_shell PUBLIC ca_chat_qt ca_memory_qt ca_journal_qt)
  endif()
endfunction()
cmake_language(DEFER DIRECTORY "${PROJECT_SOURCE_DIR}" CALL ca_s1_link_shell)
# ---- ca_topology (CA, lane S5) -----------------------------------------------
# Orion Topology ("ca-topology"): the React 3D collaboration view. The core holds the
# graph, ring layout and camera; the widget draws through QOpenGLWidget when Qt
# OpenGLWidgets is installed and the platform renders it, else through QPainter.
add_screen(ca_topology
  CORE topology_core.cpp topology_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp ca_topology_screen.cpp ca_topology_screen.hpp
     topology_canvas.cpp topology_canvas.hpp)
if(TARGET ca_topology_qt)
  find_package(Qt6OpenGLWidgets QUIET)
  if(TARGET Qt6::OpenGLWidgets)
    target_link_libraries(ca_topology_qt PUBLIC Qt6::OpenGLWidgets)
    target_compile_definitions(ca_topology_qt PRIVATE CA_TOPOLOGY_HAS_OPENGL=1)
  endif()
  # dashboard_shell is defined after this directory; link it there once it exists.
  cmake_language(DEFER DIRECTORY "${PROJECT_SOURCE_DIR}"
    CALL target_link_libraries dashboard_shell PUBLIC ca_topology_qt)
endif()
add_screen_test(NAME ca_topology_core_tests DIR ca_topology SOURCES topology_core_test.cpp
  LINK ca_topology_core)
add_screen_test(NAME ca_topology_gui_smoke_test DIR ca_topology SOURCES ca_topology_gui_smoke_test.cpp
  LINK ca_topology_qt GUI)
# ---- ca-overview (CA, lane S2) -----------------------------------------------
# Work -> Dashboard: KPIs, collaboration counts, task timeline, activity. Its core also
# holds the seam and helpers the other S2 screens share (ca_common, ca_api_transport).
add_screen(ca_overview
  CORE ca_common.cpp ca_common.hpp ca_overview_core.cpp ca_overview_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp ca_overview_screen.cpp ca_overview_screen.hpp
     ca_api_transport.hpp ca_tone.hpp ca_widgets.hpp)
add_screen_test(NAME ca_overview_core_tests DIR ca_overview SOURCES ca_overview_core_test.cpp
  LINK ca_overview_core DEFINES CA_GOLDEN_DIR="${PROJECT_SOURCE_DIR}/../fixtures/golden")
add_screen_test(NAME ca_overview_gui_smoke_test DIR ca_overview SOURCES ca_overview_gui_smoke_test.cpp
  LINK ca_overview_qt GUI)
# The shell links agents_qt; the CA screens ride on it.
if(TARGET ca_overview_qt AND TARGET agents_qt)
  target_link_libraries(agents_qt PUBLIC ca_overview_qt)
endif()

# ---- ca-ops (CA, lane S2) ----------------------------------------------------
# Operations: System, Usage, Tools, Wakes and Scorecard tabs.
add_screen(ca_ops
  CORE ca_ops_core.cpp ca_ops_core.hpp
  CORE_LINK ca_overview_core dashboard_core
  QT register.cpp register.hpp ca_ops_screen.cpp ca_ops_screen.hpp ca_ops_tabs.hpp
     ca_ops_system.cpp ca_ops_usage.cpp ca_ops_tools.cpp ca_ops_wakes.cpp ca_ops_scorecard.cpp)
add_screen_test(NAME ca_ops_core_tests DIR ca_ops SOURCES ca_ops_core_test.cpp
  LINK ca_ops_core DEFINES CA_GOLDEN_DIR="${PROJECT_SOURCE_DIR}/../fixtures/golden")
add_screen_test(NAME ca_ops_gui_smoke_test DIR ca_ops SOURCES ca_ops_gui_smoke_test.cpp
  LINK ca_ops_qt GUI)
# Screenshots of both S2 screens against a running CA control (not a test; see the source).
if(TARGET ca_ops_qt AND TARGET ca_overview_qt)
  add_screen_program(ca_s2_screenshots DIR ca_ops SOURCES ca_s2_screenshots.cpp
    LINK ca_ops_qt ca_overview_qt)
endif()
if(TARGET ca_ops_qt AND TARGET agents_qt)
  target_link_libraries(agents_qt PUBLIC ca_ops_qt)
endif()
# The seed script's URL guard (never a live port).
find_package(Python3 COMPONENTS Interpreter)
if(Python3_Interpreter_FOUND)
  add_test(NAME ca_s2_seed_guard_test
           COMMAND ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/test/screens/ca_ops/test_seed_s2_screens.py)
endif()

# ---- ca_tasks (CA, lane S2) --------------------------------------------------
# Tasks ("ca-tasks"): workflow tasks, stages, timeline and actions. ca_reply and
# ca_widgets.hpp are shared by the other S2 screens (ca_board, ca_schedule, ca_channels).
add_screen(ca_tasks
  CORE ca_reply.cpp ca_reply.hpp ca_tasks_core.cpp ca_tasks_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp ca_tasks_screen.cpp ca_tasks_screen.hpp ca_widgets.hpp)
add_screen_test(NAME ca_tasks_core_tests DIR ca_tasks SOURCES ca_tasks_core_test.cpp
  golden_output.hpp LINK ca_tasks_core DEFINES CA_GOLDEN_DIR="${PROJECT_SOURCE_DIR}/../fixtures/golden")
add_screen_test(NAME ca_tasks_gui_smoke_test DIR ca_tasks SOURCES ca_tasks_gui_smoke_test.cpp
  fake_control.hpp LINK ca_tasks_qt GUI)
# The shell links agents_qt (top-level CMakeLists.txt); this brings ca_tasks_qt with it.
if(TARGET agents_qt AND TARGET ca_tasks_qt)
  target_link_libraries(agents_qt PUBLIC ca_tasks_qt)
endif()

# ---- ca_board (CA, lane S2) --------------------------------------------------
# Board ("ca-board"): the Kanban board and the workspace's branches.
add_screen(ca_board
  CORE ca_board_core.cpp ca_board_core.hpp
  CORE_LINK dashboard_core ca_tasks_core
  QT register.cpp register.hpp ca_board_screen.cpp ca_board_screen.hpp)
add_screen_test(NAME ca_board_core_tests DIR ca_board SOURCES ca_board_core_test.cpp
  LINK ca_board_core DEFINES CA_GOLDEN_DIR="${PROJECT_SOURCE_DIR}/../fixtures/golden")
add_screen_test(NAME ca_board_gui_smoke_test DIR ca_board SOURCES ca_board_gui_smoke_test.cpp
  LINK ca_board_qt GUI)
if(TARGET agents_qt AND TARGET ca_board_qt)
  target_link_libraries(agents_qt PUBLIC ca_board_qt)
endif()

# ---- ca_schedule (CA, lane S2) -----------------------------------------------
# Schedule ("ca-schedule"): scheduled goals, the manual tick and the systemd trigger.
add_screen(ca_schedule
  CORE ca_schedule_core.cpp ca_schedule_core.hpp
  CORE_LINK dashboard_core ca_tasks_core
  QT register.cpp register.hpp ca_schedule_screen.cpp ca_schedule_screen.hpp)
add_screen_test(NAME ca_schedule_core_tests DIR ca_schedule SOURCES ca_schedule_core_test.cpp
  LINK ca_schedule_core DEFINES CA_GOLDEN_DIR="${PROJECT_SOURCE_DIR}/../fixtures/golden")
add_screen_test(NAME ca_schedule_gui_smoke_test DIR ca_schedule SOURCES ca_schedule_gui_smoke_test.cpp
  LINK ca_schedule_qt GUI)
if(TARGET agents_qt AND TARGET ca_schedule_qt)
  target_link_libraries(agents_qt PUBLIC ca_schedule_qt)
endif()

# ---- ca_channels (CA, lane S2) -----------------------------------------------
# Channels ("ca-channels"): the hub's chat channels and their posts.
add_screen(ca_channels
  CORE ca_channels_core.cpp ca_channels_core.hpp
  CORE_LINK dashboard_core ca_tasks_core
  QT register.cpp register.hpp ca_channels_screen.cpp ca_channels_screen.hpp)
add_screen_test(NAME ca_channels_core_tests DIR ca_channels SOURCES ca_channels_core_test.cpp
  LINK ca_channels_core DEFINES CA_GOLDEN_DIR="${PROJECT_SOURCE_DIR}/../fixtures/golden")
add_screen_test(NAME ca_channels_gui_smoke_test DIR ca_channels SOURCES ca_channels_gui_smoke_test.cpp
  LINK ca_channels_qt GUI)
if(TARGET agents_qt AND TARGET ca_channels_qt)
  target_link_libraries(agents_qt PUBLIC ca_channels_qt)
endif()

# ---- ca_terminals (CA, lane S4) ----------------------------------------------
# Terminals ("ca-terminals"): the terminal grid with in-process PTYs (pty.rs), libvterm
# panes, layouts saved through /ca/terminal-layouts, the llama.cpp form and the browser pane.
# libvterm (MIT, apt libvterm-dev) and Qt WebEngine are both optional: without libvterm the
# panes still run their PTYs but say they cannot show output; without WebEngine the browser
# pane says it is not built in. Neither stops the rest of the dashboard from configuring.
find_package(PkgConfig QUIET)
if(PkgConfig_FOUND)
  pkg_check_modules(VTERM QUIET IMPORTED_TARGET vterm)
endif()
if(NOT TARGET PkgConfig::VTERM)
  message(STATUS "ca_terminals: libvterm not found (apt libvterm-dev); terminal panes will not render output")
endif()
add_screen(ca_terminals
  CORE pty_session.cpp pty_session.hpp terminal_screen.cpp terminal_screen.hpp
       grid_layout.cpp grid_layout.hpp browser_policy.cpp browser_policy.hpp
       terminal_grid_model.cpp terminal_grid_model.hpp
  CORE_LINK ca_overview_core dashboard_core util
  QT register.cpp register.hpp ca_terminals_screen.cpp ca_terminals_screen.hpp
     pty_hub.cpp pty_hub.hpp terminal_view.cpp terminal_view.hpp
     browser_pane.cpp browser_pane.hpp grid_panes.cpp grid_panes.hpp)
if(TARGET ca_terminals_core AND TARGET PkgConfig::VTERM)
  # PRIVATE: only terminal_screen.cpp includes <vterm.h>; dependents link it, never see it.
  target_link_libraries(ca_terminals_core PRIVATE PkgConfig::VTERM)
  target_compile_definitions(ca_terminals_core PRIVATE CA_TERMINALS_HAS_VTERM=1)
endif()
add_screen_test(NAME ca_terminals_pty_tests DIR ca_terminals SOURCES pty_session_test.cpp
  LINK ca_terminals_core TIMEOUT 60)
add_screen_test(NAME ca_terminals_core_tests DIR ca_terminals SOURCES ca_terminals_core_test.cpp
  LINK ca_terminals_core TIMEOUT 60)
if(TARGET ca_terminals_qt)
  find_package(Qt6WebEngineWidgets QUIET)
  if(TARGET Qt6::WebEngineWidgets)
    # PRIVATE: only this screen's sources see WebEngine; the shell only links it.
    target_link_libraries(ca_terminals_qt PRIVATE Qt6::WebEngineWidgets)
    target_compile_definitions(ca_terminals_qt PRIVATE CA_TERMINALS_HAS_WEBENGINE=1)
  endif()
  if(TARGET agents_qt)
    target_link_libraries(agents_qt PUBLIC ca_terminals_qt)
  endif()
endif()
add_screen_test(NAME ca_terminals_gui_smoke_test DIR ca_terminals SOURCES ca_terminals_gui_smoke_test.cpp
  LINK ca_terminals_qt Qt6::Test GUI TIMEOUT 120 SKIP_RETURN_CODE 77)
if(TARGET ca_terminals_qt AND TARGET Qt6::WebEngineWidgets)
  # Chromium refuses its sandbox as uid 0 (as in `unshare -r`); this test only opens a local page.
  add_screen_test(NAME ca_terminals_browser_test DIR ca_terminals SOURCES ca_terminals_browser_test.cpp
    LINK ca_terminals_qt Qt6::WebEngineWidgets Qt6::Test DEFINES CA_TERMINALS_HAS_WEBENGINE=1 GUI ENV QTWEBENGINE_DISABLE_SANDBOX=1 TIMEOUT 120)
  # Screenshots against a running CA control (not a test; see the source).
  add_screen_program(ca_terminals_screenshots DIR ca_terminals SOURCES ca_terminals_screenshots.cpp
    LINK ca_terminals_qt Qt6::WebEngineWidgets DEFINES CA_TERMINALS_HAS_WEBENGINE=1)
endif()

# ---- ca-settings (CA, lane S3) -----------------------------------------------
# Settings: the React Settings window's eleven tabs over the settings, credentials, danger,
# roles and MCP routes. The MCP status parsers are ca-ops' (ca_ops_core).
add_screen(ca_settings
  CORE ca_settings_core.cpp ca_settings_core.hpp
  CORE_LINK ca_ops_core ca_overview_core dashboard_core
  QT register.cpp register.hpp ca_settings_screen.cpp ca_settings_screen.hpp ca_settings_tabs.hpp
     ca_settings_widgets.hpp ca_settings_base.cpp ca_settings_agents.cpp ca_settings_mcp.cpp
     ca_settings_credentials.cpp ca_settings_sync.cpp ca_settings_orchestration.cpp ca_settings_danger.cpp)
add_screen_test(NAME ca_settings_core_tests DIR ca_settings SOURCES ca_settings_core_test.cpp
  LINK ca_settings_core DEFINES CA_GOLDEN_DIR="${PROJECT_SOURCE_DIR}/../fixtures/golden")
add_screen_test(NAME ca_settings_gui_smoke_test DIR ca_settings SOURCES ca_settings_gui_smoke_test.cpp
  LINK ca_settings_qt GUI)
# Screenshots of every tab against a running CA control (not a test; see the source).
if(TARGET ca_settings_qt)
  add_screen_program(ca_settings_screenshots DIR ca_settings SOURCES ca_settings_screenshots.cpp
    LINK ca_settings_qt)
endif()
if(TARGET agents_qt AND TARGET ca_settings_qt)
  target_link_libraries(agents_qt PUBLIC ca_settings_qt)
endif()
# The seed script's URL guard (never a live port).
if(Python3_Interpreter_FOUND)
  add_test(NAME ca_settings_seed_guard_test
           COMMAND ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/test/screens/ca_settings/test_seed_ca_settings.py)
endif()

<<<<<<< CA
# ---- ca_orchestrate (CA, lane S3) --------------------------------------------
# Orchestrate ("ca-orchestrate"): the agent team and task runs (/ca/run, /ca/events), harness
# interfaces, llama.cpp jobs, the Remote tab (/ca/listeners, /ca/endpoint, /ca/remote) and the
# TaskTab, ApprovalPanel and OsToolApprovalModal dialogs. The llama.cpp launch body is
# ca_terminals_core's.
add_screen(ca_orchestrate
  CORE ca_orchestrate_core.cpp ca_orchestrate_core.hpp ca_orchestrate_remote.cpp ca_orchestrate_remote.hpp
       ca_orchestrate_approvals.cpp ca_orchestrate_approvals.hpp
  CORE_LINK ca_overview_core ca_tasks_core ca_terminals_core dashboard_core
  QT register.cpp register.hpp ca_orchestrate_screen.cpp ca_orchestrate_screen.hpp
     ca_orchestrate_dialogs.cpp ca_orchestrate_dialogs.hpp)
add_screen_test(NAME ca_orchestrate_core_tests DIR ca_orchestrate SOURCES ca_orchestrate_core_test.cpp
  LINK ca_orchestrate_core)
add_screen_test(NAME ca_orchestrate_gui_smoke_test DIR ca_orchestrate SOURCES ca_orchestrate_gui_smoke_test.cpp
  LINK ca_orchestrate_qt GUI)
if(TARGET ca_orchestrate_qt)
  # Screenshots against a running CA control (not a test; see the source).
  add_screen_program(ca_orchestrate_screenshots DIR ca_orchestrate SOURCES ca_orchestrate_screenshots.cpp
    LINK ca_orchestrate_qt)
  if(TARGET agents_qt)
    target_link_libraries(agents_qt PUBLIC ca_orchestrate_qt)
  endif()
endif()
=======
# ---- bus, telemetry ----------------------------------------------------------
add_screen(bus ANY_QT API_CLIENT
  CORE bus_model.cpp bus_model.hpp kanban_model.cpp kanban_model.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp bus_screen.cpp bus_screen.hpp bus_row_style.cpp bus_row_style.hpp
    kanban_board.cpp kanban_board.hpp)
add_screen_test(NAME bus_core_tests DIR bus SOURCES bus_core_test.cpp LINK bus_core)
add_screen_test(NAME bus_agent_colors_tests DIR bus SOURCES agent_colors_test.cpp LINK dashboard_core)
add_screen_test(NAME bus_kanban_core_tests DIR bus SOURCES kanban_core_test.cpp LINK bus_core
  DEFINES BUS_FIXTURE_DIR="${DASHBOARD_TEST_ROOT}/screens/bus/fixtures")
add_screen_test(NAME bus_kanban_gui_smoke_test DIR bus SOURCES kanban_gui_smoke_test.cpp LINK bus_qt
  DEFINES BUS_FIXTURE_DIR="${DASHBOARD_TEST_ROOT}/screens/bus/fixtures" GUI ANY_QT)
add_screen_test(NAME bus_gui_smoke_test DIR bus SOURCES bus_gui_smoke_test.cpp LINK bus_qt GUI ANY_QT)

add_screen(telemetry ANY_QT API_CLIENT
  CORE telemetry_theme.hpp telemetry_model.cpp telemetry_model.hpp
  QT register.cpp register.hpp telemetry_screen.cpp telemetry_screen.hpp
    telemetry_widgets.cpp telemetry_widgets.hpp)
add_screen_test(NAME telemetry_core_tests DIR telemetry SOURCES telemetry_core_test.cpp LINK telemetry_core)
add_screen_test(NAME telemetry_gui_smoke_test DIR telemetry SOURCES telemetry_gui_smoke_test.cpp
  LINK telemetry_qt GUI ANY_QT)

# ---- server ------------------------------------------------------------------
# Core: form and settings model, validation, uptime formatting, ServerControl interface.
add_screen(server ANY_QT API_CLIENT
  CORE server_core.cpp server_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp server_screen.cpp server_screen.hpp
  QT_LINK screen_common_qt server_core Qt6::Widgets
  API)
add_screen_test(NAME server_core_tests DIR server SOURCES server_core_test.cpp LINK server_core)
add_screen_test(NAME server_gui_smoke_test DIR server SOURCES server_gui_smoke_test.cpp
  LINK server_qt GUI ANY_QT)

# ---- report, crawl, blind, editor --------------------------------------------
add_screen(report ANY_QT API_CLIENT
  CORE report_model.cpp report_model.hpp
  QT register.cpp register.hpp report_screen.cpp report_screen.hpp)
add_screen_test(NAME report_core_tests DIR report SOURCES report_core_test.cpp LINK report_core)
add_screen_test(NAME report_gui_smoke_test DIR report SOURCES report_gui_smoke_test.cpp
  LINK report_qt GUI ANY_QT)

add_screen(crawl ANY_QT API_CLIENT
  CORE crawl_model.cpp crawl_model.hpp
  QT register.cpp register.hpp crawl_screen.cpp crawl_screen.hpp)
add_screen_test(NAME crawl_core_tests DIR crawl SOURCES crawl_core_test.cpp LINK crawl_core)
add_screen_test(NAME crawl_gui_smoke_test DIR crawl SOURCES crawl_gui_smoke_test.cpp
  LINK crawl_qt GUI ANY_QT)

add_screen(blind ANY_QT API_CLIENT
  CORE blind_model.cpp blind_model.hpp best_of_four_model.cpp best_of_four_model.hpp
  QT register.cpp register.hpp blind_screen.cpp blind_screen.hpp
    best_of_four_widget.cpp best_of_four_widget.hpp)
add_screen_test(NAME blind_core_tests DIR blind SOURCES blind_core_test.cpp LINK blind_core)
add_screen_test(NAME blind_gui_smoke_test DIR blind SOURCES blind_gui_smoke_test.cpp
  LINK blind_qt GUI ANY_QT)

add_screen(editor ANY_QT API_CLIENT
  CORE editor_model.cpp editor_model.hpp
  QT register.cpp register.hpp editor_screen.cpp editor_screen.hpp)
add_screen_test(NAME editor_core_tests DIR editor SOURCES editor_core_test.cpp LINK editor_core)
add_screen_test(NAME editor_gui_smoke_test DIR editor SOURCES editor_gui_smoke_test.cpp
  LINK editor_qt GUI ANY_QT)

add_subdirectory(atlas)
>>>>>>> RP
