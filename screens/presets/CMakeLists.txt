cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_presets LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

# Qt-free core: Presets parsing (GET /presets, GET /bible shapes).
set(PRESETS_CORE_SOURCES
  presets_model.cpp
)
if(NOT TARGET extract_side_core)
  list(APPEND PRESETS_CORE_SOURCES
    ${CMAKE_CURRENT_SOURCE_DIR}/../extract/options/json_util.cpp
  )
endif()

add_library(presets_core STATIC ${PRESETS_CORE_SOURCES})
target_include_directories(presets_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
if(TARGET extract_side_core)
  target_link_libraries(presets_core PUBLIC extract_side_core)
endif()
target_compile_options(presets_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(presets_core_tests test/presets_core_test.cpp)
  target_link_libraries(presets_core_tests PRIVATE presets_core)
  target_compile_options(presets_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME presets_core_tests COMMAND presets_core_tests)

  add_executable(presets_live_test test/presets_live_test.cpp)
  target_link_libraries(presets_live_test PRIVATE presets_core)
  target_compile_options(presets_live_test PRIVATE -Wall -Wextra -Wpedantic)
  if(DEFINED ENV{RP_PRESETS_LIVE_PORT})
    add_test(NAME presets_live_test
             COMMAND presets_live_test --host 127.0.0.1 --port $ENV{RP_PRESETS_LIVE_PORT})
  endif()
endif()

if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(presets_qt STATIC
    presets_screen.cpp
    presets_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(presets_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(presets_qt PUBLIC
    screen_common_qt
    presets_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(presets_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(presets_qt PUBLIC dashboard_api)
    target_compile_definitions(presets_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(presets_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    find_package(Qt6 QUIET COMPONENTS Test)
    add_executable(presets_gui_smoke_test test/presets_gui_smoke_test.cpp)
    target_link_libraries(presets_gui_smoke_test PRIVATE presets_qt)
    if(TARGET Qt6::Test)
      target_link_libraries(presets_gui_smoke_test PRIVATE Qt6::Test)
    endif()
    target_compile_options(presets_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME presets_gui_smoke_test COMMAND presets_gui_smoke_test)
    set_tests_properties(presets_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
