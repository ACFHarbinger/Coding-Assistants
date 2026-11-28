cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_economy LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`economy_core`) — always builds & runs under ctest.
add_library(economy_core STATIC
  json_lite.hpp
  economy_model.cpp
  economy_model.hpp
)
target_include_directories(economy_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(economy_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(economy_core_tests test/economy_core_test.cpp)
  target_link_libraries(economy_core_tests PRIVATE economy_core)
  target_compile_options(economy_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME economy_core_tests COMMAND economy_core_tests)
endif()

# 2. Qt 6 Widgets layer (`economy_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(economy_qt STATIC
    register.cpp
    register.hpp
    economy_screen.cpp
    economy_screen.hpp
  )
  set_target_properties(economy_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(economy_qt PUBLIC
    screen_common_qt
    economy_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(economy_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(economy_qt PUBLIC dashboard_api)
    target_compile_definitions(economy_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(economy_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(economy_gui_smoke_test test/economy_gui_smoke_test.cpp)
    target_link_libraries(economy_gui_smoke_test PRIVATE economy_qt)
    target_compile_options(economy_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME economy_gui_smoke_test COMMAND economy_gui_smoke_test)
    set_tests_properties(economy_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
