cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_bus LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`bus_core`) — always builds & runs under ctest.
add_library(bus_core STATIC
  json_lite.hpp
  bus_model.cpp
  bus_model.hpp
)
target_include_directories(bus_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(bus_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(bus_core_tests test/bus_core_test.cpp)
  target_link_libraries(bus_core_tests PRIVATE bus_core)
  target_compile_options(bus_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME bus_core_tests COMMAND bus_core_tests)
endif()

# 2. Qt 6 Widgets layer (`bus_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(bus_qt STATIC
    register.cpp
    register.hpp
    bus_screen.cpp
    bus_screen.hpp
  )
  set_target_properties(bus_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(bus_qt PUBLIC
    screen_common_qt
    bus_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(bus_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(bus_qt PUBLIC dashboard_api)
    target_compile_definitions(bus_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(bus_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(bus_gui_smoke_test test/bus_gui_smoke_test.cpp)
    target_link_libraries(bus_gui_smoke_test PRIVATE bus_qt)
    target_compile_options(bus_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME bus_gui_smoke_test COMMAND bus_gui_smoke_test)
    set_tests_properties(bus_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
