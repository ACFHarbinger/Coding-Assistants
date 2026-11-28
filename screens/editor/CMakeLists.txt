cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_editor LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`editor_core`) — always builds & runs under ctest.
add_library(editor_core STATIC
  json_lite.hpp
  editor_model.cpp
  editor_model.hpp
)
target_include_directories(editor_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(editor_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(editor_core_tests test/editor_core_test.cpp)
  target_link_libraries(editor_core_tests PRIVATE editor_core)
  target_compile_options(editor_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME editor_core_tests COMMAND editor_core_tests)
endif()

# 2. Qt 6 Widgets layer (`editor_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(editor_qt STATIC
    register.cpp
    register.hpp
    editor_screen.cpp
    editor_screen.hpp
  )
  set_target_properties(editor_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(editor_qt PUBLIC
    screen_common_qt
    editor_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(editor_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(editor_qt PUBLIC dashboard_api)
    target_compile_definitions(editor_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(editor_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(editor_gui_smoke_test test/editor_gui_smoke_test.cpp)
    target_link_libraries(editor_gui_smoke_test PRIVATE editor_qt)
    target_compile_options(editor_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME editor_gui_smoke_test COMMAND editor_gui_smoke_test)
    set_tests_properties(editor_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
