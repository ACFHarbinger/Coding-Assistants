cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_provenance LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

# Qt-free core: Provenance parsing (GET /provenance, GET /bible shapes).
set(PROVENANCE_CORE_SOURCES
  provenance_model.cpp
)
if(NOT TARGET extract_side_core)
  list(APPEND PROVENANCE_CORE_SOURCES
    ${CMAKE_CURRENT_SOURCE_DIR}/../extract/options/json_util.cpp
  )
endif()

add_library(provenance_core STATIC ${PROVENANCE_CORE_SOURCES})
target_include_directories(provenance_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
if(TARGET extract_side_core)
  target_link_libraries(provenance_core PUBLIC extract_side_core)
endif()
target_compile_options(provenance_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(provenance_core_tests test/provenance_core_test.cpp)
  target_link_libraries(provenance_core_tests PRIVATE provenance_core)
  target_compile_options(provenance_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME provenance_core_tests COMMAND provenance_core_tests)

  add_executable(provenance_live_test test/provenance_live_test.cpp)
  target_link_libraries(provenance_live_test PRIVATE provenance_core)
  target_compile_options(provenance_live_test PRIVATE -Wall -Wextra -Wpedantic)
  if(DEFINED ENV{RP_PROVENANCE_LIVE_PORT})
    add_test(NAME provenance_live_test
             COMMAND provenance_live_test --host 127.0.0.1 --port $ENV{RP_PROVENANCE_LIVE_PORT})
  endif()
endif()

if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(provenance_qt STATIC
    provenance_screen.cpp
    provenance_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(provenance_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(provenance_qt PUBLIC
    screen_common_qt
    provenance_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(provenance_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(provenance_qt PUBLIC dashboard_api)
    target_compile_definitions(provenance_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(provenance_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    find_package(Qt6 QUIET COMPONENTS Test)
    add_executable(provenance_gui_smoke_test test/provenance_gui_smoke_test.cpp)
    target_link_libraries(provenance_gui_smoke_test PRIVATE provenance_qt)
    if(TARGET Qt6::Test)
      target_link_libraries(provenance_gui_smoke_test PRIVATE Qt6::Test)
    endif()
    target_compile_options(provenance_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME provenance_gui_smoke_test COMMAND provenance_gui_smoke_test)
    set_tests_properties(provenance_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
