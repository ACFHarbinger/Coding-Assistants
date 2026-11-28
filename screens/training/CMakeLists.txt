cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_training LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

# Qt-free core: Training parsing (GET /training, GET /bible shapes).
set(TRAINING_CORE_SOURCES
  training_model.cpp
)
if(NOT TARGET extract_side_core)
  list(APPEND TRAINING_CORE_SOURCES
    ${CMAKE_CURRENT_SOURCE_DIR}/../extract/options/json_util.cpp
  )
endif()

add_library(training_core STATIC ${TRAINING_CORE_SOURCES})
target_include_directories(training_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
if(TARGET extract_side_core)
  target_link_libraries(training_core PUBLIC extract_side_core)
endif()
target_compile_options(training_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(training_core_tests test/training_core_test.cpp)
  target_link_libraries(training_core_tests PRIVATE training_core)
  target_compile_options(training_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME training_core_tests COMMAND training_core_tests)

  add_executable(training_live_test test/training_live_test.cpp)
  target_link_libraries(training_live_test PRIVATE training_core)
  target_compile_options(training_live_test PRIVATE -Wall -Wextra -Wpedantic)
  if(DEFINED ENV{RP_TRAINING_LIVE_PORT})
    add_test(NAME training_live_test
             COMMAND training_live_test --host 127.0.0.1 --port $ENV{RP_TRAINING_LIVE_PORT})
  endif()
endif()

if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(training_qt STATIC
    training_screen.cpp
    training_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(training_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(training_qt PUBLIC
    screen_common_qt
    training_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(training_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(training_qt PUBLIC dashboard_api)
    target_compile_definitions(training_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(training_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    find_package(Qt6 QUIET COMPONENTS Test)
    add_executable(training_gui_smoke_test test/training_gui_smoke_test.cpp)
    target_link_libraries(training_gui_smoke_test PRIVATE training_qt)
    if(TARGET Qt6::Test)
      target_link_libraries(training_gui_smoke_test PRIVATE Qt6::Test)
    endif()
    target_compile_options(training_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME training_gui_smoke_test COMMAND training_gui_smoke_test)
    set_tests_properties(training_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
