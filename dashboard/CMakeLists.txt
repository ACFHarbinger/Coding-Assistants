cmake_minimum_required(VERSION 3.22)
# Coding-Assistants dashboard shell, copied from Rogue Play's dashboard at the pin in
# UPSTREAM.md. The RP_* option names are kept so the two trees merge back cleanly.
project(ca_dashboard LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(RP_DASHBOARD_REQUIRE_QT "Fail CMake configure if Qt6 Widgets/Network are missing" OFF)
option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

# Opt-in sanitizers (verification-suite roadmap L6), off by default. Example:
#   -DRP_SANITIZE="address;undefined"   (or the `asan` preset)
# Applied with add_*_options before any target so every target and screen
# subdirectory picks it up.
set(RP_SANITIZE "" CACHE STRING "Sanitizers to enable, e.g. address;undefined (empty = off)")
if(RP_SANITIZE)
  list(JOIN RP_SANITIZE "," _rp_sanitize)
  message(STATUS "Dashboard sanitizers: -fsanitize=${_rp_sanitize}")
  add_compile_options(-fsanitize=${_rp_sanitize} -fno-omit-frame-pointer)
  add_link_options(-fsanitize=${_rp_sanitize})
endif()

include(CTest)
include(cmake/DashboardScreen.cmake)

# ---------------------------------------------------------------------------
# 1. Qt-free core library (`dashboard_core`) — always builds & runs under ctest.
# ---------------------------------------------------------------------------
add_library(dashboard_core STATIC
  src/core/agent_colors.cpp
  src/core/auth.cpp
  src/core/ca_control.cpp
  src/core/command_palette.cpp
  src/core/json/json_util.cpp
  src/core/layout_keys.cpp
  src/core/nav_registry.cpp
  src/core/server_config.cpp
  src/core/settings_store.cpp
  src/core/status_bar_model.cpp
  src/core/theme.cpp
  src/core/url_policy.cpp
)
# Compile the control board's canonical aliases into the standalone dashboard.
set(alias_file "${CMAKE_CURRENT_SOURCE_DIR}/../control/src/board/client/agent_aliases.json")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${alias_file}")
file(READ "${alias_file}" aliases)
string(JSON alias_count LENGTH "${aliases}")
set(alias_entries "")
math(EXPR last_alias "${alias_count} - 1")
foreach(i RANGE 0 ${last_alias})
  string(JSON alias MEMBER "${aliases}" ${i})
  string(JSON name GET "${aliases}" "${alias}")
  string(APPEND alias_entries "  {R\"alias(${alias})alias\", R\"alias(${name})alias\"},\n")
endforeach()
file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/agent_aliases.inc" CONTENT "${alias_entries}")
target_include_directories(dashboard_core PUBLIC ${DASHBOARD_INCLUDE_ROOT} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
target_compile_options(dashboard_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(dashboard_core_tests test/core/core_test.cpp)
  target_link_libraries(dashboard_core_tests PRIVATE dashboard_core)
  target_compile_options(dashboard_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME dashboard_core_tests COMMAND dashboard_core_tests)

  add_executable(core_json_tests test/core/core_json_test.cpp)
  target_link_libraries(core_json_tests PRIVATE dashboard_core)
  target_compile_options(core_json_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME core_json_tests COMMAND core_json_tests)
  set_tests_properties(core_json_tests PROPERTIES SKIP_RETURN_CODE 77)

  add_executable(status_bar_model_tests test/core/status_bar_model_test.cpp)
  target_link_libraries(status_bar_model_tests PRIVATE dashboard_core)
  target_compile_options(status_bar_model_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME status_bar_model_tests COMMAND status_bar_model_tests)

  add_executable(ca_control_tests test/core/ca_control_test.cpp)
  target_link_libraries(ca_control_tests PRIVATE dashboard_core)
  target_compile_options(ca_control_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME ca_control_tests COMMAND ca_control_tests)

  # Every verbatim file under dashboard/ still matches Rogue Play at the pin (UPSTREAM.md).
  # Prints "skipped" and passes when the RP repo or the pinned commit is not available.
  find_package(Python3 COMPONENTS Interpreter)
  if(Python3_Interpreter_FOUND)
    add_test(NAME upstream_drift
             COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/check_upstream_drift.py
                     --root ${CMAKE_CURRENT_SOURCE_DIR})
    # The checker itself, on scratch trees (needs git; skips without it).
    add_test(NAME upstream_drift_selftest
             COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/tools/test_check_upstream_drift.py)
  endif()
endif()

# ---------------------------------------------------------------------------
# 2. Qt 6 discovery + loopback HTTP client (`dashboard_api`).
#    Requires: sudo apt install qt6-base-dev ninja-build. The shell needs no libmpv,
#    Qt Multimedia, Qt WebEngine or Qt Quick.
# ---------------------------------------------------------------------------
if(RP_DASHBOARD_ENABLE_QT)
  if(RP_DASHBOARD_REQUIRE_QT)
    find_package(Qt6 REQUIRED COMPONENTS Widgets Network)
  else()
    find_package(Qt6 QUIET COMPONENTS Widgets Network)
  endif()
else()
  set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(dashboard_api STATIC
    src/net/api_client.cpp
    src/net/api_client.hpp
  )
  set_target_properties(dashboard_api PROPERTIES AUTOMOC ON)
  target_link_libraries(dashboard_api PUBLIC dashboard_core Qt6::Core Qt6::Network)
  target_compile_options(dashboard_api PRIVATE -Wall -Wextra -Wpedantic)
endif()

# ---------------------------------------------------------------------------
# 3. Screens (src/screens/CMakeLists.txt; helpers in cmake/DashboardScreen.cmake).
# ---------------------------------------------------------------------------
add_subdirectory(src/screens screens)

# ---------------------------------------------------------------------------
# 4. Qt 6 Widgets dashboard shell & executable (`dashboard_shell`, `ca_dashboard`).
# ---------------------------------------------------------------------------
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(dashboard_shell STATIC
    src/app/command_palette_dialog.cpp
    src/app/command_palette_dialog.hpp
    src/app/launcher_server_control.cpp
    src/app/launcher_server_control.hpp
    src/app/main_window.cpp
    src/app/main_window.hpp
    src/app/server_launcher.cpp
    src/app/server_launcher.hpp
    src/app/shortcut_help_dialog.cpp
    src/app/shortcut_help_dialog.hpp
    src/app/single_instance.cpp
    src/app/single_instance.hpp
  )
  set_target_properties(dashboard_shell PROPERTIES AUTOMOC ON)
  target_link_libraries(dashboard_shell PUBLIC
    dashboard_api
    screen_common_qt
    server_qt
    agents_qt
    Qt6::Widgets
  )
  target_compile_options(dashboard_shell PRIVATE -Wall -Wextra -Wpedantic)

  add_executable(ca_dashboard src/app/main.cpp)
  target_link_libraries(ca_dashboard PRIVATE dashboard_shell)
  target_compile_options(ca_dashboard PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(dashboard_gui_smoke test/app/gui_smoke_test.cpp)
    target_link_libraries(dashboard_gui_smoke PRIVATE dashboard_shell)
    target_include_directories(dashboard_gui_smoke PRIVATE ${DASHBOARD_TEST_ROOT})
    target_compile_options(dashboard_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME dashboard_gui_smoke COMMAND dashboard_gui_smoke)
    set_tests_properties(dashboard_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    # Lane 29: start/attach/stop/crash-restart of the CA control child process
    # against a fake `src.main` (skips when python3 is absent).
    add_executable(dashboard_server_launcher_test test/app/server_launcher_test.cpp)
    target_link_libraries(dashboard_server_launcher_test PRIVATE dashboard_shell)
    target_include_directories(dashboard_server_launcher_test PRIVATE ${DASHBOARD_TEST_ROOT})
    target_compile_options(dashboard_server_launcher_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME dashboard_server_launcher_test COMMAND dashboard_server_launcher_test)
    set_tests_properties(dashboard_server_launcher_test PROPERTIES
                         ENVIRONMENT "QT_QPA_PLATFORM=offscreen" TIMEOUT 120
                         SKIP_RETURN_CODE 77)
  endif()
else()
  message(WARNING
    "Qt6 Widgets/Network not found or disabled — built Qt-free dashboard_core, screen cores, and ctest targets only. "
    "Install prerequisites for the GUI app: sudo apt install qt6-base-dev ninja-build"
  )
endif()
