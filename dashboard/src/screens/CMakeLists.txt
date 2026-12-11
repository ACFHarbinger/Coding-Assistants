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
