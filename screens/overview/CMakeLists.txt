cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_overview LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

add_library(overview_core STATIC
  json_lite.hpp
  overview_model.cpp
  overview_model.hpp
)
target_include_directories(overview_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(overview_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(overview_core_tests test/overview_core_test.cpp)
  target_link_libraries(overview_core_tests PRIVATE overview_core)
  target_compile_options(overview_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME overview_core_tests COMMAND overview_core_tests)

  add_executable(overview_live_test test/overview_live_test.cpp)
  target_link_libraries(overview_live_test PRIVATE overview_core)
  target_compile_options(overview_live_test PRIVATE -Wall -Wextra -Wpedantic)
  if(DEFINED ENV{RP_OVERVIEW_LIVE_PORT})
    add_test(NAME overview_live_test
             COMMAND overview_live_test --host 127.0.0.1 --port $ENV{RP_OVERVIEW_LIVE_PORT})
  endif()
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)
if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(overview_qt STATIC
    overview_screen.cpp
    overview_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(overview_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(overview_qt PUBLIC
    screen_common_qt
    overview_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(overview_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(overview_qt PUBLIC dashboard_api)
    target_compile_definitions(overview_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(overview_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(overview_gui_smoke_test test/overview_gui_smoke_test.cpp)
    target_link_libraries(overview_gui_smoke_test PRIVATE overview_qt)
    target_compile_options(overview_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME overview_gui_smoke_test COMMAND overview_gui_smoke_test)
    set_tests_properties(overview_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
