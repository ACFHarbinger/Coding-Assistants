cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_tasks LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# ---------------------------------------------------------------------------
# 1. Qt-free core library (`tasks_core`) — always builds & runs under ctest.
# ---------------------------------------------------------------------------
add_library(tasks_core STATIC
  json_lite.hpp
  tasks_model.cpp
  tasks_model.hpp
)
target_include_directories(tasks_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(tasks_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(tasks_core_tests test/tasks_core_test.cpp)
  target_link_libraries(tasks_core_tests PRIVATE tasks_core)
  target_compile_options(tasks_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME tasks_core_tests COMMAND tasks_core_tests)

  # Live loopback HTTP test against a real local control server (opt-in via RP_TASKS_LIVE_PORT).
  add_executable(tasks_live_test test/tasks_live_test.cpp)
  target_link_libraries(tasks_live_test PRIVATE tasks_core)
  target_compile_options(tasks_live_test PRIVATE -Wall -Wextra -Wpedantic)
  if(DEFINED ENV{RP_TASKS_LIVE_PORT})
    add_test(NAME tasks_live_test
             COMMAND tasks_live_test --host 127.0.0.1 --port $ENV{RP_TASKS_LIVE_PORT})
  endif()
endif()

# ---------------------------------------------------------------------------
# 2. Qt 6 Widgets layer (`tasks_qt`) + registration + offscreen GUI smoke.
# ---------------------------------------------------------------------------
option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)
if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(tasks_qt STATIC
    register.cpp
    register.hpp
    tasks_screen.cpp
    tasks_screen.hpp
  )
  set_target_properties(tasks_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(tasks_qt PUBLIC
    screen_common_qt
    tasks_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(tasks_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(tasks_qt PUBLIC dashboard_api)
    target_compile_definitions(tasks_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(tasks_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(tasks_gui_smoke_test test/tasks_gui_smoke_test.cpp)
    target_link_libraries(tasks_gui_smoke_test PRIVATE tasks_qt)
    target_compile_options(tasks_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME tasks_gui_smoke_test COMMAND tasks_gui_smoke_test)
    set_tests_properties(tasks_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
