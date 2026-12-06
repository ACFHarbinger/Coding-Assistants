cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_blind LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`blind_core`) — always builds & runs under ctest.
add_library(blind_core STATIC
  json_lite.hpp
  blind_model.cpp
  blind_model.hpp
  best_of_four_model.cpp
  best_of_four_model.hpp
)
target_include_directories(blind_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(blind_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(blind_core_tests test/blind_core_test.cpp)
  target_link_libraries(blind_core_tests PRIVATE blind_core)
  target_compile_options(blind_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME blind_core_tests COMMAND blind_core_tests)
endif()

# 2. Qt 6 Widgets layer (`blind_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(blind_qt STATIC
    register.cpp
    register.hpp
    blind_screen.cpp
    blind_screen.hpp
    best_of_four_widget.cpp
    best_of_four_widget.hpp
  )
  set_target_properties(blind_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(blind_qt PUBLIC
    screen_common_qt
    blind_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(blind_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(blind_qt PUBLIC dashboard_api)
    target_compile_definitions(blind_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(blind_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(blind_gui_smoke_test test/blind_gui_smoke_test.cpp)
    target_link_libraries(blind_gui_smoke_test PRIVATE blind_qt)
    target_compile_options(blind_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME blind_gui_smoke_test COMMAND blind_gui_smoke_test)
    set_tests_properties(blind_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
