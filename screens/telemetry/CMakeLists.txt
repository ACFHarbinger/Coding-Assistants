cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_telemetry LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`telemetry_core`) — always builds & runs under ctest.
add_library(telemetry_core STATIC
  json_lite.hpp
  telemetry_theme.hpp
  telemetry_model.cpp
  telemetry_model.hpp
)
target_include_directories(telemetry_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(telemetry_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(telemetry_core_tests test/telemetry_core_test.cpp)
  target_link_libraries(telemetry_core_tests PRIVATE telemetry_core)
  target_compile_options(telemetry_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME telemetry_core_tests COMMAND telemetry_core_tests)
endif()

# 2. Qt 6 Widgets layer (`telemetry_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(telemetry_qt STATIC
    register.cpp
    register.hpp
    telemetry_screen.cpp
    telemetry_screen.hpp
    telemetry_widgets.cpp
    telemetry_widgets.hpp
  )
  set_target_properties(telemetry_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(telemetry_qt PUBLIC
    screen_common_qt
    telemetry_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(telemetry_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(telemetry_qt PUBLIC dashboard_api)
    target_compile_definitions(telemetry_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(telemetry_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(telemetry_gui_smoke_test test/telemetry_gui_smoke_test.cpp)
    target_link_libraries(telemetry_gui_smoke_test PRIVATE telemetry_qt)
    target_compile_options(telemetry_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME telemetry_gui_smoke_test COMMAND telemetry_gui_smoke_test)
    set_tests_properties(telemetry_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
