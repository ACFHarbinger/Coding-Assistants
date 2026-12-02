cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_server LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core (`server_core`) — form/settings model, validation, uptime
# formatting, ServerControl interface. Always builds & runs under ctest.
add_library(server_core STATIC
  server_core.cpp
  server_core.hpp
)
target_include_directories(server_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
if(TARGET dashboard_core)
  target_link_libraries(server_core PUBLIC dashboard_core)
endif()
target_compile_options(server_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(server_core_tests test/server_core_test.cpp)
  target_link_libraries(server_core_tests PRIVATE server_core)
  target_compile_options(server_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME server_core_tests COMMAND server_core_tests)
endif()

# 2. Qt 6 Widgets layer (`server_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets)
if(Qt6_FOUND)
  add_library(server_qt STATIC
    register.cpp
    register.hpp
    server_screen.cpp
    server_screen.hpp
  )
  set_target_properties(server_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(server_qt PUBLIC
    screen_common_qt
    server_core
    Qt6::Widgets
  )
  if(TARGET dashboard_core)
    target_link_libraries(server_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(server_qt PUBLIC dashboard_api)
    target_compile_definitions(server_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(server_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(server_gui_smoke_test test/server_gui_smoke_test.cpp)
    target_link_libraries(server_gui_smoke_test PRIVATE server_qt)
    target_compile_options(server_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME server_gui_smoke_test COMMAND server_gui_smoke_test)
    set_tests_properties(server_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
