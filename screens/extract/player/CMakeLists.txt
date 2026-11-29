cmake_minimum_required(VERSION 3.22)

# Supports both standalone builds (`cmake -S dashboard/screens/extract/player -B ...`)
# and `add_subdirectory(screens/extract/player)` from `dashboard/CMakeLists.txt`.
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rogue_play_extract_player LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

option(RP_EXTRACT_PLAYER_REQUIRE_QT "Fail configure if Qt6 Widgets/OpenGLWidgets are missing" OFF)
option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

find_package(PkgConfig QUIET)
if(PkgConfig_FOUND)
  pkg_check_modules(MPV QUIET IMPORTED_TARGET mpv)
endif()

# ---------------------------------------------------------------------------
# 1. Qt-free core + live libmpv engine (`extract_player_core`)
#    Compiles & runs TODAY against `libmpv.so.2` (dlopen fallback) or `libmpv-dev`.
# ---------------------------------------------------------------------------
add_library(extract_player_core STATIC
  mpv_capi.hpp
  mpv_engine.cpp
  mpv_engine.hpp
  mpv_loader.cpp
  mpv_loader.hpp
  player_session.cpp
  player_session.hpp
  shortcuts.cpp
  shortcuts.hpp
  time_format.cpp
  time_format.hpp
)
target_include_directories(extract_player_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../../..
)
target_compile_options(extract_player_core PRIVATE -Wall -Wextra -Wpedantic)

if(MPV_FOUND)
  target_compile_definitions(extract_player_core PUBLIC RP_DASHBOARD_HAS_MPV_DEV=1)
  target_link_libraries(extract_player_core PUBLIC PkgConfig::MPV)
else()
  target_compile_definitions(extract_player_core PUBLIC RP_DASHBOARD_HAS_MPV_DEV=0)
  target_link_libraries(extract_player_core PUBLIC ${CMAKE_DL_LIBS})
endif()

if(BUILD_TESTING)
  add_executable(extract_player_core_tests test/player_core_test.cpp)
  target_link_libraries(extract_player_core_tests PRIVATE extract_player_core)
  target_compile_options(extract_player_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME extract_player_core_tests COMMAND extract_player_core_tests)

  add_executable(extract_player_mpv_live_test test/mpv_live_test.cpp)
  target_link_libraries(extract_player_mpv_live_test PRIVATE extract_player_core)
  target_compile_options(extract_player_mpv_live_test PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME extract_player_mpv_live_test COMMAND extract_player_mpv_live_test)
endif()

# ---------------------------------------------------------------------------
# 2. Qt 6 Widgets + OpenGL libmpv player (`extract_player_qt`, `extract_player_demo`)
#    Requires: sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config
# ---------------------------------------------------------------------------
if(RP_DASHBOARD_ENABLE_QT)
  if(RP_EXTRACT_PLAYER_REQUIRE_QT)
    find_package(Qt6 REQUIRED COMPONENTS Widgets OpenGLWidgets)
  else()
    find_package(Qt6 QUIET COMPONENTS Widgets OpenGLWidgets)
  endif()
else()
  set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(extract_player_qt STATIC
    extract_player_widget.cpp
    extract_player_widget.hpp
    mpv_widget.cpp
    mpv_widget.hpp
    scrub_bar_widget.cpp
    scrub_bar_widget.hpp
    time_input_widget.cpp
    time_input_widget.hpp
    video_tabs_widget.cpp
    video_tabs_widget.hpp
  )
  set_target_properties(extract_player_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(extract_player_qt PUBLIC
    extract_player_core
    Qt6::Widgets
    Qt6::OpenGLWidgets
  )
  target_compile_options(extract_player_qt PRIVATE -Wall -Wextra -Wpedantic)

  add_executable(extract_player_demo demo_main.cpp)
  target_link_libraries(extract_player_demo PRIVATE extract_player_qt)
  target_compile_options(extract_player_demo PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(extract_player_gui_smoke test/player_gui_smoke_test.cpp)
    target_link_libraries(extract_player_gui_smoke PRIVATE extract_player_qt)
    target_compile_options(extract_player_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME extract_player_gui_smoke COMMAND extract_player_gui_smoke)
    set_tests_properties(extract_player_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
else()
  message(WARNING
    "Qt6 Widgets/OpenGLWidgets not found — built extract_player_core + live libmpv ctest targets only. "
    "Install prerequisites for the Qt 6 player widget: "
    "sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config"
  )
endif()

# #304: tests/demos isolate LayoutStore via dashboard/testutil/isolated_settings.hpp
if(TARGET screen_common_qt)
  if(TARGET extract_player_demo)
    target_link_libraries(extract_player_demo PRIVATE screen_common_qt)
  endif()
  if(TARGET extract_player_gui_smoke)
    target_link_libraries(extract_player_gui_smoke PRIVATE screen_common_qt)
  endif()
endif()
