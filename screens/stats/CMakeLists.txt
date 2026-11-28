cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_stats LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`stats_core`) — always builds & runs under ctest.
add_library(stats_core STATIC
  json_lite.hpp
  stats_model.cpp
  stats_model.hpp
)
target_include_directories(stats_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(stats_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(stats_core_tests test/stats_core_test.cpp)
  target_link_libraries(stats_core_tests PRIVATE stats_core)
  target_compile_options(stats_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME stats_core_tests COMMAND stats_core_tests)
endif()

# 2. Qt 6 Widgets layer (`stats_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(stats_qt STATIC
    register.cpp
    register.hpp
    stats_screen.cpp
    stats_screen.hpp
  )
  set_target_properties(stats_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(stats_qt PUBLIC
    screen_common_qt
    stats_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(stats_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(stats_qt PUBLIC dashboard_api)
    target_compile_definitions(stats_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(stats_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(stats_gui_smoke_test test/stats_gui_smoke_test.cpp)
    target_link_libraries(stats_gui_smoke_test PRIVATE stats_qt)
    target_compile_options(stats_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME stats_gui_smoke_test COMMAND stats_gui_smoke_test)
    set_tests_properties(stats_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
