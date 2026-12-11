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
