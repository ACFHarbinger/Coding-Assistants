cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_report LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`report_core`) — always builds & runs under ctest.
add_library(report_core STATIC
  json_lite.hpp
  report_model.cpp
  report_model.hpp
)
target_include_directories(report_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(report_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(report_core_tests test/report_core_test.cpp)
  target_link_libraries(report_core_tests PRIVATE report_core)
  target_compile_options(report_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME report_core_tests COMMAND report_core_tests)
endif()

# 2. Qt 6 Widgets layer (`report_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(report_qt STATIC
    register.cpp
    register.hpp
    report_screen.cpp
    report_screen.hpp
  )
  set_target_properties(report_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(report_qt PUBLIC
    screen_common_qt
    report_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(report_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(report_qt PUBLIC dashboard_api)
    target_compile_definitions(report_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(report_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(report_gui_smoke_test test/report_gui_smoke_test.cpp)
    target_link_libraries(report_gui_smoke_test PRIVATE report_qt)
    target_compile_options(report_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME report_gui_smoke_test COMMAND report_gui_smoke_test)
    set_tests_properties(report_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
