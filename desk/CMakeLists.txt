cmake_minimum_required(VERSION 3.22)
project(rogue_play_desk LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(RP_DESK_REQUIRE_QT "Fail CMake configure if Qt6 Widgets/Network are missing" OFF)

include(CTest)

# ---------------------------------------------------------------------------
# 1. Qt-free core library (`desk_core`) — always builds & runs under ctest.
# ---------------------------------------------------------------------------
add_library(desk_core STATIC
  core/auth.cpp
  core/nav_registry.cpp
  core/server_config.cpp
  core/settings_store.cpp
  core/url_policy.cpp
)
target_include_directories(desk_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_compile_options(desk_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(desk_core_tests test/core_test.cpp)
  target_link_libraries(desk_core_tests PRIVATE desk_core)
  target_compile_options(desk_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME desk_core_tests COMMAND desk_core_tests)
endif()

# ---------------------------------------------------------------------------
# 2. Qt 6 Widgets desk shell & loopback HTTP client (`desk_api`, `rogue_play_desk`).
#    Requires: sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config
# ---------------------------------------------------------------------------
if(RP_DESK_REQUIRE_QT)
  find_package(Qt6 REQUIRED COMPONENTS Widgets Network)
else()
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
endif()

if(Qt6_FOUND)
  set(CMAKE_AUTOMOC ON)

  add_library(desk_api STATIC
    core/api/api_client.cpp
    core/api/api_client.hpp
  )
  target_link_libraries(desk_api PUBLIC desk_core Qt6::Core Qt6::Network)
  target_compile_options(desk_api PRIVATE -Wall -Wextra -Wpedantic)

  add_library(desk_shell STATIC
    app/main_window.cpp
    app/main_window.hpp
    app/placeholder_screen.cpp
    app/placeholder_screen.hpp
    app/server_launcher.cpp
    app/server_launcher.hpp
  )
  target_link_libraries(desk_shell PUBLIC desk_api Qt6::Widgets)
  target_compile_options(desk_shell PRIVATE -Wall -Wextra -Wpedantic)

  add_executable(rogue_play_desk app/main.cpp)
  target_link_libraries(rogue_play_desk PRIVATE desk_shell)
  target_compile_options(rogue_play_desk PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(desk_gui_smoke test/gui_smoke_test.cpp)
    target_link_libraries(desk_gui_smoke PRIVATE desk_shell)
    target_compile_options(desk_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME desk_gui_smoke COMMAND desk_gui_smoke)
    set_tests_properties(desk_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
else()
  message(WARNING
    "Qt6 Widgets/Network not found — built Qt-free desk_core and desk_core_tests only. "
    "Install prerequisites for the GUI app: "
    "sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config"
  )
endif()
